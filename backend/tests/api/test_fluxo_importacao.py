"""Fluxo ponta a ponta: cadastro → cálculo → recálculo → provisão → Excel → auditoria."""

import io
import re
from decimal import Decimal
from itertools import count

import pytest
from openpyxl import load_workbook

_seq = count(100)


@pytest.fixture
def payload(refs):
    n = next(_seq)
    return {
        "numero_ip": f"IP-26-{n:04d}",
        "data_ip": "2026-10-16",
        "tipo_importacao_id": refs["tipos"]["USO_CONSUMO"],
        "modal": "MARITIMO",
        "valor_invoice": "10000.00",
        "moeda_invoice": "USD",
        "valor_frete": "2000.00",
        "moeda_frete": "USD",
        "qtd_itens": 10,
        "qtd_containers": 2,
        "taxa_usd": "5.000000",
        "valor_siscomex": "154.23",
        "valor_taxa_liberacao": "350.00",
        "peso_bruto_kg": "12000",
        "peso_liquido_kg": "11000",
        "transportadora_local_id": refs["transp"]["Rodo Norte Logística"],
        "despachante_id": refs["despachante"],
        "terminal_id": refs["term"]["Chibatão"],
    }


def _criar(client, headers, payload):
    r = client.post("/api/v1/importacoes", json=payload, headers=headers)
    assert r.status_code == 201, r.text
    return r.json()


def test_login_invalido(client):
    r = client.post("/api/v1/auth/login", json={"email": "pcm@forecast.local", "senha": "errada"})
    assert r.status_code == 401


def test_sem_token(client):
    assert client.get("/api/v1/importacoes").status_code == 401


def test_cadastro_calculo_e_valores(client, pcm, payload):
    imp = _criar(client, pcm, payload)
    assert imp["status"] == "RASCUNHO"
    assert imp["numero_processo"].startswith("IMP-")

    previa = client.post(f"/api/v1/importacoes/{imp['id']}/calculos/previa", headers=pcm).json()
    assert previa["exige_motivo"] is False

    r = client.post(f"/api/v1/importacoes/{imp['id']}/calculos", json={}, headers=pcm)
    assert r.status_code == 201, r.text
    calc = r.json()
    itens = {i["componente_codigo"]: i for i in calc["itens"]}
    # Mesmos valores do caso de referência do motor, com ICMS de 20% (alíquota de exemplo)
    assert itens["CIF"]["valor"] == "60000.00"  # valor aduaneiro, sem Siscomex
    assert itens["ICMS"]["memoria"]["variaveis"]["taxa_siscomex"] == "154.23"
    assert itens["II"]["valor"] == "0.00"  # suspenso
    assert itens["IPI"]["valor"] == "0.00"  # suspenso
    assert itens["II"]["memoria"]["suspenso"] is True
    assert itens["TAXA_SISCOMEX"]["valor"] == "154.23"
    assert itens["TAXA_SISCOMEX"]["natureza"] == "IMPOSTO"
    assert itens["TAXA_SISCOMEX"]["compoe_provisao"] is True
    assert itens["FRETE_INTL"]["valor"] == "10000.00"
    assert itens["TAXA_LIBERACAO"]["valor"] == "350.00"
    assert itens["DESPACHANTE"]["valor"] == "900.00"  # Uso e Consumo
    assert "TRANSP_SEC" not in itens and "AFRMM" not in itens
    assert itens["TCIF"]["valor"] == "700.00"  # 10 × 45 + 250
    assert itens["TCIF"]["competencia"] == "2026-11-01"  # IP no dia 16
    assert itens["II"]["competencia"] == "2026-10-01"
    assert "suspenso" not in itens["PIS"]["memoria"]
    assert itens["CIF"]["compoe_provisao"] is False
    assert "origens" in itens["DESPACHANTE"]["memoria"]
    assert len(calc["hash_integridade"]) == 64

    detalhe = client.get(f"/api/v1/importacoes/{imp['id']}", headers=pcm).json()
    assert detalhe["status"] == "CALCULADO"
    assert detalhe["calculo_vigente"]["numero_versao"] == 1


def test_adicionar_ativo_cobra_honorario_de_900(client, pcm, refs, payload):
    dados = {**payload, "tipo_importacao_id": refs["tipos"]["ADICIONAR_ATIVO"]}
    imp = _criar(client, pcm, dados)
    r = client.post(f"/api/v1/importacoes/{imp['id']}/calculos", json={}, headers=pcm)
    assert r.status_code == 201, r.text
    itens = {i["componente_codigo"]: i for i in r.json()["itens"]}
    assert itens["DESPACHANTE"]["valor"] == "900.00"
    assert itens["II"]["valor"] == "0.00"
    assert itens["PIS"]["valor"] == "1260.00"  # alíquotas copiadas de Uso e Consumo
    assert itens["ICMS"]["valor"] == "0.00"  # só Uso e Consumo tem ICMS


def test_taxa_de_liberacao_varia_por_processo(client, pcm, payload):
    totais = {}
    for taxa in ("280.00", "510.00"):
        dados = {
            **payload,
            "numero_ip": f"IP-26-{next(_seq):04d}",
            "valor_taxa_liberacao": taxa,
        }
        imp = _criar(client, pcm, dados)
        assert imp["valor_taxa_liberacao"] == taxa
        r = client.post(f"/api/v1/importacoes/{imp['id']}/calculos", json={}, headers=pcm)
        assert r.status_code == 201, r.text
        itens = {i["componente_codigo"]: i["valor"] for i in r.json()["itens"]}
        assert itens["TAXA_LIBERACAO"] == taxa
        assert itens["FRETE_INTL"] == "10000.00"
        totais[taxa] = Decimal(r.json()["total_provisionado"])
    assert totais["510.00"] - totais["280.00"] == Decimal("230.00")


def test_componentes_inativos_nao_aparecem(client, pcm):
    codigos = {c["codigo"] for c in client.get("/api/v1/componentes", headers=pcm).json()}
    assert not {"AFRMM", "TRANSP_SEC"} & codigos
    assert {"TAXA_SISCOMEX", "TAXA_LIBERACAO", "FRETE_INTL"} <= codigos


def test_recalculo_versiona_e_exige_motivo(client, pcm, payload):
    imp = _criar(client, pcm, payload)
    client.post(f"/api/v1/importacoes/{imp['id']}/calculos", json={}, headers=pcm)
    detalhe = client.get(f"/api/v1/importacoes/{imp['id']}", headers=pcm).json()
    total_v1 = Decimal(detalhe["calculo_vigente"]["total_provisionado"])

    alterado = {**payload, "taxa_usd": "5.500000", "versao": detalhe["versao"]}
    r = client.put(f"/api/v1/importacoes/{imp['id']}", json=alterado, headers=pcm)
    assert r.status_code == 200, r.text
    assert r.json()["calculo_desatualizado"] is True

    sem_motivo = client.post(f"/api/v1/importacoes/{imp['id']}/calculos", json={}, headers=pcm)
    assert sem_motivo.status_code == 422

    previa = client.post(f"/api/v1/importacoes/{imp['id']}/calculos/previa", headers=pcm).json()
    assert previa["exige_motivo"] is True
    assert Decimal(previa["diferencas"]["CIF"]["diferenca"]) == Decimal("6000.00")
    assert Decimal(previa["diferencas"]["FRETE_INTL"]["diferenca"]) == Decimal("1000.00")
    assert Decimal(previa["diferencas"]["TAXA_LIBERACAO"]["diferenca"]) == Decimal("0.00")

    r = client.post(
        f"/api/v1/importacoes/{imp['id']}/calculos",
        json={"motivo": "Atualização PTAX"},
        headers=pcm,
    )
    assert r.status_code == 201
    assert Decimal(r.json()["total_provisionado"]) > total_v1

    hist = client.get(f"/api/v1/importacoes/{imp['id']}/calculos", headers=pcm).json()
    assert [h["numero_versao"] for h in hist] == [2, 1]
    assert [h["vigente"] for h in hist] == [True, False]


def test_conflito_de_edicao(client, pcm, payload):
    imp = _criar(client, pcm, payload)
    desatualizado = {
        **payload,
        "observacoes": "x",
        "versao": imp["versao"] - 1 if imp["versao"] > 1 else 999,
    }
    r = client.put(f"/api/v1/importacoes/{imp['id']}", json=desatualizado, headers=pcm)
    assert r.status_code == 409


def test_validacoes_de_entrada(client, pcm, payload):
    sem_taxa = {**payload, "moeda_invoice": "CNY", "taxa_cny": None}
    r = client.post("/api/v1/importacoes", json=sem_taxa, headers=pcm)
    assert r.status_code == 422
    assert "taxa CNY" in r.text

    # IP é texto livre, sem formato fiscal; espaços são aparados e vazio vira nulo
    livre = {**payload, "numero_ip": "  PROV/2026 #7  "}
    r = client.post("/api/v1/importacoes", json=livre, headers=pcm)
    assert r.status_code == 201
    assert r.json()["numero_ip"] == "PROV/2026 #7"
    assert "tipo_declaracao" not in r.json()
    vazio = {**payload, "numero_ip": "   "}
    r = client.post("/api/v1/importacoes", json=vazio, headers=pcm)
    assert r.status_code == 201
    assert r.json()["numero_ip"] is None

    sem_datas = {**payload, "data_ip": None, "data_prevista": None}
    r = client.post("/api/v1/importacoes", json=sem_datas, headers=pcm)
    assert r.status_code == 422
    assert "data da IP ou a data prevista" in r.text

    so_prevista = {**payload, "numero_ip": None, "data_ip": None, "data_prevista": "2026-12-01"}
    assert client.post("/api/v1/importacoes", json=so_prevista, headers=pcm).status_code == 201


def test_numero_da_invoice_e_opcional_aparado_e_pesquisavel(client, pcm, payload):
    com = {**payload, "numero_ip": f"IP-26-{next(_seq):04d}", "numero_invoice": "  INV-ZX-4471  "}
    r = client.post("/api/v1/importacoes", json=com, headers=pcm)
    assert r.status_code == 201
    criado = r.json()
    assert criado["numero_invoice"] == "INV-ZX-4471"

    # a mesma invoice pode aparecer em outro processo (embarque parcial)
    outro = {**com, "numero_ip": f"IP-26-{next(_seq):04d}"}
    assert client.post("/api/v1/importacoes", json=outro, headers=pcm).status_code == 201

    # a pesquisa da lista encontra pelo número da invoice e devolve o campo no resumo
    lista = client.get("/api/v1/importacoes", params={"q": "ZX-4471"}, headers=pcm).json()
    assert lista["total"] == 2
    assert all(i["numero_invoice"] == "INV-ZX-4471" for i in lista["itens"])

    # vazio vira nulo e o campo não é obrigatório
    vazio = {**payload, "numero_ip": f"IP-26-{next(_seq):04d}", "numero_invoice": "   "}
    r = client.post("/api/v1/importacoes", json=vazio, headers=pcm)
    assert r.status_code == 201
    assert r.json()["numero_invoice"] is None

    # edição altera o número
    atual = client.get(f"/api/v1/importacoes/{criado['id']}", headers=pcm).json()
    corpo = {**com, "numero_invoice": "INV-ZX-9999", "versao": atual["versao"]}
    r = client.put(f"/api/v1/importacoes/{criado['id']}", json=corpo, headers=pcm)
    assert r.status_code == 200
    assert r.json()["numero_invoice"] == "INV-ZX-9999"


def test_ip_duplicada(client, pcm, payload):
    _criar(client, pcm, payload)
    r = client.post("/api/v1/importacoes", json=payload, headers=pcm)
    assert r.status_code == 409
    assert "IP" in r.json()["detail"]
    assert "IMP-" in r.json()["detail"]


def test_financeiro_nao_cadastra_nem_calcula(client, financeiro, pcm, payload):
    assert client.post("/api/v1/importacoes", json=payload, headers=financeiro).status_code == 403
    imp = _criar(client, pcm, payload)
    r = client.post(f"/api/v1/importacoes/{imp['id']}/calculos", json={}, headers=financeiro)
    assert r.status_code == 403
    assert client.get("/api/v1/importacoes", headers=financeiro).status_code == 200


def test_provisao_cancelamento_e_excel(client, pcm, financeiro, payload):
    payload = {**payload, "data_ip": "2027-03-10"}  # mês isolado
    imp = _criar(client, pcm, payload)
    client.post(f"/api/v1/importacoes/{imp['id']}/calculos", json={}, headers=pcm)

    params = {"de": "2027-03-01", "ate": "2027-03-01"}
    mensal = client.get("/api/v1/provisoes/mensal", params=params, headers=financeiro).json()
    codigos = {ln["chave"] for ln in mensal["linhas"]}
    assert "CIF" not in codigos and "II" in codigos
    assert re.fullmatch(r"\d+\.\d{2}", mensal["total"])  # string decimal, sem float
    total = Decimal(mensal["total"])
    assert total > 0

    por_processo = client.get(
        "/api/v1/provisoes/por-processo", params=params, headers=financeiro
    ).json()
    assert por_processo["linhas"][0]["rotulo"] == imp["numero_processo"]
    assert Decimal(por_processo["total"]) == total
    assert por_processo["linhas"][0]["numero_ip"] == imp["numero_ip"]
    assert "numero_declaracao" not in por_processo["linhas"][0]

    por_tipo = client.get("/api/v1/provisoes/por-tipo", params=params, headers=financeiro).json()
    assert por_tipo["linhas"][0]["chave"] == "USO_CONSUMO"

    for rota in (
        "/api/v1/provisoes/excel",
        "/api/v1/provisoes/mensal/excel",
        "/api/v1/provisoes/por-processo/excel",
    ):
        r = client.get(rota, params=params, headers=financeiro)
        assert r.status_code == 200
        wb = load_workbook(io.BytesIO(r.content))
        assert wb.sheetnames == ["Provisões"]
        planilha = wb.active
        cabecalho = [c.value for c in planilha[5]]
        assert cabecalho[:10] == [
            "Processo",
            "IP",
            "Invoice",
            "Data",
            "Tipo",
            "Modal",
            "Grupo",
            "Componente",
            "Competência",
            "Provisionado",
        ]
        assert "DI/DUIMP" not in cabecalho
        ultima = planilha.max_row
        assert planilha.cell(ultima, 1).value == "Total"
        # Coluna 10 = Provisionado, Coluna 14 = Realizado (nada fechado ainda)
        valor_excel = Decimal(str(planilha.cell(ultima, 10).value))
        assert valor_excel.quantize(Decimal("0.01")) == total
        assert planilha.cell(ultima, 14).value == 0
        assert planilha.cell(ultima, 15).value is None

        processos_linhas = [planilha.cell(lin, 1).value for lin in range(6, ultima)]
        componentes_linhas = [planilha.cell(lin, 8).value for lin in range(6, ultima)]
        assert set(processos_linhas) == {imp["numero_processo"]}
        assert "CIF" not in componentes_linhas
        assert "Imposto de Importação (suspenso)" in componentes_linhas
        assert "ICMS" in componentes_linhas
        assert "Frete internacional" in componentes_linhas

    r = client.post(
        f"/api/v1/importacoes/{imp['id']}/cancelar",
        json={"motivo": "Pedido cancelado"},
        headers=pcm,
    )
    assert r.json()["status"] == "CANCELADO"
    depois = client.get("/api/v1/provisoes/mensal", params=params, headers=financeiro).json()
    assert Decimal(depois["total"]) == 0


def test_excel_provisoes_agrupa_por_processo_respeita_data_e_faturas(
    client, pcm, financeiro, refs, payload
):
    # Dia 20 joga o TCIF para 09/2027, enquanto os demais itens ficam em 08/2027
    p1 = _criar(
        client,
        pcm,
        {
            **payload,
            "numero_ip": f"IP-26-{next(_seq):04d}",
            "numero_invoice": "INV-P1",
            "data_ip": "2027-08-20",
        },
    )
    client.post(f"/api/v1/importacoes/{p1['id']}/calculos", json={}, headers=pcm)
    p1_det = client.get(f"/api/v1/importacoes/{p1['id']}", headers=pcm).json()
    client.post(
        f"/api/v1/importacoes/{p1['id']}/despesas/PIS/fechar",
        json={"versao": p1_det["versao"], "numero_fatura": "FT-PIS-01", "valor": "1300.00"},
        headers=pcm,
    )

    p2 = _criar(
        client,
        pcm,
        {
            **payload,
            "numero_ip": f"IP-26-{next(_seq):04d}",
            "numero_invoice": "INV-P2",
            "data_ip": "2027-08-22",
            "tipo_importacao_id": refs["tipos"]["ADICIONAR_ATIVO"],
        },
    )
    client.post(f"/api/v1/importacoes/{p2['id']}/calculos", json={}, headers=pcm)

    # Só agosto: TCIF (competência 09/2027) fica fora e o total bate com a tela em 08/2027
    so_agosto = {"de": "2027-08-01", "ate": "2027-08-01"}
    mensal_ago = client.get("/api/v1/provisoes/mensal", params=so_agosto, headers=financeiro).json()
    wb_ago = load_workbook(
        io.BytesIO(
            client.get("/api/v1/provisoes/excel", params=so_agosto, headers=financeiro).content
        )
    ).active
    ultima_ago = wb_ago.max_row
    comps_ago = [wb_ago.cell(lin, 8).value for lin in range(6, ultima_ago)]
    assert "TCIF (SUFRAMA)" not in comps_ago
    total_ago_excel = Decimal(str(wb_ago.cell(ultima_ago, 10).value)).quantize(Decimal("0.01"))
    assert total_ago_excel == Decimal(mensal_ago["total"])
    assert Decimal(str(wb_ago.cell(ultima_ago, 14).value)).quantize(Decimal("0.01")) == Decimal(
        "1300.00"
    )
    assert "pendente(s)" in (wb_ago.cell(ultima_ago, 12).value or "")

    # Agosto a setembro: traz o TCIF junto aos demais itens de cada processo na mesma aba
    ago_set = {"de": "2027-08-01", "ate": "2027-09-01"}
    wb_periodo = load_workbook(
        io.BytesIO(
            client.get("/api/v1/provisoes/excel", params=ago_set, headers=financeiro).content
        )
    ).active
    ultima_per = wb_periodo.max_row
    linhas_proc = [wb_periodo.cell(lin, 1).value for lin in range(6, ultima_per)]
    # Todos os itens de p1 vêm juntos antes dos itens de p2
    ultimo_p1 = max(i for i, p in enumerate(linhas_proc) if p == p1["numero_processo"])
    primeiro_p2 = min(i for i, p in enumerate(linhas_proc) if p == p2["numero_processo"])
    assert ultimo_p1 < primeiro_p2

    linhas_pis = [
        lin
        for lin in range(6, ultima_per)
        if wb_periodo.cell(lin, 1).value == p1["numero_processo"]
        and wb_periodo.cell(lin, 8).value == "PIS importação"
    ]
    assert len(linhas_pis) == 1
    ln_pis = linhas_pis[0]
    assert wb_periodo.cell(ln_pis, 3).value == "INV-P1"
    assert wb_periodo.cell(ln_pis, 12).value == "Fechada"
    assert wb_periodo.cell(ln_pis, 13).value == "FT-PIS-01"
    assert Decimal(str(wb_periodo.cell(ln_pis, 14).value)).quantize(Decimal("0.01")) == Decimal(
        "1300.00"
    )

    # Filtro por tipo traz apenas o processo daquele tipo
    so_ativo = {**ago_set, "tipo": "ADICIONAR_ATIVO"}
    wb_tipo = load_workbook(
        io.BytesIO(
            client.get("/api/v1/provisoes/excel", params=so_ativo, headers=financeiro).content
        )
    ).active
    procs_tipo = {wb_tipo.cell(lin, 1).value for lin in range(6, wb_tipo.max_row)}
    assert procs_tipo == {p2["numero_processo"]}


def test_auditoria_registra_usuario_e_campos(client, pcm, admin, payload):
    imp = _criar(client, pcm, payload)
    alterado = {**payload, "observacoes": "Revisado", "versao": imp["versao"]}
    client.put(f"/api/v1/importacoes/{imp['id']}", json=alterado, headers=pcm)
    r = client.get(
        "/api/v1/auditoria",
        params={"tabela": "importacao", "registro_id": imp["id"]},
        headers=admin,
    ).json()
    acoes = [i["acao"] for i in r["itens"]]
    assert acoes == ["UPDATE", "INSERT"]
    assert r["itens"][0]["usuario_nome"] == "Analista PCM"
    assert r["itens"][0]["campos_alterados"] == ["observacoes"]


def test_dashboard(client, financeiro):
    r = client.get("/api/v1/dashboard", headers=financeiro)
    assert r.status_code == 200
    corpo = r.json()
    assert {"kpis", "serie", "importacoes_por_mes", "por_tipo", "composicao"} <= corpo.keys()
    assert len(corpo["serie"]) == 12


def test_excel_unificado_da_importacao_com_base_e_aliquota_nos_impostos(
    client, pcm, financeiro, payload
):
    imp = _criar(client, pcm, {**payload, "numero_ip": f"IP-26-{next(_seq):04d}"})
    sem_calc = client.get(f"/api/v1/importacoes/{imp['id']}/excel", headers=financeiro)
    assert sem_calc.status_code == 422

    client.post(f"/api/v1/importacoes/{imp['id']}/calculos", json={}, headers=pcm)
    det = client.get(f"/api/v1/importacoes/{imp['id']}", headers=pcm).json()
    client.post(
        f"/api/v1/importacoes/{imp['id']}/despesas/PIS/fechar",
        json={"versao": det["versao"], "numero_fatura": "DARF-PIS-01", "valor": "1260.00"},
        headers=pcm,
    )

    r = client.get(f"/api/v1/importacoes/{imp['id']}/excel", headers=financeiro)
    assert r.status_code == 200
    assert f"provisao-{imp['numero_processo']}-v1.xlsx" in r.headers["content-disposition"]

    wb = load_workbook(io.BytesIO(r.content))
    assert wb.sheetnames == ["Provisão"]
    ws = wb.active

    linha_cab = next(lin for lin in range(1, ws.max_row + 1) if ws.cell(lin, 1).value == "Item")
    cabecalho = [c.value for c in ws[linha_cab]]
    assert cabecalho[:7] == [
        "Item",
        "Base de cálculo",
        "Alíquota",
        "Competência",
        "Provisionado",
        "Provisionado + 20%",
        "Situação",
    ]

    ultima = ws.max_row
    assert ws.cell(ultima, 1).value == "Total"

    linhas = {
        ws.cell(lin, 1).value: [ws.cell(lin, col).value for col in range(1, 11)]
        for lin in range(linha_cab + 1, ultima)
    }
    # Todos os grupos juntos na mesma aba, com base e alíquota preenchidas nos impostos
    assert {
        "Impostos",
        "Imposto de Importação (suspenso)",
        "PIS importação",
        "Taxa Siscomex",
        "ICMS",
        "Taxas",
        "TCIF (SUFRAMA)",
        "Frete, transporte e armazenagem",
        "Frete internacional",
        "Serviços",
        "Despachante",
    } <= set(linhas.keys())

    ii_row = linhas["Imposto de Importação (suspenso)"]
    pis_row = linhas["PIS importação"]
    assert Decimal(str(ii_row[1])).quantize(Decimal("0.01")) == Decimal("60000.00")
    assert ii_row[2] == "Suspenso"
    assert Decimal(str(pis_row[1])).quantize(Decimal("0.01")) == Decimal("60000.00")
    assert Decimal(str(pis_row[2])).quantize(Decimal("0.0001")) == Decimal("0.0210")
    assert pis_row[6] == "Fechada"
    assert pis_row[7] == "DARF-PIS-01"
    assert Decimal(str(pis_row[8])).quantize(Decimal("0.01")) == Decimal("1260.00")
    assert linhas["Taxa Siscomex"][1] is None
    assert linhas["Taxa Siscomex"][2] == "Valor informado"
    assert Decimal(str(linhas["ICMS"][1])).quantize(Decimal("0.01")) == Decimal("84005.29")
    assert Decimal(str(linhas["ICMS"][2])).quantize(Decimal("0.01")) == Decimal("0.20")
    # Itens fora do grupo Impostos deixam Base de cálculo e Alíquota em branco
    assert linhas["Frete internacional"][1] is None
    assert linhas["Frete internacional"][2] is None
    # Subtotal do grupo Impostos já soma o realizado fechado do grupo
    assert Decimal(str(linhas["Impostos"][8])).quantize(Decimal("0.01")) == Decimal("1260.00")

    total_prov = Decimal(det["calculo_vigente"]["total_provisionado"])
    assert Decimal(str(ws.cell(ultima, 5).value)).quantize(Decimal("0.01")) == total_prov
    assert Decimal(str(ws.cell(ultima, 9).value)).quantize(Decimal("0.01")) == Decimal("1260.00")

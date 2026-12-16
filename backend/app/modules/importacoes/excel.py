"""Planilhas da provisão: cada item da despesa separado, com a margem de 20%.

- gerar_excel: um processo (detalhe da importação).
- gerar_excel_lista: os processos filtrados na lista de importações, com uma aba "Resumo" (uma
  linha por processo) e uma aba por processo, igual à exportação individual.

Exporta em qualquer situação com cálculo vigente (calculado, com despesa parcial ou fechada,
cancelado). Itens já fechados trazem a fatura e o realizado; os demais aparecem como pendentes.
"""

from __future__ import annotations

import io
import re
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta, timezone
from decimal import ROUND_HALF_UP, Decimal

import xlsxwriter
from xlsxwriter.workbook import Workbook
from xlsxwriter.worksheet import Worksheet

from app.models import Calculo, CalculoItem, Importacao
from app.modules.importacoes.schemas import DespesaFechada

# Margem de segurança ("gordura") sobre o provisionado, aplicada item a item, para a fatura não
# exigir nova aprovação se vier um pouco acima. Mesmo valor de frontend/src/lib/margem.ts.
MARGEM_PROVISAO_PCT = 20

GRUPOS = [
    ("IMPOSTO", "Impostos"),
    ("TAXA", "Taxas"),
    ("LOGISTICA", "Frete, transporte e armazenagem"),
    ("SERVICO", "Serviços"),
]

STATUS = {
    "RASCUNHO": "Rascunho",
    "CALCULADO": "Calculado",
    "FECHADO": "Fechado",
    "CANCELADO": "Cancelado",
}

CENTAVO = Decimal("0.01")
MOEDA = "R$ #,##0.00"
DIFERENCA = "+R$ #,##0.00;-R$ #,##0.00;R$ 0.00"

# Horário de Manaus (UTC−4, sem horário de verão), independente do fuso do servidor
FUSO = timezone(timedelta(hours=-4), "Manaus")


def com_margem(valor: Decimal) -> Decimal:
    """Provisionado + margem, arredondado a centavos."""
    return (valor * (100 + MARGEM_PROVISAO_PCT) / 100).quantize(CENTAVO, ROUND_HALF_UP)


def _data(d) -> str:
    return d.strftime("%d/%m/%Y") if d else "–"


def _agora() -> str:
    return f"{datetime.now(UTC).astimezone(FUSO):%d/%m/%Y %H:%M}"


@dataclass
class Processo:
    """Um processo a exportar; calculo None quando ainda não foi calculado."""

    imp: Importacao
    calculo: Calculo | None
    fechadas: list[DespesaFechada]


@dataclass
class Totais:
    provisionado: Decimal
    com_margem: Decimal
    realizado: Decimal
    diferenca: Decimal
    pendentes: int
    fechados: int


class _Formatos:
    def __init__(self, wb: Workbook):
        cor_cab = "#1F3A40"
        cab = {"bold": True, "bg_color": cor_cab, "font_color": "#FFFFFF", "border": 1}
        grupo = {"bold": True, "bg_color": "#EEF0EA", "border": 1}
        total = {"bold": True, "top": 2, "border": 1}
        self.titulo = wb.add_format({"bold": True, "font_size": 14})
        self.rotulo = wb.add_format({"font_color": "#555555"})
        self.info = wb.add_format({})
        self.info_moeda = wb.add_format({"num_format": MOEDA})
        self.cab = wb.add_format(cab)
        self.cab_num = wb.add_format({**cab, "align": "right"})
        self.grupo = wb.add_format(grupo)
        self.grupo_moeda = wb.add_format({**grupo, "num_format": MOEDA})
        self.texto = wb.add_format({"border": 1})
        self.texto_dir = wb.add_format({"border": 1, "align": "right"})
        self.link = wb.add_format({"border": 1, "font_color": "#0B5C7A", "underline": 1})
        self.moeda = wb.add_format({"num_format": MOEDA, "border": 1})
        self.pct = wb.add_format({"num_format": "0.00%", "border": 1})
        self.dif = wb.add_format({"num_format": DIFERENCA, "border": 1})
        self.total_txt = wb.add_format(total)
        self.total = wb.add_format({**total, "num_format": MOEDA})
        self.total_dif = wb.add_format({**total, "num_format": DIFERENCA})


def _escrever_processo(
    ws: Worksheet, f: _Formatos, p: Processo, emitido: str, voltar: str | None = None
) -> Totais:
    """Aba de um processo: dados, itens por grupo (provisionado, + margem, fatura) e total."""
    imp, calculo = p.imp, p.calculo
    assert calculo is not None
    ws.write(0, 0, f"Provisão do processo {imp.numero_processo}", f.titulo)
    if voltar:
        ws.write_url(0, 3, f"internal:'{voltar}'!A1", string="Voltar ao resumo")
    base = [i for i in calculo.itens if not i.compoe_provisao]
    calculado_em = calculo.calculado_em.astimezone(FUSO)
    info: list[tuple[str, str | Decimal]] = [
        ("IP", imp.numero_ip or "IP ainda não gerada"),
        ("Número da invoice", imp.numero_invoice or "–"),
        *([("Provisão baseada em", imp.origem.numero_processo)] if imp.origem is not None else []),
        ("Tipo de importação", imp.tipo_importacao.nome),
        ("Modal", "Marítimo" if imp.modal == "MARITIMO" else "Aéreo"),
        ("Data da IP", _data(imp.data_ip)),
        ("Data prevista", _data(imp.data_prevista)),
        ("Situação", STATUS.get(imp.status, imp.status)),
        (
            "Cálculo",
            f"versão {calculo.numero_versao}, de {calculado_em:%d/%m/%Y %H:%M}"
            + (f" por {calculo.usuario.nome}" if calculo.usuario else ""),
        ),
        *[(f"{i.componente_nome} (base de cálculo)", i.valor) for i in base],
        ("Margem sobre o provisionado", f"{MARGEM_PROVISAO_PCT}% em cada item"),
        ("Emitido em", emitido),
    ]
    linha = 2
    for rotulo, valor in info:
        ws.write(linha, 0, rotulo, f.rotulo)
        if isinstance(valor, Decimal):
            ws.write_number(linha, 1, float(valor), f.info_moeda)
        else:
            ws.write(linha, 1, valor, f.info)
        linha += 1

    linha += 1
    cabecalho = [
        ("Item", f.cab),
        ("Competência", f.cab),
        ("Provisionado", f.cab_num),
        (f"Provisionado + {MARGEM_PROVISAO_PCT}%", f.cab_num),
        ("Situação", f.cab),
        ("Nº da fatura", f.cab),
        ("Realizado", f.cab_num),
        (f"Diferença (realizado − provisionado + {MARGEM_PROVISAO_PCT}%)", f.cab_num),
    ]
    for col, (texto, fmt) in enumerate(cabecalho):
        ws.write(linha, col, texto, fmt)
    linha_cabecalho = linha

    por_codigo = {d.componente_codigo: d for d in p.fechadas}
    t = Totais(Decimal(0), Decimal(0), Decimal(0), Decimal(0), 0, 0)
    for natureza, titulo in GRUPOS:
        itens = [i for i in calculo.itens if i.compoe_provisao and i.natureza == natureza]
        if not itens:
            continue
        sub_prov = sum((i.valor for i in itens), Decimal(0))
        sub_margem = sum((com_margem(i.valor) for i in itens), Decimal(0))
        linha += 1
        ws.write(linha, 0, titulo, f.grupo)
        ws.write(linha, 1, "", f.grupo)
        ws.write_number(linha, 2, float(sub_prov), f.grupo_moeda)
        ws.write_number(linha, 3, float(sub_margem), f.grupo_moeda)
        for col in range(4, 8):
            ws.write(linha, col, "", f.grupo)
        for item in sorted(itens, key=lambda i: i.ordem):
            linha += 1
            nome = item.componente_nome
            if item.memoria.get("suspenso"):
                nome += " (suspenso)"
            ws.write(linha, 0, nome, f.texto)
            ws.write(linha, 1, f"{item.competencia:%m/%Y}", f.texto)
            ws.write_number(linha, 2, float(item.valor), f.moeda)
            ws.write_number(linha, 3, float(com_margem(item.valor)), f.moeda)
            fechada = por_codigo.get(item.componente_codigo)
            if fechada:
                diferenca = fechada.valor - com_margem(item.valor)
                ws.write(linha, 4, "Fechada", f.texto)
                ws.write(linha, 5, fechada.numero_fatura, f.texto)
                ws.write_number(linha, 6, float(fechada.valor), f.moeda)
                ws.write_number(linha, 7, float(diferenca), f.dif)
                t.realizado += fechada.valor
                t.diferenca += diferenca
                t.fechados += 1
            else:
                ws.write(linha, 4, "Pendente", f.texto)
                for col in range(5, 8):
                    ws.write(linha, col, "", f.texto)
                t.pendentes += 1
        t.provisionado += sub_prov
        t.com_margem += sub_margem

    linha += 1
    ws.write(linha, 0, "Total", f.total_txt)
    ws.write(linha, 1, "", f.total_txt)
    ws.write_number(linha, 2, float(t.provisionado), f.total)
    ws.write_number(linha, 3, float(t.com_margem), f.total)
    parcial = t.fechados and t.pendentes
    ws.write(linha, 4, f"{t.pendentes} pendente(s)" if parcial else "", f.total_txt)
    ws.write(linha, 5, "", f.total_txt)
    if t.fechados:
        # Realizado e diferença somam só os itens já fechados
        ws.write_number(linha, 6, float(t.realizado), f.total)
        ws.write_number(linha, 7, float(t.diferenca), f.total_dif)
    else:
        ws.write(linha, 6, "", f.total_txt)
        ws.write(linha, 7, "", f.total_txt)

    ws.set_column(0, 0, 38)
    ws.set_column(1, 1, 22)
    ws.set_column(2, 3, 20)
    ws.set_column(4, 5, 16)
    ws.set_column(6, 6, 20)
    ws.set_column(7, 7, 30)
    ws.freeze_panes(linha_cabecalho + 1, 1)
    return t


def _base_e_aliquota_imposto(
    item: CalculoItem, por_codigo: dict[str, Decimal], imp: Importacao
) -> tuple[Decimal | None, Decimal | str]:
    """Extrai a base monetária (em R$) e a alíquota/regra de cada imposto do cálculo."""
    variaveis = item.memoria.get("variaveis") or {}
    suspenso = bool(item.memoria.get("suspenso"))
    codigo = item.componente_codigo
    cif = por_codigo.get("CIF")

    if codigo == "II":
        aliq = variaveis.get("aliq.ii")
        return cif, "Suspenso" if suspenso else (Decimal(aliq) if aliq is not None else "")
    if codigo == "IPI":
        base_ipi = (cif or Decimal(0)) + por_codigo.get("II", Decimal(0))
        aliq = variaveis.get("aliq.ipi")
        return base_ipi, "Suspenso" if suspenso else (Decimal(aliq) if aliq is not None else "")
    if codigo in {"PIS", "COFINS"}:
        aliq = variaveis.get(f"aliq.{codigo.lower()}")
        return cif, Decimal(aliq) if aliq is not None else ""
    if codigo == "TAXA_SISCOMEX":
        informado = Decimal(variaveis.get("siscomex", "0"))
        regra = (
            "Valor informado"
            if informado > 0
            else f"Tabela ({imp.qtd_itens} {'item' if imp.qtd_itens == 1 else 'itens'})"
        )
        return None, regra
    if codigo == "ICMS":
        aliq_str = variaveis.get("aliq.icms")
        aliq_dec = Decimal(aliq_str) if aliq_str is not None else None
        soma = sum(
            (
                por_codigo.get(c, Decimal(0))
                for c in ("CIF", "TAXA_SISCOMEX", "II", "IPI", "PIS", "COFINS")
            ),
            Decimal(0),
        )
        if aliq_dec is not None and Decimal(0) < aliq_dec < Decimal(1):
            base_icms = (soma / (Decimal(1) - aliq_dec)).quantize(CENTAVO, ROUND_HALF_UP)
        else:
            base_icms = soma
        return base_icms, aliq_dec if aliq_dec is not None else ""

    if suspenso:
        return cif, "Suspenso"
    chave_aliq = next((k for k in variaveis if k.startswith("aliq.")), None)
    return (
        Decimal(variaveis["cif"]) if "cif" in variaveis else cif,
        Decimal(variaveis[chave_aliq]) if chave_aliq else "",
    )


def gerar_excel(
    imp: Importacao,
    calculo: Calculo,
    fechadas: list[DespesaFechada],
    emitido_por: str,
) -> bytes:
    buffer = io.BytesIO()
    wb = xlsxwriter.Workbook(buffer, {"in_memory": True})
    ws = wb.add_worksheet("Provisão")
    _escrever_processo(
        ws, _Formatos(wb), Processo(imp, calculo, fechadas), f"{_agora()} por {emitido_por}"
    )
    wb.close()
    return buffer.getvalue()


def gerar_excel_impostos(
    imp: Importacao,
    calculo: Calculo,
    fechadas: list[DespesaFechada],
    emitido_por: str,
) -> bytes:
    """Planilha somente com os impostos do processo, com base de cálculo e alíquota."""
    buffer = io.BytesIO()
    wb = xlsxwriter.Workbook(buffer, {"in_memory": True})
    ws = wb.add_worksheet("Impostos")
    f = _Formatos(wb)
    emitido = f"{_agora()} por {emitido_por}"

    ws.write(0, 0, f"Impostos do processo {imp.numero_processo}", f.titulo)
    base = [i for i in calculo.itens if not i.compoe_provisao]
    calculado_em = calculo.calculado_em.astimezone(FUSO)
    info: list[tuple[str, str | Decimal]] = [
        ("IP", imp.numero_ip or "IP ainda não gerada"),
        ("Número da invoice", imp.numero_invoice or "–"),
        *([("Provisão baseada em", imp.origem.numero_processo)] if imp.origem is not None else []),
        ("Tipo de importação", imp.tipo_importacao.nome),
        ("Modal", "Marítimo" if imp.modal == "MARITIMO" else "Aéreo"),
        ("Data da IP", _data(imp.data_ip)),
        ("Data prevista", _data(imp.data_prevista)),
        ("Situação", STATUS.get(imp.status, imp.status)),
        (
            "Cálculo",
            f"versão {calculo.numero_versao}, de {calculado_em:%d/%m/%Y %H:%M}"
            + (f" por {calculo.usuario.nome}" if calculo.usuario else ""),
        ),
        *[(f"{i.componente_nome} (base aduaneira)", i.valor) for i in base],
        ("Margem sobre o provisionado", f"{MARGEM_PROVISAO_PCT}% em cada item"),
        ("Emitido em", emitido),
    ]
    linha = 2
    for rotulo, valor in info:
        ws.write(linha, 0, rotulo, f.rotulo)
        if isinstance(valor, Decimal):
            ws.write_number(linha, 1, float(valor), f.info_moeda)
        else:
            ws.write(linha, 1, valor, f.info)
        linha += 1

    linha += 1
    cabecalho = [
        ("Imposto", f.cab),
        ("Base de cálculo", f.cab_num),
        ("Alíquota", f.cab_num),
        ("Competência", f.cab),
        ("Provisionado", f.cab_num),
        (f"Provisionado + {MARGEM_PROVISAO_PCT}%", f.cab_num),
        ("Situação", f.cab),
        ("Nº da fatura", f.cab),
        ("Realizado", f.cab_num),
        (f"Diferença (realizado − provisionado + {MARGEM_PROVISAO_PCT}%)", f.cab_num),
    ]
    for col, (texto, fmt) in enumerate(cabecalho):
        ws.write(linha, col, texto, fmt)
    linha_cabecalho = linha

    por_codigo_valor = {i.componente_codigo: i.valor for i in calculo.itens}
    fechadas_por_codigo = {d.componente_codigo: d for d in fechadas}
    impostos = sorted(
        (i for i in calculo.itens if i.compoe_provisao and i.natureza == "IMPOSTO"),
        key=lambda i: i.ordem,
    )

    t = Totais(Decimal(0), Decimal(0), Decimal(0), Decimal(0), 0, 0)
    for item in impostos:
        linha += 1
        nome = item.componente_nome
        if item.memoria.get("suspenso"):
            nome += " (suspenso)"
        base_calc, aliq = _base_e_aliquota_imposto(item, por_codigo_valor, imp)
        margem = com_margem(item.valor)

        ws.write(linha, 0, nome, f.texto)
        if base_calc is not None:
            ws.write_number(linha, 1, float(base_calc), f.moeda)
        else:
            ws.write(linha, 1, "", f.texto)
        if isinstance(aliq, Decimal):
            ws.write_number(linha, 2, float(aliq), f.pct)
        else:
            ws.write(linha, 2, aliq, f.texto_dir)
        ws.write(linha, 3, f"{item.competencia:%m/%Y}", f.texto)
        ws.write_number(linha, 4, float(item.valor), f.moeda)
        ws.write_number(linha, 5, float(margem), f.moeda)

        fechada = fechadas_por_codigo.get(item.componente_codigo)
        if fechada:
            diferenca = fechada.valor - margem
            ws.write(linha, 6, "Fechada", f.texto)
            ws.write(linha, 7, fechada.numero_fatura, f.texto)
            ws.write_number(linha, 8, float(fechada.valor), f.moeda)
            ws.write_number(linha, 9, float(diferenca), f.dif)
            t.realizado += fechada.valor
            t.diferenca += diferenca
            t.fechados += 1
        else:
            ws.write(linha, 6, "Pendente", f.texto)
            for col in range(7, 10):
                ws.write(linha, col, "", f.texto)
            t.pendentes += 1
        t.provisionado += item.valor
        t.com_margem += margem

    linha += 1
    ws.write(linha, 0, "Total dos impostos", f.total_txt)
    for col in range(1, 4):
        ws.write(linha, col, "", f.total_txt)
    ws.write_number(linha, 4, float(t.provisionado), f.total)
    ws.write_number(linha, 5, float(t.com_margem), f.total)
    parcial = t.fechados and t.pendentes
    ws.write(linha, 6, f"{t.pendentes} pendente(s)" if parcial else "", f.total_txt)
    ws.write(linha, 7, "", f.total_txt)
    if t.fechados:
        ws.write_number(linha, 8, float(t.realizado), f.total)
        ws.write_number(linha, 9, float(t.diferenca), f.total_dif)
    else:
        ws.write(linha, 8, "", f.total_txt)
        ws.write(linha, 9, "", f.total_txt)

    ws.set_column(0, 0, 36)
    ws.set_column(1, 2, 20)
    ws.set_column(3, 3, 15)
    ws.set_column(4, 5, 20)
    ws.set_column(6, 7, 16)
    ws.set_column(8, 8, 20)
    ws.set_column(9, 9, 30)
    ws.freeze_panes(linha_cabecalho + 1, 1)
    wb.close()
    return buffer.getvalue()


def _nome_aba(imp: Importacao, usados: set[str]) -> str:
    """Nome de aba válido no Excel (até 31 caracteres, sem []:*?/\\ e único)."""
    nome = imp.numero_processo + (f" {imp.numero_ip}" if imp.numero_ip else "")
    nome = re.sub(r"[\[\]:*?/\\']", "-", nome)[:31]
    candidato, n = nome, 2
    while candidato.lower() in usados:
        sufixo = f" ({n})"
        candidato = nome[: 31 - len(sufixo)] + sufixo
        n += 1
    usados.add(candidato.lower())
    return candidato


def gerar_excel_lista(processos: list[Processo], filtros: str, emitido_por: str) -> bytes:
    buffer = io.BytesIO()
    wb = xlsxwriter.Workbook(buffer, {"in_memory": True})
    f = _Formatos(wb)
    emitido = f"{_agora()} por {emitido_por}"
    resumo = wb.add_worksheet("Resumo")
    usados = {"resumo"}

    abas: list[tuple[Processo, str | None, Totais | None]] = []
    for p in processos:
        if p.calculo is None:
            abas.append((p, None, None))
            continue
        nome = _nome_aba(p.imp, usados)
        totais = _escrever_processo(wb.add_worksheet(nome), f, p, emitido, voltar="Resumo")
        abas.append((p, nome, totais))

    resumo.write(0, 0, "Provisão das importações", f.titulo)
    resumo.write(1, 0, f"Filtros: {filtros}", f.rotulo)
    resumo.write(
        2,
        0,
        f"{len(processos)} processo(s). Margem de {MARGEM_PROVISAO_PCT}% em cada item. "
        f"Emitido em {emitido}.",
        f.rotulo,
    )
    resumo.write(3, 0, "Clique no processo para abrir a aba com os itens da despesa.", f.rotulo)

    linha = 5
    cabecalho = [
        ("Processo", f.cab),
        ("IP", f.cab),
        ("Invoice", f.cab),
        ("Data", f.cab),
        ("Tipo", f.cab),
        ("Modal", f.cab),
        ("Situação", f.cab),
        ("Provisionado", f.cab_num),
        (f"Provisionado + {MARGEM_PROVISAO_PCT}%", f.cab_num),
        ("Realizado", f.cab_num),
        (f"Diferença (realizado − provisionado + {MARGEM_PROVISAO_PCT}%)", f.cab_num),
        ("Itens pendentes", f.cab_num),
    ]
    for col, (texto, fmt) in enumerate(cabecalho):
        resumo.write(linha, col, texto, fmt)
    linha_cabecalho = linha

    soma = Totais(Decimal(0), Decimal(0), Decimal(0), Decimal(0), 0, 0)
    for p, nome, t in abas:
        imp = p.imp
        linha += 1
        if nome:
            resumo.write_url(linha, 0, f"internal:'{nome}'!A1", f.link, string=imp.numero_processo)
        else:
            resumo.write(linha, 0, imp.numero_processo, f.texto)
        data_ref = _data(imp.data_ip or imp.data_prevista)
        if not imp.data_ip and imp.data_prevista:
            data_ref += " (prevista)"
        situacao = STATUS.get(imp.status, imp.status)
        if t is None:
            situacao += " (sem cálculo)"
        elif imp.calculo_desatualizado:
            situacao += " (recálculo pendente)"
        valores_texto = [
            imp.numero_ip or "IP não gerada",
            imp.numero_invoice or "–",
            data_ref,
            imp.tipo_importacao.nome,
            "Marítimo" if imp.modal == "MARITIMO" else "Aéreo",
            situacao,
        ]
        for col, valor in enumerate(valores_texto, start=1):
            resumo.write(linha, col, valor, f.texto)
        if t is None:
            for col in range(7, 12):
                resumo.write(linha, col, "", f.texto)
            continue
        resumo.write_number(linha, 7, float(t.provisionado), f.moeda)
        resumo.write_number(linha, 8, float(t.com_margem), f.moeda)
        if t.fechados:
            resumo.write_number(linha, 9, float(t.realizado), f.moeda)
            resumo.write_number(linha, 10, float(t.diferenca), f.dif)
        else:
            resumo.write(linha, 9, "", f.texto)
            resumo.write(linha, 10, "", f.texto)
        resumo.write_number(linha, 11, t.pendentes, f.texto)
        if imp.status != "CANCELADO":
            soma.provisionado += t.provisionado
            soma.com_margem += t.com_margem
            soma.realizado += t.realizado
            soma.diferenca += t.diferenca
            soma.pendentes += t.pendentes
            soma.fechados += t.fechados

    linha += 1
    resumo.write(linha, 0, "Total (sem cancelados)", f.total_txt)
    for col in range(1, 7):
        resumo.write(linha, col, "", f.total_txt)
    resumo.write_number(linha, 7, float(soma.provisionado), f.total)
    resumo.write_number(linha, 8, float(soma.com_margem), f.total)
    if soma.fechados:
        resumo.write_number(linha, 9, float(soma.realizado), f.total)
        resumo.write_number(linha, 10, float(soma.diferenca), f.total_dif)
    else:
        resumo.write(linha, 9, "", f.total_txt)
        resumo.write(linha, 10, "", f.total_txt)
    resumo.write_number(linha, 11, soma.pendentes, f.total_txt)

    resumo.set_column(0, 0, 22)
    resumo.set_column(1, 2, 18)
    resumo.set_column(3, 3, 20)
    resumo.set_column(4, 4, 18)
    resumo.set_column(5, 6, 16)
    resumo.set_column(7, 9, 18)
    resumo.set_column(10, 10, 30)
    resumo.set_column(11, 11, 14)
    resumo.freeze_panes(linha_cabecalho + 1, 1)
    resumo.activate()
    wb.close()
    return buffer.getvalue()

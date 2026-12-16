"""Consolidação das provisões a partir dos cálculos vigentes."""

from __future__ import annotations

import io
from collections import defaultdict
from dataclasses import dataclass
from datetime import UTC, date, datetime
from decimal import Decimal

import xlsxwriter
from dateutil.relativedelta import relativedelta
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.erros import ErroNegocio
from app.models import (
    Calculo,
    CalculoItem,
    ComponenteCusto,
    Importacao,
    ImportacaoDespesa,
    TipoImportacao,
)
from app.modules.importacoes.excel import (
    DIFERENCA,
    FUSO,
    GRUPOS,
    MARGEM_PROVISAO_PCT,
    MOEDA,
    com_margem,
)

MAX_MESES = 24
ZERO = Decimal(0)
ORDEM_GRUPO = {natureza: indice for indice, (natureza, _) in enumerate(GRUPOS)}
ROTULO_GRUPO = dict(GRUPOS)


@dataclass
class Linha:
    competencia: date
    codigo: str
    nome: str
    natureza: str
    ordem: int
    valor: Decimal
    importacao_id: str
    numero: int
    numero_ip: str | None
    numero_invoice: str | None
    origem_id: str | None
    data_referencia: date | None
    modal: str
    tipo_codigo: str
    tipo_nome: str
    suspenso: bool = False
    # Valor e fatura do item, quando já fechado (fica na competência em que foi provisionado)
    realizado: Decimal | None = None
    numero_fatura: str | None = None


def meses(de: date, ate: date) -> list[date]:
    de, ate = de.replace(day=1), ate.replace(day=1)
    if ate < de:
        raise ErroNegocio("A competência final deve ser igual ou posterior à inicial")
    lista = []
    atual = de
    while atual <= ate:
        lista.append(atual)
        atual += relativedelta(months=1)
    if len(lista) > MAX_MESES:
        raise ErroNegocio(f"Consulte no máximo {MAX_MESES} meses por vez")
    return lista


def buscar_linhas(db: Session, de: date, ate: date, tipo: str | None = None) -> list[Linha]:
    data_ref = func.coalesce(Importacao.data_ip, Importacao.data_prevista)
    consulta = (
        select(
            CalculoItem.competencia,
            CalculoItem.componente_codigo,
            CalculoItem.componente_nome,
            CalculoItem.natureza,
            CalculoItem.ordem,
            CalculoItem.valor,
            Importacao.id,
            Importacao.numero,
            Importacao.numero_ip,
            Importacao.numero_invoice,
            Importacao.origem_id,
            data_ref,
            Importacao.modal,
            TipoImportacao.codigo,
            TipoImportacao.nome,
            CalculoItem.memoria,
            ImportacaoDespesa.valor,
            ImportacaoDespesa.numero_fatura,
        )
        .join(Calculo, Calculo.id == CalculoItem.calculo_id)
        .outerjoin(ImportacaoDespesa, ImportacaoDespesa.calculo_item_id == CalculoItem.id)
        .join(ComponenteCusto, ComponenteCusto.id == CalculoItem.componente_id)
        .join(Importacao, Importacao.id == Calculo.importacao_id)
        .join(TipoImportacao, TipoImportacao.id == Importacao.tipo_importacao_id)
        .where(
            Calculo.vigente.is_(True),
            ComponenteCusto.ativo.is_(True),
            Importacao.status != "CANCELADO",
            CalculoItem.compoe_provisao.is_(True),
            CalculoItem.competencia >= de.replace(day=1),
            CalculoItem.competencia <= ate.replace(day=1),
        )
    )
    if tipo:
        consulta = consulta.where(TipoImportacao.codigo == tipo)
    return [
        Linha(
            competencia=row[0],
            codigo=row[1],
            nome=row[2],
            natureza=row[3],
            ordem=row[4],
            valor=row[5],
            importacao_id=str(row[6]),
            numero=row[7],
            numero_ip=row[8],
            numero_invoice=row[9],
            origem_id=str(row[10]) if row[10] else None,
            data_referencia=row[11],
            modal=row[12],
            tipo_codigo=row[13],
            tipo_nome=row[14],
            suspenso=bool((row[15] or {}).get("suspenso")),
            realizado=row[16],
            numero_fatura=row[17],
        )
        for row in db.execute(consulta)
    ]


def _montar(competencias: list[date], grupos: dict[str, dict], linhas: list[Linha], chave, extra):
    """Soma provisionado e realizado (faturas dos itens fechados) por grupo e competência."""
    for ln in linhas:
        k = chave(ln)
        if k not in grupos:
            grupos[k] = {
                **extra(ln),
                "valores": defaultdict(lambda: ZERO),
                "realizados": defaultdict(lambda: ZERO),
                "total": ZERO,
                "total_realizado": ZERO,
            }
        mes = ln.competencia.isoformat()
        grupos[k]["valores"][mes] += ln.valor
        grupos[k]["total"] += ln.valor
        if ln.realizado is not None:
            grupos[k]["realizados"][mes] += ln.realizado
            grupos[k]["total_realizado"] += ln.realizado
    totais = {m.isoformat(): ZERO for m in competencias}
    totais_realizados = {m.isoformat(): ZERO for m in competencias}
    for ln in linhas:
        totais[ln.competencia.isoformat()] += ln.valor
        if ln.realizado is not None:
            totais_realizados[ln.competencia.isoformat()] += ln.realizado
    saida = []
    for g in grupos.values():
        for campo in ("valores", "realizados"):
            g[campo] = {m.isoformat(): g[campo].get(m.isoformat(), ZERO) for m in competencias}
        saida.append(g)
    return {
        "competencias": [m.isoformat() for m in competencias],
        "linhas": saida,
        "totais": totais,
        "total": sum(totais.values(), ZERO),
        "totais_realizados": totais_realizados,
        "total_realizado": sum(totais_realizados.values(), ZERO),
    }


def mensal(db: Session, de: date, ate: date, tipo: str | None) -> dict:
    competencias = meses(de, ate)
    linhas = sorted(buscar_linhas(db, de, ate, tipo), key=lambda ln: (ln.ordem, ln.codigo))
    return _montar(
        competencias,
        {},
        linhas,
        chave=lambda ln: ln.codigo,
        extra=lambda ln: {"chave": ln.codigo, "rotulo": ln.nome, "natureza": ln.natureza},
    )


def por_processo(db: Session, de: date, ate: date, tipo: str | None) -> dict:
    competencias = meses(de, ate)
    linhas = sorted(
        buscar_linhas(db, de, ate, tipo),
        key=lambda ln: (ln.data_referencia or date.min, ln.numero),
    )
    resultado = _montar(
        competencias,
        {},
        linhas,
        chave=lambda ln: ln.importacao_id,
        extra=lambda ln: {
            "chave": ln.importacao_id,
            "rotulo": f"IMP-{ln.numero:05d}",
            "numero_ip": ln.numero_ip,
            "data_referencia": ln.data_referencia.isoformat() if ln.data_referencia else None,
            "tipo_codigo": ln.tipo_codigo,
            "tipo_nome": ln.tipo_nome,
        },
    )
    return resultado


def por_tipo(db: Session, de: date, ate: date, tipo: str | None) -> dict:
    competencias = meses(de, ate)
    linhas = sorted(buscar_linhas(db, de, ate, tipo), key=lambda ln: ln.tipo_nome)
    return _montar(
        competencias,
        {},
        linhas,
        chave=lambda ln: ln.tipo_codigo,
        extra=lambda ln: {"chave": ln.tipo_codigo, "rotulo": ln.tipo_nome},
    )


VISOES = {
    "mensal": mensal,
    "por-processo": por_processo,
    "por-tipo": por_tipo,
}


def linhas_para_excel(db: Session, de: date, ate: date, tipo: str | None = None) -> list[Linha]:
    """Todos os itens provisionados no período filtrado, agrupados por processo e grupo."""
    meses(de, ate)
    return sorted(
        buscar_linhas(db, de, ate, tipo),
        key=lambda ln: (
            ln.data_referencia or date.min,
            ln.numero,
            ORDEM_GRUPO.get(ln.natureza, len(GRUPOS)),
            ln.ordem,
            ln.codigo,
        ),
    )


def gerar_excel(linhas: list[Linha], filtros: str, emitido_por: str) -> bytes:
    """Planilha única com todas as provisões de cada processo (impostos, taxas e despesas)."""
    buffer = io.BytesIO()
    wb = xlsxwriter.Workbook(buffer, {"in_memory": True})
    ws = wb.add_worksheet("Provisões")

    cor_cab = "#1F3A40"
    cor_real = "#F2F4EE"
    cab = {"bold": True, "bg_color": cor_cab, "font_color": "#FFFFFF", "border": 1}
    total = {"bold": True, "top": 2, "border": 1}

    f_titulo = wb.add_format({"bold": True, "font_size": 14})
    f_info = wb.add_format({"font_color": "#555555"})
    f_cab = wb.add_format(cab)
    f_cab_num = wb.add_format({**cab, "align": "right"})
    f_texto = wb.add_format({"border": 1})
    f_texto_real = wb.add_format({"border": 1, "bg_color": cor_real})
    f_moeda = wb.add_format({"num_format": MOEDA, "border": 1})
    f_moeda_real = wb.add_format({"num_format": MOEDA, "border": 1, "bg_color": cor_real})
    f_dif = wb.add_format({"num_format": DIFERENCA, "border": 1})
    f_total_txt = wb.add_format(total)
    f_total = wb.add_format({**total, "num_format": MOEDA})
    f_total_real = wb.add_format({**total, "num_format": MOEDA, "bg_color": cor_real})
    f_total_dif = wb.add_format({**total, "num_format": DIFERENCA})

    qtd_processos = len({ln.importacao_id for ln in linhas})
    emitido = f"{datetime.now(UTC).astimezone(FUSO):%d/%m/%Y %H:%M} por {emitido_por}"

    ws.write(0, 0, "Provisões por processo", f_titulo)
    ws.write(1, 0, f"Filtros: {filtros}", f_info)
    ws.write(
        2,
        0,
        f"{qtd_processos} processo(s), {len(linhas)} item(ns). "
        f"Margem de {MARGEM_PROVISAO_PCT}% em cada item. Emitido em {emitido}.",
        f_info,
    )

    linha = 4
    cabecalho = [
        ("Processo", f_cab),
        ("IP", f_cab),
        ("Invoice", f_cab),
        ("Data", f_cab),
        ("Tipo", f_cab),
        ("Modal", f_cab),
        ("Grupo", f_cab),
        ("Componente", f_cab),
        ("Competência", f_cab),
        ("Provisionado", f_cab_num),
        (f"Provisionado + {MARGEM_PROVISAO_PCT}%", f_cab_num),
        ("Situação", f_cab),
        ("Nº da fatura", f_cab),
        ("Realizado", f_cab_num),
        (f"Diferença (realizado − provisionado + {MARGEM_PROVISAO_PCT}%)", f_cab_num),
    ]
    for col, (texto, fmt) in enumerate(cabecalho):
        ws.write(linha, col, texto, fmt)
    linha_cabecalho = linha

    total_prov = ZERO
    total_margem = ZERO
    total_realizado = ZERO
    total_dif = ZERO
    pendentes = 0
    fechados = 0

    for ln in linhas:
        linha += 1
        invoice = ln.numero_invoice or ("Provisão sem invoice" if ln.origem_id else "")
        componente = f"{ln.nome} (suspenso)" if ln.suspenso else ln.nome
        margem = com_margem(ln.valor)
        textos = [
            f"IMP-{ln.numero:05d}",
            ln.numero_ip or "",
            invoice,
            ln.data_referencia.strftime("%d/%m/%Y") if ln.data_referencia else "",
            ln.tipo_nome,
            "Marítimo" if ln.modal == "MARITIMO" else "Aéreo",
            ROTULO_GRUPO.get(ln.natureza, ln.natureza),
            componente,
            f"{ln.competencia:%m/%Y}",
        ]
        for col, valor in enumerate(textos):
            ws.write(linha, col, valor, f_texto)
        ws.write_number(linha, 9, float(ln.valor), f_moeda)
        ws.write_number(linha, 10, float(margem), f_moeda)
        if ln.realizado is not None:
            dif = ln.realizado - margem
            ws.write(linha, 11, "Fechada", f_texto)
            ws.write(linha, 12, ln.numero_fatura or "", f_texto)
            ws.write_number(linha, 13, float(ln.realizado), f_moeda_real)
            ws.write_number(linha, 14, float(dif), f_dif)
            total_realizado += ln.realizado
            total_dif += dif
            fechados += 1
        else:
            ws.write(linha, 11, "Pendente", f_texto)
            ws.write(linha, 12, "", f_texto)
            ws.write(linha, 13, "", f_texto_real)
            ws.write(linha, 14, "", f_texto)
            pendentes += 1
        total_prov += ln.valor
        total_margem += margem

    linha_ultimo_item = linha
    linha += 1
    ws.write(linha, 0, "Total", f_total_txt)
    for col in range(1, 9):
        ws.write(linha, col, "", f_total_txt)
    ws.write_number(linha, 9, float(total_prov), f_total)
    ws.write_number(linha, 10, float(total_margem), f_total)
    ws.write(linha, 11, f"{pendentes} pendente(s)" if (fechados and pendentes) else "", f_total_txt)
    ws.write(linha, 12, "", f_total_txt)
    ws.write_number(linha, 13, float(total_realizado), f_total_real)
    if fechados:
        ws.write_number(linha, 14, float(total_dif), f_total_dif)
    else:
        ws.write(linha, 14, "", f_total_txt)

    if linhas:
        ws.autofilter(linha_cabecalho, 0, linha_ultimo_item, len(cabecalho) - 1)
    ws.set_column(0, 0, 14)
    ws.set_column(1, 2, 18)
    ws.set_column(3, 3, 14)
    ws.set_column(4, 4, 20)
    ws.set_column(5, 5, 12)
    ws.set_column(6, 6, 30)
    ws.set_column(7, 7, 28)
    ws.set_column(8, 8, 14)
    ws.set_column(9, 10, 20)
    ws.set_column(11, 11, 15)
    ws.set_column(12, 12, 18)
    ws.set_column(13, 13, 18)
    ws.set_column(14, 14, 30)
    ws.freeze_panes(linha_cabecalho + 1, 1)
    wb.close()
    return buffer.getvalue()

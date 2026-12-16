from datetime import date
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Path, Query, Response, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.deps import Permissoes, exigir
from app.core.erros import ErroNegocio
from app.models import Calculo, TipoImportacao, Usuario
from app.modules.calculo import service as calculo_service
from app.modules.importacoes import excel, service
from app.modules.importacoes.schemas import (
    CalculoResumo,
    CalculoSaida,
    Cancelamento,
    FechamentoItem,
    ImportacaoAtualizacao,
    ImportacaoDetalhe,
    ImportacaoNova,
    Pagina,
    PreviaSaida,
    RegistroCalculo,
)

router = APIRouter(prefix="/importacoes", tags=["Importações"])

Ler = Annotated[Usuario, Depends(exigir(Permissoes.IMPORTACAO_LER))]
Editar = Annotated[Usuario, Depends(exigir(Permissoes.IMPORTACAO_EDITAR))]
Calcular = Annotated[Usuario, Depends(exigir(Permissoes.CALCULO_EXECUTAR))]
DB = Annotated[Session, Depends(get_db)]


def _detalhe(db: Session, imp) -> ImportacaoDetalhe:
    vigente = calculo_service.calculo_vigente(db, imp.id)
    detalhe = ImportacaoDetalhe.model_validate(imp)
    if vigente:
        detalhe.calculo_vigente = CalculoSaida.model_validate(calculo_service.para_saida(vigente))
    detalhe.despesas_fechadas = service.despesas_fechadas(db, imp)
    return detalhe


@router.get("", response_model=Pagina)
def listar(
    db: DB,
    _: Ler,
    q: str | None = None,
    tipo: str | None = None,
    status_: Annotated[
        Literal["RASCUNHO", "CALCULADO", "FECHADO", "CANCELADO", "DESATUALIZADO"] | None,
        Query(alias="status"),
    ] = None,
    de: date | None = None,
    ate: date | None = None,
    pagina: Annotated[int, Query(ge=1)] = 1,
    tamanho: Annotated[int, Query(ge=1, le=200)] = 25,
):
    consulta = service.consulta_lista(q, tipo, status_, de, ate)
    total = db.scalar(select(func.count()).select_from(consulta.order_by(None).subquery()))
    linhas = db.execute(consulta.offset((pagina - 1) * tamanho).limit(tamanho)).all()
    itens = [
        {
            "id": imp.id,
            "numero_processo": imp.numero_processo,
            "numero_ip": imp.numero_ip,
            "numero_invoice": imp.numero_invoice,
            "data_referencia": imp.data_referencia,
            "data_ip": imp.data_ip,
            "tipo_importacao": imp.tipo_importacao,
            "modal": imp.modal,
            "status": imp.status,
            "calculo_desatualizado": imp.calculo_desatualizado,
            "total_provisionado": total_prov,
            "atualizado_em": imp.atualizado_em,
            "origem_id": imp.origem_id,
        }
        for imp, total_prov in linhas
    ]
    return {"itens": itens, "total": total or 0, "pagina": pagina, "tamanho": tamanho}


LIMITE_EXPORTACAO = 500
ROTULO_STATUS = {
    "RASCUNHO": "Rascunho",
    "CALCULADO": "Calculado",
    "FECHADO": "Fechado",
    "CANCELADO": "Cancelado",
    "DESATUALIZADO": "Precisa recalcular",
}


# Antes de "/{importacao_id}": senão "excel" seria lido como id do processo
@router.get("/excel")
def exportar_lista(
    db: DB,
    usuario: Ler,
    q: str | None = None,
    tipo: str | None = None,
    status_: Annotated[
        Literal["RASCUNHO", "CALCULADO", "FECHADO", "CANCELADO", "DESATUALIZADO"] | None,
        Query(alias="status"),
    ] = None,
    de: date | None = None,
    ate: date | None = None,
):
    """Planilha com os processos filtrados: aba Resumo e uma aba por processo, item a item."""
    consulta = service.consulta_lista(q, tipo, status_, de, ate)
    total = db.scalar(select(func.count()).select_from(consulta.order_by(None).subquery())) or 0
    if total == 0:
        raise ErroNegocio("Nenhum processo encontrado com esses filtros")
    if total > LIMITE_EXPORTACAO:
        raise ErroNegocio(
            f"Os filtros trazem {total} processos. Refine a busca para exportar até "
            f"{LIMITE_EXPORTACAO} de uma vez."
        )
    importacoes = [imp for imp, _ in db.execute(consulta).all()]
    vigentes = {
        c.importacao_id: c
        for c in db.scalars(
            select(Calculo).where(
                Calculo.importacao_id.in_([i.id for i in importacoes]), Calculo.vigente.is_(True)
            )
        )
    }
    processos = [
        excel.Processo(imp, vigentes.get(imp.id), service.despesas_fechadas(db, imp))
        for imp in importacoes
    ]

    partes = []
    if q:
        partes.append(f'busca "{q.strip()}"')
    if tipo:
        nome_tipo = db.scalar(select(TipoImportacao.nome).where(TipoImportacao.codigo == tipo))
        partes.append(f"tipo {nome_tipo or tipo}")
    if status_:
        partes.append(f"situação {ROTULO_STATUS[status_]}")
    if de or ate:
        partes.append(
            f"data {de.strftime('%d/%m/%Y') if de else 'início'} a "
            f"{ate.strftime('%d/%m/%Y') if ate else 'hoje em diante'}"
        )
    filtros = "; ".join(partes) or "nenhum (todos os processos)"

    conteudo = excel.gerar_excel_lista(processos, filtros, usuario.nome)
    nome = f"provisao-importacoes-{date.today():%Y%m%d}.xlsx"
    return Response(
        content=conteudo,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="{nome}"'},
    )


@router.post("", response_model=ImportacaoDetalhe, status_code=status.HTTP_201_CREATED)
def criar(dados: ImportacaoNova, db: DB, usuario: Editar):
    imp = service.criar(db, dados, usuario)
    db.commit()
    return _detalhe(db, imp)


@router.get("/{importacao_id}", response_model=ImportacaoDetalhe)
def detalhar(importacao_id: UUID, db: DB, _: Ler):
    return _detalhe(db, service.obter(db, importacao_id))


@router.put("/{importacao_id}", response_model=ImportacaoDetalhe)
def atualizar(importacao_id: UUID, dados: ImportacaoAtualizacao, db: DB, _: Editar):
    imp = service.atualizar(db, service.obter(db, importacao_id), dados)
    db.commit()
    return _detalhe(db, imp)


@router.post("/{importacao_id}/cancelar", response_model=ImportacaoDetalhe)
def cancelar(importacao_id: UUID, dados: Cancelamento, db: DB, _: Editar):
    imp = service.cancelar(db, service.obter(db, importacao_id), dados.motivo)
    db.commit()
    return _detalhe(db, imp)


@router.post(
    "/{importacao_id}/despesas/{componente_codigo}/fechar", response_model=ImportacaoDetalhe
)
def fechar_despesa(
    importacao_id: UUID,
    componente_codigo: Annotated[str, Path(min_length=1, max_length=30)],
    dados: FechamentoItem,
    db: DB,
    usuario: Editar,
):
    """Fecha um item da despesa (imposto, taxa, frete...) com a fatura dele."""
    imp = service.obter(db, importacao_id)
    imp = service.fechar_item(db, imp, componente_codigo, dados, usuario)
    db.commit()
    return _detalhe(db, imp)


@router.get("/{importacao_id}/excel")
def exportar(importacao_id: UUID, db: DB, usuario: Ler):
    """Planilha da provisão do processo, item a item, com o provisionado + margem."""
    imp = service.obter(db, importacao_id)
    vigente = calculo_service.calculo_vigente(db, imp.id)
    if vigente is None:
        raise ErroNegocio("Calcule o processo antes de exportar")
    conteudo = excel.gerar_excel(imp, vigente, service.despesas_fechadas(db, imp), usuario.nome)
    nome = f"provisao-{imp.numero_processo}-v{vigente.numero_versao}.xlsx"
    return Response(
        content=conteudo,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="{nome}"'},
    )


@router.get("/{importacao_id}/impostos/excel")
def exportar_impostos(importacao_id: UUID, db: DB, usuario: Ler):
    """Planilha somente com os impostos do processo (base, alíquota, provisionado + margem)."""
    imp = service.obter(db, importacao_id)
    vigente = calculo_service.calculo_vigente(db, imp.id)
    if vigente is None:
        raise ErroNegocio("Calcule o processo antes de exportar")
    conteudo = excel.gerar_excel_impostos(
        imp, vigente, service.despesas_fechadas(db, imp), usuario.nome
    )
    nome = f"impostos-{imp.numero_processo}-v{vigente.numero_versao}.xlsx"
    return Response(
        content=conteudo,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="{nome}"'},
    )


@router.post("/{importacao_id}/calculos/previa", response_model=PreviaSaida)
def previa(importacao_id: UUID, db: DB, _: Calcular):
    return calculo_service.previa(db, service.obter(db, importacao_id))


@router.post(
    "/{importacao_id}/calculos", response_model=CalculoSaida, status_code=status.HTTP_201_CREATED
)
def registrar_calculo(importacao_id: UUID, dados: RegistroCalculo, db: DB, usuario: Calcular):
    imp = service.obter(db, importacao_id)
    calculo = calculo_service.registrar(db, imp, dados.motivo, usuario)
    db.commit()
    return calculo_service.para_saida(calculo)


@router.get("/{importacao_id}/calculos", response_model=list[CalculoResumo])
def historico(importacao_id: UUID, db: DB, _: Ler):
    service.obter(db, importacao_id)
    calculos = db.scalars(
        select(Calculo)
        .where(Calculo.importacao_id == importacao_id)
        .order_by(Calculo.numero_versao.desc())
    ).all()
    return [calculo_service.para_saida(c) for c in calculos]


@router.get("/{importacao_id}/calculos/{calculo_id}", response_model=CalculoSaida)
def obter_calculo(importacao_id: UUID, calculo_id: UUID, db: DB, _: Ler):
    calculo = db.get(Calculo, calculo_id)
    if calculo is None or calculo.importacao_id != importacao_id:
        raise ErroNegocio("Cálculo não encontrado", status=404)
    return calculo_service.para_saida(calculo)

from __future__ import annotations

import uuid
from datetime import UTC, date, datetime

from sqlalchemy import Select, func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.erros import ErroNegocio
from app.models import (
    Calculo,
    Despachante,
    Importacao,
    ImportacaoDespesa,
    Terminal,
    TipoImportacao,
    Transportadora,
    Usuario,
)
from app.modules.importacoes.schemas import (
    DespesaFechada,
    FechamentoItem,
    ImportacaoAtualizacao,
    ImportacaoEntrada,
    ImportacaoNova,
)

CAMPOS_EDITAVEIS = [campo for campo in ImportacaoEntrada.model_fields if campo not in {"versao"}]


def _validar_referencias(db: Session, dados: ImportacaoEntrada) -> None:
    problemas = []
    checagens = [
        (TipoImportacao, dados.tipo_importacao_id, "Tipo de importação"),
        (Transportadora, dados.transportadora_local_id, "Transportadora local"),
        (Despachante, dados.despachante_id, "Despachante"),
        (Terminal, dados.terminal_id, "Terminal"),
    ]
    for modelo, ref_id, rotulo in checagens:
        if ref_id is None:
            continue
        obj = db.get(modelo, ref_id)
        if obj is None or not obj.ativo:
            problemas.append(f"{rotulo} não encontrado ou inativo")
    if problemas:
        raise ErroNegocio("Revise os vínculos do processo", problemas=problemas)


def _verificar_duplicidade(db: Session, dados: ImportacaoEntrada, ignorar_id: uuid.UUID | None):
    if not dados.numero_ip:
        return
    consulta = select(Importacao).where(Importacao.numero_ip == dados.numero_ip)
    if ignorar_id:
        consulta = consulta.where(Importacao.id != ignorar_id)
    existente = db.scalar(consulta)
    if existente:
        raise ErroNegocio(
            f"A IP {dados.numero_ip} já está no processo "
            f"{existente.numero_processo}",
            status=409,
        )


def criar(db: Session, dados: ImportacaoEntrada, usuario: Usuario) -> Importacao:
    """Cria o processo em rascunho. Com `origem_id` (ImportacaoNova), é uma provisão sem invoice
    baseada naquele processo: os dados vêm copiados pela tela e o vínculo fica registrado."""
    _validar_referencias(db, dados)
    _verificar_duplicidade(db, dados, None)
    origem_id = dados.origem_id if isinstance(dados, ImportacaoNova) else None
    if origem_id is not None and db.get(Importacao, origem_id) is None:
        raise ErroNegocio("Processo de origem não encontrado")
    imp = Importacao(
        **dados.model_dump(exclude={"origem_id"}),
        origem_id=origem_id,
        criado_por=usuario.id,
        status="RASCUNHO",
    )
    db.add(imp)
    try:
        db.flush()
    except IntegrityError as exc:
        raise ErroNegocio("Número de IP já cadastrado", status=409) from exc
    return imp


def obter(db: Session, importacao_id: uuid.UUID) -> Importacao:
    imp = db.get(Importacao, importacao_id)
    if imp is None:
        raise ErroNegocio("Processo não encontrado", status=404)
    return imp


MSG_CONFLITO = "Outra pessoa alterou este processo. Recarregue a página para ver a versão atual."


def tem_despesa_fechada(db: Session, imp: Importacao) -> bool:
    """Algum item da despesa já foi fechado (o cálculo vigente fica congelado)."""
    return (
        db.scalar(
            select(ImportacaoDespesa.id).where(ImportacaoDespesa.importacao_id == imp.id).limit(1)
        )
        is not None
    )


def atualizar(db: Session, imp: Importacao, dados: ImportacaoAtualizacao) -> Importacao:
    if imp.status == "CANCELADO":
        raise ErroNegocio("Processo cancelado não pode ser editado")
    if imp.status == "FECHADO":
        raise ErroNegocio("Processo fechado não pode ser editado")
    if tem_despesa_fechada(db, imp):
        raise ErroNegocio("Processo com despesa fechada não pode ser editado")
    if dados.versao != imp.versao:
        raise ErroNegocio(MSG_CONFLITO, status=409)
    _validar_referencias(db, dados)
    _verificar_duplicidade(db, dados, imp.id)
    novos = dados.model_dump(exclude={"versao"})
    mudou = any(getattr(imp, k) != v for k, v in novos.items())
    for campo, valor in novos.items():
        setattr(imp, campo, valor)
    if mudou and imp.status == "CALCULADO":
        imp.calculo_desatualizado = True
    db.flush()
    return imp


def cancelar(db: Session, imp: Importacao, motivo: str) -> Importacao:
    if imp.status == "CANCELADO":
        raise ErroNegocio("O processo já está cancelado")
    if imp.status == "FECHADO":
        raise ErroNegocio("Processo fechado não pode ser cancelado")
    if tem_despesa_fechada(db, imp):
        raise ErroNegocio("Processo com despesa fechada não pode ser cancelado")
    imp.status = "CANCELADO"
    imp.motivo_cancelamento = motivo.strip()
    db.flush()
    return imp


def fechar_item(
    db: Session,
    imp: Importacao,
    componente_codigo: str,
    dados: FechamentoItem,
    usuario: Usuario,
) -> Importacao:
    """Fecha um item da despesa com a fatura dele. O processo fecha junto com o último item."""
    if dados.versao != imp.versao:
        raise ErroNegocio(MSG_CONFLITO, status=409)
    if imp.status == "FECHADO":
        raise ErroNegocio("A despesa já está fechada")
    if imp.status == "CANCELADO":
        raise ErroNegocio("Processo cancelado não pode ser fechado")
    if imp.status == "RASCUNHO":
        raise ErroNegocio("Calcule o processo antes de fechar a despesa")
    if imp.calculo_desatualizado:
        raise ErroNegocio("Recalcule o processo antes de fechar a despesa")
    vigente = db.scalar(
        select(Calculo).where(Calculo.importacao_id == imp.id, Calculo.vigente.is_(True))
    )
    if vigente is None:
        raise ErroNegocio("Calcule o processo antes de fechar a despesa")
    itens = {i.componente_codigo: i for i in vigente.itens if i.compoe_provisao}
    item = itens.get(componente_codigo)
    if item is None:
        raise ErroNegocio(
            f"Item {componente_codigo} não faz parte da despesa deste processo", status=404
        )
    fechados = {
        d.calculo_item_id: d
        for d in db.scalars(
            select(ImportacaoDespesa).where(ImportacaoDespesa.importacao_id == imp.id)
        )
    }
    if item.id in fechados:
        raise ErroNegocio(f"A despesa {item.componente_nome} já está fechada")

    ultimo = all(i.id in fechados for i in itens.values() if i.id != item.id)
    agora = datetime.now(UTC)
    if ultimo:
        total = sum((d.valor for d in fechados.values()), dados.valor)
        if total <= 0:
            raise ErroNegocio("O total da despesa deve ser maior que zero")
        imp.valor_fatura = total
        imp.status = "FECHADO"
        imp.fechado_em = agora
        imp.fechador = usuario  # grava fechado_por e mantém fechado_por_nome atualizado
    else:
        # Incrementa a versão do processo: o fechamento concorre com edições e outros fechamentos
        imp.atualizado_em = agora
    db.add(
        ImportacaoDespesa(
            importacao_id=imp.id,
            calculo_item_id=item.id,
            valor=dados.valor,
            numero_fatura=dados.numero_fatura,
            fechado_por=usuario.id,
            criado_em=agora,
        )
    )
    try:
        db.flush()
    except IntegrityError as exc:  # outro fechamento do mesmo item no mesmo instante
        raise ErroNegocio(MSG_CONFLITO, status=409) from exc
    return imp


def despesas_fechadas(db: Session, imp: Importacao) -> list[DespesaFechada]:
    """Itens da despesa já fechados, com valor realizado e fatura, na ordem do cálculo."""
    linhas = db.scalars(
        select(ImportacaoDespesa).where(ImportacaoDespesa.importacao_id == imp.id)
    ).all()
    return [
        DespesaFechada(
            componente_codigo=d.item.componente_codigo,
            componente_nome=d.item.componente_nome,
            natureza=d.item.natureza,
            ordem=d.item.ordem,
            provisionado=d.item.valor,
            valor=d.valor,
            numero_fatura=d.numero_fatura,
            fechado_em=d.criado_em,
            fechado_por_nome=d.fechador.nome if d.fechador else None,
        )
        for d in sorted(linhas, key=lambda d: d.item.ordem)
    ]


def consulta_lista(
    texto: str | None,
    tipo_codigo: str | None,
    status: str | None,
    de: date | None,
    ate: date | None,
) -> Select:
    data_ref = func.coalesce(Importacao.data_ip, Importacao.data_prevista)
    consulta = (
        select(Importacao, Calculo.total_provisionado)
        .join(TipoImportacao, TipoImportacao.id == Importacao.tipo_importacao_id)
        .outerjoin(Calculo, (Calculo.importacao_id == Importacao.id) & Calculo.vigente.is_(True))
    )
    if texto:
        termo = f"%{texto.strip()}%"
        filtro_numero = []
        digitos = "".join(ch for ch in texto if ch.isdigit())
        if texto.strip().upper().startswith("IMP-") and digitos:
            filtro_numero.append(Importacao.numero == int(digitos))
        consulta = consulta.where(
            or_(
                Importacao.numero_ip.ilike(termo),
                Importacao.numero_invoice.ilike(termo),
                Importacao.observacoes.ilike(termo),
                *filtro_numero,
            )
        )
    if tipo_codigo:
        consulta = consulta.where(TipoImportacao.codigo == tipo_codigo)
    if status == "DESATUALIZADO":
        consulta = consulta.where(Importacao.calculo_desatualizado.is_(True))
    elif status:
        consulta = consulta.where(Importacao.status == status)
    if de:
        consulta = consulta.where(data_ref >= de)
    if ate:
        consulta = consulta.where(data_ref <= ate)
    return consulta.order_by(data_ref.desc().nulls_last(), Importacao.numero.desc())

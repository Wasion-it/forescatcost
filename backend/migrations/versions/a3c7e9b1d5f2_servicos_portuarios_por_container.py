"""Armazenagem marítima: serviços portuários multiplicados pela quantidade de containers

Revision ID: a3c7e9b1d5f2
Revises: f4b8d2c6a1e3
Create Date: 2026-11-09 16:00:00

Só dados, sem alteração de esquema. Roda apenas quando o banco já está populado (existe
componente_custo); em banco novo o seed cria parâmetros e fórmulas.

- nova versão da fórmula ARM_MARITIMA: os serviços portuários itemizados do terminal (pesagem,
  infraestrutura, ISPS, seguro, inspeção e serviços administrativos) passam a ser por container
  armazenado, como o total por container (arm_mar_taxas_container). Os valores não mudam
  (Chibatão R$ 1.444,76 e Superterminais R$ 1.730,49 por container);
- a descrição dos seis parâmetros troca "(fixo)" por "(por container)";
- processos marítimos CALCULADOS ficam com recálculo pendente, exceto os que já têm despesa
  fechada (o cálculo deles está congelado e um recálculo pendente bloquearia o fechamento dos
  itens restantes).

Downgrade: volta a fórmula anterior (como nova versão) e as descrições, com a mesma marcação.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "a3c7e9b1d5f2"
down_revision: str | Sequence[str] | None = "f4b8d2c6a1e3"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

CHAVES = [
    "arm_mar_pesagem",
    "arm_mar_infra",
    "arm_mar_isps",
    "arm_mar_seguro",
    "arm_mar_inspecao",
    "arm_mar_servicos_adm",
]

FORMULA_NOVA = (
    "se(modal == 'MARITIMO', "
    "max((cif * p.arm_mar_pct_periodo1 + qtd_containers * (p.arm_mar_taxas_container "
    "+ p.arm_mar_pesagem + p.arm_mar_infra + p.arm_mar_isps + p.arm_mar_seguro "
    "+ p.arm_mar_inspecao + p.arm_mar_servicos_adm)) "
    "/ (1 - p.arm_mar_pct_impostos), p.arm_mar_minimo), 0)"
)
FORMULA_ANTERIOR = (
    "se(modal == 'MARITIMO', "
    "max((cif * p.arm_mar_pct_periodo1 + qtd_containers * p.arm_mar_taxas_container "
    "+ p.arm_mar_pesagem + p.arm_mar_infra + p.arm_mar_isps + p.arm_mar_seguro "
    "+ p.arm_mar_inspecao + p.arm_mar_servicos_adm) "
    "/ (1 - p.arm_mar_pct_impostos), p.arm_mar_minimo), 0)"
)


def _banco_populado(conn) -> bool:
    return conn.execute(sa.text("SELECT 1 FROM componente_custo LIMIT 1")).first() is not None


def _publicar_formula(conn, codigo: str, expressao: str) -> None:
    """Fecha a fórmula publicada em aberto (dia anterior) e publica a próxima versão."""
    ja_vigente = conn.execute(
        sa.text(
            "SELECT 1 FROM formula f JOIN componente_custo c ON c.id = f.componente_id "
            "WHERE c.codigo = :codigo AND f.status = 'PUBLICADA' "
            "AND f.vigencia_fim IS NULL AND f.expressao = :expr"
        ),
        {"codigo": codigo, "expr": expressao},
    ).first()
    if ja_vigente:
        return
    conn.execute(
        sa.text(
            "UPDATE formula f SET vigencia_fim = CURRENT_DATE - 1 "
            "FROM componente_custo c "
            "WHERE c.id = f.componente_id AND c.codigo = :codigo "
            "AND f.status = 'PUBLICADA' AND f.vigencia_fim IS NULL"
        ),
        {"codigo": codigo},
    )
    conn.execute(
        sa.text(
            "INSERT INTO formula (id, componente_id, versao, expressao, status, vigencia_inicio) "
            "SELECT gen_random_uuid(), c.id, "
            "coalesce((SELECT max(f.versao) FROM formula f WHERE f.componente_id = c.id), 0) + 1, "
            ":expr, 'PUBLICADA', CURRENT_DATE "
            "FROM componente_custo c WHERE c.codigo = :codigo"
        ),
        {"codigo": codigo, "expr": expressao},
    )


def _descricoes(conn, de: str, para: str) -> None:
    conn.execute(
        sa.text(
            "UPDATE parametro SET descricao = replace(descricao, :de, :para) "
            "WHERE chave = ANY(:chaves)"
        ),
        {"de": de, "para": para, "chaves": CHAVES},
    )


def _marcar_recalculo(conn) -> None:
    conn.execute(
        sa.text(
            "UPDATE importacao i SET calculo_desatualizado = true "
            "WHERE i.status = 'CALCULADO' AND i.modal = 'MARITIMO' "
            "AND NOT EXISTS (SELECT 1 FROM importacao_despesa d WHERE d.importacao_id = i.id)"
        )
    )


def upgrade() -> None:
    conn = op.get_bind()
    if not _banco_populado(conn):
        return
    _publicar_formula(conn, "ARM_MARITIMA", FORMULA_NOVA)
    _descricoes(conn, "(fixo)", "(por container)")
    _marcar_recalculo(conn)


def downgrade() -> None:
    conn = op.get_bind()
    if not _banco_populado(conn):
        return
    _publicar_formula(conn, "ARM_MARITIMA", FORMULA_ANTERIOR)
    _descricoes(conn, "(por container)", "(fixo)")
    _marcar_recalculo(conn)

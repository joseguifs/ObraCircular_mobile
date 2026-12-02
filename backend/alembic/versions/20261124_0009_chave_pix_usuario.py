"""Adiciona o tipo da chave Pix (e-mail ou CPF) do usuário para receber o valor das vendas.

As features de repasses e de chave Pix do vendedor criaram duas migrations com o
mesmo id (20261124_0008). Esta migration passa a ser a 0009, depois dos repasses,
e funciona em qualquer banco já marcado como 0008 por uma das duas versões:

- vindo dos repasses: a coluna ``chave_pix`` já existe com chaves livres. Chaves que
  são e-mail ou CPF válidos recebem o tipo; as demais são apagadas, e o vendedor é
  avisado pelo app para cadastrar de novo antes de anunciar.
- vindo da chave Pix: ``chave_pix_tipo`` e a restrição já existem, mas falta a tabela
  ``repasses``, criada aqui.
"""
import importlib.util
import re
from pathlib import Path

from alembic import op
import sqlalchemy as sa

revision = "20261124_0009"
down_revision = "20261124_0008"
branch_labels = None
depends_on = None

RESTRICAO = "ck_usuarios_chave_pix"
CONDICAO = (
    "(chave_pix_tipo IS NULL AND chave_pix IS NULL) OR "
    "(chave_pix_tipo IS NOT NULL AND chave_pix_tipo IN ('EMAIL', 'CPF') AND chave_pix IS NOT NULL)"
)
_EMAIL = re.compile(r"^[^\s@]+@[^\s@]+\.[^\s@]+$")


def _cpf_valido(numeros: str) -> bool:
    if len(numeros) != 11 or not numeros.isdigit() or numeros == numeros[0] * 11:
        return False
    for tamanho in (9, 10):
        soma = sum(int(numeros[i]) * (tamanho + 1 - i) for i in range(tamanho))
        if (soma * 10) % 11 % 10 != int(numeros[tamanho]):
            return False
    return True


def _classificar(chave: str) -> tuple[str, str] | None:
    """Mesmas regras de app/schemas/chave_pix.py, copiadas para a migration não mudar com o app."""
    email = chave.strip().lower()
    if len(email) <= 77 and _EMAIL.match(email):
        return "EMAIL", email
    numeros = re.sub(r"\D", "", chave)
    if _cpf_valido(numeros):
        return "CPF", numeros
    return None


def _criar_tabela_repasses() -> None:
    caminho = Path(__file__).with_name("20261124_0008_repasses_vendedores.py")
    especificacao = importlib.util.spec_from_file_location("migracao_repasses_0008", caminho)
    modulo = importlib.util.module_from_spec(especificacao)
    especificacao.loader.exec_module(modulo)
    modulo.criar_tabela_repasses()


def upgrade() -> None:
    conexao = op.get_bind()
    inspetor = sa.inspect(conexao)
    colunas = {coluna["name"] for coluna in inspetor.get_columns("usuarios")}

    if not inspetor.has_table("repasses"):
        _criar_tabela_repasses()
    if "chave_pix" not in colunas:
        op.add_column("usuarios", sa.Column("chave_pix", sa.String(77), nullable=True))
    if "chave_pix_tipo" not in colunas:
        op.add_column("usuarios", sa.Column("chave_pix_tipo", sa.String(10), nullable=True))

    # A restrição antiga aceitava chave sem tipo (NULL IN (...) não reprova a CHECK).
    restricoes = {restricao["name"] for restricao in inspetor.get_check_constraints("usuarios")}
    if RESTRICAO in restricoes:
        op.drop_constraint(op.f(RESTRICAO), "usuarios", type_="check")

    usuarios = sa.table(
        "usuarios",
        sa.column("id"),
        sa.column("chave_pix", sa.String),
        sa.column("chave_pix_tipo", sa.String),
    )
    sem_tipo = conexao.execute(
        sa.select(usuarios.c.id, usuarios.c.chave_pix).where(
            usuarios.c.chave_pix.is_not(None), usuarios.c.chave_pix_tipo.is_(None)
        )
    ).all()
    for usuario_id, chave in sem_tipo:
        classificada = _classificar(chave)
        tipo, valor = classificada if classificada else (None, None)
        conexao.execute(
            usuarios.update()
            .where(usuarios.c.id == usuario_id)
            .values(chave_pix_tipo=tipo, chave_pix=valor)
        )

    op.create_check_constraint(op.f(RESTRICAO), "usuarios", CONDICAO)


def downgrade() -> None:
    # A coluna chave_pix e a tabela repasses pertencem à 0008.
    op.drop_constraint(op.f(RESTRICAO), "usuarios", type_="check")
    op.drop_column("usuarios", "chave_pix_tipo")

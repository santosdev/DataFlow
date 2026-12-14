"""Histórico de processamentos no SQLite: só metadados, nunca o conteúdo das planilhas.

Cada função abre e fecha a própria conexão (o Streamlit usa várias threads) e
recebe o caminho do banco, para os testes usarem um banco temporário.
"""

import logging
import sqlite3
from collections.abc import Iterator
from contextlib import closing, contextmanager
from pathlib import Path

import pandas as pd

from config import VERSAO_ESQUEMA

logger = logging.getLogger(__name__)

TABELA = "processamentos"
COLUNAS = (
    "nome_arquivo",
    "data_hora",
    "qtd_registros",
    "qtd_problemas",
    "qtd_corrigidos",
    "status",
    "resumo_json",
)
# A data de criação não muda quando o processamento é atualizado.
COLUNAS_ATUALIZAVEIS = tuple(coluna for coluna in COLUNAS if coluna != "data_hora")
CAMPOS_SELECT = "id, " + ", ".join(COLUNAS)

_CRIAR_TABELA = f"""
CREATE TABLE IF NOT EXISTS {TABELA} (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    nome_arquivo TEXT NOT NULL,
    data_hora TEXT NOT NULL,
    qtd_registros INTEGER NOT NULL,
    qtd_problemas INTEGER NOT NULL,
    qtd_corrigidos INTEGER NOT NULL,
    status TEXT NOT NULL,
    resumo_json TEXT NOT NULL
)
"""
MENSAGEM_ERRO = "Não foi possível acessar o histórico de processamentos."


class ErroBanco(Exception):
    """Falha ao ler ou gravar o histórico, com mensagem pronta para a tela."""


def _criar_esquema(conexao: sqlite3.Connection) -> None:
    """Cria a tabela num banco novo (user_version 0) e grava a versão do esquema."""
    versao = conexao.execute("PRAGMA user_version").fetchone()[0]
    if versao == 0:
        with conexao:
            conexao.execute(_CRIAR_TABELA)
            # PRAGMA não aceita "?"; o valor é uma constante inteira do config.
            conexao.execute(f"PRAGMA user_version = {int(VERSAO_ESQUEMA)}")


def conectar(caminho: Path) -> sqlite3.Connection:
    """Abre o banco, criando a pasta e a tabela se ainda não existirem."""
    try:
        caminho.parent.mkdir(parents=True, exist_ok=True)
        conexao = sqlite3.connect(caminho)
    except (OSError, sqlite3.Error) as erro:
        logger.exception("Falha ao abrir o banco em %s", caminho)
        raise ErroBanco(MENSAGEM_ERRO) from erro
    try:
        _criar_esquema(conexao)
    except sqlite3.Error as erro:
        conexao.close()
        logger.exception("Falha ao preparar o banco em %s", caminho)
        raise ErroBanco(MENSAGEM_ERRO) from erro
    return conexao


@contextmanager
def _transacao(caminho: Path) -> Iterator[sqlite3.Connection]:
    """Conexão de uso único: commit no fim, rollback em erro, sempre fechada."""
    with closing(conectar(caminho)) as conexao:
        try:
            with conexao:
                yield conexao
        except sqlite3.Error as erro:
            logger.exception("Falha no banco em %s", caminho)
            raise ErroBanco(MENSAGEM_ERRO) from erro


def inserir_processamento(caminho: Path, dados: dict) -> int:
    """Grava um processamento novo e devolve o id."""
    marcadores = ", ".join("?" for _ in COLUNAS)
    sql = f"INSERT INTO {TABELA} ({', '.join(COLUNAS)}) VALUES ({marcadores})"
    with _transacao(caminho) as conexao:
        cursor = conexao.execute(sql, [dados[coluna] for coluna in COLUNAS])
        return int(cursor.lastrowid)


def atualizar_processamento(caminho: Path, id_processamento: int, dados: dict) -> int:
    """Atualiza o processamento e devolve o id.

    Se o id não existir mais (ex.: o banco foi apagado), grava um novo e devolve o id dele.
    """
    atribuicoes = ", ".join(f"{coluna} = ?" for coluna in COLUNAS_ATUALIZAVEIS)
    sql = f"UPDATE {TABELA} SET {atribuicoes} WHERE id = ?"
    valores = [dados[coluna] for coluna in COLUNAS_ATUALIZAVEIS]
    with _transacao(caminho) as conexao:
        cursor = conexao.execute(sql, [*valores, id_processamento])
        alterados = cursor.rowcount
    if alterados:
        return id_processamento
    return inserir_processamento(caminho, dados)


def _ler_tabela(caminho: Path, sql: str, parametros: list) -> pd.DataFrame:
    with _transacao(caminho) as conexao:
        cursor = conexao.execute(sql, parametros)
        nomes = [descricao[0] for descricao in cursor.description]
        return pd.DataFrame(cursor.fetchall(), columns=nomes)


def _escapar_like(texto: str) -> str:
    """Faz "%" e "_" digitados pelo usuário valerem como texto, não como curinga."""
    return texto.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def listar_processamentos(
    caminho: Path, nome: str | None = None, status: list[str] | None = None
) -> pd.DataFrame:
    """Lista os processamentos, mais recentes primeiro, com filtros opcionais."""
    condicoes = []
    parametros: list = []
    if nome:
        condicoes.append("nome_arquivo LIKE ? ESCAPE '\\'")
        parametros.append(f"%{_escapar_like(nome)}%")
    if status:
        condicoes.append(f"status IN ({', '.join('?' for _ in status)})")
        parametros.extend(status)
    where = f" WHERE {' AND '.join(condicoes)}" if condicoes else ""
    sql = f"SELECT {CAMPOS_SELECT} FROM {TABELA}{where} ORDER BY data_hora DESC, id DESC"
    return _ler_tabela(caminho, sql, parametros)


def ultimos_processamentos(caminho: Path, limite: int) -> pd.DataFrame:
    """Devolve os últimos processamentos, mais recentes primeiro."""
    sql = f"SELECT {CAMPOS_SELECT} FROM {TABELA} ORDER BY data_hora DESC, id DESC LIMIT ?"
    return _ler_tabela(caminho, sql, [limite])


def obter_totais(caminho: Path) -> dict:
    """Soma os processamentos do banco (zeros quando ainda não há nenhum)."""
    sql = (
        "SELECT COUNT(*), COALESCE(SUM(qtd_registros), 0), "
        f"COALESCE(SUM(qtd_problemas), 0), COALESCE(SUM(qtd_corrigidos), 0) FROM {TABELA}"
    )
    with _transacao(caminho) as conexao:
        arquivos, registros, problemas, corrigidos = conexao.execute(sql).fetchone()
    return {
        "arquivos": int(arquivos),
        "registros": int(registros),
        "problemas": int(problemas),
        "corrigidos": int(corrigidos),
    }


def contar_por_dia(caminho: Path) -> pd.DataFrame:
    """Quantidade de processamentos por dia, do mais antigo ao mais recente."""
    sql = (
        "SELECT substr(data_hora, 1, 10) AS dia, COUNT(*) AS quantidade "
        f"FROM {TABELA} GROUP BY dia ORDER BY dia"
    )
    tabela = _ler_tabela(caminho, sql, [])
    tabela["dia"] = pd.to_datetime(tabela["dia"], format="%Y-%m-%d")
    return tabela

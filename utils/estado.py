"""Acesso ao st.session_state: único módulo que lê e grava o estado do app."""

import pandas as pd
import streamlit as st

from config import (
    CHAVE_DF_ORIGINAL,
    CHAVE_DF_TRATADO,
    CHAVE_LOG_TRATAMENTOS,
    CHAVE_MAPEAMENTO,
    CHAVE_NOME_ARQUIVO,
    CHAVE_OPERACOES,
    CHAVES_ESTADO,
)
from services.analise import mapeamento_vazio
from services.limpeza import Operacao, desfazer_ultima


def salvar_importacao(df: pd.DataFrame, nome_arquivo: str) -> None:
    """Limpa o estado anterior do app e guarda a planilha recém-importada."""
    for chave in CHAVES_ESTADO:
        st.session_state.pop(chave, None)
    st.session_state[CHAVE_DF_ORIGINAL] = df
    st.session_state[CHAVE_NOME_ARQUIVO] = nome_arquivo


def obter_df_original() -> pd.DataFrame | None:
    """Devolve a planilha importada, ou None se ainda não houver."""
    return st.session_state.get(CHAVE_DF_ORIGINAL)


def obter_nome_arquivo() -> str | None:
    """Devolve o nome do arquivo importado, ou None se ainda não houver."""
    return st.session_state.get(CHAVE_NOME_ARQUIVO)


def tem_dados() -> bool:
    """Indica se já existe uma planilha importada na sessão."""
    return obter_df_original() is not None


def obter_df_tratado() -> pd.DataFrame | None:
    """Devolve a planilha tratada, ou None se nenhum tratamento foi confirmado."""
    return st.session_state.get(CHAVE_DF_TRATADO)


def obter_df_atual() -> pd.DataFrame | None:
    """Devolve a planilha tratada, se houver; senão, a original."""
    tratado = obter_df_tratado()
    return tratado if tratado is not None else obter_df_original()


def obter_operacoes() -> list[Operacao]:
    """Devolve as operações já confirmadas, na ordem em que foram aplicadas."""
    return list(st.session_state.get(CHAVE_OPERACOES, []))


def obter_log() -> list[dict]:
    """Devolve o log dos tratamentos confirmados."""
    return list(st.session_state.get(CHAVE_LOG_TRATAMENTOS, []))


def salvar_tratamento(df: pd.DataFrame, operacoes: list[Operacao], log: list[dict]) -> None:
    """Guarda a planilha tratada com as operações e o log que a geraram."""
    st.session_state[CHAVE_DF_TRATADO] = df
    st.session_state[CHAVE_OPERACOES] = list(operacoes)
    st.session_state[CHAVE_LOG_TRATAMENTOS] = list(log)


def voltar_ao_original() -> None:
    """Descarta todos os tratamentos; a planilha original continua intacta."""
    for chave in (CHAVE_DF_TRATADO, CHAVE_OPERACOES, CHAVE_LOG_TRATAMENTOS):
        st.session_state.pop(chave, None)


def desfazer_ultima_operacao() -> None:
    """Remove a última operação e recalcula a planilha tratada a partir da original."""
    df, operacoes, log = desfazer_ultima(obter_df_original(), obter_operacoes())
    if operacoes:
        salvar_tratamento(df, operacoes, log)
    else:
        voltar_ao_original()


def obter_mapeamento() -> dict:
    """Devolve o mapeamento de colunas salvo, ou um mapeamento vazio."""
    return dict(st.session_state.get(CHAVE_MAPEAMENTO) or mapeamento_vazio())


def salvar_mapeamento(mapeamento: dict) -> None:
    """Guarda o mapeamento de colunas escolhido na tela Análises."""
    st.session_state[CHAVE_MAPEAMENTO] = dict(mapeamento)

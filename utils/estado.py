"""Acesso ao st.session_state: único módulo que lê e grava o estado do app."""

import pandas as pd
import streamlit as st

from config import CHAVE_DF_ORIGINAL, CHAVE_NOME_ARQUIVO, CHAVES_ESTADO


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

"""Acesso ao st.session_state: único módulo que lê e grava o estado do app."""

import logging
from datetime import datetime
from pathlib import Path

import pandas as pd
import streamlit as st

from config import (
    CAMINHO_BANCO,
    CHAVE_AVISO_BANCO,
    CHAVE_DF_ORIGINAL,
    CHAVE_DF_TRATADO,
    CHAVE_DIAGNOSTICO,
    CHAVE_EXPORTADO,
    CHAVE_ID_PROCESSAMENTO,
    CHAVE_LOG_TRATAMENTOS,
    CHAVE_MAPEAMENTO,
    CHAVE_NOME_ARQUIVO,
    CHAVE_OPERACOES,
    CHAVES_ESTADO,
)
from database.conexao import ErroBanco, atualizar_processamento, inserir_processamento
from services.analise import mapeamento_vazio
from services.diagnostico import ResumoDiagnostico, diagnosticar
from services.historico import montar_processamento
from services.limpeza import Operacao, desfazer_ultima

logger = logging.getLogger(__name__)

AVISO_HISTORICO = (
    "Não foi possível salvar no histórico. Seu trabalho continua normalmente, "
    "mas este processamento pode não aparecer nas telas Histórico e Dashboard."
)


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


def obter_diagnostico() -> ResumoDiagnostico | None:
    """Diagnóstico da original, calculado uma vez por importação (a original não muda).

    Devolve None se ainda não houver planilha importada.
    """
    diagnostico = st.session_state.get(CHAVE_DIAGNOSTICO)
    df_original = obter_df_original()
    if diagnostico is None and df_original is not None:
        diagnostico = diagnosticar(df_original)
        st.session_state[CHAVE_DIAGNOSTICO] = diagnostico
    return diagnostico


def _gravar_processamento(dados: dict, caminho: Path) -> None:
    id_processamento = st.session_state.get(CHAVE_ID_PROCESSAMENTO)
    if id_processamento is None:
        id_processamento = inserir_processamento(caminho, dados)
    else:
        id_processamento = atualizar_processamento(caminho, id_processamento, dados)
    st.session_state[CHAVE_ID_PROCESSAMENTO] = id_processamento


def registrar_processamento(exportou: bool = False, caminho: Path = CAMINHO_BANCO) -> None:
    """Cria ou atualiza o registro da planilha atual no histórico.

    Nunca lança erro do banco: guarda um aviso para a tela mostrar e o app segue.
    """
    df_original = obter_df_original()
    if df_original is None:
        return
    if exportou:
        st.session_state[CHAVE_EXPORTADO] = True
    dados = montar_processamento(
        nome_arquivo=obter_nome_arquivo() or "",
        diagnostico=obter_diagnostico(),
        df_original=df_original,
        df_atual=obter_df_atual(),
        log=obter_log(),
        mapeamento=obter_mapeamento(),
        exportado=bool(st.session_state.get(CHAVE_EXPORTADO)),
        data_hora=datetime.now(),
    )
    try:
        _gravar_processamento(dados, caminho)
    except ErroBanco:
        logger.warning("Histórico não foi gravado", exc_info=True)
        st.session_state[CHAVE_AVISO_BANCO] = AVISO_HISTORICO


def obter_aviso_banco() -> str | None:
    """Devolve o aviso de falha no histórico (uma vez só) ou None."""
    return st.session_state.pop(CHAVE_AVISO_BANCO, None)

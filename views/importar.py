"""Tela Importar: upload, escolha de aba e prévia da planilha."""

import pandas as pd
import streamlit as st

from config import LIMITE_UPLOAD_MB, LINHAS_PREVIA
from services.leitura import ErroLeitura, descrever_colunas, ler_arquivo, listar_abas
from utils.estado import (
    obter_aviso_banco,
    obter_nome_arquivo,
    registrar_processamento,
    salvar_importacao,
)


@st.cache_data(show_spinner="Lendo o arquivo...")
def _ler_arquivo_cache(nome_arquivo: str, conteudo: bytes, aba: str | None) -> pd.DataFrame:
    return ler_arquivo(nome_arquivo, conteudo, aba)


@st.cache_data(show_spinner=False)
def _listar_abas_cache(conteudo: bytes) -> list[str]:
    return listar_abas(conteudo)


def _mostrar_erro(erro: ErroLeitura) -> None:
    st.error(str(erro))
    with st.expander("Detalhe técnico"):
        causa = erro.__cause__
        st.code(repr(causa) if causa else repr(erro))


def _escolher_aba(conteudo: bytes) -> str:
    abas = _listar_abas_cache(conteudo)
    if len(abas) == 1:
        return abas[0]
    return st.selectbox("Esta planilha tem várias abas. Qual delas você quer usar?", abas)


def _mostrar_previa(df: pd.DataFrame, nome_arquivo: str) -> None:
    col1, col2, col3 = st.columns(3)
    col1.metric("Arquivo", nome_arquivo)
    col2.metric("Linhas", len(df))
    col3.metric("Colunas", len(df.columns))

    st.subheader("Colunas e tipos detectados")
    st.dataframe(descrever_colunas(df), hide_index=True)

    st.subheader(f"Primeiras {LINHAS_PREVIA} linhas")
    st.dataframe(df.head(LINHAS_PREVIA))


st.title("Importar planilha")
st.write("Envie um arquivo CSV ou Excel (.xlsx). Nada é alterado nesta etapa.")

arquivo = st.file_uploader(
    "Escolha o arquivo",
    type=["csv", "xlsx"],
    help=f"Tamanho máximo: {LIMITE_UPLOAD_MB} MB.",
)

if arquivo is None:
    nome_atual = obter_nome_arquivo()
    if nome_atual:
        st.info(f"Planilha em uso: {nome_atual}")
    st.stop()

conteudo = arquivo.getvalue()
try:
    aba = _escolher_aba(conteudo) if arquivo.name.lower().endswith(".xlsx") else None
    df = _ler_arquivo_cache(arquivo.name, conteudo, aba)
except ErroLeitura as erro:
    _mostrar_erro(erro)
    st.stop()

_mostrar_previa(df, arquivo.name)

if st.button("Usar esta planilha", type="primary"):
    salvar_importacao(df, arquivo.name)
    registrar_processamento()
    aviso = obter_aviso_banco()
    if aviso:
        st.warning(aviso, icon=":material/warning:")
    st.success(f"Planilha {arquivo.name} importada. Siga para a próxima etapa pelo menu.")

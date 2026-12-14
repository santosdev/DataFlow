"""Tela Diagnóstico: mostra os problemas da planilha sem alterar nada."""

import pandas as pd
import streamlit as st

from services.diagnostico import (
    ResumoDiagnostico,
    contar_duplicatas,
    contar_espacos_extras,
    contar_vazios,
    detectar_tipos_suspeitos,
    detectar_variacao_caixa,
    diagnosticar,
    listar_duplicatas,
)
from utils.estado import obter_df_original, obter_nome_arquivo

# O df_original nunca é alterado, então os resultados podem ficar em cache.


@st.cache_data(show_spinner="Analisando a planilha...")
def _diagnosticar_cache(df: pd.DataFrame) -> ResumoDiagnostico:
    return diagnosticar(df)


@st.cache_data(show_spinner=False)
def _contar_vazios_cache(df: pd.DataFrame) -> pd.DataFrame:
    return contar_vazios(df)


@st.cache_data(show_spinner=False)
def _contar_duplicatas_cache(df: pd.DataFrame, colunas: tuple[str, ...]) -> int:
    return contar_duplicatas(df, list(colunas))


@st.cache_data(show_spinner=False)
def _listar_duplicatas_cache(df: pd.DataFrame, colunas: tuple[str, ...]) -> pd.DataFrame:
    return listar_duplicatas(df, list(colunas))


@st.cache_data(show_spinner=False)
def _tipos_suspeitos_cache(df: pd.DataFrame) -> pd.DataFrame:
    return detectar_tipos_suspeitos(df)


@st.cache_data(show_spinner=False)
def _espacos_extras_cache(df: pd.DataFrame) -> pd.DataFrame:
    return contar_espacos_extras(df)


@st.cache_data(show_spinner=False)
def _variacao_caixa_cache(df: pd.DataFrame) -> pd.DataFrame:
    return detectar_variacao_caixa(df)


def _mostrar_cards(resumo: ResumoDiagnostico) -> None:
    linha1 = st.columns(3)
    linha1[0].metric("Linhas", resumo.qtd_linhas)
    linha1[1].metric("Células vazias", resumo.qtd_celulas_vazias)
    linha1[2].metric("Linhas duplicadas", resumo.qtd_duplicatas)
    linha2 = st.columns(3)
    linha2[0].metric("Colunas a revisar", resumo.qtd_colunas_suspeitas)
    linha2[1].metric("Células com espaços extras", resumo.qtd_celulas_espacos)
    linha2[2].metric("Variações de maiúsculas", resumo.qtd_grupos_caixa)


def _aba_vazios(df: pd.DataFrame) -> None:
    st.caption("Quantas células estão em branco em cada coluna.")
    st.dataframe(_contar_vazios_cache(df), hide_index=True)


def _aba_duplicatas(df: pd.DataFrame) -> None:
    st.caption(
        "Por padrão, só conta como duplicata a linha inteira repetida. "
        "Um cliente que aparece várias vezes não é duplicata por si só."
    )
    colunas = st.multiselect(
        "Comparar só por estas colunas (opcional)",
        [str(coluna) for coluna in df.columns],
        placeholder="Linha inteira",
    )
    chave = tuple(colunas)
    quantidade = _contar_duplicatas_cache(df, chave)
    if quantidade == 0:
        st.success("Nenhuma linha repetida encontrada.")
        return
    st.warning(f"{quantidade} linha(s) repetida(s), sem contar a primeira ocorrência.")
    st.dataframe(_listar_duplicatas_cache(df, chave), hide_index=True)


def _aba_tipos(df: pd.DataFrame) -> None:
    st.caption(
        "Colunas guardadas como texto que parecem números ou datas. "
        "Elas poderão ser convertidas na tela Tratamento."
    )
    tipos = _tipos_suspeitos_cache(df)
    if tipos.empty:
        st.success("Nenhuma coluna de texto parece número ou data.")
        return
    st.dataframe(tipos, hide_index=True)


def _aba_espacos(df: pd.DataFrame) -> None:
    st.caption("Textos com espaço no início, no fim ou repetido no meio (entre aspas).")
    espacos = _espacos_extras_cache(df)
    if espacos.empty:
        st.success("Nenhum espaço extra encontrado.")
        return
    st.dataframe(espacos, hide_index=True)


def _aba_caixa(df: pd.DataFrame) -> None:
    st.caption("Mesmo texto escrito com maiúsculas e minúsculas diferentes.")
    caixa = _variacao_caixa_cache(df)
    if caixa.empty:
        st.success("Nenhuma variação de maiúsculas e minúsculas encontrada.")
        return
    st.dataframe(caixa, hide_index=True)


st.title("Diagnóstico")

df = obter_df_original()
if df is None:
    st.info("Nenhuma planilha importada ainda.")
    st.page_link("views/importar.py", label="Ir para Importar", icon=":material/upload_file:")
    st.stop()

st.write(
    f"Planilha: **{obter_nome_arquivo()}**. Esta tela só aponta problemas: nada é alterado aqui."
)
_mostrar_cards(_diagnosticar_cache(df))

aba_vazios, aba_dup, aba_tipos, aba_espacos, aba_caixa = st.tabs(
    ["Vazios", "Duplicatas", "Tipos", "Espaços", "Maiúsculas"]
)
with aba_vazios:
    _aba_vazios(df)
with aba_dup:
    _aba_duplicatas(df)
with aba_tipos:
    _aba_tipos(df)
with aba_espacos:
    _aba_espacos(df)
with aba_caixa:
    _aba_caixa(df)

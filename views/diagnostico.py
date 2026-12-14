"""Tela Diagnóstico: mostra os problemas da planilha sem alterar nada."""

from types import SimpleNamespace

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
from utils.estado import obter_df_atual, obter_df_tratado, obter_nome_arquivo, obter_operacoes

# Cache só para o df_original, que nunca muda. A planilha tratada muda a cada
# tratamento, então é analisada sem cache.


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


COM_CACHE = SimpleNamespace(
    diagnosticar=_diagnosticar_cache,
    contar_vazios=_contar_vazios_cache,
    contar_duplicatas=_contar_duplicatas_cache,
    listar_duplicatas=_listar_duplicatas_cache,
    tipos_suspeitos=_tipos_suspeitos_cache,
    espacos_extras=_espacos_extras_cache,
    variacao_caixa=_variacao_caixa_cache,
)
SEM_CACHE = SimpleNamespace(
    diagnosticar=diagnosticar,
    contar_vazios=contar_vazios,
    contar_duplicatas=lambda df, colunas: contar_duplicatas(df, list(colunas)),
    listar_duplicatas=lambda df, colunas: listar_duplicatas(df, list(colunas)),
    tipos_suspeitos=detectar_tipos_suspeitos,
    espacos_extras=contar_espacos_extras,
    variacao_caixa=detectar_variacao_caixa,
)


def _mostrar_cards(resumo: ResumoDiagnostico) -> None:
    linha1 = st.columns(3)
    linha1[0].metric("Linhas", resumo.qtd_linhas)
    linha1[1].metric("Células vazias", resumo.qtd_celulas_vazias)
    linha1[2].metric("Linhas duplicadas", resumo.qtd_duplicatas)
    linha2 = st.columns(3)
    linha2[0].metric("Colunas a revisar", resumo.qtd_colunas_suspeitas)
    linha2[1].metric("Células com espaços extras", resumo.qtd_celulas_espacos)
    linha2[2].metric("Variações de maiúsculas", resumo.qtd_grupos_caixa)


def _aba_vazios(df: pd.DataFrame, calc: SimpleNamespace) -> None:
    st.caption("Quantas células estão em branco em cada coluna.")
    st.dataframe(calc.contar_vazios(df), hide_index=True)


def _aba_duplicatas(df: pd.DataFrame, calc: SimpleNamespace) -> None:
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
    quantidade = calc.contar_duplicatas(df, chave)
    if quantidade == 0:
        st.success("Nenhuma linha repetida encontrada.")
        return
    st.warning(f"{quantidade} linha(s) repetida(s), sem contar a primeira ocorrência.")
    st.dataframe(calc.listar_duplicatas(df, chave), hide_index=True)


def _aba_tipos(df: pd.DataFrame, calc: SimpleNamespace) -> None:
    st.caption(
        "Colunas guardadas como texto que parecem números ou datas. "
        "Elas poderão ser convertidas na tela Tratamento."
    )
    tipos = calc.tipos_suspeitos(df)
    if tipos.empty:
        st.success("Nenhuma coluna de texto parece número ou data.")
        return
    st.dataframe(tipos, hide_index=True)


def _aba_espacos(df: pd.DataFrame, calc: SimpleNamespace) -> None:
    st.caption("Textos com espaço no início, no fim ou repetido no meio (entre aspas).")
    espacos = calc.espacos_extras(df)
    if espacos.empty:
        st.success("Nenhum espaço extra encontrado.")
        return
    st.dataframe(espacos, hide_index=True)


def _aba_caixa(df: pd.DataFrame, calc: SimpleNamespace) -> None:
    st.caption("Mesmo texto escrito com maiúsculas e minúsculas diferentes.")
    caixa = calc.variacao_caixa(df)
    if caixa.empty:
        st.success("Nenhuma variação de maiúsculas e minúsculas encontrada.")
        return
    st.dataframe(caixa, hide_index=True)


st.title("Diagnóstico")

df = obter_df_atual()
if df is None:
    st.info("Nenhuma planilha importada ainda.")
    st.page_link("views/importar.py", label="Ir para Importar", icon=":material/upload_file:")
    st.stop()

eh_tratada = obter_df_tratado() is not None
calc = SEM_CACHE if eh_tratada else COM_CACHE
st.write(
    f"Planilha: **{obter_nome_arquivo()}**. Esta tela só aponta problemas: nada é alterado aqui."
)
if eh_tratada:
    st.info(
        f"Diagnosticando a planilha **tratada** ({len(obter_operacoes())} tratamento(s) "
        "aplicado(s)). Os problemas abaixo são os que ainda restam.",
        icon=":material/cleaning_services:",
    )
else:
    st.info(
        "Diagnosticando a planilha **original**, como foi importada.",
        icon=":material/description:",
    )
_mostrar_cards(calc.diagnosticar(df))

aba_vazios, aba_dup, aba_tipos, aba_espacos, aba_caixa = st.tabs(
    ["Vazios", "Duplicatas", "Tipos", "Espaços", "Maiúsculas"]
)
with aba_vazios:
    _aba_vazios(df, calc)
with aba_dup:
    _aba_duplicatas(df, calc)
with aba_tipos:
    _aba_tipos(df, calc)
with aba_espacos:
    _aba_espacos(df, calc)
with aba_caixa:
    _aba_caixa(df, calc)

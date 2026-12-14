"""Tela Relatórios: download da planilha atual em Excel e CSV e do relatório em PDF."""

from datetime import date, datetime

import pandas as pd
import streamlit as st

from config import MAX_ENTRADAS_CACHE_EXPORTACAO
from services.analise import validar_mapeamento
from services.diagnostico import ResumoDiagnostico, diagnosticar
from services.exportacao import ErroExportacao, gerar_csv, gerar_excel, nome_arquivo_exportacao
from services.formatacao import formatar_inteiro_br
from services.relatorio_pdf import gerar_pdf
from utils.estado import (
    obter_aviso_banco,
    obter_df_atual,
    obter_df_tratado,
    obter_diagnostico,
    obter_log,
    obter_mapeamento,
    obter_nome_arquivo,
    registrar_processamento,
)

TIPO_XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
TIPO_CSV = "text/csv"
TIPO_PDF = "application/pdf"


# Cache com chave pelo conteúdo: tudo o que muda entra como argumento, então um
# tratamento novo gera o arquivo de novo. Nada aqui lê o session_state.
@st.cache_data(max_entries=MAX_ENTRADAS_CACHE_EXPORTACAO, show_spinner="Preparando o Excel...")
def _excel_cache(df: pd.DataFrame, mapeamento: dict, log: list[dict], tratado: bool) -> bytes:
    return gerar_excel(df, mapeamento, log, tratado)


# O CSV depende só da planilha.
@st.cache_data(max_entries=MAX_ENTRADAS_CACHE_EXPORTACAO, show_spinner="Preparando o CSV...")
def _csv_cache(df: pd.DataFrame) -> bytes:
    return gerar_csv(df)


# Diagnóstico da planilha tratada, para a coluna "Depois" do PDF.
@st.cache_data(max_entries=MAX_ENTRADAS_CACHE_EXPORTACAO, show_spinner=False)
def _diagnostico_cache(df: pd.DataFrame) -> ResumoDiagnostico:
    return diagnosticar(df)


# A data e hora entra truncada no minuto: o PDF não é refeito a cada clique.
@st.cache_data(max_entries=MAX_ENTRADAS_CACHE_EXPORTACAO, show_spinner="Preparando o PDF...")
def _pdf_cache(
    df: pd.DataFrame,
    nome_arquivo: str | None,
    diagnostico_antes: ResumoDiagnostico,
    mapeamento: dict,
    log: list[dict],
    tratado: bool,
    data_hora: datetime,
) -> bytes:
    depois = _diagnostico_cache(df) if tratado else None
    return gerar_pdf(
        df, nome_arquivo, diagnostico_antes, depois, mapeamento, log, tratado, data_hora
    )


def _registrar_exportacao() -> None:
    """Callback do download: marca o processamento como exportado no histórico."""
    registrar_processamento(exportou=True)


def _mostrar_versao(tratado: bool, qtd_tratamentos: int) -> None:
    """Deixa claro se a exportação é da planilha tratada ou da original."""
    if tratado:
        plural = "tratamento aplicado" if qtd_tratamentos == 1 else "tratamentos aplicados"
        st.success(f"Você vai exportar a planilha **TRATADA** ({qtd_tratamentos} {plural}).")
        return
    st.info(
        "Você vai exportar a planilha **ORIGINAL**, como foi importada: "
        "nenhum tratamento foi aplicado."
    )
    st.page_link(
        "views/tratamento.py", label="Ir para Tratamento", icon=":material/cleaning_services:"
    )


def _mostrar_erro(erro: ErroExportacao) -> None:
    st.error(str(erro))
    with st.expander("Detalhe técnico"):
        causa = erro.__cause__
        st.code(repr(causa) if causa else repr(erro))


def _secao_excel(df: pd.DataFrame, tratado: bool, nome_original: str | None) -> None:
    st.subheader("Excel (.xlsx)")
    st.caption(
        "Três abas: Dados (a planilha), Resumo (linhas, colunas, vazios e os indicadores "
        "da tela Análises, se você mapeou as colunas) e Tratamentos (o que foi feito e quando)."
    )
    try:
        conteudo = _excel_cache(df, obter_mapeamento(), obter_log(), tratado)
    except ErroExportacao as erro:
        _mostrar_erro(erro)
        return
    st.download_button(
        "Baixar Excel",
        data=conteudo,
        file_name=nome_arquivo_exportacao(nome_original, tratado, "xlsx", date.today()),
        mime=TIPO_XLSX,
        on_click=_registrar_exportacao,
        type="primary",
        icon=":material/download:",
    )


def _secao_csv(df: pd.DataFrame, tratado: bool, nome_original: str | None) -> None:
    st.subheader("CSV")
    st.caption(
        "Separado por ponto e vírgula, com vírgula nos decimais e datas em dd/mm/aaaa, "
        "para abrir direto no Excel em português."
    )
    st.download_button(
        "Baixar CSV",
        data=_csv_cache(df),
        file_name=nome_arquivo_exportacao(nome_original, tratado, "csv", date.today()),
        mime=TIPO_CSV,
        on_click=_registrar_exportacao,
        icon=":material/download:",
    )


def _secao_pdf(df: pd.DataFrame, tratado: bool, nome_original: str | None) -> None:
    st.subheader("Relatório em PDF")
    st.caption(
        "Resumo para apresentar ou arquivar: problemas encontrados, tratamentos realizados, "
        "indicadores com ranking e evolução por mês (se você mapeou as colunas) e uma "
        "amostra das primeiras linhas. A planilha completa fica no Excel e no CSV."
    )
    agora = datetime.now().replace(second=0, microsecond=0)
    try:
        conteudo = _pdf_cache(
            df, nome_original, obter_diagnostico(), obter_mapeamento(), obter_log(), tratado, agora
        )
    except ErroExportacao as erro:
        _mostrar_erro(erro)
        return
    st.download_button(
        "Baixar PDF",
        data=conteudo,
        file_name=nome_arquivo_exportacao(nome_original, tratado, "pdf", agora.date()),
        mime=TIPO_PDF,
        on_click=_registrar_exportacao,
        icon=":material/download:",
    )


st.title("Relatórios")

aviso_banco = obter_aviso_banco()
if aviso_banco:
    st.warning(aviso_banco, icon=":material/warning:")

df_atual = obter_df_atual()
if df_atual is None:
    st.info("Nenhuma planilha importada ainda.")
    st.page_link("views/importar.py", label="Ir para Importar", icon=":material/upload_file:")
    st.stop()

nome_arquivo = obter_nome_arquivo()
eh_tratada = obter_df_tratado() is not None
st.write(f"Planilha: **{nome_arquivo}**")
_mostrar_versao(eh_tratada, len(obter_log()))

_, avisos = validar_mapeamento(df_atual, obter_mapeamento())
for aviso in avisos:
    st.warning(f"{aviso} O Resumo do Excel e o PDF saem sem os indicadores dessa coluna.")

coluna_linhas, coluna_colunas = st.columns(2)
coluna_linhas.metric("Linhas", formatar_inteiro_br(len(df_atual)))
coluna_colunas.metric("Colunas", formatar_inteiro_br(df_atual.shape[1]))

st.divider()
_secao_excel(df_atual, eh_tratada, nome_arquivo)
st.divider()
_secao_csv(df_atual, eh_tratada, nome_arquivo)
st.divider()
_secao_pdf(df_atual, eh_tratada, nome_arquivo)

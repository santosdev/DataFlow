"""Tela Dashboard: totais, últimas importações e processamentos por dia."""

import plotly.express as px
import streamlit as st

from config import (
    CAMINHO_BANCO,
    FORMATO_DIA_GRAFICO,
    QTD_ULTIMOS_DASHBOARD,
    SEPARADORES_PLOTLY,
)
from database.conexao import ErroBanco, contar_por_dia, obter_totais, ultimos_processamentos
from services.formatacao import formatar_inteiro_br
from services.historico import tabela_exibicao
from utils.estado import obter_nome_arquivo


def _mostrar_cards(totais: dict) -> None:
    col1, col2, col3, col4 = st.columns(4)
    col1.metric("Arquivos importados", formatar_inteiro_br(totais["arquivos"]))
    col2.metric("Registros processados", formatar_inteiro_br(totais["registros"]))
    col3.metric("Problemas encontrados", formatar_inteiro_br(totais["problemas"]))
    col4.metric("Correções feitas", formatar_inteiro_br(totais["corrigidos"]))


def _mostrar_grafico() -> None:
    st.subheader("Processamentos por dia")
    por_dia = contar_por_dia(CAMINHO_BANCO)
    # Rótulos dd/mm como categorias: um tique por dia com barra, sem horários.
    dias = por_dia["dia"].dt.strftime(FORMATO_DIA_GRAFICO)
    fig = px.bar(x=dias, y=por_dia["quantidade"])
    fig.update_layout(
        separators=SEPARADORES_PLOTLY,
        showlegend=False,
        margin={"l": 10, "r": 10, "t": 10, "b": 10},
    )
    fig.update_traces(hovertemplate="%{x}<br>%{y:,d} processamento(s)<extra></extra>")
    fig.update_xaxes(title=None, type="category")
    fig.update_yaxes(title="Processamentos", tickformat=",d", rangemode="tozero")
    st.plotly_chart(fig)


st.title("Dashboard")

nome_atual = obter_nome_arquivo()
if nome_atual:
    st.write(f"Planilha atual: **{nome_atual}**")
    st.page_link(
        "views/tratamento.py", label="Ir para Tratamento", icon=":material/cleaning_services:"
    )

try:
    totais = obter_totais(CAMINHO_BANCO)
    if totais["arquivos"] == 0:
        st.info(
            "Ainda não há processamentos. Depois da primeira importação, aqui aparecem os "
            "totais (arquivos, registros, problemas e correções), as últimas importações "
            "e um gráfico de processamentos por dia."
        )
        st.page_link("views/importar.py", label="Ir para Importar", icon=":material/upload_file:")
        st.stop()

    _mostrar_cards(totais)
    st.subheader("Últimas importações")
    ultimos = ultimos_processamentos(CAMINHO_BANCO, QTD_ULTIMOS_DASHBOARD)
    st.dataframe(tabela_exibicao(ultimos), hide_index=True)
    st.page_link("views/historico.py", label="Ver histórico completo", icon=":material/history:")
    _mostrar_grafico()
except ErroBanco as erro:
    st.warning(str(erro), icon=":material/warning:")
    with st.expander("Detalhe técnico"):
        st.code(repr(erro.__cause__ or erro))

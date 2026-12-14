"""Ponto de entrada do DataFlow: configuração da página e navegação."""

import logging

import streamlit as st

from config import NOME_APP

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")

st.set_page_config(page_title=NOME_APP, page_icon=":material/table_chart:", layout="wide")

paginas = [
    st.Page("views/dashboard.py", title="Dashboard", icon=":material/dashboard:", default=True),
    st.Page("views/importar.py", title="Importar", icon=":material/upload_file:"),
    st.Page("views/diagnostico.py", title="Diagnóstico", icon=":material/troubleshoot:"),
    st.Page("views/tratamento.py", title="Tratamento", icon=":material/cleaning_services:"),
    st.Page("views/analises.py", title="Análises", icon=":material/bar_chart:"),
    st.Page("views/relatorios.py", title="Relatórios", icon=":material/description:"),
    st.Page("views/historico.py", title="Histórico", icon=":material/history:"),
]

st.navigation(paginas).run()

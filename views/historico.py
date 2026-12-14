"""Tela Histórico: processamentos gravados no banco, com filtros."""

import streamlit as st

from config import CAMINHO_BANCO, NOMES_STATUS
from database.conexao import ErroBanco, listar_processamentos, obter_totais
from services.historico import tabela_exibicao

st.title("Histórico")
st.write(
    "Cada planilha importada vira um processamento. Ele é atualizado sozinho quando "
    "você trata ou exporta a planilha. Só guardamos contagens e o que foi feito, "
    "nunca o conteúdo das células."
)

try:
    if obter_totais(CAMINHO_BANCO)["arquivos"] == 0:
        st.info(
            "Ainda não há processamentos. Quando você importar uma planilha, ela aparece "
            "aqui com a data, o número de registros, os problemas encontrados, as correções "
            "feitas e o status (importado, tratado ou exportado)."
        )
        st.page_link("views/importar.py", label="Ir para Importar", icon=":material/upload_file:")
        st.stop()

    coluna_nome, coluna_status = st.columns(2)
    nome = coluna_nome.text_input("Nome do arquivo", placeholder="Ex.: vendas")
    status = coluna_status.multiselect(
        "Status", list(NOMES_STATUS), format_func=NOMES_STATUS.get, placeholder="Todos"
    )
    processamentos = listar_processamentos(CAMINHO_BANCO, nome.strip() or None, status)
except ErroBanco as erro:
    st.warning(str(erro), icon=":material/warning:")
    with st.expander("Detalhe técnico"):
        st.code(repr(erro.__cause__ or erro))
    st.stop()

if processamentos.empty:
    st.info("Nenhum processamento com esses filtros.")
    st.stop()

st.caption(f"{len(processamentos)} processamento(s), mais recentes primeiro.")
st.dataframe(tabela_exibicao(processamentos), hide_index=True)

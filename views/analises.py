"""Tela Análises: mapeamento de colunas, indicadores e gráficos."""

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from config import (
    MAP_CATEGORIAS,
    MAP_DATA,
    MAP_DINHEIRO,
    MAP_VALOR,
    RANKING_POR_CONTAGEM,
    RANKING_POR_SOMA,
    SEPARADORES_PLOTLY,
    TOP_N_RANKING,
)
from services.analise import (
    calcular_indicadores,
    colunas_data,
    colunas_numericas,
    evolucao_mensal,
    ranking_por_categoria,
    validar_mapeamento,
)
from services.diagnostico import detectar_tipos_suspeitos
from services.formatacao import formatar_inteiro_br, formatar_mes_br, formatar_valor
from utils.estado import (
    obter_df_atual,
    obter_df_tratado,
    obter_mapeamento,
    obter_nome_arquivo,
    salvar_mapeamento,
)

# Sem st.cache_data nesta tela: a planilha atual muda a cada tratamento confirmado.

NENHUMA = "(nenhuma)"


def _link_tratamento() -> None:
    st.page_link(
        "views/tratamento.py", label="Ir para Tratamento", icon=":material/cleaning_services:"
    )


def _texto_fora(qtd: int, motivo: str, onde: str) -> str:
    """Ex.: "3 registros sem valor não entraram no cálculo"."""
    if qtd == 1:
        return f"1 registro {motivo} não entrou {onde}."
    return f"{formatar_inteiro_br(qtd)} registros {motivo} não entraram {onde}."


def _formatar(valor: float | None, dinheiro: bool) -> str:
    return "sem dados" if valor is None else formatar_valor(valor, dinheiro)


def _configurar_figura(fig: go.Figure, dinheiro: bool, eixo_valor: str, titulo: str) -> None:
    """Separadores pt-BR, R$ quando for dinheiro e dica de passar o mouse formatada."""
    eixo_categoria = "y" if eixo_valor == "x" else "x"
    prefixo = "R$ " if dinheiro else ""
    formato = ",.2f" if dinheiro else ",.2~f"
    fig.update_layout(
        separators=SEPARADORES_PLOTLY,
        showlegend=False,
        margin={"l": 10, "r": 10, "t": 10, "b": 10},
    )
    fig.update_traces(
        hovertemplate=f"%{{{eixo_categoria}}}<br>{prefixo}%{{{eixo_valor}:{formato}}}<extra></extra>"
    )
    eixo = {"title": titulo, "tickprefix": prefixo, "tickformat": ",~f"}
    if eixo_valor == "x":
        fig.update_xaxes(**eixo)
        fig.update_yaxes(title=None, type="category", autorange="reversed")
    else:
        fig.update_yaxes(**eixo)
        fig.update_xaxes(title=None, type="category")


# Mapeamento


def _avisar_colunas_texto(df: pd.DataFrame) -> None:
    """Aponta colunas de texto que parecem número ou data; nada é convertido aqui."""
    suspeitas = detectar_tipos_suspeitos(df)
    if suspeitas.empty:
        return
    for _, linha in suspeitas.iterrows():
        st.info(
            f"A coluna **{linha['Coluna']}** parece {linha['Tipo provável'].lower()}, "
            "mas ainda é texto. Converta na tela Tratamento para poder usá-la aqui."
        )
    _link_tratamento()


def _opcoes(colunas: list[str]) -> list[str | None]:
    return [None, *colunas]


def _indice(opcoes: list[str | None], escolhida: str | None) -> int:
    return opcoes.index(escolhida) if escolhida in opcoes else 0


def _secao_mapeamento(df: pd.DataFrame, mapeamento: dict) -> None:
    st.subheader("Mapeamento das colunas")
    st.caption(
        "Diga o papel de cada coluna. O DataFlow não tenta adivinhar o tipo da planilha. "
        "Valor só aceita colunas de número e Data só aceita colunas de data."
    )
    _avisar_colunas_texto(df)
    opcoes_valor = _opcoes(colunas_numericas(df))
    opcoes_data = _opcoes(colunas_data(df))
    with st.form("form_mapeamento"):
        valor = st.selectbox(
            "Valor (número)",
            opcoes_valor,
            index=_indice(opcoes_valor, mapeamento[MAP_VALOR]),
            format_func=lambda c: NENHUMA if c is None else c,
            help="Usado na soma, na média, no maior e no menor valor.",
        )
        dinheiro = st.checkbox(
            "O valor é dinheiro (mostrar com R$)", value=mapeamento[MAP_DINHEIRO]
        )
        data = st.selectbox(
            "Data",
            opcoes_data,
            index=_indice(opcoes_data, mapeamento[MAP_DATA]),
            format_func=lambda c: NENHUMA if c is None else c,
            help="Usada na evolução por mês.",
        )
        categorias = st.multiselect(
            "Categorias",
            list(df.columns),
            default=mapeamento[MAP_CATEGORIAS],
            help="Ex.: Produto, Cliente, Departamento. Usadas nos rankings.",
        )
        if st.form_submit_button("Salvar mapeamento", type="primary"):
            repetidas = [c for c in categorias if c in (valor, data)]
            if repetidas:
                st.warning(
                    "Uma coluna não pode ser valor ou data e categoria ao mesmo tempo. "
                    f"Tiradas das categorias: {', '.join(repetidas)}."
                )
            salvar_mapeamento(
                {
                    MAP_VALOR: valor,
                    MAP_DATA: data,
                    MAP_CATEGORIAS: [c for c in categorias if c not in repetidas],
                    MAP_DINHEIRO: dinheiro,
                }
            )
            st.toast("Mapeamento salvo.", icon=":material/check:")
    if len(opcoes_valor) == 1:
        st.warning("Nenhuma coluna de número ainda. Converta a coluna de valor no Tratamento.")
    if len(opcoes_data) == 1:
        st.caption(
            "Nenhuma coluna de data ainda. Para ver a evolução por mês, converta no Tratamento."
        )


# Indicadores


def _secao_indicadores(df: pd.DataFrame, mapeamento: dict) -> None:
    st.subheader("Indicadores")
    valor = mapeamento[MAP_VALOR]
    if valor is None:
        st.metric("Registros", formatar_inteiro_br(len(df)))
        st.info("Escolha a coluna de valor no mapeamento para ver total, média, maior e menor.")
        return
    dinheiro = mapeamento[MAP_DINHEIRO]
    ind = calcular_indicadores(df, valor)
    cartoes = (
        ("Registros", formatar_inteiro_br(ind.qtd_registros)),
        ("Total", _formatar(ind.total, dinheiro)),
        ("Média", _formatar(ind.media, dinheiro)),
        ("Maior valor", _formatar(ind.maior, dinheiro)),
        ("Menor valor", _formatar(ind.menor, dinheiro)),
    )
    for coluna, (rotulo, texto) in zip(st.columns(len(cartoes)), cartoes, strict=True):
        coluna.metric(rotulo, texto)
    st.caption(f"Valores da coluna **{valor}**.")
    if ind.qtd_sem_valor:
        st.info(_texto_fora(ind.qtd_sem_valor, "sem valor", "no cálculo"))


# Ranking


def _mostrar_ranking(
    df: pd.DataFrame, categoria: str, valor: str | None, por: str, dinheiro: bool
) -> None:
    tabela = ranking_por_categoria(df, categoria, valor, por=por)
    if tabela.empty:
        st.info("Não há dados para montar este ranking.")
        return
    eh_soma = por == RANKING_POR_SOMA
    titulo = f"Soma de {valor}" if eh_soma else "Quantidade de registros"
    fig = px.bar(tabela, x="valor", y="categoria", orientation="h")
    _configurar_figura(fig, dinheiro and eh_soma, "x", titulo)
    grafico, quadro = st.columns([3, 2])
    grafico.plotly_chart(fig)
    formatar = (lambda v: formatar_valor(v, dinheiro)) if eh_soma else formatar_inteiro_br
    quadro.dataframe(
        pd.DataFrame({categoria: tabela["categoria"], titulo: tabela["valor"].map(formatar)}),
        hide_index=True,
    )
    if len(tabela) > TOP_N_RANKING:
        st.caption(
            f"As {TOP_N_RANKING} primeiras aparecem separadas; as demais estão somadas "
            f'na última linha ("{tabela["categoria"].iloc[-1]}").'
        )


def _secao_ranking(df: pd.DataFrame, mapeamento: dict) -> None:
    st.subheader("Ranking por categoria")
    categorias = mapeamento[MAP_CATEGORIAS]
    if not categorias:
        st.info("Escolha uma ou mais categorias no mapeamento para ver o ranking.")
        return
    categoria = categorias[0]
    if len(categorias) > 1:
        categoria = st.selectbox("Categoria", categorias)
    valor = mapeamento[MAP_VALOR]
    modos = [(RANKING_POR_CONTAGEM, "Por quantidade")]
    if valor is not None:
        modos.insert(0, (RANKING_POR_SOMA, "Por soma"))
    abas = st.tabs([rotulo for _, rotulo in modos])
    for aba, (por, _) in zip(abas, modos, strict=True):
        with aba:
            _mostrar_ranking(df, categoria, valor, por, mapeamento[MAP_DINHEIRO])


# Evolução por mês


def _grafico_mensal(meses: list[str], valores: pd.Series, dinheiro: bool, titulo: str) -> None:
    fig = px.line(x=meses, y=valores, markers=True)
    _configurar_figura(fig, dinheiro, "y", titulo)
    st.plotly_chart(fig)


def _secao_evolucao(df: pd.DataFrame, mapeamento: dict) -> None:
    st.subheader("Evolução por mês")
    data = mapeamento[MAP_DATA]
    if data is None:
        st.info("Escolha a coluna de data no mapeamento para ver a evolução por mês.")
        return
    valor = mapeamento[MAP_VALOR]
    evolucao = evolucao_mensal(df, data, valor)
    if evolucao.qtd_sem_data:
        st.info(_texto_fora(evolucao.qtd_sem_data, "sem data", "na evolução por mês"))
    tabela = evolucao.tabela
    if tabela.empty:
        st.info("Nenhum registro tem data preenchida.")
        return
    meses = [formatar_mes_br(mes) for mes in tabela["mes"]]
    if len(meses) == 1:
        st.info(
            f"Todos os registros são de {meses[0]}. "
            "A evolução por mês aparece quando houver mais de um mês."
        )
        return
    st.caption("Meses sem nenhum registro aparecem com zero.")
    if valor is None:
        _grafico_mensal(meses, tabela["contagem"], False, "Quantidade de registros")
        return
    aba_soma, aba_contagem = st.tabs(["Soma", "Quantidade"])
    with aba_soma:
        _grafico_mensal(meses, tabela["soma"], mapeamento[MAP_DINHEIRO], f"Soma de {valor}")
    with aba_contagem:
        _grafico_mensal(meses, tabela["contagem"], False, "Quantidade de registros")


st.title("Análises")

df_atual = obter_df_atual()
if df_atual is None:
    st.info("Nenhuma planilha importada ainda.")
    st.page_link("views/importar.py", label="Ir para Importar", icon=":material/upload_file:")
    st.stop()

texto_planilha = "tratada" if obter_df_tratado() is not None else "importada"
st.write(f"Planilha: **{obter_nome_arquivo()}** (versão {texto_planilha}).")

# O mapeamento é conferido a cada carregamento: desfazer uma conversão pode invalidá-lo.
mapeamento_atual, avisos = validar_mapeamento(df_atual, obter_mapeamento())
if avisos:
    salvar_mapeamento(mapeamento_atual)
    for aviso in avisos:
        st.warning(aviso)
    _link_tratamento()

_secao_mapeamento(df_atual, mapeamento_atual)
mapeamento_atual = obter_mapeamento()
st.divider()
_secao_indicadores(df_atual, mapeamento_atual)
st.divider()
_secao_ranking(df_atual, mapeamento_atual)
st.divider()
_secao_evolucao(df_atual, mapeamento_atual)

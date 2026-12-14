"""Tela Tratamento: escolher operações, ver a prévia, confirmar e desfazer."""

import pandas as pd
import streamlit as st

from config import (
    CAIXAS,
    FORMATO_DATA_HORA,
    LINHAS_COMPARACAO,
    NOMES_OPERACOES,
    OP_PADRONIZAR_CAIXA,
    OP_PREENCHER_VAZIOS,
    OP_REMOVER_DUPLICATAS,
    OP_REMOVER_LINHAS_VAZIAS,
)
from services.limpeza import (
    ErroTratamento,
    Operacao,
    ResumoImpacto,
    aplicar,
    comparar_antes_depois,
    confirmar_operacao,
    criar_operacao,
    simular,
)
from utils.estado import (
    desfazer_ultima_operacao,
    obter_aviso_banco,
    obter_df_atual,
    obter_df_original,
    obter_df_tratado,
    obter_log,
    obter_nome_arquivo,
    obter_operacoes,
    registrar_processamento,
    salvar_tratamento,
    voltar_ao_original,
)

# Sem st.cache_data nesta tela: a planilha tratada muda a cada confirmação.

DICA_ORDEM = (
    "**Ordem recomendada:** 1) aparar espaços, 2) padronizar maiúsculas e minúsculas, "
    "3) converter número e data e, por último, 4) remover duplicatas. "
    "Limpar espaços e maiúsculas pode revelar duplicatas que antes não apareciam "
    '(ex.: " Ana " e "ana" viram "Ana").'
)


def _confirmar(operacao: Operacao) -> None:
    operacoes = [*obter_operacoes(), confirmar_operacao(operacao)]
    df, log = aplicar(obter_df_original(), operacoes)
    salvar_tratamento(df, operacoes, log)
    registrar_processamento()
    st.toast(f"Aplicado: {operacao.descricao}", icon=":material/check:")


def _desfazer() -> None:
    desfazer_ultima_operacao()
    registrar_processamento()


def _voltar_ao_original() -> None:
    voltar_ao_original()
    registrar_processamento()


def _escolher_colunas(tipo: str, colunas: list[str]) -> list[str]:
    if tipo == OP_REMOVER_LINHAS_VAZIAS:
        st.caption("Remove só as linhas em que todas as células estão vazias.")
        return []
    if tipo == OP_REMOVER_DUPLICATAS:
        return st.multiselect(
            "Comparar só por estas colunas (opcional)",
            colunas,
            placeholder="Linha inteira",
            help="Sem colunas, só conta como duplicata a linha inteira repetida.",
        )
    return st.multiselect("Colunas", colunas, placeholder="Escolha uma ou mais colunas")


def _escolher_parametros(tipo: str) -> dict:
    if tipo == OP_PADRONIZAR_CAIXA:
        caixa = st.radio(
            "Como deixar o texto",
            list(CAIXAS),
            format_func=CAIXAS.get,
            horizontal=True,
            help='No modo "Primeira Letra Maiúscula", da, de, do, das, dos e e ficam minúsculos.',
        )
        return {"caixa": caixa}
    if tipo == OP_PREENCHER_VAZIOS:
        valor = st.text_input(
            "Preencher com",
            help="Em coluna de número, use um número (ex.: 0 ou 1.234,56). "
            "Em coluna de data, use dd/mm/aaaa ou aaaa-mm-dd.",
        )
        return {"valor": valor}
    return {}


def _mostrar_metricas(resumo: ResumoImpacto, tipo: str) -> None:
    if tipo in (OP_REMOVER_DUPLICATAS, OP_REMOVER_LINHAS_VAZIAS):
        st.metric("Linhas que seriam removidas", resumo.linhas_removidas)
        return
    col1, col2, col3 = st.columns(3)
    col1.metric("Células que mudariam", resumo.celulas_alteradas)
    col2.metric("Células que ficariam vazias", resumo.celulas_viram_vazias)
    col3.metric("Valores não reconhecidos", len(resumo.falhas_conversao))


def _nada_muda(resumo: ResumoImpacto) -> bool:
    return resumo.linhas_removidas == 0 and resumo.celulas_alteradas == 0


def _mostrar_previa(df: pd.DataFrame, operacao: Operacao) -> None:
    resumo = simular(df, operacao)
    _mostrar_metricas(resumo, operacao.tipo)
    for aviso in resumo.avisos:
        st.warning(aviso, icon=":material/warning:")
    if not resumo.falhas_conversao.empty:
        st.warning(
            f"{len(resumo.falhas_conversao)} valor(es) não foram reconhecidos e ficariam "
            "vazios. Confira a lista abaixo antes de confirmar.",
            icon=":material/warning:",
        )
        st.dataframe(resumo.falhas_conversao, hide_index=True)
    if _nada_muda(resumo):
        st.success("Nada a mudar com esta escolha.")
        return
    comparacao = comparar_antes_depois(df, operacao)
    st.caption(f"Linhas afetadas (mostrando até {LINHAS_COMPARACAO} de {len(comparacao)}):")
    st.dataframe(comparacao.head(LINHAS_COMPARACAO), hide_index=True)
    st.button(
        "Confirmar e aplicar",
        type="primary",
        icon=":material/check:",
        on_click=_confirmar,
        args=(operacao,),
    )


def _secao_nova_operacao(df: pd.DataFrame) -> None:
    st.subheader("Novo tratamento")
    st.info(DICA_ORDEM, icon=":material/lightbulb:")
    tipo = st.selectbox(
        "O que você quer fazer?", list(NOMES_OPERACOES), format_func=NOMES_OPERACOES.get
    )
    colunas = _escolher_colunas(tipo, [str(coluna) for coluna in df.columns])
    parametros = _escolher_parametros(tipo)
    st.markdown("**Prévia** (nada é alterado até você confirmar)")
    try:
        _mostrar_previa(df, criar_operacao(tipo, colunas, parametros))
    except ErroTratamento as erro:
        st.info(str(erro))


def _secao_log() -> None:
    st.subheader("Tratamentos realizados")
    log = obter_log()
    if not log:
        st.caption("Nenhum tratamento aplicado ainda.")
        return
    for numero, entrada in enumerate(log, start=1):
        detalhes = []
        if entrada["linhas_removidas"]:
            detalhes.append(f"{entrada['linhas_removidas']} linha(s) removida(s)")
        if entrada["celulas_alteradas"]:
            detalhes.append(f"{entrada['celulas_alteradas']} célula(s) alterada(s)")
        if entrada["celulas_viram_vazias"]:
            detalhes.append(f"{entrada['celulas_viram_vazias']} célula(s) ficaram vazias")
        if entrada["falhas_conversao"]:
            detalhes.append(f"{entrada['falhas_conversao']} valor(es) não reconhecido(s)")
        horario = entrada["data_hora"]
        quando = f" (em {horario.strftime(FORMATO_DATA_HORA)})" if horario else ""
        st.markdown(
            f"{numero}. {entrada['descricao']}: {', '.join(detalhes) or 'sem mudanças'}{quando}"
        )
    col1, col2 = st.columns(2)
    col1.button(
        "Desfazer última operação",
        icon=":material/undo:",
        on_click=_desfazer,
    )
    with col2.popover("Voltar ao original", icon=":material/restart_alt:"):
        st.write(
            f"Isso apaga os {len(log)} tratamento(s) aplicados e volta para a planilha "
            "como foi importada."
        )
        st.button("Sim, apagar todos", type="primary", on_click=_voltar_ao_original)


def _secao_antes_depois() -> None:
    original = obter_df_original()
    tratado = obter_df_tratado()
    if tratado is None:
        return
    st.subheader("Antes e depois")
    col1, col2 = st.columns(2)
    col1.metric("Linhas", len(tratado), delta=len(tratado) - len(original))
    vazios_antes = int(original.isna().sum().sum())
    vazios_depois = int(tratado.isna().sum().sum())
    col2.metric(
        "Células vazias",
        vazios_depois,
        delta=vazios_depois - vazios_antes,
        delta_color="inverse",
    )
    aba_original, aba_tratada = st.tabs(["Original", "Tratada"])
    with aba_original:
        st.dataframe(original)
    with aba_tratada:
        st.dataframe(tratado)


st.title("Tratamento")

aviso_banco = obter_aviso_banco()
if aviso_banco:
    st.warning(aviso_banco, icon=":material/warning:")

df_atual = obter_df_atual()
if df_atual is None:
    st.info("Nenhuma planilha importada ainda.")
    st.page_link("views/importar.py", label="Ir para Importar", icon=":material/upload_file:")
    st.stop()

st.write(
    f"Planilha: **{obter_nome_arquivo()}**. Os tratamentos são aplicados numa cópia: "
    "a planilha importada nunca é alterada."
)
_secao_nova_operacao(df_atual)
st.divider()
_secao_log()
_secao_antes_depois()

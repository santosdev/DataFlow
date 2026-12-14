"""Monta os registros do histórico de processamentos (só metadados, sem células).

Pela LGPD, nada aqui copia valores da planilha: só nomes de colunas, contagens e
descrições das operações.
"""

import json
from datetime import datetime

import pandas as pd

from config import (
    FORMATO_DATA_HORA,
    FORMATO_DATA_HORA_BANCO,
    NOMES_OPERACOES,
    NOMES_STATUS,
    OP_PREENCHER_VAZIOS,
    STATUS_EXPORTADO,
    STATUS_IMPORTADO,
    STATUS_TRATADO,
)
from services.diagnostico import ResumoDiagnostico

COLUNAS_EXIBICAO = {
    "nome_arquivo": "Arquivo",
    "data_hora": "Data e hora",
    "qtd_registros": "Registros",
    "qtd_problemas": "Problemas",
    "qtd_corrigidos": "Correções",
    "status": "Status",
}
COLUNAS_INTEIRAS = ("qtd_registros", "qtd_problemas", "qtd_corrigidos")
# Posição antes de cada grupo de 3 dígitos, contando da direita (ex.: 1234567).
_PADRAO_MILHAR = r"\B(?=(?:\d{3})+$)"


def contar_problemas(resumo: ResumoDiagnostico) -> int:
    """Soma os cards do diagnóstico: vazios, duplicatas, espaços, colunas suspeitas e caixa."""
    return (
        resumo.qtd_celulas_vazias
        + resumo.qtd_duplicatas
        + resumo.qtd_celulas_espacos
        + resumo.qtd_colunas_suspeitas
        + resumo.qtd_grupos_caixa
    )


def contar_corrigidos(log: list[dict]) -> int:
    """Soma as linhas removidas e as células alteradas de todos os tratamentos."""
    return sum(entrada["linhas_removidas"] + entrada["celulas_alteradas"] for entrada in log)


def definir_status(tem_tratamento: bool, exportado: bool) -> str:
    """Exportado não volta atrás; senão, tratado se houver tratamento, importado se não."""
    if exportado:
        return STATUS_EXPORTADO
    return STATUS_TRATADO if tem_tratamento else STATUS_IMPORTADO


def _descricao_segura(entrada: dict) -> str:
    """Descrição da operação sem o valor digitado em "Preencher vazios" (pode ser um dado)."""
    if entrada["tipo"] != OP_PREENCHER_VAZIOS:
        return entrada["descricao"]
    descricao = NOMES_OPERACOES[OP_PREENCHER_VAZIOS]
    if entrada["colunas"]:
        descricao += " em " + ", ".join(entrada["colunas"])
    return descricao


def _resumir_operacao(entrada: dict) -> dict:
    data_hora = entrada.get("data_hora")
    return {
        "tipo": entrada["tipo"],
        "descricao": _descricao_segura(entrada),
        "colunas": list(entrada["colunas"]),
        "data_hora": data_hora.strftime(FORMATO_DATA_HORA_BANCO) if data_hora else None,
        "linhas_removidas": int(entrada["linhas_removidas"]),
        "celulas_alteradas": int(entrada["celulas_alteradas"]),
        "celulas_viram_vazias": int(entrada["celulas_viram_vazias"]),
        "falhas_conversao": int(entrada["falhas_conversao"]),
    }


def montar_resumo(
    diagnostico: ResumoDiagnostico,
    df_original: pd.DataFrame,
    df_atual: pd.DataFrame,
    log: list[dict],
    mapeamento: dict,
) -> dict:
    """Resumo do processamento para o campo resumo_json (sem valores de células)."""
    return {
        "linhas_original": len(df_original),
        "colunas_original": df_original.shape[1],
        "linhas_atual": len(df_atual),
        "colunas_atual": df_atual.shape[1],
        "problemas": {
            "celulas_vazias": diagnostico.qtd_celulas_vazias,
            "duplicatas": diagnostico.qtd_duplicatas,
            "celulas_espacos": diagnostico.qtd_celulas_espacos,
            "colunas_suspeitas": diagnostico.qtd_colunas_suspeitas,
            "grupos_caixa": diagnostico.qtd_grupos_caixa,
        },
        "operacoes": [_resumir_operacao(entrada) for entrada in log],
        "mapeamento": dict(mapeamento),
    }


def montar_processamento(
    nome_arquivo: str,
    diagnostico: ResumoDiagnostico,
    df_original: pd.DataFrame,
    df_atual: pd.DataFrame,
    log: list[dict],
    mapeamento: dict,
    exportado: bool,
    data_hora: datetime,
) -> dict:
    """Monta os campos da tabela processamentos, com o resumo já em JSON."""
    resumo = montar_resumo(diagnostico, df_original, df_atual, log, mapeamento)
    return {
        "nome_arquivo": nome_arquivo,
        "data_hora": data_hora.strftime(FORMATO_DATA_HORA_BANCO),
        "qtd_registros": len(df_atual),
        "qtd_problemas": contar_problemas(diagnostico),
        "qtd_corrigidos": contar_corrigidos(log),
        "status": definir_status(bool(log), exportado),
        "resumo_json": json.dumps(resumo, ensure_ascii=False),
    }


def tabela_exibicao(processamentos: pd.DataFrame) -> pd.DataFrame:
    """Prepara a lista do banco para a tela: data dd/mm/aaaa hh:mm, números e status em PT-BR."""
    tabela = processamentos[list(COLUNAS_EXIBICAO)].copy()
    datas = pd.to_datetime(tabela["data_hora"], format=FORMATO_DATA_HORA_BANCO)
    tabela["data_hora"] = datas.dt.strftime(FORMATO_DATA_HORA)
    for coluna in COLUNAS_INTEIRAS:
        # Contagens são inteiros >= 0: basta pôr "." como separador de milhar.
        tabela[coluna] = (
            tabela[coluna].astype("int64").astype(str).str.replace(_PADRAO_MILHAR, ".", regex=True)
        )
    tabela["status"] = tabela["status"].map(NOMES_STATUS).fillna(tabela["status"])
    return tabela.rename(columns=COLUNAS_EXIBICAO).reset_index(drop=True)

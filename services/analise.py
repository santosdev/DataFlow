"""Indicadores a partir do mapeamento de colunas (valor, data e categorias)."""

from dataclasses import dataclass

import pandas as pd

from config import (
    MAP_CATEGORIAS,
    MAP_DATA,
    MAP_DINHEIRO,
    MAP_VALOR,
    RANKING_POR_CONTAGEM,
    RANKING_POR_SOMA,
    ROTULO_OUTROS,
    ROTULO_OUTROS_ALTERNATIVO,
    ROTULO_SEM_CATEGORIA,
    TOP_N_RANKING,
)


class ErroAnalise(Exception):
    """Pedido de análise inválido, com mensagem pronta para mostrar ao usuário."""


@dataclass
class Indicadores:
    """Indicadores da coluna de valor; vazios ficam de fora e são contados."""

    qtd_registros: int
    qtd_com_valor: int
    qtd_sem_valor: int
    total: float | None
    media: float | None
    maior: float | None
    menor: float | None


@dataclass
class Evolucao:
    """Totais por mês (meses sem registro com zero) e quantos registros não têm data."""

    tabela: pd.DataFrame
    qtd_sem_data: int


def mapeamento_vazio() -> dict:
    """Devolve um mapeamento sem nenhuma coluna escolhida."""
    return {MAP_VALOR: None, MAP_DATA: None, MAP_CATEGORIAS: [], MAP_DINHEIRO: False}


def colunas_numericas(df: pd.DataFrame) -> list[str]:
    """Lista as colunas que já são numéricas (sim/não não conta)."""
    return [
        coluna
        for coluna in df.columns
        if pd.api.types.is_numeric_dtype(df[coluna]) and not pd.api.types.is_bool_dtype(df[coluna])
    ]


def colunas_data(df: pd.DataFrame) -> list[str]:
    """Lista as colunas que já são do tipo data."""
    return [coluna for coluna in df.columns if pd.api.types.is_datetime64_any_dtype(df[coluna])]


def validar_mapeamento(df: pd.DataFrame, mapeamento: dict | None) -> tuple[dict, list[str]]:
    """Tira do mapeamento as colunas que sumiram ou mudaram de tipo; devolve os avisos."""
    limpo = {**mapeamento_vazio(), **(mapeamento or {})}
    limpo[MAP_CATEGORIAS] = list(limpo[MAP_CATEGORIAS])
    avisos = []
    regras = (
        (MAP_VALOR, colunas_numericas(df), "número"),
        (MAP_DATA, colunas_data(df), "data"),
    )
    for chave, validas, tipo in regras:
        coluna = limpo[chave]
        if coluna is None or coluna in validas:
            continue
        if coluna not in df.columns:
            avisos.append(f'A coluna "{coluna}" não existe mais na planilha e saiu do mapeamento.')
        else:
            avisos.append(
                f'A coluna "{coluna}" deixou de ser {tipo} (o tratamento que a convertia '
                "pode ter sido desfeito) e saiu do mapeamento. Converta de novo na tela Tratamento."
            )
        limpo[chave] = None
    for coluna in [c for c in limpo[MAP_CATEGORIAS] if c not in df.columns]:
        avisos.append(f'A coluna "{coluna}" não existe mais na planilha e saiu das categorias.')
        limpo[MAP_CATEGORIAS].remove(coluna)
    return limpo, avisos


def _como_float(valor: object) -> float | None:
    return None if pd.isna(valor) else float(valor)


def calcular_indicadores(df: pd.DataFrame, coluna_valor: str) -> Indicadores:
    """Calcula total, média, maior e menor ignorando vazios, que são contados à parte."""
    valores = df[coluna_valor].dropna()
    return Indicadores(
        qtd_registros=len(df),
        qtd_com_valor=len(valores),
        qtd_sem_valor=len(df) - len(valores),
        total=_como_float(valores.sum()) if len(valores) else None,
        media=_como_float(valores.mean()),
        maior=_como_float(valores.max()),
        menor=_como_float(valores.min()),
    )


def _rotulos_categoria(serie: pd.Series) -> pd.Series:
    """Converte a categoria em texto; vazios viram ROTULO_SEM_CATEGORIA."""
    texto = serie.astype("string")
    vazio = serie.isna() | texto.str.strip().eq("")
    return texto.mask(vazio, ROTULO_SEM_CATEGORIA)


def _agrupar_outros(tabela: pd.DataFrame, top_n: int) -> pd.DataFrame:
    """Mantém as top_n primeiras linhas e soma o resto numa linha "Outros"."""
    if len(tabela) <= top_n:
        return tabela
    rotulo = ROTULO_OUTROS
    if tabela["categoria"].eq(ROTULO_OUTROS).any():
        rotulo = ROTULO_OUTROS_ALTERNATIVO
    outros = pd.DataFrame({"categoria": [rotulo], "valor": [tabela["valor"].iloc[top_n:].sum()]})
    return pd.concat([tabela.iloc[:top_n], outros], ignore_index=True)


def ranking_por_categoria(
    df: pd.DataFrame,
    categoria: str,
    coluna_valor: str | None = None,
    por: str = RANKING_POR_SOMA,
    top_n: int = TOP_N_RANKING,
) -> pd.DataFrame:
    """Ranking da categoria por soma do valor ou por contagem, com o resto em "Outros".

    Devolve as colunas "categoria" e "valor", do maior para o menor.
    """
    if por not in (RANKING_POR_SOMA, RANKING_POR_CONTAGEM):
        raise ErroAnalise(f"Tipo de ranking desconhecido: {por}.")
    if por == RANKING_POR_SOMA and coluna_valor is None:
        raise ErroAnalise("Escolha a coluna de valor para ver o ranking por soma.")
    if top_n < 1:
        raise ErroAnalise("O ranking precisa mostrar pelo menos 1 categoria.")
    rotulos = _rotulos_categoria(df[categoria])
    if por == RANKING_POR_SOMA:
        com_valor = df[coluna_valor].notna()
        totais = df.loc[com_valor, coluna_valor].groupby(rotulos[com_valor]).sum()
    else:
        totais = rotulos.value_counts()
    tabela = pd.DataFrame({"categoria": totais.index.astype(object), "valor": totais.to_numpy()})
    tabela = tabela.sort_values(["valor", "categoria"], ascending=[False, True])
    return _agrupar_outros(tabela.reset_index(drop=True), top_n)


def evolucao_mensal(
    df: pd.DataFrame, coluna_data: str, coluna_valor: str | None = None
) -> Evolucao:
    """Contagem (e soma, se houver valor) por mês, do primeiro ao último mês, sem buracos.

    A tabela tem as colunas "mes" (Period mensal), "contagem" e, com valor, "soma".
    """
    datas = df[coluna_data]
    if isinstance(datas.dtype, pd.DatetimeTZDtype):
        datas = datas.dt.tz_localize(None)
    com_data = datas.notna()
    colunas = ["mes", "contagem"] + (["soma"] if coluna_valor else [])
    if not com_data.any():
        return Evolucao(tabela=pd.DataFrame(columns=colunas), qtd_sem_data=len(df))
    meses = datas[com_data].dt.to_period("M")
    indice = pd.period_range(meses.min(), meses.max(), freq="M")
    tabela = pd.DataFrame({"mes": indice})
    tabela["contagem"] = meses.value_counts().reindex(indice, fill_value=0).to_numpy()
    if coluna_valor:
        soma = df.loc[com_data, coluna_valor].groupby(meses).sum(min_count=0)
        tabela["soma"] = soma.reindex(indice, fill_value=0).astype("float64").to_numpy()
    return Evolucao(tabela=tabela, qtd_sem_data=int((~com_data).sum()))

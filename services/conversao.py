"""Reconhecimento e conversão de textos no formato brasileiro (números e datas)."""

import pandas as pd

from config import FORMATOS_DATA, PADRAO_NUMERO_BR, PADRAO_ZEROS_ESQUERDA

# Tipos do pandas.api.types.infer_dtype que podem conter valores str.
INFERENCIAS_COM_TEXTO = ("string", "mixed", "mixed-integer")


def somente_texto(serie: pd.Series) -> pd.Series:
    """Devolve só os valores str da série (colunas de XLSX podem misturar tipos)."""
    if pd.api.types.infer_dtype(serie, skipna=True) not in INFERENCIAS_COM_TEXTO:
        return pd.Series(dtype=str)
    # O acessor .str devolve NA para o que não é str, inclusive em colunas mistas.
    return serie[serie.str.len().notna()].astype(str)


def marcar_numero_br(serie: pd.Series) -> pd.Series:
    """Indica, valor a valor, se o texto tem formato de número brasileiro (não converte)."""
    texto = somente_texto(serie).str.strip()
    marcado = texto.str.fullmatch(PADRAO_NUMERO_BR).astype(bool)
    return marcado.reindex(serie.index, fill_value=False)


def identificar_formato_data(serie: pd.Series) -> pd.Series:
    """Devolve o rótulo do formato de data de cada valor, ou NA se não for data válida."""
    texto = somente_texto(serie).str.strip()
    formatos = pd.Series(pd.NA, index=serie.index, dtype="object")
    for formato, rotulo in FORMATOS_DATA.items():
        valido = pd.to_datetime(texto, format=formato, errors="coerce").notna()
        valido = valido.reindex(serie.index, fill_value=False)
        formatos = formatos.mask(valido & formatos.isna(), rotulo)
    return formatos


def marcar_zeros_esquerda(serie: pd.Series) -> pd.Series:
    """Indica os textos só com dígitos que começam com zero (ex.: "00123")."""
    texto = somente_texto(serie).str.strip()
    marcado = texto.str.fullmatch(PADRAO_ZEROS_ESQUERDA).astype(bool)
    return marcado.reindex(serie.index, fill_value=False)


def _valores_nao_texto(serie: pd.Series) -> pd.Series:
    """Devolve os valores preenchidos da série que não são str."""
    texto = somente_texto(serie)
    return serie.drop(index=texto.index).dropna()


def converter_numero_br(serie: pd.Series) -> pd.Series:
    """Converte números no formato brasileiro em float; o que não reconhece vira vazio."""
    if pd.api.types.is_numeric_dtype(serie) and not pd.api.types.is_bool_dtype(serie):
        return serie.astype("float64")
    resultado = pd.Series(float("nan"), index=serie.index, dtype="float64")
    # Números vindos do Excel já são números; datas e outros objetos viram NaN.
    nativos = pd.to_numeric(_valores_nao_texto(serie), errors="coerce")
    resultado.loc[nativos.index] = nativos
    texto = somente_texto(serie).str.strip()
    texto = texto[marcar_numero_br(serie).reindex(texto.index)]
    negativo = texto.str.contains("-", regex=False)
    limpo = (
        texto.str.replace(r"R\$|-|\s", "", regex=True)
        .str.replace(".", "", regex=False)
        .str.replace(",", ".", regex=False)
    )
    numeros = pd.to_numeric(limpo).astype("float64")
    resultado.loc[numeros.index] = numeros.where(~negativo, -numeros)
    return resultado


def converter_data_br(serie: pd.Series) -> pd.Series:
    """Converte textos nos formatos de FORMATOS_DATA em data; o resto vira vazio."""
    if pd.api.types.is_datetime64_any_dtype(serie):
        return serie.copy()
    resultado = pd.Series(pd.NaT, index=serie.index, dtype="datetime64[ns]")
    # Datas vindas do Excel já são datas; números não são tratados como data.
    outros = _valores_nao_texto(serie)
    outros = outros[pd.to_numeric(outros, errors="coerce").isna()]
    nativas = pd.to_datetime(outros, errors="coerce")
    resultado.loc[nativas.index] = nativas
    texto = somente_texto(serie).str.strip()
    for formato in FORMATOS_DATA:
        datas = pd.to_datetime(texto, format=formato, errors="coerce")
        datas = datas.reindex(serie.index)
        resultado = resultado.combine_first(datas)
    return resultado

"""Diagnóstico da planilha: encontra problemas sem alterar nenhum dado."""

from dataclasses import dataclass

import pandas as pd

from config import (
    COLUNA_LINHA_PLANILHA,
    DESLOCAMENTO_LINHA_PLANILHA,
    FORMATOS_DATA,
    LIMIAR_TIPO,
    MAX_EXEMPLOS,
    PADRAO_ESPACOS_EXTRAS,
    PADRAO_NUMERO_BR,
    TIPO_DATA,
    TIPO_NUMERO,
)

# Tipos do pandas.api.types.infer_dtype que podem conter valores str.
INFERENCIAS_COM_TEXTO = ("string", "mixed", "mixed-integer")


@dataclass
class ResumoDiagnostico:
    """Totais do diagnóstico, usados nos cards da tela."""

    qtd_linhas: int
    qtd_celulas_vazias: int
    qtd_duplicatas: int
    qtd_colunas_suspeitas: int
    qtd_celulas_espacos: int
    qtd_grupos_caixa: int


def _somente_texto(serie: pd.Series) -> pd.Series:
    """Devolve só os valores str da série (colunas de XLSX podem misturar tipos)."""
    if pd.api.types.infer_dtype(serie, skipna=True) not in INFERENCIAS_COM_TEXTO:
        return pd.Series(dtype=str)
    # O acessor .str devolve NA para o que não é str, inclusive em colunas mistas.
    return serie[serie.str.len().notna()].astype(str)


def _juntar_exemplos(valores: pd.Series) -> str:
    """Junta até MAX_EXEMPLOS valores distintos entre aspas, para mostrar espaços."""
    return ", ".join(f'"{valor}"' for valor in valores.unique()[:MAX_EXEMPLOS])


def contar_vazios(df: pd.DataFrame) -> pd.DataFrame:
    """Conta as células vazias de cada coluna, em quantidade e percentual."""
    vazios = df.isna().sum()
    percentual = (vazios / len(df) * 100).round(1) if len(df) else vazios * 0.0
    return pd.DataFrame(
        {
            "Coluna": [str(coluna) for coluna in df.columns],
            "Vazios": vazios.astype(int).tolist(),
            "% vazios": percentual.tolist(),
        }
    )


def contar_duplicatas(df: pd.DataFrame, colunas: list[str] | None = None) -> int:
    """Conta as linhas repetidas, sem contar a 1ª ocorrência; sem colunas, compara a linha toda."""
    return int(df.duplicated(subset=colunas or None, keep="first").sum())


def listar_duplicatas(df: pd.DataFrame, colunas: list[str] | None = None) -> pd.DataFrame:
    """Lista todas as linhas repetidas, agrupadas, com o número da linha no Excel."""
    chave = list(colunas) if colunas else list(df.columns)
    repetidas = df[df.duplicated(subset=chave, keep=False)]
    grupos = repetidas.groupby(chave, sort=False, dropna=False).ngroup() + 1
    resultado = repetidas.assign(Grupo=grupos).sort_values("Grupo", kind="stable")
    resultado.insert(0, COLUNA_LINHA_PLANILHA, resultado.index + DESLOCAMENTO_LINHA_PLANILHA)
    grupo = resultado.pop("Grupo")
    resultado.insert(0, "Grupo", grupo)
    return resultado.reset_index(drop=True)


def marcar_numero_br(serie: pd.Series) -> pd.Series:
    """Indica, valor a valor, se o texto tem formato de número brasileiro (não converte)."""
    texto = _somente_texto(serie).str.strip()
    marcado = texto.str.fullmatch(PADRAO_NUMERO_BR).astype(bool)
    return marcado.reindex(serie.index, fill_value=False)


def identificar_formato_data(serie: pd.Series) -> pd.Series:
    """Devolve o rótulo do formato de data de cada valor, ou NA se não for data válida."""
    texto = _somente_texto(serie).str.strip()
    formatos = pd.Series(pd.NA, index=serie.index, dtype="object")
    for formato, rotulo in FORMATOS_DATA.items():
        valido = pd.to_datetime(texto, format=formato, errors="coerce").notna()
        valido = valido.reindex(serie.index, fill_value=False)
        formatos = formatos.mask(valido & formatos.isna(), rotulo)
    return formatos


def _avaliar_coluna(serie: pd.Series) -> dict | None:
    """Avalia se a coluna de texto parece número ou data; devolve a linha do relatório."""
    texto = _somente_texto(serie)
    if texto.empty:
        return None
    eh_numero = marcar_numero_br(texto)
    formatos = identificar_formato_data(texto)
    eh_data = formatos.notna()
    if eh_data.mean() >= max(LIMIAR_TIPO, eh_numero.mean()):
        tipo, reconhecido = TIPO_DATA, eh_data
    elif eh_numero.mean() >= LIMIAR_TIPO:
        tipo, reconhecido = TIPO_NUMERO, eh_numero
    else:
        return None
    encontrados = formatos.dropna().unique().tolist() if tipo == TIPO_DATA else []
    return {
        "Coluna": str(serie.name),
        "Tipo provável": tipo,
        "Reconhecidos": int(reconhecido.sum()),
        "Não reconhecidos": int((~reconhecido).sum()),
        "Exemplos não reconhecidos": _juntar_exemplos(texto[~reconhecido]),
        "Formatos de data": ", ".join(encontrados),
        "Formatos misturados": len(encontrados) > 1,
    }


def detectar_tipos_suspeitos(df: pd.DataFrame) -> pd.DataFrame:
    """Lista as colunas guardadas como texto que parecem número ou data."""
    linhas = [_avaliar_coluna(df[coluna]) for coluna in df.columns]
    colunas = [
        "Coluna",
        "Tipo provável",
        "Reconhecidos",
        "Não reconhecidos",
        "Exemplos não reconhecidos",
        "Formatos de data",
        "Formatos misturados",
    ]
    return pd.DataFrame([linha for linha in linhas if linha], columns=colunas)


def contar_espacos_extras(df: pd.DataFrame) -> pd.DataFrame:
    """Conta, por coluna, os textos com espaço no início, no fim ou repetido no meio."""
    linhas = []
    for coluna in df.columns:
        texto = _somente_texto(df[coluna])
        com_espaco = texto[texto.str.contains(PADRAO_ESPACOS_EXTRAS, regex=True)]
        if not com_espaco.empty:
            linhas.append(
                {
                    "Coluna": str(coluna),
                    "Células": len(com_espaco),
                    "Exemplos": _juntar_exemplos(com_espaco),
                }
            )
    return pd.DataFrame(linhas, columns=["Coluna", "Células", "Exemplos"])


def _grupos_caixa(serie: pd.Series) -> pd.DataFrame:
    """Agrupa os textos iguais quando se ignora maiúsculas e espaços nas pontas."""
    texto = _somente_texto(serie).str.strip()
    texto = texto[texto != ""]
    tabela = pd.DataFrame({"chave": texto.str.casefold(), "valor": texto})
    agrupado = tabela.groupby("chave", sort=False)["valor"]
    resumo = pd.DataFrame({"grafias": agrupado.nunique(), "ocorrencias": agrupado.size()})
    resumo = resumo[resumo["grafias"] > 1]
    variantes = (
        tabela[tabela["chave"].isin(resumo.index)]
        .drop_duplicates()
        .groupby("chave", sort=False)["valor"]
        .agg(" / ".join)
    )
    return pd.DataFrame(
        {
            "Coluna": str(serie.name),
            "Grafias": variantes,
            "Ocorrências": resumo["ocorrencias"].reindex(variantes.index).astype(int),
        }
    )


def detectar_variacao_caixa(df: pd.DataFrame) -> pd.DataFrame:
    """Lista os grupos de textos que só mudam em maiúsculas e minúsculas."""
    partes = [_grupos_caixa(df[coluna]) for coluna in df.columns]
    colunas = ["Coluna", "Grafias", "Ocorrências"]
    partes = [parte for parte in partes if not parte.empty]
    if not partes:
        return pd.DataFrame(columns=colunas)
    return pd.concat(partes, ignore_index=True)[colunas]


def diagnosticar(df: pd.DataFrame) -> ResumoDiagnostico:
    """Calcula os totais do diagnóstico da planilha."""
    return ResumoDiagnostico(
        qtd_linhas=len(df),
        qtd_celulas_vazias=int(df.isna().sum().sum()),
        qtd_duplicatas=contar_duplicatas(df),
        qtd_colunas_suspeitas=len(detectar_tipos_suspeitos(df)),
        qtd_celulas_espacos=int(contar_espacos_extras(df)["Células"].sum()),
        qtd_grupos_caixa=len(detectar_variacao_caixa(df)),
    )

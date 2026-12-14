"""Leitura de planilhas CSV e XLSX, com detecção de encoding e separador."""

import csv
import io
import logging
import zipfile
from pathlib import Path

import pandas as pd
from openpyxl import load_workbook
from openpyxl.utils.exceptions import InvalidFileException

from config import (
    ENCODINGS_CSV,
    EXTENSOES_PERMITIDAS,
    SEPARADOR_PADRAO,
    SEPARADORES_CSV,
    TIPO_DATA,
    TIPO_NUMERO,
    TIPO_TEXTO,
    TIPO_VAZIA,
)
from services.conversao import identificar_formato_data

logger = logging.getLogger(__name__)

ERROS_XLSX = (zipfile.BadZipFile, InvalidFileException, KeyError, ValueError, OSError)
LINHAS_AMOSTRA_SNIFFER = 20


class ErroLeitura(Exception):
    """Erro ao ler um arquivo, com mensagem pronta para mostrar ao usuário."""


def validar_extensao(nome_arquivo: str) -> str:
    """Devolve a extensão do arquivo em minúsculas, se for aceita."""
    extensao = Path(nome_arquivo).suffix.lower()
    if extensao not in EXTENSOES_PERMITIDAS:
        aceitos = ", ".join(EXTENSOES_PERMITIDAS)
        raise ErroLeitura(f"Formato não aceito. Envie um arquivo {aceitos}.")
    return extensao


def decodificar_texto(conteudo: bytes) -> tuple[str, str]:
    """Converte os bytes de um CSV em texto, tentando os encodings em ordem."""
    if b"\x00" in conteudo:
        raise ErroLeitura("O arquivo não parece ser um CSV válido")
    for encoding in ENCODINGS_CSV:
        try:
            return conteudo.decode(encoding), encoding
        except UnicodeDecodeError:
            logger.debug("Encoding %s falhou, tentando o próximo", encoding)
    raise ErroLeitura("Não foi possível reconhecer a codificação do arquivo.")


def detectar_separador(texto: str) -> str:
    """Detecta o separador pelo cabeçalho; o Sniffer só desempata."""
    linhas = [linha for linha in texto.splitlines() if linha.strip()]
    if not linhas:
        return SEPARADOR_PADRAO
    contagens = {sep: linhas[0].count(sep) for sep in SEPARADORES_CSV}
    maior = max(contagens.values())
    vencedores = [sep for sep, qtd in contagens.items() if qtd == maior]
    if len(vencedores) == 1:
        return vencedores[0]
    amostra = "\n".join(linhas[:LINHAS_AMOSTRA_SNIFFER])
    try:
        return csv.Sniffer().sniff(amostra, delimiters="".join(SEPARADORES_CSV)).delimiter
    except csv.Error:
        return SEPARADOR_PADRAO


def ler_csv(conteudo: bytes) -> pd.DataFrame:
    """Lê um CSV mantendo todas as células como texto, sem conversões."""
    texto, encoding = decodificar_texto(conteudo)
    separador = detectar_separador(texto)
    logger.info("CSV lido com encoding %s e separador %r", encoding, separador)
    try:
        df = pd.read_csv(
            io.StringIO(texto),
            sep=separador,
            dtype=str,
            keep_default_na=False,
            na_values=[""],
        )
    except pd.errors.EmptyDataError as erro:
        raise ErroLeitura("O arquivo está vazio.") from erro
    except pd.errors.ParserError as erro:
        raise ErroLeitura(
            "Não foi possível ler o CSV: as linhas não seguem o mesmo formato."
        ) from erro
    if df.empty:
        raise ErroLeitura("O arquivo não tem nenhuma linha de dados.")
    return df


def listar_abas(conteudo: bytes) -> list[str]:
    """Lista os nomes das abas de um arquivo XLSX."""
    try:
        livro = load_workbook(io.BytesIO(conteudo), read_only=True, data_only=True)
    except ERROS_XLSX as erro:
        raise ErroLeitura("O arquivo não parece ser um Excel (.xlsx) válido.") from erro
    abas = list(livro.sheetnames)
    livro.close()
    return abas


def ler_xlsx(conteudo: bytes, aba: str | int = 0) -> pd.DataFrame:
    """Lê uma aba de um XLSX como dados, mantendo os tipos do Excel."""
    try:
        df = pd.read_excel(
            io.BytesIO(conteudo),
            sheet_name=aba,
            engine="openpyxl",
            keep_default_na=False,
            na_values=[""],
        )
    except ERROS_XLSX as erro:
        raise ErroLeitura("O arquivo não parece ser um Excel (.xlsx) válido.") from erro
    if df.empty:
        raise ErroLeitura("A aba escolhida não tem nenhuma linha de dados.")
    return df


def ler_arquivo(nome_arquivo: str, conteudo: bytes, aba: str | None = None) -> pd.DataFrame:
    """Valida a extensão e lê o arquivo como CSV ou XLSX."""
    extensao = validar_extensao(nome_arquivo)
    if extensao == ".csv":
        return ler_csv(conteudo)
    return ler_xlsx(conteudo, aba if aba is not None else 0)


def inferir_tipo(serie: pd.Series) -> str:
    """Indica o tipo provável da coluna, testando conversões numa cópia."""
    valores = serie.dropna()
    if valores.empty:
        return TIPO_VAZIA
    if pd.api.types.is_numeric_dtype(valores):
        return TIPO_NUMERO
    if pd.api.types.is_datetime64_any_dtype(valores):
        return TIPO_DATA
    texto = valores.astype(str).str.strip()
    if pd.to_numeric(texto, errors="coerce").notna().all():
        return TIPO_NUMERO
    if identificar_formato_data(texto).notna().all():
        return TIPO_DATA
    return TIPO_TEXTO


def descrever_colunas(df: pd.DataFrame) -> pd.DataFrame:
    """Monta a tabela com nome, tipo detectado e quantidade de vazios por coluna."""
    return pd.DataFrame(
        {
            "Coluna": [str(coluna) for coluna in df.columns],
            "Tipo detectado": [inferir_tipo(df[coluna]) for coluna in df.columns],
            "Vazios": [int(df[coluna].isna().sum()) for coluna in df.columns],
        }
    )

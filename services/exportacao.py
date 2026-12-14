"""Exportação da planilha para Excel (abas Dados, Resumo e Tratamentos) e CSV.

Tudo é gerado em memória e devolvido como bytes; nada é gravado em disco.
"""

import re
from datetime import date, datetime
from io import BytesIO
from pathlib import PurePath

import pandas as pd
from openpyxl.cell.cell import IllegalCharacterError
from openpyxl.styles import Font
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.worksheet import Worksheet

from config import (
    ABA_DADOS,
    ABA_RESUMO,
    ABA_TRATAMENTOS,
    DECIMAL_CSV,
    ENCODING_EXPORTACAO,
    FORMATO_DATA_CSV,
    FORMATO_DATA_EXCEL,
    FORMATO_DATA_HORA_EXCEL,
    FORMATO_INTEIRO_EXCEL,
    FORMATO_MOEDA_EXCEL,
    FORMATO_NUMERO_EXCEL,
    LARGURA_MAX_COLUNA,
    LARGURA_MIN_COLUNA,
    LIMITE_LINHAS_EXCEL,
    LINHAS_AMOSTRA_LARGURA,
    MAP_DINHEIRO,
    MAP_VALOR,
    NOME_PADRAO_EXPORTACAO,
    PADRAO_CARACTERES_INVALIDOS,
    PADRAO_SINAL_SEGURO_CSV,
    PREFIXO_PROTECAO_CSV,
    PREFIXOS_FORMULA_CSV,
    PREFIXOS_FORMULA_EXCEL,
    PREFIXOS_SINAL_CSV,
    SEPARADOR_PADRAO,
    SUFIXO_TRATADO,
    TEXTO_SEM_TRATAMENTO,
)
from services.analise import calcular_indicadores, validar_mapeamento
from services.conversao import somente_texto
from services.formatacao import formatar_inteiro_br

# Larguras fixas para datas, que o Excel mostra como dd/mm/aaaa (hh:mm).
_LARGURA_DATA = 12
_LARGURA_DATA_HORA = 17


class ErroExportacao(Exception):
    """Exportação impossível, com mensagem pronta para mostrar ao usuário."""


# Preparação dos dados


def _sem_fuso(df: pd.DataFrame) -> pd.DataFrame:
    """Copia a planilha com índice 0..n-1 e datas sem fuso (o Excel não aceita fuso)."""
    copia = df.reset_index(drop=True)
    for posicao in range(copia.shape[1]):
        serie = copia.iloc[:, posicao]
        if isinstance(serie.dtype, pd.DatetimeTZDtype):
            copia.isetitem(posicao, serie.dt.tz_localize(None))
    return copia


def _textos_perigosos_excel(serie: pd.Series) -> pd.Index:
    """Índices dos textos que o Excel leria como fórmula."""
    texto = somente_texto(serie)
    return texto.index[texto.str.startswith(PREFIXOS_FORMULA_EXCEL)]


def _textos_perigosos_csv(serie: pd.Series) -> pd.Index:
    """Índices dos textos que precisam de apóstrofo no CSV.

    "+" e "-" só contam quando o texto não é só número, dinheiro ou telefone.
    """
    texto = somente_texto(serie)
    sempre = texto.str.startswith(PREFIXOS_FORMULA_CSV)
    com_sinal = texto.str.startswith(PREFIXOS_SINAL_CSV)
    seguro = texto.str.fullmatch(PADRAO_SINAL_SEGURO_CSV).astype(bool)
    return texto.index[sempre | (com_sinal & ~seguro)]


# Formatação das abas


def _formato_coluna(serie: pd.Series, eh_dinheiro: bool) -> str | None:
    """Formato de número do Excel para a coluna, ou None se for texto."""
    if pd.api.types.is_bool_dtype(serie):
        return None
    if pd.api.types.is_datetime64_any_dtype(serie):
        return FORMATO_DATA_EXCEL
    if not pd.api.types.is_numeric_dtype(serie):
        return None
    if eh_dinheiro:
        return FORMATO_MOEDA_EXCEL
    return FORMATO_INTEIRO_EXCEL if pd.api.types.is_integer_dtype(serie) else FORMATO_NUMERO_EXCEL


def _forcar_texto(ws: Worksheet, linhas: pd.Index, coluna: int) -> None:
    """Grava como texto as células indicadas (linha 0 dos dados = linha 2 da aba)."""
    for linha in linhas:
        ws.cell(row=int(linha) + 2, column=coluna).data_type = "s"


def _formatar_dados(ws: Worksheet, df: pd.DataFrame, mapeamento: dict) -> None:
    """Aplica formatos de número, moeda e data e protege textos com cara de fórmula."""
    coluna_dinheiro = mapeamento[MAP_VALOR] if mapeamento[MAP_DINHEIRO] else None
    for posicao, nome in enumerate(df.columns):
        serie = df.iloc[:, posicao]
        coluna = posicao + 1
        if isinstance(nome, str) and nome.startswith(PREFIXOS_FORMULA_EXCEL):
            ws.cell(row=1, column=coluna).data_type = "s"
        _forcar_texto(ws, _textos_perigosos_excel(serie), coluna)
        formato = _formato_coluna(serie, nome == coluna_dinheiro)
        if formato is None:
            continue
        for (celula,) in ws.iter_rows(min_row=2, min_col=coluna, max_col=coluna):
            celula.number_format = formato


def _proteger_aba(ws: Worksheet) -> None:
    """Grava como texto qualquer célula da aba com cara de fórmula (abas pequenas)."""
    for linha in ws.iter_rows():
        for celula in linha:
            if isinstance(celula.value, str) and celula.value.startswith(PREFIXOS_FORMULA_EXCEL):
                celula.data_type = "s"


def _largura(valor: object) -> int:
    if isinstance(valor, datetime):
        return _LARGURA_DATA_HORA if (valor.hour, valor.minute) != (0, 0) else _LARGURA_DATA
    if isinstance(valor, date):
        return _LARGURA_DATA
    return 0 if valor is None else len(str(valor))


def _estilizar(ws: Worksheet) -> None:
    """Cabeçalho em negrito, primeira linha congelada e largura das colunas ajustada."""
    for celula in ws[1]:
        celula.font = Font(bold=True)
    ws.freeze_panes = "A2"
    larguras: dict[int, int] = {}
    for linha in ws.iter_rows(max_row=LINHAS_AMOSTRA_LARGURA + 1):
        for celula in linha:
            larguras[celula.column] = max(larguras.get(celula.column, 0), _largura(celula.value))
    for coluna, largura in larguras.items():
        ajustada = min(max(largura + 2, LARGURA_MIN_COLUNA), LARGURA_MAX_COLUNA)
        ws.column_dimensions[get_column_letter(coluna)].width = ajustada


# Aba Resumo


def _linhas_resumo(df: pd.DataFrame, mapeamento: dict, tratado: bool) -> list[tuple]:
    """Linhas (indicador, valor, formato) da aba Resumo."""
    linhas = [
        ("Planilha exportada", "Tratada" if tratado else "Original", None),
        ("Linhas", len(df), FORMATO_INTEIRO_EXCEL),
        ("Colunas", df.shape[1], FORMATO_INTEIRO_EXCEL),
        ("Células vazias", int(df.isna().sum().sum()), FORMATO_INTEIRO_EXCEL),
    ]
    coluna_valor = mapeamento[MAP_VALOR]
    if coluna_valor is None:
        return linhas
    indicadores = calcular_indicadores(df, coluna_valor)
    formato = FORMATO_MOEDA_EXCEL if mapeamento[MAP_DINHEIRO] else FORMATO_NUMERO_EXCEL
    linhas += [
        ("Coluna de valor", str(coluna_valor), None),
        ("Registros com valor", indicadores.qtd_com_valor, FORMATO_INTEIRO_EXCEL),
        ("Registros sem valor", indicadores.qtd_sem_valor, FORMATO_INTEIRO_EXCEL),
    ]
    for rotulo, valor in (
        ("Total", indicadores.total),
        ("Média", indicadores.media),
        ("Maior valor", indicadores.maior),
        ("Menor valor", indicadores.menor),
    ):
        linhas.append((rotulo, "sem dados", None) if valor is None else (rotulo, valor, formato))
    return linhas


def _escrever_resumo(ws: Worksheet, linhas: list[tuple]) -> None:
    ws.append(["Indicador", "Valor"])
    for indicador, valor, formato in linhas:
        ws.append([indicador, valor])
        if formato:
            ws.cell(row=ws.max_row, column=2).number_format = formato


# Aba Tratamentos

_CABECALHO_TRATAMENTOS = (
    "Nº",
    "Data e hora",
    "Tratamento",
    "Colunas",
    "Linhas removidas",
    "Células alteradas",
    "Células que ficaram vazias",
    "Falhas de conversão",
)
_CHAVES_CONTAGEM = (
    "linhas_removidas",
    "celulas_alteradas",
    "celulas_viram_vazias",
    "falhas_conversao",
)


def _escrever_tratamentos(ws: Worksheet, log: list[dict]) -> None:
    if not log:
        ws.append([TEXTO_SEM_TRATAMENTO])
        return
    ws.append(list(_CABECALHO_TRATAMENTOS))
    for numero, entrada in enumerate(log, start=1):
        contagens = [entrada.get(chave, 0) for chave in _CHAVES_CONTAGEM]
        colunas = ", ".join(str(coluna) for coluna in entrada.get("colunas", []))
        ws.append([numero, entrada.get("data_hora"), entrada["descricao"], colunas, *contagens])
        linha = ws.max_row
        ws.cell(row=linha, column=2).number_format = FORMATO_DATA_HORA_EXCEL
        for coluna in (1, 5, 6, 7, 8):
            ws.cell(row=linha, column=coluna).number_format = FORMATO_INTEIRO_EXCEL


# Funções públicas


def gerar_excel(
    df: pd.DataFrame,
    mapeamento: dict | None,
    log: list[dict],
    tratado: bool,
    limite_linhas: int = LIMITE_LINHAS_EXCEL,
) -> bytes:
    """Gera o .xlsx com as abas Dados, Resumo e Tratamentos e devolve os bytes."""
    if len(df) > limite_linhas:
        raise ErroExportacao(
            f"A planilha tem {formatar_inteiro_br(len(df))} linhas, mais do que cabe numa aba "
            f"do Excel ({formatar_inteiro_br(limite_linhas)}). Baixe em CSV."
        )
    try:
        return _montar_excel(df, mapeamento, log, tratado)
    except IllegalCharacterError as erro:
        raise ErroExportacao(
            "A planilha tem caracteres invisíveis (de controle) que o Excel não aceita. "
            "Baixe em CSV ou limpe esses textos."
        ) from erro


def _montar_excel(
    df: pd.DataFrame, mapeamento: dict | None, log: list[dict], tratado: bool
) -> bytes:
    mapeamento_valido, _ = validar_mapeamento(df, mapeamento)
    dados = _sem_fuso(df)
    buffer = BytesIO()
    with pd.ExcelWriter(buffer, engine="openpyxl") as escritor:
        dados.to_excel(escritor, sheet_name=ABA_DADOS, index=False)
        livro = escritor.book
        aba_dados = livro[ABA_DADOS]
        _formatar_dados(aba_dados, dados, mapeamento_valido)
        aba_resumo = livro.create_sheet(ABA_RESUMO)
        _escrever_resumo(aba_resumo, _linhas_resumo(dados, mapeamento_valido, tratado))
        aba_tratamentos = livro.create_sheet(ABA_TRATAMENTOS)
        _escrever_tratamentos(aba_tratamentos, log)
        for aba in (aba_resumo, aba_tratamentos):
            _proteger_aba(aba)
        for aba in (aba_dados, aba_resumo, aba_tratamentos):
            _estilizar(aba)
    return buffer.getvalue()


def proteger_csv(df: pd.DataFrame) -> pd.DataFrame:
    """Copia a planilha pondo apóstrofo nos textos que o Excel leria como fórmula."""
    copia = df.reset_index(drop=True)
    for posicao in range(copia.shape[1]):
        serie = copia.iloc[:, posicao]
        alvos = _textos_perigosos_csv(serie)
        if alvos.empty:
            continue
        nova = serie.astype(object)
        nova.loc[alvos] = PREFIXO_PROTECAO_CSV + nova.loc[alvos].astype(str)
        copia.isetitem(posicao, nova)
    return copia


def gerar_csv(df: pd.DataFrame) -> bytes:
    """Gera o CSV para o Excel em PT-BR (";", decimal ",", datas dd/mm/aaaa, utf-8-sig)."""
    texto = proteger_csv(df).to_csv(
        sep=SEPARADOR_PADRAO,
        decimal=DECIMAL_CSV,
        date_format=FORMATO_DATA_CSV,
        index=False,
    )
    return texto.encode(ENCODING_EXPORTACAO)


def nome_arquivo_exportacao(
    nome_original: str | None, tratado: bool, extensao: str, data: date
) -> str:
    """Monta o nome do download, ex.: "vendas_tratado_2026-12-14.xlsx"."""
    base = PurePath(nome_original or "").stem
    base = re.sub(PADRAO_CARACTERES_INVALIDOS, "_", base).strip(" .")
    base = base or NOME_PADRAO_EXPORTACAO
    sufixo = SUFIXO_TRATADO if tratado else ""
    return f"{base}{sufixo}_{data.isoformat()}.{extensao.lstrip('.')}"

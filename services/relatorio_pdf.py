"""Relatório em PDF do processamento: resumo, problemas, tratamentos e indicadores.

Gerado em memória com ReportLab e devolvido como bytes. É um relatório, não uma
cópia da planilha: dos dados só entra uma amostra pequena.

Todo texto vindo do usuário passa por _texto_pdf antes de entrar num Paragraph,
porque o ReportLab interpreta tags (ex.: "<b>") dentro dele.
"""

from collections.abc import Callable
from datetime import datetime
from io import BytesIO
from xml.sax.saxutils import escape

import numpy as np
import pandas as pd
from reportlab.graphics.charts.barcharts import HorizontalBarChart
from reportlab.graphics.charts.linecharts import HorizontalLineChart
from reportlab.graphics.shapes import Drawing
from reportlab.graphics.widgets.markers import makeMarker
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.pdfgen.canvas import Canvas
from reportlab.platypus import Flowable, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
from reportlab.platypus.doctemplate import LayoutError

from config import (
    COR_CABECALHO_TABELA_PDF,
    COR_DESTAQUE_PDF,
    COR_GRADE_PDF,
    ENCODING_FONTE_PDF,
    FONTE_PDF,
    FONTE_PDF_NEGRITO,
    FORMATO_DATA_CSV,
    FORMATO_DATA_HORA,
    LINHAS_AMOSTRA_PDF,
    MAP_CATEGORIAS,
    MAP_DATA,
    MAP_DINHEIRO,
    MAP_VALOR,
    MARGEM_PDF_CM,
    MAX_CARACTERES_CELULA_PDF,
    MAX_CARACTERES_ROTULO_GRAFICO,
    MAX_COLUNAS_AMOSTRA_PDF,
    MAX_MESES_PDF,
    NOME_APP,
    RANKING_POR_CONTAGEM,
    RANKING_POR_SOMA,
    TEXTO_MES_UNICO,
    TEXTO_SEM_NOME_ARQUIVO,
    TEXTO_SEM_TRATAMENTO,
    TOP_N_RANKING,
)
from services.analise import (
    calcular_indicadores,
    evolucao_mensal,
    ranking_por_categoria,
    validar_mapeamento,
)
from services.diagnostico import ResumoDiagnostico
from services.exportacao import ErroExportacao
from services.formatacao import (
    formatar_inteiro_br,
    formatar_mes_br,
    formatar_numero_br,
    formatar_valor,
)
from services.historico import contar_problemas

_LARGURA_UTIL = A4[0] - 2 * MARGEM_PDF_CM * cm
_RETICENCIAS = "..."

Formatador = Callable[[float], str]

_ESTILOS = getSampleStyleSheet()
_TITULO = ParagraphStyle(
    "titulo",
    parent=_ESTILOS["Title"],
    fontName=FONTE_PDF_NEGRITO,
    textColor=colors.HexColor(COR_DESTAQUE_PDF),
    alignment=0,
    spaceAfter=2,
)
_SECAO = ParagraphStyle(
    "secao",
    parent=_ESTILOS["Heading2"],
    fontName=FONTE_PDF_NEGRITO,
    textColor=colors.HexColor(COR_DESTAQUE_PDF),
    spaceBefore=12,
    spaceAfter=6,
)
_SUBSECAO = ParagraphStyle(
    "subsecao", parent=_ESTILOS["Heading4"], fontName=FONTE_PDF_NEGRITO, spaceBefore=8
)
_NORMAL = ParagraphStyle("normal", parent=_ESTILOS["Normal"], fontName=FONTE_PDF, fontSize=9.5)
_NOTA = ParagraphStyle("nota", parent=_NORMAL, fontSize=8, textColor=colors.HexColor("#555555"))
_CELULA = ParagraphStyle("celula", parent=_NORMAL, fontSize=8, leading=10)
_CELULA_CABECALHO = ParagraphStyle("celula_cabecalho", parent=_CELULA, fontName=FONTE_PDF_NEGRITO)


# Textos


def _compativel_fonte(valor: object) -> str:
    """Converte em texto e troca por "?" o que a fonte do PDF não consegue desenhar."""
    texto = str(valor)
    return texto.encode(ENCODING_FONTE_PDF, errors="replace").decode(ENCODING_FONTE_PDF)


def _texto_pdf(valor: object) -> str:
    """Texto seguro para Paragraph: escapa < > & e troca o que a fonte não tem. Sem corte."""
    return escape(_compativel_fonte(valor))


def _cortar(texto: str, limite: int) -> str:
    if len(texto) <= limite:
        return texto
    return texto[: limite - len(_RETICENCIAS)] + _RETICENCIAS


def _numero(valor: float | int | None, dinheiro: bool = False) -> str:
    return "sem dados" if valor is None else formatar_valor(valor, dinheiro)


# Blocos de layout


def _tabela(cabecalho: list[str], linhas: list[list[str]], larguras: list[float]) -> Table:
    """Tabela com quebra de linha nas células e cabeçalho repetido a cada página.

    Os textos já chegam seguros (passados por _texto_pdf).
    """
    dados = [[Paragraph(texto, _CELULA_CABECALHO) for texto in cabecalho]]
    dados += [[Paragraph(texto, _CELULA) for texto in linha] for linha in linhas]
    tabela = Table(dados, colWidths=larguras, repeatRows=1, hAlign="LEFT")
    tabela.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor(COR_CABECALHO_TABELA_PDF)),
                ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor(COR_GRADE_PDF)),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("TOPPADDING", (0, 0), (-1, -1), 3),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
            ]
        )
    )
    return tabela


def _larguras(proporcoes: list[float]) -> list[float]:
    total = sum(proporcoes)
    return [_LARGURA_UTIL * parte / total for parte in proporcoes]


def _nota(texto: str) -> Paragraph:
    return Paragraph(texto, _NOTA)


# Cabeçalho


def _cabecalho(
    df: pd.DataFrame, nome_arquivo: str | None, tratado: bool, data_hora: datetime
) -> list[Flowable]:
    linhas = [
        ["Arquivo", _texto_pdf(nome_arquivo or TEXTO_SEM_NOME_ARQUIVO)],
        ["Gerado em", data_hora.strftime(FORMATO_DATA_HORA)],
        ["Planilha exportada", "Tratada" if tratado else "Original"],
        ["Linhas", formatar_inteiro_br(len(df))],
        ["Colunas", formatar_inteiro_br(df.shape[1])],
    ]
    return [
        Paragraph(NOME_APP, _TITULO),
        Paragraph("Relatório de processamento da planilha", _NORMAL),
        Spacer(1, 8),
        _tabela(["Informação", "Detalhe"], linhas, _larguras([1, 3])),
    ]


# Problemas encontrados

_ROTULOS_PROBLEMAS = (
    ("Células vazias", "qtd_celulas_vazias"),
    ("Linhas duplicadas", "qtd_duplicatas"),
    ("Células com espaços extras", "qtd_celulas_espacos"),
    ("Colunas de texto que parecem número ou data", "qtd_colunas_suspeitas"),
    ("Variações de maiúsculas e minúsculas", "qtd_grupos_caixa"),
)


def _secao_problemas(antes: ResumoDiagnostico, depois: ResumoDiagnostico | None) -> list[Flowable]:
    cabecalho = ["Problema", "Na planilha importada"]
    if depois is not None:
        cabecalho.append("Depois dos tratamentos")
    linhas = []
    for rotulo, campo in _ROTULOS_PROBLEMAS:
        linha = [rotulo, formatar_inteiro_br(getattr(antes, campo))]
        if depois is not None:
            linha.append(formatar_inteiro_br(getattr(depois, campo)))
        linhas.append(linha)
    total = ["<b>Total</b>", f"<b>{formatar_inteiro_br(contar_problemas(antes))}</b>"]
    if depois is not None:
        total.append(f"<b>{formatar_inteiro_br(contar_problemas(depois))}</b>")
    linhas.append(total)
    proporcoes = [3, 1.3, 1.3] if depois is not None else [3, 1.3]
    return [
        Paragraph("Problemas encontrados", _SECAO),
        _tabela(cabecalho, linhas, _larguras(proporcoes)),
    ]


# Tratamentos realizados

_CABECALHO_TRATAMENTOS = [
    "Nº",
    "Data e hora",
    "Tratamento",
    "Linhas removidas",
    "Células alteradas",
    "Falhas de conversão",
]


def _linha_tratamento(numero: int, entrada: dict) -> list[str]:
    data_hora = entrada.get("data_hora")
    return [
        str(numero),
        data_hora.strftime(FORMATO_DATA_HORA) if data_hora else "",
        _texto_pdf(entrada["descricao"]),
        formatar_inteiro_br(entrada.get("linhas_removidas", 0)),
        formatar_inteiro_br(entrada.get("celulas_alteradas", 0)),
        formatar_inteiro_br(entrada.get("falhas_conversao", 0)),
    ]


def _secao_tratamentos(log: list[dict]) -> list[Flowable]:
    titulo = Paragraph("Tratamentos realizados", _SECAO)
    if not log:
        return [titulo, Paragraph(TEXTO_SEM_TRATAMENTO + ".", _NORMAL)]
    linhas = [_linha_tratamento(numero, entrada) for numero, entrada in enumerate(log, start=1)]
    larguras = _larguras([0.7, 2.1, 5.0, 1.5, 1.5, 1.5])
    return [titulo, _tabela(_CABECALHO_TRATAMENTOS, linhas, larguras)]


# Gráficos (nativos do ReportLab, sem dependência extra)


def _ajustar_eixo(eixo: object, valores: list[float], formatar: Formatador) -> None:
    """Eixo de valores começando em zero (ou no menor negativo) e rótulos em pt-BR."""
    menor = min([0.0, *valores])
    maior = max([0.0, *valores])
    eixo.valueMin = menor
    eixo.valueMax = maior if maior > menor else menor + 1
    eixo.labelTextFormat = formatar
    eixo.labels.fontName = FONTE_PDF
    eixo.labels.fontSize = 7


def _grafico_barras(rotulos: list[str], valores: list[float], formatar: Formatador) -> Drawing:
    """Barras horizontais com a maior categoria no topo."""
    altura_barras = 18 * len(rotulos)
    desenho = Drawing(_LARGURA_UTIL, altura_barras + 30)
    grafico = HorizontalBarChart()
    grafico.x, grafico.y = 150, 20
    grafico.width, grafico.height = _LARGURA_UTIL - 170, altura_barras
    # O ReportLab desenha a primeira categoria embaixo: inverte para o ranking ler de cima.
    grafico.data = [list(reversed(valores))]
    grafico.categoryAxis.categoryNames = [
        _cortar(_compativel_fonte(rotulo), MAX_CARACTERES_ROTULO_GRAFICO)
        for rotulo in reversed(rotulos)
    ]
    grafico.categoryAxis.labels.fontName = FONTE_PDF
    grafico.categoryAxis.labels.fontSize = 7.5
    grafico.bars[0].fillColor = colors.HexColor(COR_DESTAQUE_PDF)
    _ajustar_eixo(grafico.valueAxis, valores, formatar)
    desenho.add(grafico)
    return desenho


def _grafico_linha(rotulos: list[str], valores: list[float], formatar: Formatador) -> Drawing:
    """Linha com marcadores, um ponto por mês."""
    desenho = Drawing(_LARGURA_UTIL, 190)
    grafico = HorizontalLineChart()
    grafico.x, grafico.y = 60, 45
    grafico.width, grafico.height = _LARGURA_UTIL - 80, 130
    grafico.data = [valores]
    grafico.categoryAxis.categoryNames = rotulos
    grafico.categoryAxis.labels.fontName = FONTE_PDF
    grafico.categoryAxis.labels.fontSize = 7
    grafico.categoryAxis.labels.angle = 45
    grafico.categoryAxis.labels.boxAnchor = "ne"
    grafico.lines[0].strokeColor = colors.HexColor(COR_DESTAQUE_PDF)
    grafico.lines[0].strokeWidth = 1.5
    grafico.lines[0].symbol = makeMarker("Circle")
    _ajustar_eixo(grafico.valueAxis, valores, formatar)
    desenho.add(grafico)
    return desenho


# Indicadores


def _formatador(dinheiro: bool) -> Formatador:
    return lambda valor: formatar_valor(valor, dinheiro)


def _bloco_indicadores(df: pd.DataFrame, coluna_valor: str, dinheiro: bool) -> list[Flowable]:
    ind = calcular_indicadores(df, coluna_valor)
    linhas = [
        ["Registros", formatar_inteiro_br(ind.qtd_registros)],
        ["Registros com valor", formatar_inteiro_br(ind.qtd_com_valor)],
        ["Registros sem valor", formatar_inteiro_br(ind.qtd_sem_valor)],
        ["Total", _numero(ind.total, dinheiro)],
        ["Média", _numero(ind.media, dinheiro)],
        ["Maior valor", _numero(ind.maior, dinheiro)],
        ["Menor valor", _numero(ind.menor, dinheiro)],
    ]
    return [
        Paragraph(f"Coluna de valor: {_texto_pdf(coluna_valor)}", _SUBSECAO),
        _tabela(["Indicador", "Valor"], linhas, _larguras([2, 2])),
    ]


def _bloco_ranking(
    df: pd.DataFrame, categoria: str, coluna_valor: str | None, dinheiro: bool
) -> list[Flowable]:
    por = RANKING_POR_SOMA if coluna_valor is not None else RANKING_POR_CONTAGEM
    tabela = ranking_por_categoria(df, categoria, coluna_valor, por=por)
    titulo = Paragraph(f"Ranking por {_texto_pdf(categoria)}", _SUBSECAO)
    if tabela.empty:
        return [titulo, _nota("Não há dados para montar este ranking.")]
    eh_soma = por == RANKING_POR_SOMA
    formatar = _formatador(dinheiro) if eh_soma else formatar_inteiro_br
    medida = f"Soma de {coluna_valor}" if eh_soma else "Quantidade de registros"
    rotulos = [str(rotulo) for rotulo in tabela["categoria"]]
    valores = [float(valor) for valor in tabela["valor"]]
    linhas = [[_texto_pdf(r), formatar(v)] for r, v in zip(rotulos, valores, strict=True)]
    blocos = [
        titulo,
        _tabela([_texto_pdf(categoria), _texto_pdf(medida)], linhas, _larguras([3, 2])),
        Spacer(1, 6),
        _grafico_barras(rotulos, valores, formatar),
    ]
    if len(tabela) > TOP_N_RANKING:
        blocos.append(
            _nota(
                f"As {TOP_N_RANKING} primeiras aparecem separadas; as demais estão somadas na "
                f'última linha ("{_texto_pdf(rotulos[-1])}").'
            )
        )
    return blocos


def _linhas_evolucao(tabela: pd.DataFrame, dinheiro: bool) -> list[list[str]]:
    linhas = []
    for registro in tabela.itertuples(index=False):
        linha = [formatar_mes_br(registro.mes), formatar_inteiro_br(registro.contagem)]
        if "soma" in tabela.columns:
            linha.append(formatar_valor(registro.soma, dinheiro))
        linhas.append(linha)
    return linhas


def _bloco_evolucao(
    df: pd.DataFrame, coluna_data: str, coluna_valor: str | None, dinheiro: bool
) -> list[Flowable]:
    evolucao = evolucao_mensal(df, coluna_data, coluna_valor)
    titulo = Paragraph(f"Evolução por mês ({_texto_pdf(coluna_data)})", _SUBSECAO)
    if evolucao.tabela.empty:
        return [titulo, _nota("Nenhum registro tem data preenchida.")]
    tabela = evolucao.tabela.tail(MAX_MESES_PDF)
    cabecalho = ["Mês", "Registros"]
    if coluna_valor:
        cabecalho.append(_texto_pdf(f"Soma de {coluna_valor}"))
    serie, formatar = (
        ("soma", _formatador(dinheiro)) if coluna_valor else ("contagem", formatar_inteiro_br)
    )
    meses = [formatar_mes_br(mes) for mes in tabela["mes"]]
    blocos = [
        titulo,
        _tabela(cabecalho, _linhas_evolucao(tabela, dinheiro), _larguras([1] * len(cabecalho))),
        Spacer(1, 6),
    ]
    # Com um mês só não há evolução para desenhar: fica a tabela e a mesma frase da tela.
    if len(meses) == 1:
        blocos.append(_nota(TEXTO_MES_UNICO.format(mes=meses[0])))
    else:
        valores = [float(valor) for valor in tabela[serie]]
        blocos.append(_grafico_linha(meses, valores, formatar))
    if len(evolucao.tabela) > MAX_MESES_PDF:
        blocos.append(
            _nota(f"Mostrando os últimos {MAX_MESES_PDF} meses de {len(evolucao.tabela)}.")
        )
    if evolucao.qtd_sem_data:
        blocos.append(
            _nota(
                f"{formatar_inteiro_br(evolucao.qtd_sem_data)} registro(s) sem data "
                "ficaram fora desta tabela."
            )
        )
    return blocos


def _secao_indicadores(df: pd.DataFrame, mapeamento: dict | None) -> list[Flowable]:
    blocos: list[Flowable] = [Paragraph("Indicadores", _SECAO)]
    valido, avisos = validar_mapeamento(df, mapeamento)
    blocos += [_nota(_texto_pdf(aviso)) for aviso in avisos]
    valor, data, categorias = valido[MAP_VALOR], valido[MAP_DATA], valido[MAP_CATEGORIAS]
    if valor is None and data is None and not categorias:
        blocos.append(
            Paragraph(
                "Nenhuma coluna foi mapeada. Para ver indicadores, ranking e evolução "
                "por mês, mapeie as colunas na tela Análises.",
                _NORMAL,
            )
        )
        return blocos
    dinheiro = bool(valido[MAP_DINHEIRO])
    if valor is not None:
        blocos += _bloco_indicadores(df, valor, dinheiro)
    for categoria in categorias:
        blocos += _bloco_ranking(df, categoria, valor, dinheiro)
    if data is not None:
        blocos += _bloco_evolucao(df, data, valor, dinheiro)
    return blocos


# Amostra dos dados


def _formatar_coluna_amostra(serie: pd.Series, dinheiro: bool) -> pd.Series:
    """Texto de exibição da coluna; colunas mistas (XLSX) são tratadas valor a valor."""
    vazio = serie.isna()
    if pd.api.types.is_datetime64_any_dtype(serie):
        texto = serie.dt.strftime(FORMATO_DATA_CSV)
    elif pd.api.types.is_bool_dtype(serie):
        texto = serie.map({True: "Sim", False: "Não"})
    elif pd.api.types.is_integer_dtype(serie):
        texto = serie.map(formatar_inteiro_br, na_action="ignore")
    elif pd.api.types.is_numeric_dtype(serie):
        texto = serie.map(lambda v: formatar_valor(v, dinheiro), na_action="ignore")
    else:
        texto = serie.map(_formatar_valor_misto, na_action="ignore")
    return texto.astype(object).where(~vazio, "")


def _formatar_valor_misto(valor: object) -> str:
    if isinstance(valor, datetime):
        return valor.strftime(FORMATO_DATA_CSV)
    if isinstance(valor, bool):
        return "Sim" if valor else "Não"
    if isinstance(valor, int | np.integer):
        return formatar_inteiro_br(valor)
    if isinstance(valor, float | np.floating):
        return formatar_numero_br(valor)
    return str(valor)


def _secao_amostra(df: pd.DataFrame, mapeamento: dict | None) -> list[Flowable]:
    titulo = Paragraph("Amostra dos dados", _SECAO)
    if df.empty or df.shape[1] == 0:
        return [titulo, Paragraph("A planilha não tem linhas para mostrar.", _NORMAL)]
    valido, _ = validar_mapeamento(df, mapeamento)
    coluna_dinheiro = valido[MAP_VALOR] if valido[MAP_DINHEIRO] else None
    amostra = df.iloc[:LINHAS_AMOSTRA_PDF, :MAX_COLUNAS_AMOSTRA_PDF]
    colunas = []
    for posicao, nome in enumerate(amostra.columns):
        texto = _formatar_coluna_amostra(amostra.iloc[:, posicao], nome == coluna_dinheiro)
        colunas.append([_texto_pdf(_cortar(t, MAX_CARACTERES_CELULA_PDF)) for t in texto])
    linhas = [list(linha) for linha in zip(*colunas, strict=True)]
    cabecalho = [_texto_pdf(nome) for nome in amostra.columns]
    aviso = (
        f"Mostrando {formatar_inteiro_br(len(amostra))} de {formatar_inteiro_br(len(df))} "
        f"linhas e {amostra.shape[1]} de {df.shape[1]} colunas. Textos longos aparecem "
        f"cortados em {MAX_CARACTERES_CELULA_PDF} caracteres. A planilha completa está "
        "no Excel e no CSV."
    )
    return [
        titulo,
        _nota(aviso),
        Spacer(1, 4),
        _tabela(cabecalho, linhas, _larguras([1] * amostra.shape[1])),
    ]


# Rodapé "Página X de Y"


class _CanvasNumerado(Canvas):
    """Guarda as páginas até o fim para saber o total antes de escrever o rodapé."""

    def __init__(self, *args: object, **kwargs: object) -> None:
        super().__init__(*args, **kwargs)
        self._paginas: list[dict] = []

    def showPage(self) -> None:  # noqa: N802 (nome exigido pelo ReportLab)
        self._paginas.append(dict(self.__dict__))
        self._startPage()

    def save(self) -> None:
        total = len(self._paginas)
        for estado in self._paginas:
            self.__dict__.update(estado)
            self._desenhar_rodape(total)
            super().showPage()
        super().save()

    def _desenhar_rodape(self, total: int) -> None:
        self.setFont(FONTE_PDF, 8)
        self.setFillColor(colors.HexColor("#555555"))
        altura = MARGEM_PDF_CM * cm / 2
        self.drawString(MARGEM_PDF_CM * cm, altura, NOME_APP)
        self.drawRightString(
            A4[0] - MARGEM_PDF_CM * cm, altura, f"Página {self._pageNumber} de {total}"
        )


# Função pública


def gerar_pdf(
    df_atual: pd.DataFrame,
    nome_arquivo: str | None,
    diagnostico_antes: ResumoDiagnostico,
    diagnostico_depois: ResumoDiagnostico | None,
    mapeamento: dict | None,
    log: list[dict],
    tratado: bool,
    data_hora: datetime,
) -> bytes:
    """Gera o relatório em PDF (A4) e devolve os bytes. Não altera a planilha recebida."""
    buffer = BytesIO()
    margem = MARGEM_PDF_CM * cm
    documento = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        leftMargin=margem,
        rightMargin=margem,
        topMargin=margem,
        bottomMargin=margem,
        title=f"{NOME_APP}: {nome_arquivo or TEXTO_SEM_NOME_ARQUIVO}",
        author=NOME_APP,
    )
    conteudo = [
        *_cabecalho(df_atual, nome_arquivo, tratado, data_hora),
        *_secao_problemas(diagnostico_antes, diagnostico_depois if tratado else None),
        *_secao_tratamentos(log),
        *_secao_indicadores(df_atual, mapeamento),
        *_secao_amostra(df_atual, mapeamento),
    ]
    try:
        documento.build(conteudo, canvasmaker=_CanvasNumerado)
    except LayoutError as erro:
        raise ErroExportacao(
            "Não foi possível montar o PDF: algum conteúdo não coube na página. "
            "Baixe o Excel ou o CSV."
        ) from erro
    return buffer.getvalue()

"""Testes de services/relatorio_pdf.py (leem o texto do PDF gerado com pypdf)."""

from datetime import datetime
from io import BytesIO

import pandas as pd
import pytest
from pypdf import PdfReader

from config import (
    LINHAS_AMOSTRA_PDF,
    MAP_CATEGORIAS,
    MAP_DATA,
    MAP_DINHEIRO,
    MAP_VALOR,
    MAX_CARACTERES_CELULA_PDF,
    MAX_COLUNAS_AMOSTRA_PDF,
    MAX_MESES_PDF,
    TEXTO_MES_UNICO,
    TEXTO_SEM_TRATAMENTO,
)
from services import relatorio_pdf
from services.analise import mapeamento_vazio
from services.diagnostico import diagnosticar
from services.relatorio_pdf import gerar_pdf

DATA_HORA = datetime(2026, 12, 14, 17, 50)


@pytest.fixture
def df_vendas() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "Cliente": ["João", "Maria", "João"],
            "Valor": [3500.0, 150.5, None],
            "Data": pd.to_datetime(["2026-12-10", "2026-12-11", None]),
        }
    )


@pytest.fixture
def mapeamento_vendas() -> dict:
    return {MAP_VALOR: "Valor", MAP_DATA: "Data", MAP_CATEGORIAS: ["Cliente"], MAP_DINHEIRO: True}


def _log(descricao: str = "Remover linhas duplicadas (linha inteira)") -> list[dict]:
    return [
        {
            "tipo": "remover_duplicatas",
            "descricao": descricao,
            "colunas": [],
            "data_hora": datetime(2026, 12, 14, 17, 45),
            "linhas_removidas": 1234,
            "celulas_alteradas": 0,
            "celulas_viram_vazias": 0,
            "falhas_conversao": 0,
        }
    ]


def _gerar(
    df: pd.DataFrame,
    mapeamento: dict | None = None,
    log: list[dict] | None = None,
    nome: str | None = "vendas.csv",
) -> bytes:
    log = log or []
    tratado = bool(log)
    depois = diagnosticar(df) if tratado else None
    return gerar_pdf(df, nome, diagnosticar(df), depois, mapeamento, log, tratado, DATA_HORA)


def _paginas(pdf: bytes) -> list[str]:
    return [pagina.extract_text() for pagina in PdfReader(BytesIO(pdf)).pages]


def _texto(pdf: bytes) -> str:
    """Texto de todas as páginas com os espaços e quebras de linha normalizados."""
    return " ".join(" ".join(_paginas(pdf)).split())


# Estrutura


def test_gera_pdf_valido_com_rodape_de_paginas(df_vendas, mapeamento_vendas):
    pdf = _gerar(df_vendas, mapeamento_vendas, _log())
    assert pdf.startswith(b"%PDF")
    paginas = _paginas(pdf)
    total = len(paginas)
    for numero, texto in enumerate(paginas, start=1):
        assert f"Página {numero} de {total}" in texto


def test_cabecalho_tem_app_arquivo_data_versao_e_tamanho(df_vendas):
    texto = _texto(_gerar(df_vendas, nome="relatório_dezembro.csv"))
    assert "DataFlow" in texto
    assert "relatório_dezembro.csv" in texto
    assert "14/12/2026 17:50" in texto
    assert "Planilha exportada Original" in texto
    assert "Linhas 3" in texto
    assert "Colunas 3" in texto


def test_planilha_tratada_mostra_antes_e_depois(df_vendas):
    texto = _texto(_gerar(df_vendas, log=_log()))
    assert "Planilha exportada Tratada" in texto
    assert "Depois dos tratamentos" in texto


def test_sem_nome_de_arquivo_nao_quebra(df_vendas):
    assert "(sem nome)" in _texto(_gerar(df_vendas, nome=None))


# Problemas e tratamentos


def test_problemas_por_tipo_com_total():
    df = pd.DataFrame({"Nome": ["Ana", "Ana", None, " Bia"], "Cidade": ["SP", "SP", "RJ", "RJ"]})
    texto = _texto(_gerar(df))
    assert "Células vazias 1" in texto
    assert "Linhas duplicadas 1" in texto
    assert "Células com espaços extras 1" in texto
    assert "Total" in texto


def test_sem_tratamento_e_sem_mapeamento(df_vendas):
    texto = _texto(_gerar(df_vendas, mapeamento=None))
    assert TEXTO_SEM_TRATAMENTO in texto
    assert "mapeie as colunas na tela Análises" in texto
    assert "Depois dos tratamentos" not in texto


def test_tratamentos_com_numero_pt_br(df_vendas):
    texto = _texto(_gerar(df_vendas, log=_log()))
    assert "Remover linhas duplicadas (linha inteira)" in texto
    assert "14/12/2026 17:45" in texto
    assert "1.234" in texto


def test_descricao_longa_de_tratamento_aparece_inteira(df_vendas):
    descricao = (
        "Preencher células vazias em Cliente, Valor e Data com o texto "
        '"Não informado pelo vendedor responsável"'
    )
    assert len(descricao) > 70
    texto = _texto(_gerar(df_vendas, log=_log(descricao)))
    assert descricao in texto


# Indicadores


def test_indicadores_em_reais_pt_br(df_vendas, mapeamento_vendas):
    texto = _texto(_gerar(df_vendas, mapeamento_vendas))
    assert "Total R$ 3.650,50" in texto
    assert "Média R$ 1.825,25" in texto
    assert "Maior valor R$ 3.500,00" in texto
    assert "Registros sem valor 1" in texto


def test_indicadores_sem_dinheiro_saem_como_numero(df_vendas, mapeamento_vendas):
    texto = _texto(_gerar(df_vendas, {**mapeamento_vendas, MAP_DINHEIRO: False}))
    assert "Total 3.650,50" in texto
    assert "R$" not in texto


def test_ranking_e_evolucao_mensal(df_vendas, mapeamento_vendas):
    texto = _texto(_gerar(df_vendas, mapeamento_vendas))
    assert "Ranking por Cliente" in texto
    assert "João R$ 3.500,00" in texto
    assert "Evolução por mês (Data)" in texto
    assert "dez/2026 2 R$ 3.650,50" in texto
    assert "1 registro(s) sem data" in texto


def test_ranking_por_contagem_sem_coluna_de_valor(df_vendas):
    mapeamento = {**mapeamento_vazio(), MAP_CATEGORIAS: ["Cliente"]}
    texto = _texto(_gerar(df_vendas, mapeamento))
    assert "Quantidade de registros" in texto
    assert "João 2" in texto


def test_ranking_com_valores_zerados_e_negativos():
    df = pd.DataFrame({"Loja": ["A", "B", "C"], "Saldo": [0.0, 0.0, -1200.0]})
    mapeamento = {**mapeamento_vazio(), MAP_VALOR: "Saldo", MAP_CATEGORIAS: ["Loja"]}
    texto = _texto(_gerar(df, mapeamento))
    assert "-1.200,00" in texto


@pytest.fixture
def chamadas_grafico_linha(monkeypatch) -> list:
    """Espiona o gráfico de linha: registra os meses de cada chamada."""
    chamadas = []
    original = relatorio_pdf._grafico_linha

    def espiao(rotulos, valores, formatar):
        chamadas.append(list(rotulos))
        return original(rotulos, valores, formatar)

    monkeypatch.setattr(relatorio_pdf, "_grafico_linha", espiao)
    return chamadas


def test_evolucao_com_um_mes_so_tem_tabela_e_frase_sem_grafico(
    df_vendas, mapeamento_vendas, chamadas_grafico_linha
):
    texto = _texto(_gerar(df_vendas, mapeamento_vendas))
    assert chamadas_grafico_linha == []
    assert "dez/2026 2 R$ 3.650,50" in texto
    assert " ".join(TEXTO_MES_UNICO.format(mes="dez/2026").split()) in texto


def test_evolucao_com_varios_meses_desenha_o_grafico(chamadas_grafico_linha):
    df = pd.DataFrame({"Data": pd.to_datetime(["2026-10-05", "2026-12-10"])})
    texto = _texto(_gerar(df, {**mapeamento_vazio(), MAP_DATA: "Data"}))
    assert chamadas_grafico_linha == [["out/2026", "nov/2026", "dez/2026"]]
    assert "Todos os registros são de" not in texto


def test_evolucao_mostra_so_os_ultimos_meses():
    datas = pd.date_range("2024-01-01", periods=MAX_MESES_PDF + 6, freq="MS")
    df = pd.DataFrame({"Data": datas})
    texto = _texto(_gerar(df, {**mapeamento_vazio(), MAP_DATA: "Data"}))
    assert f"Mostrando os últimos {MAX_MESES_PDF} meses de {MAX_MESES_PDF + 6}" in texto
    assert "jan/2024" not in texto
    assert "jun/2026" in texto


def test_mapeamento_com_coluna_que_sumiu_nao_quebra(df_vendas):
    mapeamento = {**mapeamento_vazio(), MAP_VALOR: "Inexistente"}
    texto = _texto(_gerar(df_vendas, mapeamento))
    assert 'A coluna "Inexistente" não existe mais' in texto


# Segurança: textos do usuário não viram markup


def test_tags_em_textos_do_usuario_aparecem_literais():
    coluna = "<b>&teste</b>"
    df = pd.DataFrame({coluna: ["<i>Ana</i>", "Bia & Cia"], "Valor": [10.0, 20.0]})
    mapeamento = {**mapeamento_vazio(), MAP_VALOR: "Valor", MAP_CATEGORIAS: [coluna]}
    log = _log(f"Aparar espaços extras em {coluna}")
    texto = _texto(_gerar(df, mapeamento, log, nome="<font size=40>x</font>.csv"))
    assert "<b>&teste</b>" in texto
    assert "Ranking por <b>&teste</b>" in texto
    assert "Aparar espaços extras em <b>&teste</b>" in texto
    assert "<i>Ana</i>" in texto
    assert "Bia & Cia" in texto
    assert "<font size=40>x</font>.csv" in texto


def test_coluna_com_tag_nao_vira_negrito():
    coluna = "<b>&teste</b>"
    log = _log(f"Aparar espaços extras em {coluna}")
    pdf = _gerar(pd.DataFrame({coluna: ["a"]}), log=log)
    fontes = {}

    def visitante(texto, cm, tm, fonte, tamanho):
        if "Aparar" in texto and fonte:
            fontes[texto.strip()] = fonte.get("/BaseFont")

    for pagina in PdfReader(BytesIO(pdf)).pages:
        pagina.extract_text(visitor_text=visitante)
    # A célula da descrição usa fonte normal: se a tag fosse interpretada, o trecho
    # sairia em Helvetica-Bold e sem o "<b>" escrito.
    assert fontes == {f"Aparar espaços extras em {coluna}": "/Helvetica"}


def test_caracteres_fora_da_fonte_viram_interrogacao():
    df = pd.DataFrame({"Produto": ["Café ☕", "Chá 🍵"]})
    texto = _texto(_gerar(df))
    assert "Café ?" in texto
    assert "Chá ?" in texto


# Amostra dos dados


def test_amostra_respeita_limites_e_avisa():
    qtd_linhas = LINHAS_AMOSTRA_PDF + 10
    qtd_colunas = MAX_COLUNAS_AMOSTRA_PDF + 2
    df = pd.DataFrame(
        {f"Col{c}": [f"v{linha}c{c}" for linha in range(qtd_linhas)] for c in range(qtd_colunas)}
    )
    texto = _texto(_gerar(df))
    assert (
        f"Mostrando {LINHAS_AMOSTRA_PDF} de {qtd_linhas} linhas e "
        f"{MAX_COLUNAS_AMOSTRA_PDF} de {qtd_colunas} colunas"
    ) in texto
    assert f"v{LINHAS_AMOSTRA_PDF - 1}c0" in texto
    assert f"v{LINHAS_AMOSTRA_PDF}c0" not in texto
    assert f"Col{qtd_colunas - 1}" not in texto


def test_celula_longa_da_amostra_sai_cortada():
    longo = "palavra " * 20
    texto = _texto(_gerar(pd.DataFrame({"Obs": [longo]})))
    cortado = " ".join(longo[: MAX_CARACTERES_CELULA_PDF - 3].split()) + "..."
    assert cortado in texto
    assert " ".join(longo.split()) not in texto


def test_amostra_formata_coluna_mista_do_xlsx():
    mista = pd.Series([1500, "texto", datetime(2026, 12, 10), 2.5, None], dtype=object)
    df = pd.DataFrame({"Mista": mista, "Ok": ["a", "b", "c", "d", "e"]})
    texto = _texto(_gerar(df))
    for esperado in ("1.500", "texto", "10/12/2026", "2,50"):
        assert esperado in texto


def test_amostra_usa_reais_na_coluna_de_dinheiro(df_vendas, mapeamento_vendas):
    texto = _texto(_gerar(df_vendas, mapeamento_vendas))
    assert "João R$ 3.500,00 10/12/2026" in texto


def test_planilha_sem_linhas_gera_pdf(df_vendas, mapeamento_vendas):
    texto = _texto(_gerar(df_vendas.iloc[:0], mapeamento_vendas))
    assert "A planilha não tem linhas para mostrar." in texto
    assert "Linhas 0" in texto


def test_nao_altera_a_planilha_recebida(df_vendas, mapeamento_vendas):
    copia = df_vendas.copy()
    _gerar(df_vendas, mapeamento_vendas, _log())
    pd.testing.assert_frame_equal(df_vendas, copia)

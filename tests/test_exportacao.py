"""Testes de services/exportacao.py (reabrem os arquivos gerados)."""

from datetime import date, datetime
from io import BytesIO, StringIO

import pandas as pd
import pytest
from openpyxl import load_workbook

from config import (
    ABA_DADOS,
    ABA_RESUMO,
    ABA_TRATAMENTOS,
    FORMATO_DATA_EXCEL,
    FORMATO_DATA_HORA_EXCEL,
    FORMATO_INTEIRO_EXCEL,
    FORMATO_MOEDA_EXCEL,
    FORMATO_NUMERO_EXCEL,
    MAP_DINHEIRO,
    MAP_VALOR,
    TEXTO_SEM_TRATAMENTO,
)
from services.analise import mapeamento_vazio
from services.exportacao import (
    ErroExportacao,
    gerar_csv,
    gerar_excel,
    nome_arquivo_exportacao,
    proteger_csv,
)


@pytest.fixture
def df_vendas() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "Cliente": ["João", "=1+1", "Ana"],
            "Quantidade": [1, 2, 3],
            "Valor": [3500.0, 150.5, None],
            "Data": pd.to_datetime(["2026-12-10", "2026-12-11", None]),
        },
        index=[5, 7, 9],
    )


@pytest.fixture
def mapeamento_dinheiro() -> dict:
    return {**mapeamento_vazio(), MAP_VALOR: "Valor", MAP_DINHEIRO: True}


@pytest.fixture
def log_um() -> list[dict]:
    return [
        {
            "tipo": "aparar_espacos",
            "colunas": ["Cliente"],
            "parametros": {},
            "descricao": "Aparar espaços extras em Cliente",
            "data_hora": datetime(2026, 12, 14, 17, 50),
            "linhas_removidas": 0,
            "celulas_alteradas": 2,
            "celulas_viram_vazias": 0,
            "falhas_conversao": 0,
        }
    ]


def _abrir(conteudo: bytes):
    return load_workbook(BytesIO(conteudo))


def _coluna_valores(ws, coluna: int) -> list:
    return [linha[0] for linha in ws.iter_rows(min_col=coluna, max_col=coluna, values_only=True)]


def _resumo(ws) -> dict:
    return {linha[0]: linha[1] for linha in ws.iter_rows(min_row=2, values_only=True)}


# Excel


def test_excel_tem_as_tres_abas(df_vendas):
    livro = _abrir(gerar_excel(df_vendas, None, [], tratado=False))
    assert livro.sheetnames == [ABA_DADOS, ABA_RESUMO, ABA_TRATAMENTOS]


def test_excel_numeros_sao_numeros_com_formato(df_vendas):
    ws = _abrir(gerar_excel(df_vendas, None, [], tratado=False))[ABA_DADOS]
    assert ws["B2"].data_type == "n"
    assert ws["B2"].value == 1
    assert ws["B2"].number_format == FORMATO_INTEIRO_EXCEL
    assert ws["C2"].data_type == "n"
    assert ws["C2"].value == 3500.0
    assert ws["C2"].number_format == FORMATO_NUMERO_EXCEL


def test_excel_coluna_dinheiro_usa_formato_moeda(df_vendas, mapeamento_dinheiro):
    ws = _abrir(gerar_excel(df_vendas, mapeamento_dinheiro, [], tratado=False))[ABA_DADOS]
    assert ws["C3"].number_format == FORMATO_MOEDA_EXCEL
    assert ws["B2"].number_format == FORMATO_INTEIRO_EXCEL


def test_excel_datas_sao_datas(df_vendas):
    ws = _abrir(gerar_excel(df_vendas, None, [], tratado=False))[ABA_DADOS]
    assert ws["D2"].is_date
    assert ws["D2"].value == datetime(2026, 12, 10)
    assert ws["D2"].number_format == FORMATO_DATA_EXCEL
    assert ws["D4"].value is None


def test_excel_data_com_fuso_nao_quebra():
    df = pd.DataFrame({"Data": pd.to_datetime(["2026-12-10 10:00"]).tz_localize("UTC")})
    ws = _abrir(gerar_excel(df, None, [], tratado=False))[ABA_DADOS]
    assert ws["A2"].value == datetime(2026, 12, 10, 10, 0)


def test_excel_texto_com_cara_de_formula_vira_texto():
    textos = ["=1+1", "+5", "-2", "@SOMA(A1)", '=HYPERLINK("x")']
    df = pd.DataFrame({"Texto": textos, "Misto": [10, "=2*3", 2.5, None, "ok"]})
    ws = _abrir(gerar_excel(df, None, [], tratado=False))[ABA_DADOS]
    for linha, texto in enumerate(textos, start=2):
        celula = ws.cell(row=linha, column=1)
        assert celula.data_type == "s"
        assert celula.value == texto
    assert ws["B3"].data_type == "s"
    assert ws["B3"].value == "=2*3"
    assert ws["B2"].data_type == "n"
    assert ws["B4"].value == 2.5


def test_excel_cabecalho_com_cara_de_formula_vira_texto():
    df = pd.DataFrame({"=cmd": [1]})
    ws = _abrir(gerar_excel(df, None, [], tratado=False))[ABA_DADOS]
    assert ws["A1"].data_type == "s"
    assert ws["A1"].value == "=cmd"


def test_excel_estilo_cabecalho_congelado_e_largura(df_vendas):
    livro = _abrir(gerar_excel(df_vendas, None, [], tratado=False))
    for nome in (ABA_DADOS, ABA_RESUMO, ABA_TRATAMENTOS):
        ws = livro[nome]
        assert ws["A1"].font.bold
        assert ws.freeze_panes == "A2"
    assert livro[ABA_DADOS].column_dimensions["A"].width >= len("Cliente")


def test_excel_resumo_sem_mapeamento_tem_so_linhas_colunas_e_vazios(df_vendas):
    ws = _abrir(gerar_excel(df_vendas, None, [], tratado=False))[ABA_RESUMO]
    resumo = _resumo(ws)
    assert resumo == {
        "Planilha exportada": "Original",
        "Linhas": 3,
        "Colunas": 4,
        "Células vazias": 2,
    }


def test_excel_resumo_com_mapeamento_tem_indicadores(df_vendas, mapeamento_dinheiro):
    ws = _abrir(gerar_excel(df_vendas, mapeamento_dinheiro, [], tratado=True))[ABA_RESUMO]
    resumo = _resumo(ws)
    assert resumo["Planilha exportada"] == "Tratada"
    assert resumo["Total"] == pytest.approx(3650.5)
    assert resumo["Média"] == pytest.approx(1825.25)
    assert resumo["Maior valor"] == 3500.0
    assert resumo["Menor valor"] == 150.5
    assert resumo["Registros sem valor"] == 1
    linha_total = next(linha for linha in ws.iter_rows(min_row=2) if linha[0].value == "Total")
    assert linha_total[1].number_format == FORMATO_MOEDA_EXCEL


def test_excel_resumo_ignora_mapeamento_invalido(df_vendas):
    mapeamento = {**mapeamento_vazio(), MAP_VALOR: "Cliente"}
    resumo = _resumo(_abrir(gerar_excel(df_vendas, mapeamento, [], tratado=False))[ABA_RESUMO])
    assert "Total" not in resumo


def test_excel_sem_tratamentos(df_vendas):
    ws = _abrir(gerar_excel(df_vendas, None, [], tratado=False))[ABA_TRATAMENTOS]
    assert ws["A1"].value == TEXTO_SEM_TRATAMENTO
    assert ws.max_row == 1


def test_excel_tratamentos_com_data_hora(df_vendas, log_um):
    ws = _abrir(gerar_excel(df_vendas, None, log_um, tratado=True))[ABA_TRATAMENTOS]
    assert ws["A1"].value == "Nº"
    assert ws["B2"].is_date
    assert ws["B2"].value == datetime(2026, 12, 14, 17, 50)
    assert ws["B2"].number_format == FORMATO_DATA_HORA_EXCEL
    assert ws["C2"].value == "Aparar espaços extras em Cliente"
    assert ws["D2"].value == "Cliente"
    assert ws["F2"].value == 2


def test_excel_tratamento_com_coluna_formula_vira_texto(df_vendas, log_um):
    log_um[0]["descricao"] = "=cmd|' /C calc'!A0"
    ws = _abrir(gerar_excel(df_vendas, None, log_um, tratado=True))[ABA_TRATAMENTOS]
    assert ws["C2"].data_type == "s"


def test_excel_acima_do_limite_sugere_csv(df_vendas):
    with pytest.raises(ErroExportacao, match="CSV"):
        gerar_excel(df_vendas, None, [], tratado=False, limite_linhas=2)


def test_excel_no_limite_funciona(df_vendas):
    assert gerar_excel(df_vendas, None, [], tratado=False, limite_linhas=3)


def test_excel_caractere_de_controle_vira_erro_amigavel():
    df = pd.DataFrame({"Texto": ["abc\x01"]})
    with pytest.raises(ErroExportacao, match="CSV"):
        gerar_excel(df, None, [], tratado=False)


def test_excel_nao_altera_o_dataframe(df_vendas):
    copia = df_vendas.copy()
    gerar_excel(df_vendas, None, [], tratado=False)
    pd.testing.assert_frame_equal(df_vendas, copia)


# CSV


def _reler_csv(conteudo: bytes) -> pd.DataFrame:
    return pd.read_csv(
        StringIO(conteudo.decode("utf-8-sig")), sep=";", decimal=",", dtype={"Cliente": str}
    )


def test_csv_formato_brasileiro(df_vendas):
    conteudo = gerar_csv(df_vendas)
    assert conteudo.startswith(b"\xef\xbb\xbf")
    texto = conteudo.decode("utf-8-sig")
    assert texto.splitlines()[0] == "Cliente;Quantidade;Valor;Data"
    assert "João;1;3500,0;10/12/2026" in texto
    assert "150,5" in texto


def test_csv_relido_mantem_valores_e_acentos(df_vendas):
    df = _reler_csv(gerar_csv(df_vendas))
    assert list(df.columns) == ["Cliente", "Quantidade", "Valor", "Data"]
    assert df["Cliente"].tolist() == ["João", "'=1+1", "Ana"]
    assert df["Quantidade"].tolist() == [1, 2, 3]
    assert df["Valor"].iloc[:2].tolist() == [3500.0, 150.5]
    assert pd.isna(df["Valor"].iloc[2])
    assert df["Data"].iloc[:2].tolist() == ["10/12/2026", "11/12/2026"]


@pytest.mark.parametrize(
    "texto",
    ["=1+1", "@SOMA(A1)", "\tcmd", "\rcmd", "\ncmd", "-2+3+cmd|' /C calc'!A0", "+cmd"],
)
def test_csv_protege_formulas(texto):
    df = pd.DataFrame({"Texto": [texto]})
    assert proteger_csv(df)["Texto"].iloc[0] == "'" + texto


@pytest.mark.parametrize(
    "texto", ["-5", "-R$ 1.200,00", "+55 61 99999-8888", "(61) 3333-4444", "texto", "a=b"]
)
def test_csv_nao_mexe_em_numero_dinheiro_e_telefone(texto):
    df = pd.DataFrame({"Texto": [texto]})
    assert proteger_csv(df)["Texto"].iloc[0] == texto


def test_csv_protecao_em_coluna_mista_preserva_numeros():
    df = pd.DataFrame({"Misto": [10, "=2*3", 2.5, None, datetime(2026, 12, 10)]})
    protegido = proteger_csv(df)["Misto"].tolist()
    assert protegido[0] == 10
    assert protegido[1] == "'=2*3"
    assert protegido[2] == 2.5
    assert protegido[3] is None
    assert protegido[4] == datetime(2026, 12, 10)


def test_csv_nao_altera_o_dataframe(df_vendas):
    copia = df_vendas.copy()
    gerar_csv(df_vendas)
    pd.testing.assert_frame_equal(df_vendas, copia)


# Nome do arquivo


@pytest.mark.parametrize(
    ("nome", "tratado", "extensao", "esperado"),
    [
        ("vendas_sujas.csv", False, "xlsx", "vendas_sujas_2026-12-14.xlsx"),
        ("vendas_sujas.csv", True, "csv", "vendas_sujas_tratado_2026-12-14.csv"),
        ("Relatório: dez?*.xlsx", True, "xlsx", "Relatório_ dez___tratado_2026-12-14.xlsx"),
        ("sem_extensao", False, ".csv", "sem_extensao_2026-12-14.csv"),
        ("???.csv", False, "csv", "____2026-12-14.csv"),
        ("  .csv", False, "csv", "planilha_2026-12-14.csv"),
        (None, False, "csv", "planilha_2026-12-14.csv"),
    ],
)
def test_nome_arquivo_exportacao(nome, tratado, extensao, esperado):
    assert nome_arquivo_exportacao(nome, tratado, extensao, date(2026, 12, 14)) == esperado

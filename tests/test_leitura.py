"""Testes de services/leitura.py."""

import io
from pathlib import Path

import pandas as pd
import pytest

from config import TIPO_DATA, TIPO_NUMERO, TIPO_TEXTO, TIPO_VAZIA
from services.leitura import (
    ErroLeitura,
    decodificar_texto,
    descrever_colunas,
    detectar_separador,
    inferir_tipo,
    ler_arquivo,
    ler_csv,
    ler_xlsx,
    listar_abas,
    validar_extensao,
)

PASTA_FIXTURES = Path(__file__).parent / "fixtures"


@pytest.fixture
def csv_exemplo() -> bytes:
    return (PASTA_FIXTURES / "vendas_sujas.csv").read_bytes()


@pytest.fixture
def xlsx_duas_abas() -> bytes:
    buffer = io.BytesIO()
    with pd.ExcelWriter(buffer, engine="openpyxl") as escritor:
        pd.DataFrame({"Nome": ["Ana", "Bruno"], "Salário": [3500.5, 4200]}).to_excel(
            escritor, sheet_name="Funcionários", index=False
        )
        pd.DataFrame({"Produto": ["Mouse"], "Qtd": [3]}).to_excel(
            escritor, sheet_name="Estoque", index=False
        )
    return buffer.getvalue()


# validar_extensao


@pytest.mark.parametrize(
    ("nome", "esperado"),
    [
        ("vendas.csv", ".csv"),
        ("vendas.xlsx", ".xlsx"),
        ("VENDAS.CSV", ".csv"),
        ("a.b.XLSX", ".xlsx"),
    ],
)
def test_validar_extensao_aceita_csv_e_xlsx(nome, esperado):
    assert validar_extensao(nome) == esperado


@pytest.mark.parametrize("nome", ["dados.txt", "planilha.xls", "macro.xlsm", "sem_extensao"])
def test_validar_extensao_rejeita_outros_formatos(nome):
    with pytest.raises(ErroLeitura):
        validar_extensao(nome)


# decodificar_texto


def test_decodificar_texto_utf8():
    texto, _ = decodificar_texto("Cliente;São Paulo".encode())
    assert texto == "Cliente;São Paulo"


def test_decodificar_texto_utf8_com_bom_remove_bom():
    texto, encoding = decodificar_texto("Cliente;Ação".encode("utf-8-sig"))
    assert texto == "Cliente;Ação"
    assert encoding == "utf-8-sig"


def test_decodificar_texto_latin1():
    texto, encoding = decodificar_texto("Cliente;João".encode("latin-1"))
    assert texto == "Cliente;João"
    assert encoding == "latin-1"


def test_decodificar_texto_com_byte_nulo_lanca_erro():
    with pytest.raises(ErroLeitura, match="não parece ser um CSV válido"):
        decodificar_texto(b"PK\x03\x04\x00\x00conteudo binario")


# detectar_separador


def test_detectar_separador_ponto_e_virgula():
    assert detectar_separador("a;b;c\n1;2;3") == ";"


def test_detectar_separador_virgula():
    assert detectar_separador("a,b,c\n1,2,3") == ","


def test_detectar_separador_ponto_e_virgula_com_decimal_brasileiro():
    texto = "Produto;Valor\nTeclado;150,5\nMouse;80,25\nCabo;35,9"
    assert detectar_separador(texto) == ";"


# ler_csv


def test_ler_csv_planilha_exemplo(csv_exemplo):
    df = ler_csv(csv_exemplo)
    assert list(df.columns) == ["Cliente", "Produto", "Valor", "Data"]
    assert len(df) == 30
    assert df.loc[1, "Cliente"] == "João Souza"
    assert df.loc[2, "Cliente"] == " Maria "
    assert df.loc[0, "Valor"] == "R$ 3.500,00"


def test_ler_csv_nao_converte_valores():
    conteudo = b"Codigo;Valor;Data\n00123;1.500;10/12/2026\n00456;150,5;2026-12-11\n"
    df = ler_csv(conteudo)
    assert df["Codigo"].tolist() == ["00123", "00456"]
    assert df["Valor"].tolist() == ["1.500", "150,5"]
    assert df["Data"].tolist() == ["10/12/2026", "2026-12-11"]


def test_ler_csv_latin1_com_acento():
    conteudo = "Cliente;Cidade\nJoão;São Paulo\nConceição;Maceió\n".encode("latin-1")
    df = ler_csv(conteudo)
    assert df["Cliente"].tolist() == ["João", "Conceição"]
    assert df["Cidade"].tolist() == ["São Paulo", "Maceió"]


def test_ler_csv_so_celula_vazia_vira_vazio():
    conteudo = b"Nome;Obs\nAna;\nBia;NA\nCaio;null\n"
    df = ler_csv(conteudo)
    assert pd.isna(df.loc[0, "Obs"])
    assert df.loc[1, "Obs"] == "NA"
    assert df.loc[2, "Obs"] == "null"


def test_ler_csv_vazio_lanca_erro():
    with pytest.raises(ErroLeitura):
        ler_csv(b"")


def test_ler_csv_so_cabecalho_lanca_erro():
    with pytest.raises(ErroLeitura):
        ler_csv(b"Cliente;Produto;Valor\n")


def test_ler_csv_binario_lanca_erro():
    with pytest.raises(ErroLeitura):
        ler_csv(b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR")


# listar_abas e ler_xlsx


def test_listar_abas(xlsx_duas_abas):
    assert listar_abas(xlsx_duas_abas) == ["Funcionários", "Estoque"]


def test_ler_xlsx_aba_escolhida_mantem_tipos(xlsx_duas_abas):
    df = ler_xlsx(xlsx_duas_abas, "Estoque")
    assert df["Produto"].tolist() == ["Mouse"]
    assert pd.api.types.is_integer_dtype(df["Qtd"])


def test_ler_xlsx_primeira_aba_por_padrao(xlsx_duas_abas):
    df = ler_xlsx(xlsx_duas_abas)
    assert list(df.columns) == ["Nome", "Salário"]
    assert pd.api.types.is_float_dtype(df["Salário"])


def test_ler_xlsx_so_celula_vazia_vira_vazio():
    buffer = io.BytesIO()
    pd.DataFrame(
        {"Nome": ["Ana", "Bia", "Caio", "Davi"], "Obs": [None, "NA", "null", "N/A"]}
    ).to_excel(buffer, index=False)
    df = ler_xlsx(buffer.getvalue())
    assert pd.isna(df.loc[0, "Obs"])
    assert df["Obs"].tolist()[1:] == ["NA", "null", "N/A"]


def test_ler_xlsx_aba_inexistente_lanca_erro(xlsx_duas_abas):
    with pytest.raises(ErroLeitura):
        ler_xlsx(xlsx_duas_abas, "Não existe")


@pytest.mark.parametrize("conteudo", [b"isto nao e um excel", b"PK\x03\x04corrompido"])
def test_xlsx_invalido_lanca_erro(conteudo):
    with pytest.raises(ErroLeitura):
        listar_abas(conteudo)
    with pytest.raises(ErroLeitura):
        ler_xlsx(conteudo)


# ler_arquivo


def test_ler_arquivo_csv(csv_exemplo):
    assert len(ler_arquivo("vendas.csv", csv_exemplo)) == 30


def test_ler_arquivo_xlsx_com_aba(xlsx_duas_abas):
    df = ler_arquivo("dados.xlsx", xlsx_duas_abas, "Estoque")
    assert list(df.columns) == ["Produto", "Qtd"]


def test_ler_arquivo_extensao_invalida(csv_exemplo):
    with pytest.raises(ErroLeitura):
        ler_arquivo("vendas.txt", csv_exemplo)


# inferir_tipo e descrever_colunas


@pytest.mark.parametrize(
    ("valores", "esperado"),
    [
        (["80", "1.500", "-3"], TIPO_NUMERO),
        ([1, 2.5, None], TIPO_NUMERO),
        (["10/12/2026", "2026-12-11"], TIPO_DATA),
        (pd.to_datetime(["2026-12-10", "2026-12-11"]), TIPO_DATA),
        (["R$ 3.500,00", "80"], TIPO_TEXTO),
        (["10/12/2026", "31/02/2026"], TIPO_TEXTO),
        # Só os formatos de FORMATOS_DATA contam como data (sem format="mixed").
        (["December 10, 2026", "10/12/2026"], TIPO_TEXTO),
        (["10.12.2026"], TIPO_TEXTO),
        (["Maria", "João"], TIPO_TEXTO),
        ([None, None], TIPO_VAZIA),
    ],
)
def test_inferir_tipo(valores, esperado):
    assert inferir_tipo(pd.Series(valores)) == esperado


def test_descrever_colunas_planilha_exemplo(csv_exemplo):
    df = ler_csv(csv_exemplo)
    descricao = descrever_colunas(df)
    assert descricao["Coluna"].tolist() == ["Cliente", "Produto", "Valor", "Data"]
    assert descricao["Tipo detectado"].tolist() == [TIPO_TEXTO, TIPO_TEXTO, TIPO_TEXTO, TIPO_TEXTO]
    assert descricao["Vazios"].tolist() == [0, 0, 3, 1]


def test_descrever_colunas_nao_altera_original():
    df = pd.DataFrame({"Codigo": ["00123", "1.500"], "Data": ["10/12/2026", None]})
    copia = df.copy()
    descrever_colunas(df)
    pd.testing.assert_frame_equal(df, copia)

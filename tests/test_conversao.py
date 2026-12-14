"""Testes de services/conversao.py.

marcar_numero_br e identificar_formato_data também têm testes em test_diagnostico.py,
de quando moravam em services/diagnostico.py.
"""

import datetime as dt

import pandas as pd
import pytest

from services.conversao import (
    converter_data_br,
    converter_numero_br,
    marcar_zeros_esquerda,
    somente_texto,
)

# somente_texto


def test_somente_texto_coluna_mista():
    serie = pd.Series(["Ana", 10, None, pd.Timestamp("2026-12-10"), "Bia"], dtype=object)
    assert somente_texto(serie).to_dict() == {0: "Ana", 4: "Bia"}


def test_somente_texto_coluna_numerica_devolve_vazio():
    assert somente_texto(pd.Series([1.5, 2.0])).empty


# converter_numero_br


@pytest.mark.parametrize(
    ("valor", "esperado"),
    [
        ("R$ 3.500,00", 3500.0),
        ("R$3.500,00", 3500.0),
        ("  R$   80  ", 80.0),
        ("1.234,5", 1234.5),
        ("80", 80.0),
        ("150,5", 150.5),
        ("-R$ 1.200,00", -1200.0),
        ("R$ -1.200,00", -1200.0),
        ("- 3,5", -3.5),
        ("00123", 123.0),
    ],
)
def test_converter_numero_br_reconhece(valor, esperado):
    assert converter_numero_br(pd.Series([valor])).tolist() == [esperado]


@pytest.mark.parametrize("valor", ["abc", "R$", "1,234.50", "12.34", "", "   "])
def test_converter_numero_br_nao_reconhecido_vira_vazio(valor):
    assert converter_numero_br(pd.Series([valor])).isna().all()


def test_converter_numero_br_celula_vazia_continua_vazia():
    resultado = converter_numero_br(pd.Series(["80", None]))
    assert resultado.iloc[0] == 80.0
    assert pd.isna(resultado.iloc[1])


def test_converter_numero_br_coluna_mista():
    serie = pd.Series(
        [10, 2.5, "R$ 1.000,00", pd.Timestamp("2026-12-10"), "texto", None], dtype=object
    )
    resultado = converter_numero_br(serie)
    assert resultado.iloc[:3].tolist() == [10.0, 2.5, 1000.0]
    assert resultado.iloc[3:].isna().all()
    assert resultado.dtype == "float64"


def test_converter_numero_br_coluna_ja_numerica():
    resultado = converter_numero_br(pd.Series([1, 2, 3]))
    assert resultado.tolist() == [1.0, 2.0, 3.0]


def test_converter_numero_br_nao_altera_original():
    serie = pd.Series(["R$ 1,00", "x"])
    copia = serie.copy()
    converter_numero_br(serie)
    pd.testing.assert_series_equal(serie, copia)


# converter_data_br


def test_converter_data_br_formatos_aceitos():
    resultado = converter_data_br(pd.Series(["10/12/2026", " 2026-12-11 "]))
    assert resultado.tolist() == [pd.Timestamp("2026-12-10"), pd.Timestamp("2026-12-11")]


@pytest.mark.parametrize(
    "valor",
    # Data impossível e formatos fora de FORMATOS_DATA (format="mixed" aceitaria alguns).
    ["31/02/2026", "December 10, 2026", "10.12.2026", "2026/12/10", "abc", ""],
)
def test_converter_data_br_nao_reconhecido_vira_vazio(valor):
    assert converter_data_br(pd.Series([valor])).isna().all()


def test_converter_data_br_coluna_mista():
    serie = pd.Series(
        [pd.Timestamp("2026-12-10"), dt.datetime(2026, 1, 2), "05/03/2026", 45000, None],
        dtype=object,
    )
    resultado = converter_data_br(serie)
    assert resultado.iloc[:3].tolist() == [
        pd.Timestamp("2026-12-10"),
        pd.Timestamp("2026-01-02"),
        pd.Timestamp("2026-03-05"),
    ]
    # Número não vira data por engano.
    assert resultado.iloc[3:].isna().all()


def test_converter_data_br_coluna_ja_data():
    serie = pd.Series(pd.to_datetime(["2026-12-10", None]))
    pd.testing.assert_series_equal(converter_data_br(serie), serie)


# marcar_zeros_esquerda


@pytest.mark.parametrize(
    ("valor", "esperado"),
    [
        ("00123", True),
        ("0123", True),
        (" 007 ", True),
        ("0", False),
        ("0,5", False),
        ("123", False),
        ("R$ 0123", False),
        ("abc", False),
    ],
)
def test_marcar_zeros_esquerda(valor, esperado):
    assert marcar_zeros_esquerda(pd.Series([valor])).tolist() == [esperado]


def test_marcar_zeros_esquerda_ignora_nao_texto():
    serie = pd.Series([123, "0123", None, 0.5], dtype=object)
    assert marcar_zeros_esquerda(serie).tolist() == [False, True, False, False]

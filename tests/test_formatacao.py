"""Testes de services/formatacao.py."""

import pandas as pd
import pytest

from services.formatacao import (
    formatar_inteiro_br,
    formatar_mes_br,
    formatar_moeda_br,
    formatar_numero_br,
    formatar_valor,
)


@pytest.mark.parametrize(
    ("valor", "esperado"),
    [
        (1234.56, "1.234,56"),
        (1234567.8, "1.234.567,80"),
        (150.5, "150,50"),
        (0, "0,00"),
        (-1200, "-1.200,00"),
        (-0.001, "0,00"),
        (999.999, "1.000,00"),
    ],
)
def test_formatar_numero_br(valor: float, esperado: str) -> None:
    assert formatar_numero_br(valor) == esperado


def test_formatar_numero_br_com_casas() -> None:
    assert formatar_numero_br(5042.892857, casas=1) == "5.042,9"


@pytest.mark.parametrize(
    ("valor", "esperado"), [(1234, "1.234"), (0, "0"), (30, "30"), (-5000, "-5.000")]
)
def test_formatar_inteiro_br(valor: int, esperado: str) -> None:
    assert formatar_inteiro_br(valor) == esperado


@pytest.mark.parametrize(
    ("valor", "esperado"),
    [(3500, "R$ 3.500,00"), (35.9, "R$ 35,90"), (-1200, "-R$ 1.200,00"), (0, "R$ 0,00")],
)
def test_formatar_moeda_br(valor: float, esperado: str) -> None:
    assert formatar_moeda_br(valor) == esperado


def test_formatar_valor_escolhe_formato() -> None:
    assert formatar_valor(1234.5, dinheiro=True) == "R$ 1.234,50"
    assert formatar_valor(1234.5, dinheiro=False) == "1.234,50"


@pytest.mark.parametrize(
    ("periodo", "esperado"),
    [("2026-12", "dez/2026"), ("2027-01", "jan/2027"), ("2026-03", "mar/2026")],
)
def test_formatar_mes_br(periodo: str, esperado: str) -> None:
    assert formatar_mes_br(pd.Period(periodo, freq="M")) == esperado

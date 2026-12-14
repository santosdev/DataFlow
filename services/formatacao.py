"""Formatação no padrão brasileiro para exibir números, dinheiro e meses."""

import pandas as pd

from config import MESES_ABREV


def formatar_numero_br(valor: float, casas: int = 2) -> str:
    """Formata com milhar "." e decimal ",", ex.: 1234.56 vira "1.234,56"."""
    texto = f"{abs(valor):,.{casas}f}"
    texto = texto.replace(",", "_").replace(".", ",").replace("_", ".")
    # Valores que arredondam para zero não ganham sinal ("-0,00").
    negativo = valor < 0 and texto.strip("0.,") != ""
    return f"-{texto}" if negativo else texto


def formatar_inteiro_br(valor: int) -> str:
    """Formata um inteiro com milhar ".", ex.: 1234 vira "1.234"."""
    return formatar_numero_br(valor, casas=0)


def formatar_moeda_br(valor: float) -> str:
    """Formata como dinheiro, ex.: 1234.5 vira "R$ 1.234,50" e -1200 vira "-R$ 1.200,00"."""
    texto = formatar_numero_br(valor)
    if texto.startswith("-"):
        return f"-R$ {texto[1:]}"
    return f"R$ {texto}"


def formatar_valor(valor: float, dinheiro: bool) -> str:
    """Formata como dinheiro ou como número, conforme o mapeamento."""
    return formatar_moeda_br(valor) if dinheiro else formatar_numero_br(valor)


def formatar_mes_br(periodo: pd.Period) -> str:
    """Formata um mês como "dez/2026"."""
    return f"{MESES_ABREV[periodo.month - 1]}/{periodo.year}"

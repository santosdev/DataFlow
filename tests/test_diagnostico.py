"""Testes de services/diagnostico.py."""

from pathlib import Path

import pandas as pd
import pytest

from config import COLUNA_LINHA_PLANILHA, TIPO_DATA, TIPO_NUMERO
from services.conversao import identificar_formato_data, marcar_numero_br
from services.diagnostico import (
    ResumoDiagnostico,
    contar_duplicatas,
    contar_espacos_extras,
    contar_vazios,
    detectar_tipos_suspeitos,
    detectar_variacao_caixa,
    diagnosticar,
    listar_duplicatas,
)
from services.leitura import ler_csv

PASTA_FIXTURES = Path(__file__).parent / "fixtures"


@pytest.fixture
def df_exemplo() -> pd.DataFrame:
    return ler_csv((PASTA_FIXTURES / "vendas_sujas.csv").read_bytes())


@pytest.fixture
def df_vendas() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "Cliente": ["Ana", "Bia", "Ana", "Caio", "Ana"],
            "Produto": ["Mouse", "Mesa", "Mouse", "Cabo", "Teclado"],
            "Valor": ["80", "R$ 500,00", "80", None, "150,5"],
        }
    )


@pytest.fixture
def coluna_mista() -> pd.Series:
    """Coluna como pode vir de um XLSX: números, datas e textos misturados."""
    return pd.Series(
        [" Ana", 10, "Bia ", 3.5, None, "ana", pd.Timestamp("2026-12-10"), "ANA"],
        dtype=object,
        name="Mista",
    )


# contar_vazios


def test_contar_vazios(df_vendas):
    vazios = contar_vazios(df_vendas)
    assert vazios["Coluna"].tolist() == ["Cliente", "Produto", "Valor"]
    assert vazios["Vazios"].tolist() == [0, 0, 1]
    assert vazios["% vazios"].tolist() == [0.0, 0.0, 20.0]


def test_contar_vazios_df_sem_linhas():
    vazios = contar_vazios(pd.DataFrame({"A": []}))
    assert vazios["Vazios"].tolist() == [0]
    assert vazios["% vazios"].tolist() == [0.0]


# contar_duplicatas e listar_duplicatas


def test_contar_duplicatas_linha_inteira(df_vendas):
    assert contar_duplicatas(df_vendas) == 1


def test_contar_duplicatas_por_colunas_chave(df_vendas):
    assert contar_duplicatas(df_vendas, ["Cliente"]) == 2


def test_contar_duplicatas_lista_vazia_compara_linha_inteira(df_vendas):
    assert contar_duplicatas(df_vendas, []) == 1


def test_cliente_repetido_nao_e_duplicata_da_linha_inteira():
    df = pd.DataFrame({"Cliente": ["Ana", "Ana"], "Produto": ["Mouse", "Mesa"]})
    assert contar_duplicatas(df) == 0


def test_listar_duplicatas_numero_da_linha_no_excel(df_vendas):
    lista = listar_duplicatas(df_vendas)
    # Índices 0 e 2 viram as linhas 2 e 4 do Excel (a linha 1 é o cabeçalho).
    assert lista[COLUNA_LINHA_PLANILHA].tolist() == [2, 4]
    assert lista["Grupo"].tolist() == [1, 1]
    assert lista["Cliente"].tolist() == ["Ana", "Ana"]


def test_listar_duplicatas_agrupa_por_colunas_chave():
    df = pd.DataFrame({"Cliente": ["Ana", "Bia", "Caio", "Bia", "Ana"], "Valor": [1, 2, 3, 4, 5]})
    lista = listar_duplicatas(df, ["Cliente"])
    assert lista["Grupo"].tolist() == [1, 1, 2, 2]
    assert lista[COLUNA_LINHA_PLANILHA].tolist() == [2, 6, 3, 5]


def test_listar_duplicatas_sem_repeticao_devolve_vazio():
    df = pd.DataFrame({"A": [1, 2, 3]})
    assert listar_duplicatas(df).empty


# marcar_numero_br


@pytest.mark.parametrize(
    "valor",
    [
        "-R$ 1.200,00",
        "R$ -1.200,00",
        "R$1.200,00",
        "R$ 1.200,00",
        "R$\xa01.200,00",
        "-R$\xa01.200,00",
        "R$\xa0-1.200,00",
        "3.500",
        "150,5",
        "80",
        "-80",
        " 80 ",
    ],
)
def test_marcar_numero_br_reconhece(valor):
    assert marcar_numero_br(pd.Series([valor])).tolist() == [True]


@pytest.mark.parametrize(
    "valor",
    [
        "1.5",
        "1.50",
        "12.34,5",
        "R$",
        "-",
        "--80",
        "-R$ -80",
        "R$ 80 reais",
        "abc",
        "10/12/2026",
        "",
    ],
)
def test_marcar_numero_br_nao_reconhece(valor):
    assert marcar_numero_br(pd.Series([valor])).tolist() == [False]


def test_marcar_numero_br_coluna_mista_e_vazios():
    serie = pd.Series(["80", 80, None, "abc"], dtype=object)
    assert marcar_numero_br(serie).tolist() == [True, False, False, False]


def test_marcar_numero_br_coluna_numerica():
    assert marcar_numero_br(pd.Series([1, 2])).tolist() == [False, False]


# identificar_formato_data


def test_identificar_formato_data():
    serie = pd.Series(["10/12/2026", "2026-12-11", "31/02/2026", "abc", None, " 01/12/2026 "])
    formatos = identificar_formato_data(serie)
    assert formatos.tolist()[:2] == ["dd/mm/aaaa", "aaaa-mm-dd"]
    assert formatos.iloc[2:5].isna().all()
    assert formatos.iloc[5] == "dd/mm/aaaa"


def test_identificar_formato_data_coluna_mista():
    serie = pd.Series([pd.Timestamp("2026-12-10"), "10/12/2026", 5], dtype=object)
    formatos = identificar_formato_data(serie)
    assert pd.isna(formatos.iloc[0])
    assert formatos.iloc[1] == "dd/mm/aaaa"
    assert pd.isna(formatos.iloc[2])


# detectar_tipos_suspeitos


def test_detectar_tipos_suspeitos_numero_e_data():
    df = pd.DataFrame(
        {
            "Nome": ["Ana", "Bia", "Caio", "Davi", "Eva"],
            "Valor": ["R$ 3.500,00", "80", "150,5", "-R$ 10,00", "abc"],
            "Data": ["10/12/2026", "2026-12-11", "11/12/2026", "12/12/2026", "31/02/2026"],
        }
    )
    tipos = detectar_tipos_suspeitos(df).set_index("Coluna")
    assert list(tipos.index) == ["Valor", "Data"]
    assert tipos.loc["Valor", "Tipo provável"] == TIPO_NUMERO
    assert tipos.loc["Valor", "Não reconhecidos"] == 1
    assert tipos.loc["Valor", "Exemplos não reconhecidos"] == '"abc"'
    assert tipos.loc["Data", "Tipo provável"] == TIPO_DATA
    assert tipos.loc["Data", "Reconhecidos"] == 4
    assert tipos.loc["Data", "Exemplos não reconhecidos"] == '"31/02/2026"'
    assert bool(tipos.loc["Data", "Formatos misturados"]) is True


def test_detectar_tipos_suspeitos_abaixo_do_limiar_nao_aparece():
    df = pd.DataFrame({"Obs": ["80", "abc", "def", "ghi", "jkl"]})
    assert detectar_tipos_suspeitos(df).empty


def test_detectar_tipos_suspeitos_ignora_coluna_ja_numerica():
    df = pd.DataFrame({"Valor": [1.5, 2.0], "Qtd": [1, 2]})
    assert detectar_tipos_suspeitos(df).empty


# contar_espacos_extras


def test_contar_espacos_extras():
    df = pd.DataFrame(
        {"Nome": [" Maria ", "Ana", "Bia  Lima", "Caio\xa0", None], "Cod": list("abcde")}
    )
    espacos = contar_espacos_extras(df)
    assert espacos["Coluna"].tolist() == ["Nome"]
    assert espacos.loc[0, "Células"] == 3
    assert '" Maria "' in espacos.loc[0, "Exemplos"]


def test_contar_espacos_extras_coluna_mista_conta_so_textos(coluna_mista):
    espacos = contar_espacos_extras(coluna_mista.to_frame())
    assert espacos.loc[0, "Células"] == 2


def test_contar_espacos_extras_sem_problemas():
    assert contar_espacos_extras(pd.DataFrame({"A": ["x", "y"], "B": [1, 2]})).empty


# detectar_variacao_caixa


def test_detectar_variacao_caixa():
    df = pd.DataFrame({"Cliente": ["joão", "João", "Bia", "JOÃO", "Bia"]})
    caixa = detectar_variacao_caixa(df)
    assert caixa["Coluna"].tolist() == ["Cliente"]
    assert caixa.loc[0, "Grafias"] == "joão / João / JOÃO"
    assert caixa.loc[0, "Ocorrências"] == 3


def test_detectar_variacao_caixa_ignora_diferenca_so_de_espaco():
    df = pd.DataFrame({"Cliente": ["Ana Paula", " Ana Paula", "Ana Paula "]})
    assert detectar_variacao_caixa(df).empty


def test_detectar_variacao_caixa_coluna_mista_conta_so_textos(coluna_mista):
    caixa = detectar_variacao_caixa(coluna_mista.to_frame())
    assert caixa["Grafias"].tolist() == ["Ana / ana / ANA"]
    assert caixa["Ocorrências"].tolist() == [3]


def test_detectar_variacao_caixa_sem_texto():
    assert detectar_variacao_caixa(pd.DataFrame({"A": [1, 2]})).empty


# diagnosticar e planilha de exemplo


def test_diagnosticar_planilha_exemplo(df_exemplo):
    assert diagnosticar(df_exemplo) == ResumoDiagnostico(
        qtd_linhas=30,
        qtd_celulas_vazias=4,
        qtd_duplicatas=2,
        qtd_colunas_suspeitas=2,
        qtd_celulas_espacos=3,
        qtd_grupos_caixa=3,
    )


def test_planilha_exemplo_detalhes(df_exemplo):
    vazios = contar_vazios(df_exemplo).set_index("Coluna")["Vazios"]
    assert vazios.to_dict() == {"Cliente": 0, "Produto": 0, "Valor": 3, "Data": 1}

    assert listar_duplicatas(df_exemplo)[COLUNA_LINHA_PLANILHA].tolist() == [2, 22, 3, 29]

    tipos = detectar_tipos_suspeitos(df_exemplo).set_index("Coluna")
    assert tipos.loc["Valor", "Tipo provável"] == TIPO_NUMERO
    assert tipos.loc["Valor", "Não reconhecidos"] == 0
    assert tipos.loc["Data", "Tipo provável"] == TIPO_DATA
    assert tipos.loc["Data", "Exemplos não reconhecidos"] == '"31/02/2026"'
    assert bool(tipos.loc["Data", "Formatos misturados"]) is True

    assert contar_espacos_extras(df_exemplo)["Coluna"].tolist() == ["Cliente"]

    grafias = set(detectar_variacao_caixa(df_exemplo)["Grafias"])
    assert grafias == {"João Souza / JOÃO SOUZA", "joão / João", "Maria Silva / maria silva"}


def test_diagnostico_nao_altera_original(df_exemplo, coluna_mista):
    for df in (df_exemplo, coluna_mista.to_frame()):
        copia = df.copy()
        diagnosticar(df)
        listar_duplicatas(df)
        detectar_tipos_suspeitos(df)
        pd.testing.assert_frame_equal(df, copia)

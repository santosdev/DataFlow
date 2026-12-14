"""Testes de services/analise.py."""

from pathlib import Path

import pandas as pd
import pytest

from config import (
    MAP_CATEGORIAS,
    MAP_DATA,
    MAP_DINHEIRO,
    MAP_VALOR,
    RANKING_POR_CONTAGEM,
    ROTULO_OUTROS,
    ROTULO_OUTROS_ALTERNATIVO,
    ROTULO_SEM_CATEGORIA,
)
from services.analise import (
    ErroAnalise,
    calcular_indicadores,
    colunas_data,
    colunas_numericas,
    evolucao_mensal,
    mapeamento_vazio,
    ranking_por_categoria,
    validar_mapeamento,
)
from services.conversao import converter_data_br, converter_numero_br
from services.leitura import ler_csv

PASTA_FIXTURES = Path(__file__).parent / "fixtures"


def _ler_convertido(nome: str, coluna_valor: str, coluna_data: str) -> pd.DataFrame:
    """Lê a planilha e converte valor e data como a tela Tratamento faria."""
    df = ler_csv((PASTA_FIXTURES / nome).read_bytes())
    df[coluna_valor] = converter_numero_br(df[coluna_valor])
    df[coluna_data] = converter_data_br(df[coluna_data])
    return df


@pytest.fixture
def vendas() -> pd.DataFrame:
    return _ler_convertido("vendas_sujas.csv", "Valor", "Data")


@pytest.fixture
def funcionarios() -> pd.DataFrame:
    return _ler_convertido("funcionarios.csv", "Salário", "Data de admissão")


@pytest.fixture
def df_tipos() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "inteiro": [1, 2, 3],
            "real": [1.5, None, 3.0],
            "booleano": [True, False, True],
            "texto_numero": ["1", "2", "3"],
            "misto": [1, "dois", 3.0],
            "data": pd.to_datetime(["2026-12-01", None, "2026-12-03"]),
            "data_fuso": pd.to_datetime(["2026-12-01", "2026-12-02", "2026-12-03"]).tz_localize(
                "America/Sao_Paulo"
            ),
            "data_texto": ["01/12/2026", "02/12/2026", "03/12/2026"],
        }
    )


# Tipos de coluna


def test_colunas_numericas_ignora_bool_texto_e_misto(df_tipos: pd.DataFrame) -> None:
    assert colunas_numericas(df_tipos) == ["inteiro", "real"]


def test_colunas_data_so_aceita_datetime(df_tipos: pd.DataFrame) -> None:
    assert colunas_data(df_tipos) == ["data", "data_fuso"]


# Validação do mapeamento


def test_validar_mapeamento_valido_fica_igual(df_tipos: pd.DataFrame) -> None:
    mapeamento = {
        MAP_VALOR: "real",
        MAP_DATA: "data",
        MAP_CATEGORIAS: ["texto_numero"],
        MAP_DINHEIRO: True,
    }
    limpo, avisos = validar_mapeamento(df_tipos, mapeamento)
    assert limpo == mapeamento
    assert avisos == []


def test_validar_mapeamento_none_vira_vazio(df_tipos: pd.DataFrame) -> None:
    assert validar_mapeamento(df_tipos, None) == (mapeamento_vazio(), [])


def test_validar_mapeamento_valor_que_voltou_a_ser_texto(df_tipos: pd.DataFrame) -> None:
    mapeamento = {**mapeamento_vazio(), MAP_VALOR: "texto_numero", MAP_DINHEIRO: True}
    limpo, avisos = validar_mapeamento(df_tipos, mapeamento)
    assert limpo[MAP_VALOR] is None
    assert limpo[MAP_DINHEIRO] is True
    assert len(avisos) == 1
    assert "texto_numero" in avisos[0] and "número" in avisos[0]


def test_validar_mapeamento_data_que_voltou_a_ser_texto(df_tipos: pd.DataFrame) -> None:
    limpo, avisos = validar_mapeamento(df_tipos, {MAP_DATA: "data_texto"})
    assert limpo[MAP_DATA] is None
    assert len(avisos) == 1
    assert "data_texto" in avisos[0] and "Tratamento" in avisos[0]


def test_validar_mapeamento_colunas_que_sumiram(df_tipos: pd.DataFrame) -> None:
    mapeamento = {
        MAP_VALOR: "sumiu",
        MAP_DATA: "data",
        MAP_CATEGORIAS: ["texto_numero", "outra"],
        MAP_DINHEIRO: False,
    }
    limpo, avisos = validar_mapeamento(df_tipos, mapeamento)
    assert limpo[MAP_VALOR] is None
    assert limpo[MAP_DATA] == "data"
    assert limpo[MAP_CATEGORIAS] == ["texto_numero"]
    assert len(avisos) == 2


def test_validar_mapeamento_nao_altera_o_dict_recebido(df_tipos: pd.DataFrame) -> None:
    mapeamento = {MAP_VALOR: "sumiu", MAP_DATA: None, MAP_CATEGORIAS: ["outra"]}
    validar_mapeamento(df_tipos, mapeamento)
    assert mapeamento == {MAP_VALOR: "sumiu", MAP_DATA: None, MAP_CATEGORIAS: ["outra"]}


# Indicadores


def test_calcular_indicadores_ignora_e_conta_vazios() -> None:
    df = pd.DataFrame({"v": [10.0, None, 30.0, None, -5.0]})
    ind = calcular_indicadores(df, "v")
    assert (ind.qtd_registros, ind.qtd_com_valor, ind.qtd_sem_valor) == (5, 3, 2)
    assert ind.total == pytest.approx(35.0)
    assert ind.media == pytest.approx(35.0 / 3)
    assert (ind.maior, ind.menor) == (30.0, -5.0)


def test_calcular_indicadores_coluna_toda_vazia() -> None:
    df = pd.DataFrame({"v": pd.Series([None, None], dtype="float64")})
    ind = calcular_indicadores(df, "v")
    assert (ind.qtd_registros, ind.qtd_com_valor, ind.qtd_sem_valor) == (2, 0, 2)
    assert ind.total is None and ind.media is None
    assert ind.maior is None and ind.menor is None


def test_calcular_indicadores_coluna_inteira_devolve_float() -> None:
    ind = calcular_indicadores(pd.DataFrame({"v": [1, 2]}), "v")
    assert isinstance(ind.total, float) and ind.total == 3.0


# Ranking


@pytest.fixture
def df_ranking() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "cat": ["A", "B", "C", "D", "A", "B", "A", None, "  "],
            "v": [10.0, 20.0, 5.0, 1.0, 10.0, None, 10.0, 7.0, 2.0],
        }
    )


def test_ranking_por_soma_com_outros(df_ranking: pd.DataFrame) -> None:
    tabela = ranking_por_categoria(df_ranking, "cat", "v", top_n=2)
    assert tabela["categoria"].tolist() == ["A", "B", ROTULO_OUTROS]
    # Outros = C (5) + D (1) + vazios (7 + 2); a linha de B sem valor não entra.
    assert tabela["valor"].tolist() == [30.0, 20.0, 15.0]


def test_ranking_por_contagem_com_outros(df_ranking: pd.DataFrame) -> None:
    tabela = ranking_por_categoria(df_ranking, "cat", por=RANKING_POR_CONTAGEM, top_n=2)
    assert tabela["categoria"].tolist() == ["A", ROTULO_SEM_CATEGORIA, ROTULO_OUTROS]
    assert tabela["valor"].tolist() == [3, 2, 4]
    assert tabela["valor"].sum() == len(df_ranking)


def test_ranking_sem_outros_quando_cabe(df_ranking: pd.DataFrame) -> None:
    tabela = ranking_por_categoria(df_ranking, "cat", "v", top_n=10)
    assert ROTULO_OUTROS not in tabela["categoria"].tolist()
    assert tabela["categoria"].tolist() == ["A", "B", ROTULO_SEM_CATEGORIA, "C", "D"]


def test_ranking_empate_ordena_por_nome() -> None:
    df = pd.DataFrame({"cat": ["Zeta", "Alfa", "Meio"], "v": [5.0, 5.0, 5.0]})
    tabela = ranking_por_categoria(df, "cat", "v")
    assert tabela["categoria"].tolist() == ["Alfa", "Meio", "Zeta"]


def test_ranking_com_categoria_real_chamada_outros() -> None:
    df = pd.DataFrame({"cat": [ROTULO_OUTROS, "B", "C"], "v": [9.0, 5.0, 1.0]})
    tabela = ranking_por_categoria(df, "cat", "v", top_n=1)
    assert tabela["categoria"].tolist() == [ROTULO_OUTROS, ROTULO_OUTROS_ALTERNATIVO]
    assert tabela["valor"].tolist() == [9.0, 6.0]


def test_ranking_com_categoria_numerica() -> None:
    df = pd.DataFrame({"ano": [2025, 2026, 2026], "v": [1.0, 2.0, 3.0]})
    tabela = ranking_por_categoria(df, "ano", "v")
    assert tabela["categoria"].tolist() == ["2026", "2025"]


@pytest.mark.parametrize(
    ("kwargs", "trecho"),
    [
        ({"por": "media"}, "desconhecido"),
        ({"coluna_valor": None}, "valor"),
        ({"top_n": 0}, "pelo menos"),
    ],
)
def test_ranking_parametros_invalidos(df_ranking: pd.DataFrame, kwargs: dict, trecho: str) -> None:
    parametros = {"coluna_valor": "v", **kwargs}
    with pytest.raises(ErroAnalise, match=trecho):
        ranking_por_categoria(df_ranking, "cat", **parametros)


# Evolução por mês


def test_evolucao_mensal_preenche_meses_sem_registro_com_zero() -> None:
    df = pd.DataFrame(
        {
            "d": pd.to_datetime(["2026-11-05", "2027-02-10", "2026-11-20", None]),
            "v": [100.0, 50.0, None, 30.0],
        }
    )
    evolucao = evolucao_mensal(df, "d", "v")
    tabela = evolucao.tabela
    assert [str(m) for m in tabela["mes"]] == ["2026-11", "2026-12", "2027-01", "2027-02"]
    assert tabela["contagem"].tolist() == [2, 0, 0, 1]
    assert tabela["soma"].tolist() == [100.0, 0.0, 0.0, 50.0]
    assert evolucao.qtd_sem_data == 1


def test_evolucao_mensal_sem_valor_so_tem_contagem() -> None:
    df = pd.DataFrame({"d": pd.to_datetime(["2026-12-01", "2027-01-01"])})
    tabela = evolucao_mensal(df, "d").tabela
    assert tabela.columns.tolist() == ["mes", "contagem"]
    assert tabela["contagem"].tolist() == [1, 1]


def test_evolucao_mensal_um_mes_so() -> None:
    df = pd.DataFrame(
        {"d": pd.to_datetime(["2026-12-01", "2026-12-31", "2026-12-15"]), "v": [1.0, 2.0, None]}
    )
    evolucao = evolucao_mensal(df, "d", "v")
    assert len(evolucao.tabela) == 1
    assert evolucao.tabela["mes"].iloc[0] == pd.Period("2026-12", freq="M")
    assert evolucao.tabela["contagem"].iloc[0] == 3
    assert evolucao.tabela["soma"].iloc[0] == 3.0


def test_evolucao_mensal_sem_nenhuma_data() -> None:
    df = pd.DataFrame({"d": pd.Series([None, None], dtype="datetime64[ns]"), "v": [1.0, 2.0]})
    evolucao = evolucao_mensal(df, "d", "v")
    assert evolucao.tabela.empty
    assert evolucao.qtd_sem_data == 2


def test_evolucao_mensal_data_com_fuso() -> None:
    datas = pd.to_datetime(["2026-12-01", "2027-01-01"]).tz_localize("America/Sao_Paulo")
    tabela = evolucao_mensal(pd.DataFrame({"d": datas}), "d").tabela
    assert [str(m) for m in tabela["mes"]] == ["2026-12", "2027-01"]


def test_funcoes_nao_alteram_o_dataframe(df_ranking: pd.DataFrame) -> None:
    df = df_ranking.assign(d=pd.to_datetime(["2026-12-01"] * 8 + [None]))
    copia = df.copy()
    calcular_indicadores(df, "v")
    ranking_por_categoria(df, "cat", "v", top_n=1)
    evolucao_mensal(df, "d", "v")
    pd.testing.assert_frame_equal(df, copia)


# Planilhas reais: as mesmas funções servem para vendas e para funcionários.


def test_vendas_mapeamento_e_indicadores(vendas: pd.DataFrame) -> None:
    assert colunas_numericas(vendas) == ["Valor"]
    assert colunas_data(vendas) == ["Data"]
    ind = calcular_indicadores(vendas, "Valor")
    assert (ind.qtd_registros, ind.qtd_com_valor, ind.qtd_sem_valor) == (30, 27, 3)
    assert ind.total == pytest.approx(22813.0)
    assert ind.media == pytest.approx(22813.0 / 27)
    assert (ind.maior, ind.menor) == (3500.0, -1200.0)


def test_vendas_ranking_por_produto(vendas: pd.DataFrame) -> None:
    soma = ranking_por_categoria(vendas, "Produto", "Valor")
    assert soma["categoria"].tolist() == [
        "Notebook",
        "Mesa",
        "Impressora",
        "Monitor",
        "Cadeira",
        ROTULO_OUTROS,
    ]
    assert soma["valor"].tolist() == pytest.approx([14000.0, 2699.7, 2100.0, 1200.0, 750.0, 2063.3])
    contagem = ranking_por_categoria(vendas, "Produto", por=RANKING_POR_CONTAGEM)
    assert contagem["categoria"].tolist()[:2] == ["Mouse", "Notebook"]
    assert contagem["valor"].tolist() == [5, 4, 3, 3, 3, 12]


def test_vendas_evolucao_tem_um_mes_so(vendas: pd.DataFrame) -> None:
    # 31/02/2026 (inválida) e a data vazia ficam de fora; o resto é tudo de dez/2026.
    evolucao = evolucao_mensal(vendas, "Data", "Valor")
    assert evolucao.qtd_sem_data == 2
    assert len(evolucao.tabela) == 1
    assert evolucao.tabela["contagem"].iloc[0] == 28
    assert evolucao.tabela["soma"].iloc[0] == pytest.approx(22582.5)


def test_funcionarios_mapeamento_e_indicadores(funcionarios: pd.DataFrame) -> None:
    assert colunas_numericas(funcionarios) == ["Salário"]
    assert colunas_data(funcionarios) == ["Data de admissão"]
    ind = calcular_indicadores(funcionarios, "Salário")
    assert (ind.qtd_registros, ind.qtd_com_valor, ind.qtd_sem_valor) == (15, 14, 1)
    assert ind.total == pytest.approx(70600.5)
    assert ind.media == pytest.approx(70600.5 / 14)
    assert (ind.maior, ind.menor) == (9000.0, 1500.0)


def test_funcionarios_ranking_por_departamento(funcionarios: pd.DataFrame) -> None:
    soma = ranking_por_categoria(funcionarios, "Departamento", "Salário")
    assert soma["categoria"].tolist() == [
        "Tecnologia",
        "Vendas",
        "Jurídico",
        "Marketing",
        "Financeiro",
        ROTULO_OUTROS,
    ]
    assert soma["valor"].tolist() == pytest.approx(
        [25000.5, 12900.0, 9000.0, 8800.0, 5200.0, 9700.0]
    )
    contagem = ranking_por_categoria(funcionarios, "Departamento", por=RANKING_POR_CONTAGEM)
    assert contagem["categoria"].tolist() == [
        "Tecnologia",
        "Vendas",
        "Financeiro",
        "Logística",
        "Marketing",
        ROTULO_OUTROS,
    ]
    assert contagem["valor"].tolist() == [4, 3, 2, 2, 2, 2]


def test_funcionarios_evolucao_com_mes_zerado(funcionarios: pd.DataFrame) -> None:
    evolucao = evolucao_mensal(funcionarios, "Data de admissão", "Salário")
    tabela = evolucao.tabela
    assert [str(m) for m in tabela["mes"]] == [
        "2026-01",
        "2026-02",
        "2026-03",
        "2026-04",
        "2026-05",
        "2026-06",
    ]
    assert tabela["contagem"].tolist() == [2, 3, 0, 3, 3, 3]
    assert tabela["soma"].tolist() == pytest.approx(
        [13000.0, 13900.0, 0.0, 17500.5, 11100.0, 8600.0]
    )
    assert evolucao.qtd_sem_data == 1

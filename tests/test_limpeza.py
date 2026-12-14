"""Testes de services/limpeza.py."""

from datetime import datetime
from pathlib import Path

import pandas as pd
import pytest

from config import (
    CAIXA_MAIUSCULAS,
    CAIXA_MINUSCULAS,
    CAIXA_TITULO,
    COLUNA_LINHA_PLANILHA,
    OP_APARAR_ESPACOS,
    OP_CONVERTER_DATA,
    OP_CONVERTER_NUMERO,
    OP_PADRONIZAR_CAIXA,
    OP_PREENCHER_VAZIOS,
    OP_REMOVER_DUPLICATAS,
    OP_REMOVER_LINHAS_VAZIAS,
)
from services.leitura import ler_csv
from services.limpeza import (
    ErroTratamento,
    Operacao,
    aplicar,
    comparar_antes_depois,
    confirmar_operacao,
    criar_operacao,
    desfazer_ultima,
    simular,
)

PASTA_FIXTURES = Path(__file__).parent / "fixtures"


@pytest.fixture
def df_exemplo() -> pd.DataFrame:
    return ler_csv((PASTA_FIXTURES / "vendas_sujas.csv").read_bytes())


@pytest.fixture
def df_vendas() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "Cliente": [" Ana ", "Bia", " Ana ", "ana", None],
            "Valor": ["80", "R$ 1.500,00", "80", "abc", None],
            "Data": ["10/12/2026", "2026-12-11", "10/12/2026", "31/02/2026", None],
        }
    )


def _aplicar_uma(df: pd.DataFrame, tipo: str, colunas: list[str], **parametros) -> pd.DataFrame:
    novo, _ = aplicar(df, [criar_operacao(tipo, colunas, parametros)])
    return novo


# criar_operacao


def test_criar_operacao_monta_descricao():
    operacao = criar_operacao(OP_PADRONIZAR_CAIXA, ["Cliente"], {"caixa": CAIXA_TITULO})
    assert operacao == Operacao(
        tipo=OP_PADRONIZAR_CAIXA,
        colunas=["Cliente"],
        parametros={"caixa": CAIXA_TITULO},
        descricao="Padronizar maiúsculas e minúsculas em Cliente (Primeira Letra Maiúscula)",
    )


def test_criar_operacao_duplicatas_linha_inteira():
    assert criar_operacao(OP_REMOVER_DUPLICATAS, []).descricao.endswith("(linha inteira)")


def test_criar_operacao_tipo_desconhecido_lanca_erro():
    with pytest.raises(ErroTratamento):
        criar_operacao("apagar_tudo", ["Cliente"])


# confirmar_operacao e data_hora no log


def test_confirmar_operacao_guarda_data_hora_sem_alterar_original():
    operacao = criar_operacao(OP_APARAR_ESPACOS, ["Cliente"])
    antes = datetime.now()
    confirmada = confirmar_operacao(operacao)
    assert antes <= confirmada.data_hora <= datetime.now()
    assert operacao.data_hora is None
    assert confirmada.descricao == operacao.descricao


def test_log_usa_data_hora_da_confirmacao_e_recalculo_nao_muda(df_vendas):
    confirmada_em = datetime(2026, 12, 14, 9, 30)
    operacoes = [
        Operacao(OP_APARAR_ESPACOS, ["Cliente"], {}, "Aparar", data_hora=confirmada_em),
        criar_operacao(OP_REMOVER_DUPLICATAS, []),
    ]
    _, log = aplicar(df_vendas, operacoes)
    assert log[0]["data_hora"] == confirmada_em
    assert log[1]["data_hora"] is None
    _, _, log_desfeito = desfazer_ultima(df_vendas, operacoes)
    assert log_desfeito[0]["data_hora"] == confirmada_em


# Aparar espaços


def test_aparar_espacos():
    df = pd.DataFrame({"Nome": [" Ana ", "Bia  Souza", "Caio", None]})
    novo = _aplicar_uma(df, OP_APARAR_ESPACOS, ["Nome"])
    assert novo["Nome"].tolist()[:3] == ["Ana", "Bia Souza", "Caio"]
    assert pd.isna(novo["Nome"].iloc[3])


def test_aparar_espacos_celula_so_com_espacos_vira_vazia():
    df = pd.DataFrame({"Nome": ["   ", "Ana", " "]})
    novo = _aplicar_uma(df, OP_APARAR_ESPACOS, ["Nome"])
    assert novo["Nome"].isna().tolist() == [True, False, True]
    resumo = simular(df, criar_operacao(OP_APARAR_ESPACOS, ["Nome"]))
    assert resumo.celulas_viram_vazias == 2
    assert resumo.celulas_alteradas == 2


def test_aparar_espacos_coluna_mista_so_mexe_no_texto():
    df = pd.DataFrame({"Codigo": [" A1 ", 10, pd.Timestamp("2026-12-10"), None]}, dtype=object)
    novo = _aplicar_uma(df, OP_APARAR_ESPACOS, ["Codigo"])
    assert novo["Codigo"].tolist()[:3] == ["A1", 10, pd.Timestamp("2026-12-10")]


# Padronizar caixa


@pytest.mark.parametrize(
    ("caixa", "esperado"),
    [
        (CAIXA_TITULO, ["João da Silva", "De Souza", "Ana e Bia", "Maria dos Santos"]),
        (CAIXA_MAIUSCULAS, ["JOÃO DA SILVA", "DE SOUZA", "ANA E BIA", "MARIA DOS SANTOS"]),
        (CAIXA_MINUSCULAS, ["joão da silva", "de souza", "ana e bia", "maria dos santos"]),
    ],
)
def test_padronizar_caixa(caixa, esperado):
    df = pd.DataFrame({"Nome": ["JOÃO DA SILVA", "DE SOUZA", "ana e bia", "maria DOS santos"]})
    novo = _aplicar_uma(df, OP_PADRONIZAR_CAIXA, ["Nome"], caixa=caixa)
    assert novo["Nome"].tolist() == esperado


def test_padronizar_caixa_titulo_nao_mexe_em_particula_dentro_de_palavra():
    df = pd.DataFrame({"Nome": ["DEBORA DESIDERIO", "EDSON DE ELIAS"]})
    novo = _aplicar_uma(df, OP_PADRONIZAR_CAIXA, ["Nome"], caixa=CAIXA_TITULO)
    assert novo["Nome"].tolist() == ["Debora Desiderio", "Edson de Elias"]


def test_padronizar_caixa_titulo_particula_so_minuscula_com_palavra_antes():
    df = pd.DataFrame({"Nome": [" DE SOUZA ", "JOÃO DA SILVA", "E ANA"]})
    novo = _aplicar_uma(df, OP_PADRONIZAR_CAIXA, ["Nome"], caixa=CAIXA_TITULO)
    assert novo["Nome"].tolist() == [" De Souza ", "João da Silva", "E Ana"]


def test_padronizar_caixa_coluna_mista():
    df = pd.DataFrame({"Nome": ["ANA", 10, None]}, dtype=object)
    novo = _aplicar_uma(df, OP_PADRONIZAR_CAIXA, ["Nome"], caixa=CAIXA_MINUSCULAS)
    assert novo["Nome"].tolist()[:2] == ["ana", 10]


def test_padronizar_caixa_sem_caixa_lanca_erro():
    df = pd.DataFrame({"Nome": ["Ana"]})
    with pytest.raises(ErroTratamento):
        _aplicar_uma(df, OP_PADRONIZAR_CAIXA, ["Nome"])


# Converter número e data


def test_converter_numero_conta_falhas(df_vendas):
    resumo = simular(df_vendas, criar_operacao(OP_CONVERTER_NUMERO, ["Valor"]))
    assert resumo.celulas_alteradas == 4
    assert resumo.falhas_conversao.to_dict("records") == [
        {COLUNA_LINHA_PLANILHA: 5, "Coluna": "Valor", "Valor original": "abc"}
    ]
    assert resumo.avisos == []


def test_converter_numero_avisa_zeros_a_esquerda():
    df = pd.DataFrame({"Codigo": ["00123", "0456", "789", "00123"]})
    resumo = simular(df, criar_operacao(OP_CONVERTER_NUMERO, ["Codigo"]))
    assert resumo.qtd_zeros_esquerda == 3
    assert resumo.exemplos_zeros == ["00123", "0456"]
    assert len(resumo.avisos) == 1
    assert "00123" in resumo.avisos[0]
    assert "texto" in resumo.avisos[0]


def test_converter_data_conta_falhas(df_vendas):
    operacao = criar_operacao(OP_CONVERTER_DATA, ["Data"])
    resumo = simular(df_vendas, operacao)
    assert resumo.falhas_conversao["Valor original"].tolist() == ["31/02/2026"]
    novo, _ = aplicar(df_vendas, [operacao])
    assert novo["Data"].iloc[1] == pd.Timestamp("2026-12-11")


# Preencher vazios


def test_preencher_vazios_texto(df_vendas):
    novo = _aplicar_uma(df_vendas, OP_PREENCHER_VAZIOS, ["Cliente"], valor="Sem nome")
    assert novo["Cliente"].iloc[4] == "Sem nome"


def test_preencher_vazios_numero_aceita_formato_br():
    df = pd.DataFrame({"Valor": [10.0, None]})
    novo = _aplicar_uma(df, OP_PREENCHER_VAZIOS, ["Valor"], valor="R$ 1.234,50")
    assert novo["Valor"].tolist() == [10.0, 1234.5]


def test_preencher_vazios_data_valida():
    df = pd.DataFrame({"Data": pd.to_datetime(["2026-12-10", None])})
    novo = _aplicar_uma(df, OP_PREENCHER_VAZIOS, ["Data"], valor="31/12/2026")
    assert novo["Data"].iloc[1] == pd.Timestamp("2026-12-31")


@pytest.mark.parametrize(
    ("coluna", "valor"),
    [
        (pd.Series([10.0, None]), "abc"),
        (pd.Series([10.0, None]), "1,234.50"),
        (pd.Series(pd.to_datetime(["2026-12-10", None])), "31/02/2026"),
        (pd.Series(pd.to_datetime(["2026-12-10", None])), "December 31, 2026"),
    ],
)
def test_preencher_vazios_valor_incompativel_lanca_erro(coluna, valor):
    df = pd.DataFrame({"Coluna": coluna})
    with pytest.raises(ErroTratamento, match="Coluna"):
        _aplicar_uma(df, OP_PREENCHER_VAZIOS, ["Coluna"], valor=valor)


def test_preencher_vazios_sem_valor_lanca_erro(df_vendas):
    with pytest.raises(ErroTratamento):
        _aplicar_uma(df_vendas, OP_PREENCHER_VAZIOS, ["Cliente"], valor="  ")


# Remover linhas


def test_remover_linhas_vazias():
    df = pd.DataFrame({"A": ["x", None, None], "B": [None, None, "y"]})
    novo = _aplicar_uma(df, OP_REMOVER_LINHAS_VAZIAS, [])
    assert novo.index.tolist() == [0, 2]


def test_remover_duplicatas_linha_inteira(df_vendas):
    novo = _aplicar_uma(df_vendas, OP_REMOVER_DUPLICATAS, [])
    assert novo.index.tolist() == [0, 1, 3, 4]


def test_remover_duplicatas_por_colunas_chave(df_vendas):
    novo = _aplicar_uma(df_vendas, OP_REMOVER_DUPLICATAS, ["Valor"])
    assert novo.index.tolist() == [0, 1, 3, 4]
    novo = _aplicar_uma(df_vendas, OP_REMOVER_DUPLICATAS, ["Cliente", "Data"])
    assert novo.index.tolist() == [0, 1, 3, 4]


def test_simular_remocao_conta_linhas(df_vendas):
    resumo = simular(df_vendas, criar_operacao(OP_REMOVER_DUPLICATAS, []))
    assert resumo.linhas_removidas == 1
    assert resumo.celulas_alteradas == 0


# Validação


def test_coluna_inexistente_lanca_erro(df_vendas):
    with pytest.raises(ErroTratamento, match="Produto"):
        simular(df_vendas, criar_operacao(OP_APARAR_ESPACOS, ["Produto"]))


def test_operacao_de_coluna_sem_colunas_lanca_erro(df_vendas):
    with pytest.raises(ErroTratamento):
        simular(df_vendas, criar_operacao(OP_APARAR_ESPACOS, []))


def test_tipo_desconhecido_lanca_erro(df_vendas):
    operacao = Operacao(tipo="apagar_tudo", colunas=[], parametros={}, descricao="")
    with pytest.raises(ErroTratamento):
        aplicar(df_vendas, [operacao])


# simular, comparar_antes_depois, aplicar e desfazer_ultima


def test_simular_nao_altera_original(df_vendas):
    copia = df_vendas.copy()
    for operacao in [
        criar_operacao(OP_APARAR_ESPACOS, ["Cliente"]),
        criar_operacao(OP_CONVERTER_NUMERO, ["Valor"]),
        criar_operacao(OP_REMOVER_DUPLICATAS, []),
    ]:
        simular(df_vendas, operacao)
        comparar_antes_depois(df_vendas, operacao)
    pd.testing.assert_frame_equal(df_vendas, copia)


def test_comparar_antes_depois_celulas(df_vendas):
    tabela = comparar_antes_depois(df_vendas, criar_operacao(OP_APARAR_ESPACOS, ["Cliente"]))
    assert tabela.columns.tolist() == [COLUNA_LINHA_PLANILHA, "Cliente (antes)", "Cliente (depois)"]
    assert tabela.to_dict("records") == [
        {COLUNA_LINHA_PLANILHA: 2, "Cliente (antes)": " Ana ", "Cliente (depois)": "Ana"},
        {COLUNA_LINHA_PLANILHA: 4, "Cliente (antes)": " Ana ", "Cliente (depois)": "Ana"},
    ]


def test_comparar_antes_depois_linhas_removidas(df_vendas):
    tabela = comparar_antes_depois(df_vendas, criar_operacao(OP_REMOVER_DUPLICATAS, []))
    assert tabela[COLUNA_LINHA_PLANILHA].tolist() == [4]


def test_aplicar_em_ordem_com_log_e_indice_preservado(df_vendas):
    operacoes = [
        criar_operacao(OP_APARAR_ESPACOS, ["Cliente"]),
        criar_operacao(OP_PADRONIZAR_CAIXA, ["Cliente"], {"caixa": CAIXA_TITULO}),
        criar_operacao(OP_REMOVER_DUPLICATAS, ["Cliente"]),
    ]
    copia = df_vendas.copy()
    novo, log = aplicar(df_vendas, operacoes)
    # Só depois de aparar e padronizar, " Ana " e "ana" viram a mesma cliente.
    assert novo["Cliente"].tolist()[:2] == ["Ana", "Bia"]
    assert novo.index.tolist() == [0, 1, 4]
    assert [entrada["tipo"] for entrada in log] == [
        OP_APARAR_ESPACOS,
        OP_PADRONIZAR_CAIXA,
        OP_REMOVER_DUPLICATAS,
    ]
    assert log[0]["celulas_alteradas"] == 2
    assert log[2]["linhas_removidas"] == 2
    assert log[1]["descricao"] == operacoes[1].descricao
    pd.testing.assert_frame_equal(df_vendas, copia)


def test_aplicar_sem_operacoes_devolve_copia(df_vendas):
    novo, log = aplicar(df_vendas, [])
    pd.testing.assert_frame_equal(novo, df_vendas)
    assert novo is not df_vendas
    assert log == []


def test_desfazer_ultima_recalcula_do_original(df_vendas):
    operacoes = [
        criar_operacao(OP_APARAR_ESPACOS, ["Cliente"]),
        criar_operacao(OP_REMOVER_DUPLICATAS, []),
    ]
    df, restantes, log = desfazer_ultima(df_vendas, operacoes)
    assert restantes == operacoes[:1]
    assert len(operacoes) == 2
    assert len(log) == 1
    esperado, _ = aplicar(df_vendas, operacoes[:1])
    pd.testing.assert_frame_equal(df, esperado)


def test_desfazer_ultima_unica_operacao_volta_ao_original(df_vendas):
    df, restantes, log = desfazer_ultima(df_vendas, [criar_operacao(OP_REMOVER_DUPLICATAS, [])])
    pd.testing.assert_frame_equal(df, df_vendas)
    assert restantes == []
    assert log == []


def test_planilha_exemplo_ponta_a_ponta(df_exemplo):
    operacoes = [
        criar_operacao(OP_APARAR_ESPACOS, ["Cliente"]),
        criar_operacao(OP_PADRONIZAR_CAIXA, ["Cliente"], {"caixa": CAIXA_TITULO}),
        criar_operacao(OP_CONVERTER_NUMERO, ["Valor"]),
        criar_operacao(OP_CONVERTER_DATA, ["Data"]),
        criar_operacao(OP_REMOVER_DUPLICATAS, []),
    ]
    novo, log = aplicar(df_exemplo, operacoes)
    assert len(novo) == 28
    assert [entrada["falhas_conversao"] for entrada in log] == [0, 0, 0, 1, 0]
    assert novo["Valor"].iloc[0] == 3500.0
    assert novo["Valor"].min() == -1200.0
    assert pd.api.types.is_datetime64_any_dtype(novo["Data"])
    assert "joão" not in novo["Cliente"].tolist()

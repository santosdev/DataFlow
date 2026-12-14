"""Testes de services/historico.py."""

import json
from datetime import datetime
from pathlib import Path

import pandas as pd
import pytest

from config import (
    MAP_VALOR,
    OP_APARAR_ESPACOS,
    OP_PREENCHER_VAZIOS,
    OP_REMOVER_DUPLICATAS,
    STATUS_EXPORTADO,
    STATUS_IMPORTADO,
    STATUS_TRATADO,
)
from services.analise import mapeamento_vazio
from services.diagnostico import ResumoDiagnostico, diagnosticar
from services.historico import (
    contar_corrigidos,
    contar_problemas,
    definir_status,
    montar_processamento,
    montar_resumo,
    tabela_exibicao,
)
from services.leitura import ler_csv
from services.limpeza import aplicar, confirmar_operacao, criar_operacao

PASTA_FIXTURES = Path(__file__).parent / "fixtures"
DATA_HORA = datetime(2026, 12, 14, 17, 50, 3)


@pytest.fixture
def df_exemplo() -> pd.DataFrame:
    return ler_csv((PASTA_FIXTURES / "vendas_sujas.csv").read_bytes())


@pytest.fixture
def diagnostico() -> ResumoDiagnostico:
    return ResumoDiagnostico(
        qtd_linhas=30,
        qtd_celulas_vazias=4,
        qtd_duplicatas=2,
        qtd_colunas_suspeitas=2,
        qtd_celulas_espacos=3,
        qtd_grupos_caixa=1,
    )


def _log_entrada(tipo: str, linhas: int = 0, celulas: int = 0) -> dict:
    return {
        "tipo": tipo,
        "colunas": ["Cliente"],
        "parametros": {},
        "descricao": "teste",
        "data_hora": DATA_HORA,
        "linhas_removidas": linhas,
        "celulas_alteradas": celulas,
        "celulas_viram_vazias": 0,
        "falhas_conversao": 0,
    }


def _tratar(df: pd.DataFrame, *operacoes: tuple) -> tuple[pd.DataFrame, list[dict]]:
    confirmadas = [confirmar_operacao(criar_operacao(*operacao)) for operacao in operacoes]
    return aplicar(df, confirmadas)


# Contagens


def test_contar_problemas_soma_os_cards(diagnostico: ResumoDiagnostico) -> None:
    # vazios 4 + duplicatas 2 + espaços 3 + suspeitas 2 + caixa 1 (qtd_linhas não conta)
    assert contar_problemas(diagnostico) == 12


def test_contar_problemas_na_planilha_de_exemplo(df_exemplo: pd.DataFrame) -> None:
    resumo = diagnosticar(df_exemplo)
    total = contar_problemas(resumo)
    assert total == (
        resumo.qtd_celulas_vazias
        + resumo.qtd_duplicatas
        + resumo.qtd_celulas_espacos
        + resumo.qtd_colunas_suspeitas
        + resumo.qtd_grupos_caixa
    )
    # A planilha de exemplo tem duplicatas, vazios, espaços e caixa misturada.
    assert resumo.qtd_duplicatas >= 2
    assert total > resumo.qtd_duplicatas


def test_contar_corrigidos_soma_linhas_e_celulas() -> None:
    log = [
        _log_entrada(OP_APARAR_ESPACOS, celulas=3),
        _log_entrada(OP_REMOVER_DUPLICATAS, linhas=2),
    ]
    assert contar_corrigidos(log) == 5


def test_contar_corrigidos_log_vazio() -> None:
    assert contar_corrigidos([]) == 0


def test_contar_corrigidos_com_tratamento_real(df_exemplo: pd.DataFrame) -> None:
    _, log = _tratar(
        df_exemplo,
        (OP_APARAR_ESPACOS, ["Cliente"]),
        (OP_REMOVER_DUPLICATAS, []),
    )
    assert contar_corrigidos(log) == sum(
        e["linhas_removidas"] + e["celulas_alteradas"] for e in log
    )
    assert contar_corrigidos(log) > 0


# Status


@pytest.mark.parametrize(
    ("tem_tratamento", "exportado", "esperado"),
    [
        (False, False, STATUS_IMPORTADO),
        (True, False, STATUS_TRATADO),
        (True, True, STATUS_EXPORTADO),
        # Exportado não volta atrás, nem ao desfazer todos os tratamentos.
        (False, True, STATUS_EXPORTADO),
    ],
)
def test_definir_status(tem_tratamento: bool, exportado: bool, esperado: str) -> None:
    assert definir_status(tem_tratamento, exportado) == esperado


# Resumo e registro


def test_montar_processamento_sem_tratamento(
    df_exemplo: pd.DataFrame, diagnostico: ResumoDiagnostico
) -> None:
    dados = montar_processamento(
        "vendas_sujas.csv",
        diagnostico,
        df_exemplo,
        df_exemplo,
        [],
        mapeamento_vazio(),
        False,
        DATA_HORA,
    )
    assert dados["nome_arquivo"] == "vendas_sujas.csv"
    assert dados["data_hora"] == "2026-12-14T17:50:03"
    assert dados["qtd_registros"] == len(df_exemplo)
    assert dados["qtd_problemas"] == 12
    assert dados["qtd_corrigidos"] == 0
    assert dados["status"] == STATUS_IMPORTADO
    resumo = json.loads(dados["resumo_json"])
    assert resumo["operacoes"] == []
    assert resumo["problemas"]["duplicatas"] == 2


def test_montar_processamento_tratado(
    df_exemplo: pd.DataFrame, diagnostico: ResumoDiagnostico
) -> None:
    df_tratado, log = _tratar(df_exemplo, (OP_REMOVER_DUPLICATAS, []))
    dados = montar_processamento(
        "vendas_sujas.csv", diagnostico, df_exemplo, df_tratado, log, {}, False, DATA_HORA
    )
    assert dados["status"] == STATUS_TRATADO
    assert dados["qtd_registros"] == len(df_tratado) < len(df_exemplo)
    assert dados["qtd_corrigidos"] == len(df_exemplo) - len(df_tratado)
    resumo = json.loads(dados["resumo_json"])
    assert resumo["linhas_original"] == len(df_exemplo)
    assert resumo["linhas_atual"] == len(df_tratado)
    assert resumo["operacoes"][0]["tipo"] == OP_REMOVER_DUPLICATAS


def test_resumo_json_valido_com_acentos(
    df_exemplo: pd.DataFrame, diagnostico: ResumoDiagnostico
) -> None:
    dados = montar_processamento(
        "relatório_março.csv",
        diagnostico,
        df_exemplo,
        df_exemplo,
        [],
        {MAP_VALOR: "Preço"},
        False,
        DATA_HORA,
    )
    assert "Preço" in dados["resumo_json"]
    assert json.loads(dados["resumo_json"])["mapeamento"] == {MAP_VALOR: "Preço"}


def test_resumo_data_hora_das_operacoes_vira_texto(
    df_exemplo: pd.DataFrame, diagnostico: ResumoDiagnostico
) -> None:
    resumo = montar_resumo(
        diagnostico, df_exemplo, df_exemplo, [_log_entrada(OP_APARAR_ESPACOS, celulas=1)], {}
    )
    assert resumo["operacoes"][0]["data_hora"] == "2026-12-14T17:50:03"
    json.dumps(resumo)


def test_resumo_nao_guarda_valores_de_celulas(
    df_exemplo: pd.DataFrame, diagnostico: ResumoDiagnostico
) -> None:
    valor_secreto = "Fulano Confidencial 123"
    df_tratado, log = _tratar(
        df_exemplo,
        (OP_APARAR_ESPACOS, ["Cliente"]),
        (OP_PREENCHER_VAZIOS, ["Valor"], {"valor": valor_secreto}),
    )
    texto = montar_processamento(
        "vendas.csv", diagnostico, df_exemplo, df_tratado, log, {}, False, DATA_HORA
    )["resumo_json"]
    assert valor_secreto not in texto
    clientes = df_exemplo["Cliente"].dropna().astype(str).str.strip()
    for cliente in clientes[clientes != ""].unique():
        assert cliente not in texto
    # A descrição do preencher continua legível, só sem o valor.
    descricoes = [op["descricao"] for op in json.loads(texto)["operacoes"]]
    assert any(descricao.endswith("em Valor") for descricao in descricoes)


def test_montar_nao_altera_os_dataframes(
    df_exemplo: pd.DataFrame, diagnostico: ResumoDiagnostico
) -> None:
    copia = df_exemplo.copy()
    montar_processamento("vendas.csv", diagnostico, df_exemplo, df_exemplo, [], {}, True, DATA_HORA)
    pd.testing.assert_frame_equal(df_exemplo, copia)


# Exibição


def test_tabela_exibicao_formata_em_pt_br() -> None:
    processamentos = pd.DataFrame(
        {
            "id": [2, 1],
            "nome_arquivo": ["b.csv", "a.csv"],
            "data_hora": ["2026-12-14T17:50:03", "2026-01-02T08:05:00"],
            "qtd_registros": [1234567, 30],
            "qtd_problemas": [1000, 0],
            "qtd_corrigidos": [999, 5],
            "status": [STATUS_EXPORTADO, "desconhecido"],
            "resumo_json": ["{}", "{}"],
        }
    )
    copia = processamentos.copy()
    tabela = tabela_exibicao(processamentos)
    assert list(tabela.columns) == [
        "Arquivo",
        "Data e hora",
        "Registros",
        "Problemas",
        "Correções",
        "Status",
    ]
    assert tabela["Data e hora"].tolist() == ["14/12/2026 17:50", "02/01/2026 08:05"]
    assert tabela["Registros"].tolist() == ["1.234.567", "30"]
    assert tabela["Problemas"].tolist() == ["1.000", "0"]
    assert tabela["Correções"].tolist() == ["999", "5"]
    assert tabela["Status"].tolist() == ["Exportado", "desconhecido"]
    pd.testing.assert_frame_equal(processamentos, copia)


def test_tabela_exibicao_vazia() -> None:
    vazia = pd.DataFrame(
        columns=[
            "id",
            "nome_arquivo",
            "data_hora",
            "qtd_registros",
            "qtd_problemas",
            "qtd_corrigidos",
            "status",
            "resumo_json",
        ]
    )
    assert tabela_exibicao(vazia).empty

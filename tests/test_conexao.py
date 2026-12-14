"""Testes de database/conexao.py (sempre num banco temporário)."""

import sqlite3
from contextlib import closing
from pathlib import Path

import pandas as pd
import pytest

from config import STATUS_EXPORTADO, STATUS_IMPORTADO, STATUS_TRATADO, VERSAO_ESQUEMA
from database.conexao import (
    ErroBanco,
    atualizar_processamento,
    conectar,
    contar_por_dia,
    inserir_processamento,
    listar_processamentos,
    obter_totais,
    ultimos_processamentos,
)


@pytest.fixture
def caminho(tmp_path: Path) -> Path:
    return tmp_path / "pasta_nova" / "dataflow.db"


def _dados(**mudancas: object) -> dict:
    dados = {
        "nome_arquivo": "vendas_sujas.csv",
        "data_hora": "2026-12-14T10:00:00",
        "qtd_registros": 30,
        "qtd_problemas": 12,
        "qtd_corrigidos": 0,
        "status": STATUS_IMPORTADO,
        "resumo_json": '{"operacoes": []}',
    }
    dados.update(mudancas)
    return dados


def test_conectar_cria_pasta_tabela_e_versao(caminho: Path) -> None:
    with closing(conectar(caminho)) as conexao:
        versao = conexao.execute("PRAGMA user_version").fetchone()[0]
        tabelas = conexao.execute("SELECT name FROM sqlite_master WHERE type = 'table'").fetchall()
    assert caminho.exists()
    assert versao == VERSAO_ESQUEMA == 1
    assert ("processamentos",) in tabelas


def test_conectar_nao_recria_esquema_ja_versionado(caminho: Path) -> None:
    inserir_processamento(caminho, _dados())
    with closing(conectar(caminho)) as conexao:
        versao = conexao.execute("PRAGMA user_version").fetchone()[0]
        total = conexao.execute("SELECT COUNT(*) FROM processamentos").fetchone()[0]
    assert versao == VERSAO_ESQUEMA
    assert total == 1


def test_inserir_devolve_ids_crescentes(caminho: Path) -> None:
    primeiro = inserir_processamento(caminho, _dados())
    segundo = inserir_processamento(caminho, _dados(nome_arquivo="funcionarios.csv"))
    assert segundo > primeiro


def test_dados_persistem_em_nova_conexao(caminho: Path) -> None:
    id_processamento = inserir_processamento(caminho, _dados())
    # Conexão nova, independente da usada para gravar (simula reiniciar o app).
    with closing(sqlite3.connect(caminho)) as conexao:
        linha = conexao.execute(
            "SELECT nome_arquivo, qtd_registros, status FROM processamentos WHERE id = ?",
            (id_processamento,),
        ).fetchone()
    assert linha == ("vendas_sujas.csv", 30, STATUS_IMPORTADO)
    assert len(listar_processamentos(caminho)) == 1


def test_atualizar_muda_campos_e_mantem_data_de_criacao(caminho: Path) -> None:
    id_processamento = inserir_processamento(caminho, _dados())
    novo = _dados(
        data_hora="2026-12-15T09:00:00",
        qtd_registros=28,
        qtd_corrigidos=5,
        status=STATUS_TRATADO,
    )
    assert atualizar_processamento(caminho, id_processamento, novo) == id_processamento
    linha = listar_processamentos(caminho).iloc[0]
    assert linha["qtd_registros"] == 28
    assert linha["qtd_corrigidos"] == 5
    assert linha["status"] == STATUS_TRATADO
    assert linha["data_hora"] == "2026-12-14T10:00:00"
    assert len(listar_processamentos(caminho)) == 1


def test_atualizar_id_inexistente_grava_novo(caminho: Path) -> None:
    id_novo = atualizar_processamento(caminho, 999, _dados(status=STATUS_TRATADO))
    assert id_novo != 999
    tabela = listar_processamentos(caminho)
    assert tabela["id"].tolist() == [id_novo]
    assert tabela["status"].tolist() == [STATUS_TRATADO]


def test_listar_mais_recentes_primeiro(caminho: Path) -> None:
    inserir_processamento(
        caminho, _dados(nome_arquivo="antigo.csv", data_hora="2026-12-01T08:00:00")
    )
    inserir_processamento(caminho, _dados(nome_arquivo="novo.csv", data_hora="2026-12-14T08:00:00"))
    inserir_processamento(caminho, _dados(nome_arquivo="meio.csv", data_hora="2026-12-07T08:00:00"))
    assert listar_processamentos(caminho)["nome_arquivo"].tolist() == [
        "novo.csv",
        "meio.csv",
        "antigo.csv",
    ]


def test_listar_filtra_por_nome_sem_diferenciar_caixa(caminho: Path) -> None:
    inserir_processamento(caminho, _dados(nome_arquivo="Vendas_Dezembro.csv"))
    inserir_processamento(caminho, _dados(nome_arquivo="funcionarios.csv"))
    tabela = listar_processamentos(caminho, nome="vendas")
    assert tabela["nome_arquivo"].tolist() == ["Vendas_Dezembro.csv"]


def test_listar_curingas_digitados_valem_como_texto(caminho: Path) -> None:
    inserir_processamento(caminho, _dados(nome_arquivo="vendas.csv"))
    inserir_processamento(caminho, _dados(nome_arquivo="100%_certo.csv"))
    assert listar_processamentos(caminho, nome="%")["nome_arquivo"].tolist() == ["100%_certo.csv"]
    assert listar_processamentos(caminho, nome="_")["nome_arquivo"].tolist() == ["100%_certo.csv"]
    # Como curinga, "s_c" acharia "vendas.csv" ("s.c").
    assert listar_processamentos(caminho, nome="s_c").empty


def test_listar_filtra_por_status(caminho: Path) -> None:
    inserir_processamento(caminho, _dados(nome_arquivo="a.csv", status=STATUS_IMPORTADO))
    inserir_processamento(caminho, _dados(nome_arquivo="b.csv", status=STATUS_TRATADO))
    inserir_processamento(caminho, _dados(nome_arquivo="c.csv", status=STATUS_EXPORTADO))
    tabela = listar_processamentos(caminho, status=[STATUS_TRATADO, STATUS_EXPORTADO])
    assert sorted(tabela["nome_arquivo"]) == ["b.csv", "c.csv"]
    assert len(listar_processamentos(caminho, status=[])) == 3


def test_listar_nome_com_sql_injection_nao_retorna_nada(caminho: Path) -> None:
    inserir_processamento(caminho, _dados())
    assert listar_processamentos(caminho, nome="' OR 1=1 --").empty
    assert listar_processamentos(caminho, status=["x' OR '1'='1"]).empty
    assert len(listar_processamentos(caminho)) == 1


def test_ultimos_respeita_limite(caminho: Path) -> None:
    for dia in range(1, 8):
        inserir_processamento(
            caminho, _dados(nome_arquivo=f"{dia}.csv", data_hora=f"2026-12-{dia:02d}T08:00:00")
        )
    ultimos = ultimos_processamentos(caminho, 5)
    assert ultimos["nome_arquivo"].tolist() == ["7.csv", "6.csv", "5.csv", "4.csv", "3.csv"]


def test_totais_com_banco_vazio(caminho: Path) -> None:
    assert obter_totais(caminho) == {"arquivos": 0, "registros": 0, "problemas": 0, "corrigidos": 0}


def test_totais_somam_processamentos(caminho: Path) -> None:
    inserir_processamento(caminho, _dados(qtd_registros=30, qtd_problemas=12, qtd_corrigidos=4))
    inserir_processamento(caminho, _dados(qtd_registros=1500, qtd_problemas=3, qtd_corrigidos=1))
    assert obter_totais(caminho) == {
        "arquivos": 2,
        "registros": 1530,
        "problemas": 15,
        "corrigidos": 5,
    }


def test_contar_por_dia(caminho: Path) -> None:
    inserir_processamento(caminho, _dados(data_hora="2026-12-14T18:00:00"))
    inserir_processamento(caminho, _dados(data_hora="2026-12-10T08:00:00"))
    inserir_processamento(caminho, _dados(data_hora="2026-12-14T09:30:00"))
    tabela = contar_por_dia(caminho)
    assert tabela["dia"].tolist() == [pd.Timestamp("2026-12-10"), pd.Timestamp("2026-12-14")]
    assert tabela["quantidade"].tolist() == [1, 2]


def test_contar_por_dia_com_banco_vazio(caminho: Path) -> None:
    tabela = contar_por_dia(caminho)
    assert tabela.empty
    assert list(tabela.columns) == ["dia", "quantidade"]


def test_caminho_invalido_lanca_erro_banco(tmp_path: Path) -> None:
    arquivo = tmp_path / "sou_um_arquivo.txt"
    arquivo.write_text("x", encoding="utf-8")
    caminho_invalido = arquivo / "dataflow.db"
    with pytest.raises(ErroBanco):
        inserir_processamento(caminho_invalido, _dados())
    with pytest.raises(ErroBanco):
        listar_processamentos(caminho_invalido)


def test_arquivo_que_nao_e_banco_lanca_erro_banco(tmp_path: Path) -> None:
    caminho = tmp_path / "dataflow.db"
    caminho.write_bytes(b"isto nao e um banco sqlite" * 100)
    with pytest.raises(ErroBanco):
        obter_totais(caminho)

"""
Etapa Load do pipeline KDD.

Carrega as tabelas processadas em um Data Warehouse SQLite, criando a dimensao
de regioes e as tabelas de fatos/agregacoes ligadas a ela por regiao_id.
"""

import sqlite3

import pandas as pd

import config


def montar_dim_regiao():
    """Cria a tabela dimensao das regioes a partir de config.REGIOES."""
    dim = pd.DataFrame(config.REGIOES)
    dim = dim[["regiao", "uf", "cultura", "bioma", "latitude", "longitude"]]
    dim.insert(0, "regiao_id", range(1, len(dim) + 1))
    return dim


def anexar_regiao_id(df, dim):
    """Anexa a coluna regiao_id a um DataFrame fazendo merge pelo nome da regiao."""
    chave = dim[["regiao", "regiao_id"]]
    return df.merge(chave, on="regiao", how="left")


def executar(tabelas):
    """Grava as tabelas no DW SQLite e roda uma consulta de exemplo."""
    config.garantir_pastas()
    conexao = sqlite3.connect(config.CAMINHO_DB)

    dim = montar_dim_regiao()
    dim.to_sql("dim_regiao", conexao, if_exists="replace", index=False)

    # O sqlite nao guarda datetime nativo; converte a data para texto.
    diario = tabelas["diario"].copy()
    diario["data"] = pd.to_datetime(diario["data"]).dt.strftime("%Y-%m-%d")

    diario = anexar_regiao_id(diario, dim)
    diario.to_sql("fato_clima_diario", conexao, if_exists="replace", index=False)

    mensal = anexar_regiao_id(tabelas["mensal"], dim)
    mensal.to_sql("clima_mensal", conexao, if_exists="replace", index=False)

    anual = anexar_regiao_id(tabelas["anual"], dim)
    anual.to_sql("clima_anual", conexao, if_exists="replace", index=False)

    perfil = anexar_regiao_id(tabelas["perfil"], dim)
    perfil.to_sql("perfil_regiao", conexao, if_exists="replace", index=False)

    print("Data Warehouse criado em:", config.CAMINHO_DB)

    consulta = """
        SELECT regiao, AVG(balanco_hidrico) AS balanco_medio
        FROM clima_anual
        GROUP BY regiao
        ORDER BY balanco_medio ASC
        LIMIT 3
    """
    resultado = pd.read_sql_query(consulta, conexao)

    print("\nTop 3 regioes com maior deficit hidrico (menor balanco anual medio):")
    for _, linha in resultado.iterrows():
        print(f"  {linha['regiao']}: {linha['balanco_medio']:.1f} mm")

    conexao.close()


def salvar_clusters(perfil_rotulado, interpretacao):
    """Regrava perfil_regiao com a coluna cluster e cria a tabela dim_cluster."""
    conexao = sqlite3.connect(config.CAMINHO_DB)

    dim = montar_dim_regiao()
    perfil = anexar_regiao_id(perfil_rotulado, dim)
    perfil.to_sql("perfil_regiao", conexao, if_exists="replace", index=False)

    dim_cluster = montar_dim_cluster(perfil_rotulado, interpretacao)
    dim_cluster.to_sql("dim_cluster", conexao, if_exists="replace", index=False)

    conexao.close()
    print("Tabela perfil_regiao atualizada com a coluna cluster.")
    print(f"Tabela dim_cluster criada com {len(dim_cluster)} zonas climaticas.")


def montar_dim_cluster(perfil_rotulado, interpretacao):
    """Resume cada zona climatica: regioes, medias e leitura agronomica."""
    linhas = []
    for cluster_id in sorted(perfil_rotulado["cluster"].unique()):
        grupo = perfil_rotulado[perfil_rotulado["cluster"] == cluster_id]
        linhas.append({
            "cluster": int(cluster_id),
            "zona": f"Zona {int(cluster_id)}",
            "regioes": ", ".join(grupo["regiao"].tolist()),
            "n_regioes": len(grupo),
            "temperatura_media": round(grupo["temperatura_media"].mean(), 1),
            "precipitacao_total": round(grupo["precipitacao_total"].mean(), 0),
            "balanco_hidrico": round(grupo["balanco_hidrico"].mean(), 0),
            "meses_secos": round(grupo["meses_secos"].mean(), 1),
            "interpretacao": interpretacao.get(int(cluster_id), ""),
        })
    return pd.DataFrame(linhas)

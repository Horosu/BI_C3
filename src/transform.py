"""
Etapa Transform do pipeline KDD.

Limpa os dados diarios, cria as variaveis derivadas e monta as tabelas
mensal, anual e perfil que alimentam a carga e a mineracao.
"""

import numpy as np
import pandas as pd

import config


def executar(df_diario):
    """Recebe o DataFrame diario bruto e retorna o dict com as 4 tabelas."""
    config.garantir_pastas()

    diario = limpar(df_diario)
    mensal = agregar_mensal(diario)
    anual = agregar_anual(mensal)
    perfil = montar_perfil(anual)

    mensal.to_csv(config.PASTA_PROCESSADO / "clima_mensal.csv", index=False)
    anual.to_csv(config.PASTA_PROCESSADO / "clima_anual.csv", index=False)
    perfil.to_csv(config.PASTA_PROCESSADO / "perfil_regiao.csv", index=False)

    return {"diario": diario, "mensal": mensal, "anual": anual, "perfil": perfil}


def limpar(df_diario):
    """Trata valores ausentes, converte tipos e cria as variaveis derivadas diarias."""
    df = df_diario.copy()
    df["data"] = pd.to_datetime(df["data"])

    for col in config.COLUNAS_MEDICAO:
        df[col] = pd.to_numeric(df[col], errors="coerce")

    # Faltantes preenchidos por interpolacao temporal dentro de cada regiao
    # (dados ja ordenados por data) e ffill/bfill para tapar as pontas.
    df = df.sort_values(["regiao", "data"]).reset_index(drop=True)
    for col in config.COLUNAS_MEDICAO:
        df[col] = df.groupby("regiao")[col].transform(
            lambda s: s.interpolate().ffill().bfill()
        )

    df["ano"] = df["data"].dt.year.astype(int)
    df["mes"] = df["data"].dt.month.astype(int)

    df["gdd"] = ((df["temperatura_max"] + df["temperatura_min"]) / 2 - config.TBASE_GDD).clip(lower=0)
    df["dia_seco"] = (df["precipitacao"] < config.LIMIAR_DIA_SECO).astype(int)
    df["deficit_diario"] = (df["et0"] - df["precipitacao"]).clip(lower=0)

    colunas = [
        "regiao", "uf", "cultura", "bioma", "latitude", "longitude", "data",
        "temperatura_media", "temperatura_max", "temperatura_min", "precipitacao",
        "et0", "radiacao", "vento_max", "umidade",
        "ano", "mes", "gdd", "dia_seco", "deficit_diario",
    ]
    return df[colunas]


def agregar_mensal(diario):
    """Agrega o diario por regiao-ano-mes."""
    mensal = diario.groupby(
        ["regiao", "uf", "cultura", "bioma", "ano", "mes"], as_index=False
    ).agg(
        temperatura_media=("temperatura_media", "mean"),
        precipitacao_total=("precipitacao", "sum"),
        et0_total=("et0", "sum"),
        radiacao_media=("radiacao", "mean"),
        umidade_media=("umidade", "mean"),
        dias_secos=("dia_seco", "sum"),
        gdd_mensal=("gdd", "sum"),
    )
    mensal["balanco_hidrico"] = mensal["precipitacao_total"] - mensal["et0_total"]

    colunas = [
        "regiao", "uf", "cultura", "bioma", "ano", "mes",
        "temperatura_media", "precipitacao_total", "et0_total", "balanco_hidrico",
        "radiacao_media", "umidade_media", "dias_secos", "gdd_mensal",
    ]
    return mensal[colunas]


def agregar_anual(mensal):
    """Agrega o mensal por regiao-ano, derivando amplitude termica e sazonalidade."""
    anual = mensal.groupby(
        ["regiao", "uf", "cultura", "bioma", "ano"], as_index=False
    ).agg(
        temperatura_media=("temperatura_media", "mean"),
        temp_mes_quente=("temperatura_media", "max"),
        temp_mes_frio=("temperatura_media", "min"),
        precipitacao_total=("precipitacao_total", "sum"),
        et0_total=("et0_total", "sum"),
        chuva_std=("precipitacao_total", "std"),
        chuva_media=("precipitacao_total", "mean"),
        gdd_anual=("gdd_mensal", "sum"),
        radiacao_media=("radiacao_media", "mean"),
        umidade_media=("umidade_media", "mean"),
    )

    anual["amplitude_termica"] = anual["temp_mes_quente"] - anual["temp_mes_frio"]
    anual["balanco_hidrico"] = anual["precipitacao_total"] - anual["et0_total"]
    anual["indice_sazonalidade_chuva"] = np.where(
        anual["chuva_media"] == 0, 0.0, anual["chuva_std"] / anual["chuva_media"]
    )

    contagens = contar_meses(mensal)
    anual = anual.merge(contagens, on=["regiao", "ano"], how="left")

    colunas = [
        "regiao", "uf", "cultura", "bioma", "ano",
        "temperatura_media", "amplitude_termica", "precipitacao_total", "et0_total",
        "balanco_hidrico", "indice_sazonalidade_chuva", "meses_secos", "meses_deficit",
        "gdd_anual", "radiacao_media", "umidade_media",
    ]
    return anual[colunas]


def contar_meses(mensal):
    """Conta, por regiao-ano, os meses secos e os meses com deficit hidrico."""
    aux = mensal.copy()
    aux["mes_seco"] = (aux["precipitacao_total"] < config.LIMIAR_MES_SECO).astype(int)
    aux["mes_deficit"] = (aux["balanco_hidrico"] < 0).astype(int)
    return aux.groupby(["regiao", "ano"], as_index=False).agg(
        meses_secos=("mes_seco", "sum"),
        meses_deficit=("mes_deficit", "sum"),
    )


def montar_perfil(anual):
    """Media das colunas numericas do anual por regiao, reanexando os dados fixos."""
    colunas_num = [
        "temperatura_media", "amplitude_termica", "precipitacao_total", "et0_total",
        "balanco_hidrico", "indice_sazonalidade_chuva", "meses_secos", "meses_deficit",
        "gdd_anual", "radiacao_media", "umidade_media",
    ]
    medias = anual.groupby("regiao", as_index=False)[colunas_num].mean()

    regioes = pd.DataFrame(config.REGIOES)
    perfil = regioes.merge(medias, on="regiao", how="left")

    colunas = [
        "regiao", "uf", "cultura", "bioma", "latitude", "longitude",
    ] + colunas_num
    return perfil[colunas]

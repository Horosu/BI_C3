"""
Etapa Extract do pipeline.

Baixa as series climaticas diarias de cada regiao na API Open-Meteo (ou gera
dados sinteticos realistas no modo offline) e devolve um unico DataFrame longo.
Os dados brutos ficam em cache para nao bater na API a cada execucao.
"""

import time

import numpy as np
import pandas as pd
import requests

import config


# Colunas de identificacao da regiao, na ordem do contrato (vem antes das
# variaveis de medicao).
COLUNAS_IDENTIFICACAO = ["regiao", "uf", "cultura", "bioma", "latitude", "longitude", "data"]


def executar():
    """Extrai os dados diarios de todas as regioes e retorna um DataFrame longo."""
    config.garantir_pastas()
    caminho_cache = config.caminho_cache()

    if caminho_cache.exists():
        print(f"Cache encontrado, lendo dados brutos de {caminho_cache}")
        return pd.read_csv(caminho_cache)

    partes = []
    for regiao_dict in config.REGIOES:
        if config.USAR_DADOS_REAIS:
            try:
                df_regiao = _extrair_api(regiao_dict)
                df_regiao = _adicionar_identificacao(df_regiao, regiao_dict)
                print(f"  {regiao_dict['regiao']}: {len(df_regiao)} dias obtidos da API")
            except Exception as erro:
                print(f"  Aviso: falha na API para {regiao_dict['regiao']} ({erro}). Gerando dados sinteticos.")
                df_regiao = gerar_sintetico(regiao_dict)
            time.sleep(1)
        else:
            df_regiao = gerar_sintetico(regiao_dict)
            print(f"  {regiao_dict['regiao']}: {len(df_regiao)} dias sinteticos")

        partes.append(df_regiao)

    df = pd.concat(partes, ignore_index=True)
    df = _ordenar_colunas(df)

    df.to_csv(caminho_cache, index=False)
    print(f"Dados brutos salvos em {caminho_cache} ({len(df)} linhas).")
    return df


def _extrair_api(regiao_dict):
    """Faz a requisicao a Open-Meteo e devolve o DataFrame diario da regiao."""
    params = {
        "latitude": regiao_dict["latitude"],
        "longitude": regiao_dict["longitude"],
        "start_date": config.DATA_INICIO,
        "end_date": config.DATA_FIM,
        "timezone": "auto",
        "daily": ",".join(config.VARIAVEIS_API),
    }

    resposta = requests.get(config.URL_API, params=params, timeout=60)
    if resposta.status_code != 200:
        raise RuntimeError(f"status HTTP {resposta.status_code}")

    dados = resposta.json()
    if dados.get("error"):
        raise RuntimeError(dados.get("reason", "erro retornado pela API"))

    diario = dados["daily"]
    df = pd.DataFrame(diario)
    df = df.rename(columns=config.MAPA_COLUNAS)
    df = df.rename(columns={"time": "data"})
    return df


def _adicionar_identificacao(df, regiao_dict):
    """Acrescenta as colunas de identificacao da regiao ao DataFrame de medicoes."""
    df = df.copy()
    df["regiao"] = regiao_dict["regiao"]
    df["uf"] = regiao_dict["uf"]
    df["cultura"] = regiao_dict["cultura"]
    df["bioma"] = regiao_dict["bioma"]
    df["latitude"] = regiao_dict["latitude"]
    df["longitude"] = regiao_dict["longitude"]
    return df


def _ordenar_colunas(df):
    """Reordena as colunas no padrao do contrato, mantendo so as que existem."""
    medicao = [c for c in config.COLUNAS_MEDICAO if c in df.columns]
    return df[COLUNAS_IDENTIFICACAO + medicao]


def gerar_sintetico(regiao_dict):
    """Gera uma serie diaria sintetica e realista para uma regiao (modo offline)."""
    indice = _indice_regiao(regiao_dict)
    rng = np.random.default_rng(config.RANDOM_STATE + indice)

    datas = pd.date_range(config.DATA_INICIO, config.DATA_FIM, freq="D")
    n = len(datas)
    dia_do_ano = datas.dayofyear.to_numpy()
    mes = datas.month.to_numpy()

    p = _parametros_clima(regiao_dict)

    # Sazonalidade no hemisferio sul: pico de calor em meados de janeiro,
    # frio em meados de julho.
    estacao = np.cos(2 * np.pi * (dia_do_ano - 15) / 365.25)

    temperatura_media = p["temp_media"] + p["amplitude"] * estacao + rng.normal(0, 1.5, n)
    temperatura_max = temperatura_media + p["folga_dia"] + rng.normal(0, 1.0, n)
    temperatura_min = temperatura_media - p["folga_dia"] + rng.normal(0, 1.0, n)
    temperatura_max = np.maximum(temperatura_max, temperatura_media + 0.5)
    temperatura_min = np.minimum(temperatura_min, temperatura_media - 0.5)

    # Chuva: sorteia se o dia e chuvoso (prob maior na estacao chuvosa) e,
    # em caso positivo, sorteia o volume com distribuicao gamma.
    prob_chuva = np.where(np.isin(mes, p["meses_chuvosos"]), p["prob_chuva_alta"], p["prob_chuva_baixa"])
    dia_chuvoso = rng.random(n) < prob_chuva
    volume = rng.gamma(p["chuva_forma"], p["chuva_escala"], n)
    precipitacao = np.where(dia_chuvoso, volume, 0.0)

    # Radiacao com sazonalidade; nuvens em dias chuvosos reduzem a radiacao.
    radiacao = p["radiacao_base"] + p["radiacao_amp"] * estacao + rng.normal(0, 1.5, n)
    radiacao = radiacao - 4.0 * dia_chuvoso
    radiacao = np.clip(radiacao, 1.0, None)

    # Umidade: maior na estacao chuvosa e nos dias de chuva.
    umidade = p["umidade_base"] + 6.0 * estacao + 8.0 * dia_chuvoso + rng.normal(0, 4.0, n)
    umidade = np.clip(umidade, 25.0, 99.0)

    # ET0 cresce com temperatura e radiacao e cai com umidade.
    et0 = (
        p["et0_base"]
        + 0.10 * (temperatura_media - p["temp_media"])
        + 0.12 * (radiacao - p["radiacao_base"])
        - 0.03 * (umidade - p["umidade_base"])
        + rng.normal(0, 0.4, n)
    )
    et0 = np.clip(et0, 0.3, 12.0)

    vento_max = np.clip(p["vento_base"] + rng.normal(0, 3.0, n), 0.5, None)

    df = pd.DataFrame({
        "regiao": regiao_dict["regiao"],
        "uf": regiao_dict["uf"],
        "cultura": regiao_dict["cultura"],
        "bioma": regiao_dict["bioma"],
        "latitude": regiao_dict["latitude"],
        "longitude": regiao_dict["longitude"],
        "data": datas.strftime("%Y-%m-%d"),
        "temperatura_media": np.round(temperatura_media, 1),
        "temperatura_max": np.round(temperatura_max, 1),
        "temperatura_min": np.round(temperatura_min, 1),
        "precipitacao": np.round(precipitacao, 1),
        "et0": np.round(et0, 2),
        "radiacao": np.round(radiacao, 2),
        "vento_max": np.round(vento_max, 1),
        "umidade": np.round(umidade, 1),
    })
    return _ordenar_colunas(df)


def _indice_regiao(regiao_dict):
    """Retorna o indice da regiao em config.REGIOES (para semear o gerador)."""
    for i, r in enumerate(config.REGIOES):
        if r["regiao"] == regiao_dict["regiao"]:
            return i
    return 0


def _parametros_clima(regiao_dict):
    """Define os parametros climaticos sinteticos conforme o bioma da regiao."""
    bioma = regiao_dict["bioma"]
    todos_os_meses = list(range(1, 13))
    estacao_chuvosa = [10, 11, 12, 1, 2, 3]

    if "Semiarido" in bioma:
        # Quente o ano todo, chuva baixa e concentrada no inicio do ano,
        # ET0 e radiacao altas, umidade baixa.
        return {
            "temp_media": 27.0, "amplitude": 2.5, "folga_dia": 6.5,
            "meses_chuvosos": [1, 2, 3, 4],
            "prob_chuva_alta": 0.22, "prob_chuva_baixa": 0.02,
            "chuva_forma": 1.2, "chuva_escala": 7.0,
            "et0_base": 5.5, "radiacao_base": 21.0, "radiacao_amp": 2.0,
            "umidade_base": 58.0, "vento_base": 14.0,
        }

    if "Cerrado" in bioma:
        # Quente, com estacao chuvosa (out-mar) e seca bem marcadas.
        return {
            "temp_media": 25.0, "amplitude": 3.0, "folga_dia": 6.0,
            "meses_chuvosos": estacao_chuvosa,
            "prob_chuva_alta": 0.45, "prob_chuva_baixa": 0.03,
            "chuva_forma": 1.5, "chuva_escala": 9.0,
            "et0_base": 4.6, "radiacao_base": 19.5, "radiacao_amp": 2.0,
            "umidade_base": 67.0, "vento_base": 10.0,
        }

    if "Subtropical" in bioma:
        # Mais frio, inverno frio, chuva bem distribuida ao longo do ano.
        return {
            "temp_media": 18.0, "amplitude": 6.5, "folga_dia": 5.5,
            "meses_chuvosos": todos_os_meses,
            "prob_chuva_alta": 0.32, "prob_chuva_baixa": 0.32,
            "chuva_forma": 1.4, "chuva_escala": 9.0,
            "et0_base": 3.4, "radiacao_base": 16.0, "radiacao_amp": 3.0,
            "umidade_base": 74.0, "vento_base": 12.0,
        }

    if "Sul de Minas" in bioma:
        # Ameno (cafe), intermediario e com inverno mais suave.
        return {
            "temp_media": 20.5, "amplitude": 4.5, "folga_dia": 6.0,
            "meses_chuvosos": estacao_chuvosa,
            "prob_chuva_alta": 0.40, "prob_chuva_baixa": 0.06,
            "chuva_forma": 1.4, "chuva_escala": 9.0,
            "et0_base": 3.9, "radiacao_base": 17.5, "radiacao_amp": 2.5,
            "umidade_base": 71.0, "vento_base": 8.0,
        }

    # Tropical (Ribeirao Preto) e demais casos intermediarios.
    return {
        "temp_media": 23.0, "amplitude": 4.0, "folga_dia": 6.0,
        "meses_chuvosos": estacao_chuvosa,
        "prob_chuva_alta": 0.42, "prob_chuva_baixa": 0.07,
        "chuva_forma": 1.5, "chuva_escala": 9.5,
        "et0_base": 4.4, "radiacao_base": 18.5, "radiacao_amp": 2.5,
        "umidade_base": 69.0, "vento_base": 9.0,
    }

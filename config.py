"""
Configuracoes centrais do projeto.

Este arquivo concentra tudo o que pode ser ajustado sem mexer na logica do
pipeline: regioes analisadas, periodo de extracao, variaveis da API, limiares
das variaveis derivadas, nomes de colunas, caminhos de saida e a flag que
liga/desliga o uso de dados reais. Os demais modulos importam daqui, de modo
que existe um unico lugar para conferir e alterar parametros.
"""

from pathlib import Path

# ---------------------------------------------------------------------------
# Flags gerais
# ---------------------------------------------------------------------------

# Se True, busca os dados na API Open-Meteo. Se False (ou se a API falhar),
# o pipeline gera dados sinteticos realistas com o mesmo formato, garantindo
# que o projeto rode mesmo sem internet.
USAR_DADOS_REAIS = True

# Semente fixa usada em todo algoritmo com aleatoriedade, para que os
# resultados sejam sempre reproduziveis.
RANDOM_STATE = 42

# ---------------------------------------------------------------------------
# Periodo de extracao (25 anos completos; o ano corrente fica de fora porque
# a reanalise ERA5 tem alguns dias de atraso)
# ---------------------------------------------------------------------------

DATA_INICIO = "2000-01-01"
DATA_FIM = "2024-12-31"

# ---------------------------------------------------------------------------
# Fonte de dados: Open-Meteo - Historical Weather API (gratuita, sem chave)
# ---------------------------------------------------------------------------

URL_API = "https://archive-api.open-meteo.com/v1/archive"

# Variaveis diarias pedidas a API (nomes exatos da documentacao).
VARIAVEIS_API = [
    "temperature_2m_mean",
    "temperature_2m_max",
    "temperature_2m_min",
    "precipitation_sum",
    "et0_fao_evapotranspiration",
    "shortwave_radiation_sum",
    "wind_speed_10m_max",
    "relative_humidity_2m_mean",
]

# Traducao dos nomes da API para os nomes usados no projeto (em portugues).
# A ordem aqui tambem define a ordem das colunas no DataFrame bruto.
MAPA_COLUNAS = {
    "temperature_2m_mean": "temperatura_media",
    "temperature_2m_max": "temperatura_max",
    "temperature_2m_min": "temperatura_min",
    "precipitation_sum": "precipitacao",
    "et0_fao_evapotranspiration": "et0",
    "shortwave_radiation_sum": "radiacao",
    "wind_speed_10m_max": "vento_max",
    "relative_humidity_2m_mean": "umidade",
}

# Lista das colunas de medicao diaria, ja em portugues.
COLUNAS_MEDICAO = list(MAPA_COLUNAS.values())

# ---------------------------------------------------------------------------
# Regioes agricolas analisadas
# Escolhidas para cobrir o maior leque de climas possivel (bom para a
# clusterizacao). Adicione aqui a sua cidade/regiao de interesse, se quiser.
# ---------------------------------------------------------------------------

REGIOES = [
    {"regiao": "Sorriso",        "uf": "MT", "cultura": "Soja/Milho",            "bioma": "Cerrado",            "latitude": -12.5453, "longitude": -55.7211},
    {"regiao": "Petrolina",      "uf": "PE", "cultura": "Fruticultura irrigada", "bioma": "Semiarido",         "latitude": -9.3891,  "longitude": -40.5030},
    {"regiao": "Passo Fundo",    "uf": "RS", "cultura": "Trigo/Soja",            "bioma": "Subtropical",       "latitude": -28.2628, "longitude": -52.4067},
    {"regiao": "Ribeirao Preto", "uf": "SP", "cultura": "Cana-de-acucar",        "bioma": "Tropical",          "latitude": -21.1775, "longitude": -47.8103},
    {"regiao": "Barreiras",      "uf": "BA", "cultura": "Graos (MATOPIBA)",      "bioma": "Cerrado",           "latitude": -12.1528, "longitude": -44.9900},
    {"regiao": "Varginha",       "uf": "MG", "cultura": "Cafe",                  "bioma": "Sul de Minas",      "latitude": -21.5510, "longitude": -45.4309},
    {"regiao": "Rio Verde",      "uf": "GO", "cultura": "Soja/Milho",            "bioma": "Cerrado",           "latitude": -17.7975, "longitude": -50.9264},
    {"regiao": "Chapeco",        "uf": "SC", "cultura": "Milho",                 "bioma": "Subtropical",       "latitude": -27.1004, "longitude": -52.6152},
    {"regiao": "Mossoro",        "uf": "RN", "cultura": "Melao/Fruticultura",    "bioma": "Semiarido",         "latitude": -5.1875,  "longitude": -37.3441},
    {"regiao": "Dourados",       "uf": "MS", "cultura": "Soja/Milho",            "bioma": "Cerrado/transicao", "latitude": -22.2231, "longitude": -54.8120},
]

# ---------------------------------------------------------------------------
# Parametros das variaveis derivadas (engenharia de atributos)
# ---------------------------------------------------------------------------

# Temperatura base para o calculo de graus-dia de crescimento (GDD).
TBASE_GDD = 10.0

# Um dia e considerado "seco" quando chove menos que este valor (mm).
LIMIAR_DIA_SECO = 1.0

# Um mes e considerado "seco" quando a chuva total fica abaixo deste valor (mm).
LIMIAR_MES_SECO = 50.0

# ---------------------------------------------------------------------------
# Conjuntos de variaveis usados na mineracao
# ---------------------------------------------------------------------------

# Atributos do perfil climatico usados na clusterizacao (descrevem o clima da
# regiao; latitude/longitude ficam de fora por serem geograficos, nao
# climaticos).
FEATURES_CLUSTER = [
    "temperatura_media",
    "amplitude_termica",
    "precipitacao_total",
    "et0_total",
    "balanco_hidrico",
    "indice_sazonalidade_chuva",
    "meses_secos",
    "meses_deficit",
    "gdd_anual",
    "radiacao_media",
    "umidade_media",
]

# Atributos preditores da classificacao. Importante: nao incluem chuva nem
# nada derivado dela (balanco hidrico, meses secos, meses de deficit,
# sazonalidade), para evitar vazamento de dados, ja que o alvo e definido a
# partir da chuva total anual.
FEATURES_CLASSIFICACAO = [
    "temperatura_media",
    "amplitude_termica",
    "et0_total",
    "radiacao_media",
    "umidade_media",
    "gdd_anual",
]

# Nome da coluna alvo da classificacao e suas classes.
ALVO_CLASSIFICACAO = "regime_hidrico"
CLASSES_REGIME = ["seco", "normal", "chuvoso"]

# Faixa de k testada na escolha do numero de clusters (k-Means).
K_MIN = 2
K_MAX = 6

# Suporte minimo do Apriori (regras de associacao).
SUPORTE_MINIMO = 0.05

# ---------------------------------------------------------------------------
# Caminhos de arquivos e pastas
# ---------------------------------------------------------------------------

RAIZ = Path(__file__).resolve().parent

PASTA_DADOS = RAIZ / "data"
PASTA_BRUTO = PASTA_DADOS / "raw"
PASTA_PROCESSADO = PASTA_DADOS / "processed"

PASTA_SAIDA = RAIZ / "outputs"
PASTA_FIGURAS = PASTA_SAIDA / "figuras"

CAMINHO_DB = PASTA_SAIDA / "clima_agro.db"

# Caches separados por modo: assim a flag USAR_DADOS_REAIS sempre escolhe a
# fonte certa, mesmo que o cache do outro modo ja exista.
CAMINHO_BRUTO = PASTA_BRUTO / "clima_diario_bruto.csv"
CAMINHO_BRUTO_SINTETICO = PASTA_BRUTO / "clima_diario_sintetico.csv"

CAMINHO_RELATORIO_MD = PASTA_SAIDA / "relatorio.md"
CAMINHO_RELATORIO_HTML = PASTA_SAIDA / "relatorio.html"

# Nomes dos arquivos de figura. viz.py grava e report.py referencia por estas
# mesmas chaves, evitando divergencia de nomes.
FIGURAS = {
    "climograma": "climograma.png",
    "pca_clusters": "pca_clusters.png",
    "dendrograma": "dendrograma.png",
    "cotovelo_silhueta": "cotovelo_silhueta.png",
    "heatmap_correlacao": "heatmap_correlacao.png",
    "matriz_confusao": "matriz_confusao.png",
    "importancia_variaveis": "importancia_variaveis.png",
    "tendencia_temperatura": "tendencia_temperatura.png",
    "painel_resumo": "painel_resumo.png",
}


def caminho_cache():
    """Retorna o arquivo de cache do modo atual (real ou sintetico)."""
    return CAMINHO_BRUTO if USAR_DADOS_REAIS else CAMINHO_BRUTO_SINTETICO


def garantir_pastas():
    """Cria as pastas de dados e saida caso ainda nao existam."""
    for pasta in (PASTA_BRUTO, PASTA_PROCESSADO, PASTA_FIGURAS):
        pasta.mkdir(parents=True, exist_ok=True)

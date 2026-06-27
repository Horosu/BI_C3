"""
Etapa de visualizacao do pipeline.

Gera os graficos do projeto a partir das tabelas e dos resultados da mineracao
e salva os arquivos PNG na pasta de figuras definida em config.
"""

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Patch
from matplotlib.lines import Line2D

import numpy as np
import seaborn as sns
from scipy.cluster.hierarchy import dendrogram

import config


MESES_NOME = ["Jan", "Fev", "Mar", "Abr", "Mai", "Jun",
              "Jul", "Ago", "Set", "Out", "Nov", "Dez"]

COR_CHUVA = "#4c9be8"
COR_TEMP = "#d1495b"


def _salvar(fig, chave):
    """Aplica layout, salva a figura pela chave de config.FIGURAS e fecha."""
    fig.tight_layout()
    caminho = config.PASTA_FIGURAS / config.FIGURAS[chave]
    fig.savefig(caminho, dpi=120, bbox_inches="tight")
    plt.close(fig)
    return str(caminho)


def _regioes_ordenadas(df):
    """Devolve as regioes presentes em df na ordem definida em config.REGIOES."""
    ordem = [r["regiao"] for r in config.REGIOES]
    presentes = list(df["regiao"].unique())
    return [r for r in ordem if r in presentes]


def _grade(n):
    """Calcula numero de linhas e colunas para uma grade de n subplots."""
    if n <= 0:
        return 1, 1
    ncols = 3 if n >= 3 else n
    nrows = int(np.ceil(n / ncols))
    return nrows, ncols


def _desligar_sobrando(axes, usados):
    """Esconde os eixos que sobraram numa grade de subplots."""
    for i in range(usados, len(axes)):
        axes[i].axis("off")


def _desenhar_pca(ax, pca_coords, variancia):
    """Desenha a dispersao PCA colorida por cluster num eixo ja existente."""
    clusters = sorted(pca_coords["cluster"].unique())
    paleta = sns.color_palette("Set2", max(len(clusters), 1))
    for cor, cl in zip(paleta, clusters):
        sub = pca_coords[pca_coords["cluster"] == cl]
        ax.scatter(sub["pc1"], sub["pc2"], color=cor, s=70,
                   edgecolor="white", label=f"Cluster {cl}")
    for _, linha in pca_coords.iterrows():
        ax.annotate(linha["regiao"], (linha["pc1"], linha["pc2"]),
                    fontsize=8, xytext=(4, 4), textcoords="offset points")

    var1 = variancia[0] * 100 if len(variancia) > 0 else 0.0
    var2 = variancia[1] * 100 if len(variancia) > 1 else 0.0
    ax.set_xlabel(f"PC1 ({var1:.1f}% da variância)")
    ax.set_ylabel(f"PC2 ({var2:.1f}% da variância)")
    ax.legend(loc="best", fontsize=8)


def _figura_climograma(mensal):
    """Climograma por regiao: chuva mensal em barras e temperatura em linha."""
    clim = mensal.groupby(["regiao", "mes"]).agg(
        chuva=("precipitacao_total", "mean"),
        temp=("temperatura_media", "mean"),
    ).reset_index()

    regioes = _regioes_ordenadas(clim)
    nrows, ncols = _grade(len(regioes))
    fig, axes = plt.subplots(nrows, ncols, figsize=(ncols * 4.2, nrows * 3.0))
    axes = np.atleast_1d(axes).ravel()

    for i, regiao in enumerate(regioes):
        ax = axes[i]
        sub = clim[clim["regiao"] == regiao].sort_values("mes")
        ax.bar(sub["mes"], sub["chuva"], color=COR_CHUVA, width=0.7)
        ax.set_title(regiao, fontsize=10)
        ax.set_xticks(range(1, 13))
        ax.set_xticklabels(MESES_NOME, rotation=45, fontsize=7)
        ax.set_ylabel("Chuva (mm)", fontsize=8)

        eixo_temp = ax.twinx()
        eixo_temp.plot(sub["mes"], sub["temp"], color=COR_TEMP, marker="o",
                       markersize=3, linewidth=1.5)
        eixo_temp.set_ylabel("Temp (°C)", fontsize=8)

    _desligar_sobrando(axes, len(regioes))

    handles = [Patch(color=COR_CHUVA, label="Chuva mensal (mm)"),
               Line2D([0], [0], color=COR_TEMP, marker="o",
                      label="Temperatura média (°C)")]
    fig.legend(handles=handles, loc="upper right", fontsize=9)
    fig.suptitle("Climograma das regioes (media de longo prazo)", y=1.02)
    return _salvar(fig, "climograma")


def _figura_pca_clusters(cluster):
    """Dispersao das regioes nas duas primeiras componentes principais."""
    fig, ax = plt.subplots(figsize=(8, 6))
    _desenhar_pca(ax, cluster["pca_coords"], cluster["variancia_pca"])
    ax.set_title("Clusters de regioes no espaço PCA")
    return _salvar(fig, "pca_clusters")


def _figura_dendrograma(cluster):
    """Dendrograma da clusterizacao hierarquica (metodo de Ward)."""
    fig, ax = plt.subplots(figsize=(9, 6))
    dendrogram(cluster["linkage"], labels=cluster["rotulos_regioes"], ax=ax)
    ax.set_title("Dendrograma das regioes (agrupamento hierárquico - Ward)")
    ax.set_xlabel("Regiao")
    ax.set_ylabel("Distância")
    plt.setp(ax.get_xticklabels(), rotation=45, ha="right", fontsize=9)
    return _salvar(fig, "dendrograma")


def _figura_cotovelo_silhueta(cluster):
    """Metodo do cotovelo (inercia) e silhueta para escolha do k."""
    metricas = cluster["metricas_k"].sort_values("k")
    k_escolhido = cluster["k_escolhido"]

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11, 4.5))

    ax1.plot(metricas["k"], metricas["inercia"], marker="o", color="#3b7dd8")
    ax1.axvline(k_escolhido, color="gray", linestyle="--")
    ax1.set_title("Método do cotovelo")
    ax1.set_xlabel("Numero de clusters (k)")
    ax1.set_ylabel("Inércia")
    ax1.set_xticks(metricas["k"])

    ax2.plot(metricas["k"], metricas["silhueta"], marker="o", color="#2a9d8f")
    ax2.axvline(k_escolhido, color="gray", linestyle="--",
                label=f"k escolhido = {k_escolhido}")
    ax2.set_title("Coeficiente de silhueta")
    ax2.set_xlabel("Numero de clusters (k)")
    ax2.set_ylabel("Silhueta média")
    ax2.set_xticks(metricas["k"])
    ax2.legend(loc="best", fontsize=9)

    return _salvar(fig, "cotovelo_silhueta")


def _figura_heatmap_correlacao(perfil):
    """Mapa de calor da correlacao entre as variaveis climaticas do perfil."""
    colunas = [c for c in config.FEATURES_CLUSTER if c in perfil.columns]
    correlacao = perfil[colunas].corr()

    fig, ax = plt.subplots(figsize=(9, 8))
    sns.heatmap(correlacao, annot=True, fmt=".2f", cmap="coolwarm",
                center=0, vmin=-1, vmax=1, square=True,
                cbar_kws={"shrink": 0.8}, ax=ax)
    ax.set_title("Correlação entre as variáveis climáticas")
    plt.setp(ax.get_xticklabels(), rotation=45, ha="right", fontsize=8)
    plt.setp(ax.get_yticklabels(), fontsize=8)
    return _salvar(fig, "heatmap_correlacao")


def _figura_matriz_confusao(classificacao):
    """Matriz de confusao do melhor classificador."""
    matriz = np.asarray(classificacao["matriz_confusao"]).astype(int)
    classes = classificacao["classes"]
    melhor = classificacao["melhor_modelo"]

    fig, ax = plt.subplots(figsize=(6, 5))
    sns.heatmap(matriz, annot=True, fmt="d", cmap="Blues",
                xticklabels=classes, yticklabels=classes, cbar=False, ax=ax)
    ax.set_title(f"Matriz de confusão - {melhor}")
    ax.set_xlabel("Classe prevista")
    ax.set_ylabel("Classe real")
    return _salvar(fig, "matriz_confusao")


def _figura_importancia(classificacao):
    """Importancia das variaveis na arvore de decisao."""
    importancia = classificacao["importancia_variaveis"].sort_values("importancia")

    fig, ax = plt.subplots(figsize=(8, 5))
    ax.barh(importancia["variavel"], importancia["importancia"], color="#5b8c5a")
    ax.set_title("Importância das variáveis (Árvore de Decisão)")
    ax.set_xlabel("Importância")
    ax.set_ylabel("Variável")
    return _salvar(fig, "importancia_variaveis")


def _figura_tendencia(anual):
    """Tendencia da temperatura anual por regiao com reta de regressao."""
    regioes = _regioes_ordenadas(anual)
    nrows, ncols = _grade(len(regioes))
    fig, axes = plt.subplots(nrows, ncols, figsize=(ncols * 4.2, nrows * 3.0))
    axes = np.atleast_1d(axes).ravel()

    inclinacoes = []
    for i, regiao in enumerate(regioes):
        ax = axes[i]
        sub = anual[anual["regiao"] == regiao].sort_values("ano")
        x = sub["ano"].values
        y = sub["temperatura_media"].values
        ax.plot(x, y, color="#888888", marker="o", markersize=3,
                linewidth=1, label="Observado")

        if len(x) >= 2:
            coef = np.polyfit(x, y, 1)
            ax.plot(x, np.polyval(coef, x), color=COR_TEMP, linewidth=2,
                    label="Tendência")
            inclinacoes.append(coef[0] * 10)

        ax.set_title(regiao, fontsize=10)
        ax.set_xlabel("Ano", fontsize=8)
        ax.set_ylabel("Temp (°C)", fontsize=8)
        ax.tick_params(labelsize=7)

    _desligar_sobrando(axes, len(regioes))

    media_decada = np.mean(inclinacoes) if inclinacoes else 0.0
    fig.suptitle(
        f"Tendência da temperatura média anual "
        f"(inclinação média: {media_decada:+.2f} °C/década)",
        y=1.02,
    )
    return _salvar(fig, "tendencia_temperatura")


def _painel_balanco(ax, perfil):
    """Ranking do balanco hidrico medio por regiao."""
    dados = perfil.sort_values("balanco_hidrico")
    cores = [COR_TEMP if v < 0 else COR_CHUVA for v in dados["balanco_hidrico"]]
    ax.barh(dados["regiao"], dados["balanco_hidrico"], color=cores)
    ax.axvline(0, color="gray", linewidth=1)
    ax.set_title("Balanço hídrico médio por regiao")
    ax.set_xlabel("Balanço hídrico (mm/ano)")
    ax.tick_params(labelsize=8)


def _painel_metricas(ax, classificacao):
    """Comparacao de acuracia e F1 entre os classificadores."""
    tabela = classificacao["tabela_metricas"]
    dados = tabela.melt(id_vars="modelo", value_vars=["acuracia", "f1"],
                        var_name="metrica", value_name="valor")
    sns.barplot(data=dados, x="modelo", y="valor", hue="metrica", ax=ax)
    ax.set_title("Desempenho dos classificadores")
    ax.set_xlabel("Modelo")
    ax.set_ylabel("Valor")
    ax.set_ylim(0, 1)
    ax.legend(title="Métrica", fontsize=8)
    plt.setp(ax.get_xticklabels(), rotation=15, fontsize=8)


def _painel_tendencia(ax, anual):
    """Temperatura media de todas as regioes ao longo dos anos."""
    serie = anual.groupby("ano").agg(temp=("temperatura_media", "mean")).reset_index()
    x = serie["ano"].values
    y = serie["temp"].values
    ax.plot(x, y, color="#888888", marker="o", markersize=3, label="Média geral")
    if len(x) >= 2:
        coef = np.polyfit(x, y, 1)
        ax.plot(x, np.polyval(coef, x), color=COR_TEMP, linewidth=2,
                label=f"Tendência ({coef[0] * 10:+.2f} °C/década)")
    ax.set_title("Tendência média de temperatura")
    ax.set_xlabel("Ano")
    ax.set_ylabel("Temperatura (°C)")
    ax.legend(fontsize=8)


def _figura_painel_resumo(tabelas, resultados):
    """Painel 2x2 com os principais achados do projeto."""
    fig, axes = plt.subplots(2, 2, figsize=(14, 11))

    _desenhar_pca(axes[0, 0], resultados["cluster"]["pca_coords"],
                  resultados["cluster"]["variancia_pca"])
    axes[0, 0].set_title("Agrupamento das regioes (PCA)")

    _painel_balanco(axes[0, 1], tabelas["perfil"])
    _painel_metricas(axes[1, 0], resultados["classificacao"])
    _painel_tendencia(axes[1, 1], tabelas["anual"])

    fig.suptitle("Painel resumo - Clima e Agricultura", fontsize=15, y=1.01)
    return _salvar(fig, "painel_resumo")


def executar(tabelas, resultados):
    """Gera todas as figuras e retorna um dict {chave: caminho do arquivo}."""
    sns.set_theme(style="whitegrid")
    config.garantir_pastas()

    cluster = resultados["cluster"]
    classificacao = resultados["classificacao"]

    caminhos = {}
    caminhos["climograma"] = _figura_climograma(tabelas["mensal"])
    caminhos["pca_clusters"] = _figura_pca_clusters(cluster)
    caminhos["dendrograma"] = _figura_dendrograma(cluster)
    caminhos["cotovelo_silhueta"] = _figura_cotovelo_silhueta(cluster)
    caminhos["heatmap_correlacao"] = _figura_heatmap_correlacao(tabelas["perfil"])
    caminhos["matriz_confusao"] = _figura_matriz_confusao(classificacao)
    caminhos["importancia_variaveis"] = _figura_importancia(classificacao)
    caminhos["tendencia_temperatura"] = _figura_tendencia(tabelas["anual"])
    caminhos["painel_resumo"] = _figura_painel_resumo(tabelas, resultados)

    print(f"  {len(caminhos)} figuras geradas em {config.PASTA_FIGURAS}")
    return caminhos

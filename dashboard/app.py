"""
Dashboard interativo (opcional) do projeto.

Le o Data Warehouse gerado pelo pipeline e mostra um painel explicado: visao
geral com numeros-resumo, as zonas climaticas (clusters) com leitura
agronomica, a ficha da regiao escolhida e o climograma. Nao faz parte da
rubrica obrigatoria.

Como rodar:
    pip install streamlit
    streamlit run dashboard/app.py

Rode antes o pipeline (python main.py) para que o banco exista.
"""

import sqlite3
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd
import streamlit as st

# Permite importar o config.py da raiz do projeto.
RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
import config

MESES_NOME = ["Jan", "Fev", "Mar", "Abr", "Mai", "Jun",
              "Jul", "Ago", "Set", "Out", "Nov", "Dez"]


def carregar_tabela(nome):
    """Le uma tabela do Data Warehouse SQLite e devolve um DataFrame."""
    with sqlite3.connect(config.CAMINHO_DB) as con:
        return pd.read_sql(f"SELECT * FROM {nome}", con)


def figura_climograma(mensal_regiao, nome_regiao):
    """Monta o climograma da regiao: chuva em barras e temperatura em linha."""
    por_mes = mensal_regiao.groupby("mes").agg(
        chuva=("precipitacao_total", "mean"),
        temp=("temperatura_media", "mean"),
    ).reindex(range(1, 13))

    fig, ax_chuva = plt.subplots(figsize=(8, 4))
    ax_chuva.bar(range(1, 13), por_mes["chuva"], color="#4c9be8", width=0.7)
    ax_chuva.set_ylabel("Chuva mensal (mm)", color="#4c9be8")
    ax_chuva.set_xticks(range(1, 13))
    ax_chuva.set_xticklabels(MESES_NOME)

    ax_temp = ax_chuva.twinx()
    ax_temp.plot(range(1, 13), por_mes["temp"], color="#d1495b", marker="o")
    ax_temp.set_ylabel("Temperatura media (C)", color="#d1495b")

    ax_chuva.set_title(f"Climograma - {nome_regiao}")
    fig.tight_layout()
    return fig


def main():
    st.set_page_config(page_title="Clima x Agro - Painel", layout="wide")

    if not config.CAMINHO_DB.exists():
        st.error("Banco nao encontrado. Rode antes: python main.py")
        return

    perfil = carregar_tabela("perfil_regiao")
    mensal = carregar_tabela("clima_mensal")
    anual = carregar_tabela("clima_anual")
    zonas = carregar_tabela("dim_cluster")

    st.title("Zonas climaticas do agronegocio brasileiro")
    st.markdown(
        "Este painel resume o perfil climatico de regioes agricolas do Brasil e "
        "as agrupa em **zonas climaticas** (clusters) com leitura agronomica. "
        "Use os filtros na barra lateral para explorar uma zona ou uma regiao."
    )

    # Numeros gerais do conjunto de dados.
    st.subheader("Visao geral")
    col1, col2, col3, col4 = st.columns(4)
    col1.metric("Regioes analisadas", perfil["regiao"].nunique())
    col2.metric("Zonas climaticas", int(zonas["cluster"].nunique()))
    col3.metric("Anos de dados", int(anual["ano"].nunique()))
    col4.metric("Temperatura media geral", f"{perfil['temperatura_media'].mean():.1f} C")
    st.caption("Medias e contagens gerais do conjunto de dados usado na analise.")

    # Filtros na barra lateral.
    st.sidebar.header("Filtros")
    clusters = sorted(perfil["cluster"].dropna().unique().tolist())
    escolhidos = st.sidebar.multiselect("Zonas (cluster)", clusters, default=clusters)
    perfil_f = perfil[perfil["cluster"].isin(escolhidos)]
    if perfil_f.empty:
        st.warning("Selecione ao menos uma zona para continuar.")
        return
    regiao_sel = st.sidebar.selectbox("Regiao em detalhe", perfil_f["regiao"].tolist())

    # Zonas climaticas com a interpretacao agronomica.
    st.subheader("Zonas climaticas e o que cada uma significa")
    st.markdown(
        "Cada zona reune regioes de clima parecido (resultado da clusterizacao). "
        "A coluna **Interpretacao** traz a leitura agronomica do grupo: o que "
        "aquele clima costuma exigir no campo."
    )
    zonas_show = zonas.rename(columns={
        "zona": "Zona", "regioes": "Regioes", "n_regioes": "N regioes",
        "temperatura_media": "Temp. media (C)", "precipitacao_total": "Chuva anual (mm)",
        "balanco_hidrico": "Balanco hidrico (mm)", "meses_secos": "Meses secos",
        "interpretacao": "Interpretacao",
    })
    colunas_zona = ["Zona", "Regioes", "Temp. media (C)", "Chuva anual (mm)",
                    "Balanco hidrico (mm)", "Meses secos", "Interpretacao"]
    st.dataframe(zonas_show[colunas_zona], use_container_width=True, hide_index=True)

    # Mapa das regioes filtradas.
    st.subheader("Mapa das regioes")
    st.caption("Cada ponto e uma regiao produtora analisada.")
    mapa = perfil_f[["latitude", "longitude"]].rename(
        columns={"latitude": "lat", "longitude": "lon"}
    )
    st.map(mapa)

    # Ficha resumida da regiao escolhida.
    regiao = perfil[perfil["regiao"] == regiao_sel].iloc[0]
    zona_regiao = zonas[zonas["cluster"] == regiao["cluster"]].iloc[0]

    st.subheader(f"Ficha da regiao: {regiao_sel} ({regiao['uf']})")
    st.markdown(
        f"Cultura principal: **{regiao['cultura']}**  |  "
        f"Bioma: **{regiao['bioma']}**  |  "
        f"Zona climatica: **{zona_regiao['zona']}**"
    )
    met1, met2, met3, met4 = st.columns(4)
    met1.metric("Temperatura media", f"{regiao['temperatura_media']:.1f} C")
    met2.metric("Chuva anual", f"{regiao['precipitacao_total']:.0f} mm")
    met3.metric("Balanco hidrico", f"{regiao['balanco_hidrico']:.0f} mm")
    met4.metric("Meses secos por ano", f"{regiao['meses_secos']:.1f}")
    st.info(f"Leitura da zona: {zona_regiao['interpretacao']}")

    # Climograma da regiao escolhida.
    st.subheader(f"Climograma de {regiao_sel}")
    st.caption(
        "Como ler: as barras azuis sao a chuva media de cada mes (mm) e a linha "
        "vermelha e a temperatura media (C). O grafico revela as estacoes seca e "
        "chuvosa da regiao."
    )
    clima_regiao = mensal[mensal["regiao"] == regiao_sel]
    st.pyplot(figura_climograma(clima_regiao, regiao_sel))

    # Tabela completa, recolhida para nao poluir a tela.
    with st.expander("Ver tabela completa de perfis climaticos"):
        st.dataframe(perfil_f, use_container_width=True, hide_index=True)


if __name__ == "__main__":
    main()

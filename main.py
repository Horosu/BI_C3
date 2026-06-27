"""
Orquestrador do pipeline KDD.

Executa, na ordem, todas as etapas do processo de descoberta de conhecimento:
Extract -> Transform -> Load -> Mineracao -> Visualizacao -> Relatorio.
Basta rodar `python main.py`. Os parametros estao em config.py (inclusive a
flag USAR_DADOS_REAIS, que permite rodar offline com dados sinteticos).
"""

import time

import config
from src import extract, transform, load, mining, viz, report


def cabecalho(numero, titulo):
    """Imprime um separador de etapa no terminal para acompanhar o progresso."""
    print("\n" + "=" * 70)
    print(f"ETAPA {numero} - {titulo}")
    print("=" * 70)


def main():
    inicio = time.time()
    config.garantir_pastas()

    print("Projeto C3 - Pipeline de ETL + Mineracao de Dados Climaticos (Agro)")
    print(f"Modo de dados: {'REAIS (Open-Meteo)' if config.USAR_DADOS_REAIS else 'SINTETICOS (offline)'}")

    cabecalho(1, "EXTRACT - extracao dos dados climaticos")
    df_diario = extract.executar()

    cabecalho(2, "TRANSFORM - limpeza, variaveis derivadas e agregacoes")
    tabelas = transform.executar(df_diario)

    cabecalho(3, "LOAD - carga no Data Warehouse (SQLite)")
    load.executar(tabelas)

    cabecalho(4, "MINERACAO - clusterizacao, classificacao e regras de associacao")
    resultados = mining.executar(tabelas)
    load.salvar_clusters(
        resultados["cluster"]["perfil_rotulado"],
        resultados["cluster"]["interpretacao"],
    )

    cabecalho(5, "VISUALIZACAO - geracao dos graficos")
    figuras = viz.executar(tabelas, resultados)

    cabecalho(6, "RELATORIO - montagem do relatorio final")
    report.executar(tabelas, resultados, figuras)

    minutos = (time.time() - inicio) / 60
    print("\n" + "=" * 70)
    print(f"Pipeline concluido em {minutos:.1f} min.")
    print(f"Banco de dados: {config.CAMINHO_DB}")
    print(f"Figuras: {config.PASTA_FIGURAS}")
    print(f"Relatorio: {config.CAMINHO_RELATORIO_HTML}")
    print("=" * 70)


if __name__ == "__main__":
    main()

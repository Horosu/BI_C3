"""
Relatorio final do pipeline (CRISP-DM) em Markdown e HTML.

Monta um unico relatorio a partir das tabelas e dos resultados da mineracao,
escrevendo as duas versoes (Markdown e HTML) ao mesmo tempo. Nao usa nenhuma
biblioteca externa de markdown: o conteudo e construido com pequenos helpers
que devolvem, para cada bloco, a versao Markdown e a versao HTML.
"""

import pandas as pd

import config


# CSS embutido simples e sobrio usado no relatorio HTML.
CSS = """
body { font-family: Arial, Helvetica, sans-serif; margin: 40px; color: #222; line-height: 1.55; }
h1, h2, h3 { color: #1a3b5d; }
h1 { border-bottom: 2px solid #1a3b5d; padding-bottom: 6px; }
table { border-collapse: collapse; margin: 14px 0; }
th, td { border: 1px solid #999; padding: 6px 10px; text-align: left; }
th { background: #e8eef7; }
img { max-width: 100%; height: auto; display: block; margin: 14px 0; }
.legenda { font-size: 0.9em; color: #555; margin-top: 2px; }
hr { border: none; border-top: 1px solid #ccc; margin: 28px 0; }
ul { margin: 8px 0; }
"""


# ---------------------------------------------------------------------------
# Helpers de formatacao
# ---------------------------------------------------------------------------

def escapar(texto):
    """Escapa os caracteres especiais de HTML em um texto."""
    texto = str(texto)
    texto = texto.replace("&", "&amp;")
    texto = texto.replace("<", "&lt;")
    texto = texto.replace(">", "&gt;")
    return texto


def formatar_valor(valor, casas=2):
    """Converte um valor em texto, arredondando numeros decimais."""
    if isinstance(valor, float):
        return f"{valor:.{casas}f}"
    return str(valor)


def formatar_numeros(df, casas=2):
    """Devolve uma copia do DataFrame com as colunas decimais arredondadas."""
    copia = df.copy()
    for coluna in copia.columns:
        if pd.api.types.is_float_dtype(copia[coluna]):
            copia[coluna] = copia[coluna].round(casas)
    return copia


def formatar_itens(conjunto):
    """Transforma um conjunto de itens (frozenset do Apriori) em texto legivel."""
    try:
        return ", ".join(str(item) for item in conjunto)
    except TypeError:
        return str(conjunto)


# ---------------------------------------------------------------------------
# Helpers de blocos: cada um retorna (markdown, html)
# ---------------------------------------------------------------------------

def titulo(nivel, texto):
    md = "#" * nivel + " " + texto
    html = f"<h{nivel}>{escapar(texto)}</h{nivel}>"
    return (md, html)


def paragrafo(texto):
    md = texto
    html = "<p>" + escapar(texto) + "</p>"
    return (md, html)


def lista(itens):
    md = "\n".join("- " + item for item in itens)
    html = "<ul>" + "".join("<li>" + escapar(item) + "</li>" for item in itens) + "</ul>"
    return (md, html)


def separador():
    return ("---", "<hr>")


def imagem(caminho_rel, legenda):
    md = f"![{legenda}]({caminho_rel})"
    if legenda:
        md += f"\n\n*{legenda}*"
    html = f'<img src="{caminho_rel}" alt="{escapar(legenda)}">'
    if legenda:
        html += f'<p class="legenda">{escapar(legenda)}</p>'
    return (md, html)


def df_para_md(df, incluir_indice=False, nome_indice="", casas=2):
    """Monta uma tabela Markdown a partir de um DataFrame (sem usar to_html)."""
    colunas = list(df.columns)
    cabecalho = list(colunas)
    if incluir_indice:
        cabecalho = [nome_indice] + cabecalho

    linhas = []
    linhas.append("| " + " | ".join(str(c) for c in cabecalho) + " |")
    linhas.append("| " + " | ".join("---" for _ in cabecalho) + " |")
    for idx, linha in df.iterrows():
        celulas = []
        if incluir_indice:
            celulas.append(str(idx))
        for coluna in colunas:
            celulas.append(formatar_valor(linha[coluna], casas))
        linhas.append("| " + " | ".join(celulas) + " |")
    return "\n".join(linhas)


def df_para_html(df, incluir_indice=False, casas=2):
    """Versao HTML da tabela usando o to_html do pandas (permitido para o HTML)."""
    copia = formatar_numeros(df, casas)
    return copia.to_html(index=incluir_indice, border=0, classes="tabela")


def tabela_df(df, incluir_indice=False, nome_indice="", casas=2):
    md = df_para_md(df, incluir_indice, nome_indice, casas)
    html = df_para_html(df, incluir_indice, casas)
    return (md, html)


def tabela_listas(cabecalho, linhas):
    """Monta uma tabela md/html a partir de listas (cabecalho + linhas)."""
    md = []
    md.append("| " + " | ".join(str(c) for c in cabecalho) + " |")
    md.append("| " + " | ".join("---" for _ in cabecalho) + " |")
    for linha in linhas:
        md.append("| " + " | ".join(str(c) for c in linha) + " |")

    html = ['<table class="tabela">', "<thead><tr>"]
    html.append("".join("<th>" + escapar(c) + "</th>" for c in cabecalho))
    html.append("</tr></thead><tbody>")
    for linha in linhas:
        html.append("<tr>" + "".join("<td>" + escapar(c) + "</td>" for c in linha) + "</tr>")
    html.append("</tbody></table>")
    return ("\n".join(md), "\n".join(html))


def caminho_figura(figuras, chave):
    """Retorna o caminho relativo da figura (a partir da pasta outputs)."""
    if chave in figuras:
        return "figuras/" + config.FIGURAS[chave]
    return None


def montar_html(corpo):
    """Envolve o corpo HTML com cabecalho, charset e CSS embutido."""
    return (
        '<!DOCTYPE html>\n<html lang="pt-br">\n<head>\n'
        '<meta charset="utf-8">\n'
        '<meta name="viewport" content="width=device-width, initial-scale=1">\n'
        "<title>Relatorio Projeto C3 - Clima x Agronegocio</title>\n"
        "<style>" + CSS + "</style>\n"
        "</head>\n<body>\n" + corpo + "\n</body>\n</html>\n"
    )


# ---------------------------------------------------------------------------
# Montagem das secoes do relatorio
# ---------------------------------------------------------------------------

def tabela_requisitos():
    """Tabela 'Requisito -> Onde foi atendido' da rubrica C3 / Unidade 4."""
    cabecalho = ["Requisito", "Onde foi atendido"]
    linhas = [
        ["Extract (API + fallback sintetico + cache)", "src/extract.py | Secao 3"],
        ["Transform (limpeza, variaveis derivadas, agregacoes)", "src/transform.py | Secao 3"],
        ["Load (Data Warehouse em SQLite)", "src/load.py | Secao 3"],
        ["Mineracao de dados", "src/mining.py | Secoes 4 e 5"],
        ["Visualizacao e painel resumo", "src/viz.py | Secoes 2, 5 e 6"],
        ["Relatorio final integrando o pipeline", "src/report.py | este documento"],
        ["Ciclo KDD completo", "main.py + modulos de src/ | todo o relatorio"],
        ["Metodologia CRISP-DM", "estrutura deste relatorio (Secoes 1 a 6)"],
        ["Pre-processamento (ausentes, normalizacao, discretizacao, PCA)", "transform.py e mining.py | Secoes 3 e 5"],
        ["Clusterizacao (k-Means + hierarquica)", "mining.py | Secoes 4 e 5"],
        ["Classificacao (Arvore, k-NN, Naive Bayes)", "mining.py | Secao 5"],
        ["Regras de associacao (Apriori)", "mining.py | Secao 5"],
        ["Silhueta e Davies-Bouldin", "mining.py | Secao 5"],
        ["Matriz de confusao, acuracia, precisao, recall, F1", "mining.py e viz.py | Secao 5"],
        ["Reprodutibilidade (random_state = 42)", "config.py"],
        ["Ferramenta scikit-learn", "mining.py"],
    ]
    return tabela_listas(cabecalho, linhas)


def secao_negocio():
    partes = []
    partes.append(titulo(2, "1. Entendimento do Negocio"))
    partes.append(paragrafo(
        "O agronegocio brasileiro convive com uma enorme diversidade de climas: do "
        "semiarido quente e seco do Nordeste ao subtropical do Sul, passando pelo "
        "Cerrado e pelo tropical de altitude. Esse contraste afeta diretamente a "
        "escolha da cultura, o manejo da agua (irrigacao) e o risco de cada safra. "
        "Entender o perfil climatico de cada regiao produtora e, portanto, uma "
        "informacao valiosa para o planejamento agricola."))
    partes.append(paragrafo(
        "O objetivo deste projeto e construir um pipeline de ETL e mineracao de dados "
        "que extrai series climaticas historicas de varias regioes agricolas, organiza "
        "essas informacoes em um Data Warehouse e aplica tecnicas de descoberta de "
        "conhecimento (KDD) para apoiar a decisao no campo."))
    partes.append(paragrafo("As perguntas analiticas que guiam o trabalho sao:"))
    partes.append(lista([
        "Quais regioes possuem perfil climatico parecido e podem ser agrupadas em zonas climaticas?",
        "E possivel prever se um ano sera seco, normal ou chuvoso a partir de variaveis como temperatura, radiacao e evapotranspiracao?",
        "Existem padroes que associem meses quentes e secos a ocorrencia de deficit hidrico?",
        "Ha tendencia de aquecimento ao longo dos 25 anos analisados?",
    ]))
    return partes


def secao_dados(tabelas, figuras):
    partes = []
    partes.append(titulo(2, "2. Entendimento dos Dados"))

    if config.USAR_DADOS_REAIS:
        fonte = (
            "Os dados vem da API publica Open-Meteo (Historical Weather API), baseada "
            "na reanalise ERA5, que fornece series diarias globais sem lacunas, de forma "
            "gratuita e sem necessidade de cadastro.")
    else:
        fonte = (
            "Nesta execucao o pipeline rodou em modo offline: as series foram geradas "
            "de forma sintetica, mas realista, respeitando o mesmo formato e a sazonalidade "
            "tipica de cada regiao. Isso garante que o projeto sempre roda, mesmo sem internet.")

    anual = tabelas["anual"]
    perfil = tabelas["perfil"]
    n_regioes = len(config.REGIOES)
    n_anos = int(anual["ano"].nunique())
    n_dias = len(tabelas["diario"])

    partes.append(paragrafo(fonte))
    partes.append(paragrafo(
        f"Foram analisadas {n_regioes} regioes agricolas, escolhidas para cobrir o maior "
        f"leque climatico possivel, no periodo de {config.DATA_INICIO} a {config.DATA_FIM} "
        f"({n_anos} anos completos), totalizando {n_dias} registros diarios. Cada regiao "
        "tem cultura principal e bioma associados, conforme definido em config.py."))

    partes.append(titulo(3, "Variaveis coletadas"))
    descricoes = {
        "temperatura_media": "Temperatura media diaria (graus Celsius)",
        "temperatura_max": "Temperatura maxima diaria (graus Celsius)",
        "temperatura_min": "Temperatura minima diaria (graus Celsius)",
        "precipitacao": "Precipitacao acumulada no dia (mm)",
        "et0": "Evapotranspiracao de referencia FAO (mm)",
        "radiacao": "Radiacao solar de ondas curtas (MJ/m2)",
        "vento_max": "Velocidade maxima do vento a 10 m (km/h)",
        "umidade": "Umidade relativa media do ar (%)",
    }
    linhas_var = [[coluna, descricoes.get(coluna, "")] for coluna in config.COLUNAS_MEDICAO]
    partes.append(tabela_listas(["Variavel", "Descricao"], linhas_var))

    partes.append(titulo(3, "Estatisticas descritivas do perfil climatico"))
    partes.append(paragrafo(
        "A tabela abaixo resume as normais climatologicas das regioes (media dos 25 anos), "
        "trazendo a distribuicao de cada atributo usado na mineracao."))
    estatisticas = perfil[config.FEATURES_CLUSTER].describe().T
    partes.append(tabela_df(estatisticas, incluir_indice=True, nome_indice="Variavel", casas=1))

    partes.append(titulo(3, "Perfil resumido por regiao"))
    colunas_perfil = ["regiao", "uf", "bioma", "temperatura_media", "precipitacao_total",
                      "et0_total", "balanco_hidrico", "meses_secos"]
    partes.append(tabela_df(perfil[colunas_perfil], casas=1))

    cam = caminho_figura(figuras, "climograma")
    if cam:
        partes.append(paragrafo(
            "O climograma mostra, para cada regiao, a chuva mensal (barras) e a "
            "temperatura media (linha), evidenciando os regimes de seca e de chuva."))
        partes.append(imagem(cam, "Climograma por regiao"))

    cam = caminho_figura(figuras, "heatmap_correlacao")
    if cam:
        partes.append(paragrafo(
            "O mapa de calor de correlacao ajuda a entender como as variaveis climaticas "
            "se relacionam entre si."))
        partes.append(imagem(cam, "Mapa de calor de correlacao entre variaveis"))

    return partes


def secao_preparacao():
    partes = []
    partes.append(titulo(2, "3. Preparacao dos Dados (ETL)"))

    partes.append(titulo(3, "Extract"))
    partes.append(paragrafo(
        "A extracao baixa as series diarias de cada regiao via API Open-Meteo (ou gera "
        "dados sinteticos no modo offline), concatena tudo em um unico DataFrame longo e "
        "salva o bruto em data/raw/ como cache, evitando novas chamadas a cada execucao."))

    partes.append(titulo(3, "Transform"))
    partes.append(paragrafo(
        "Na transformacao a data e convertida para datetime, sao criadas as colunas de ano "
        "e mes e os valores ausentes sao tratados. Em seguida sao calculadas as variaveis "
        "derivadas e geradas as agregacoes mensal, anual e o perfil por regiao."))
    partes.append(paragrafo("Principais variaveis derivadas:"))
    partes.append(lista([
        "GDD (graus-dia de crescimento): max(0, (Tmax + Tmin) / 2 - Tbase), com Tbase = 10 C.",
        "dia_seco: indica se o dia teve chuva abaixo do limiar (1 mm).",
        "deficit_diario: max(0, ET0 - precipitacao), a falta de agua do dia.",
        "balanco_hidrico: chuva total menos ET0 (mensal e anual).",
        "indice_sazonalidade_chuva: coeficiente de variacao das 12 chuvas mensais.",
        "meses_secos e meses_deficit: contagens anuais de meses criticos.",
        "amplitude_termica: diferenca entre o mes mais quente e o mais frio.",
    ]))

    partes.append(titulo(3, "Load"))
    partes.append(paragrafo(
        "A carga cria um Data Warehouse em SQLite (outputs/clima_agro.db) com um modelo "
        "dimensional simples: a dimensao dim_regiao e as tabelas de fato/agregacao "
        "fato_clima_diario, clima_mensal, clima_anual e perfil_regiao, todas ligadas a "
        "dimensao pelo regiao_id. Ao final, o modulo executa e imprime uma consulta SQL de "
        "exemplo (top 3 regioes por deficit hidrico medio), comprovando que o DW e consultavel."))
    return partes


def secao_modelagem():
    partes = []
    partes.append(titulo(2, "4. Modelagem"))
    partes.append(paragrafo(
        "Foram aplicadas tres tarefas de mineracao, todas com as variaveis numericas "
        "padronizadas (StandardScaler) quando o algoritmo depende de distancia."))

    partes.append(titulo(3, "Clusterizacao (tarefa descritiva)"))
    partes.append(paragrafo(
        "Agrupa as regioes pelo perfil climatico para descobrir zonas climaticas. Usa "
        "k-Means (com a escolha de k pelo metodo do cotovelo e pela silhueta) e tambem "
        "clusterizacao hierarquica (dendrograma). O PCA reduz os dados a duas dimensoes "
        "para visualizar os grupos. E a tarefa principal porque responde diretamente a "
        "pergunta sobre semelhanca entre regioes."))

    partes.append(titulo(3, "Classificacao (tarefa preditiva)"))
    partes.append(paragrafo(
        "Tenta prever o regime hidrico do ano (seco, normal ou chuvoso) a partir de "
        "variaveis climaticas. O alvo vem da discretizacao da chuva total anual em tercis. "
        "Para evitar vazamento de dados, as variaveis preditoras NAO incluem a chuva nem "
        "nada derivado dela: usa temperatura, amplitude termica, ET0, radiacao, umidade e "
        "GDD. Comparam-se Arvore de Decisao, k-NN e Naive Bayes, os tres modelos citados na ementa."))

    partes.append(titulo(3, "Regras de associacao (descritiva)"))
    partes.append(paragrafo(
        "Usa o algoritmo Apriori sobre os meses discretizados (temperatura, chuva, radiacao "
        "e deficit) para encontrar regras do tipo 'mes quente e seco -> deficit hidrico', "
        "medindo suporte, confianca e lift. Complementa a analise mostrando padroes "
        "interpretaveis entre as condicoes climaticas."))
    return partes


def secao_avaliacao(resultados, figuras):
    partes = []
    partes.append(titulo(2, "5. Avaliacao"))

    cluster = resultados["cluster"]
    k = cluster["k_escolhido"]
    silhueta = cluster["silhueta"]
    davies = cluster["davies_bouldin"]
    var_pca = cluster["variancia_pca"]
    var_total = (var_pca[0] + var_pca[1]) * 100

    partes.append(titulo(3, "Clusterizacao"))
    partes.append(paragrafo(
        f"O numero de grupos escolhido foi k = {k}. A qualidade do agrupamento ficou em "
        f"silhueta de {silhueta:.2f} (quanto mais perto de 1, melhor a separacao) e indice "
        f"de Davies-Bouldin de {davies:.2f} (quanto menor, melhor). As duas componentes "
        f"principais do PCA explicam cerca de {var_total:.1f}% da variancia dos dados."))
    partes.append(tabela_df(cluster["metricas_k"], casas=2))

    cam = caminho_figura(figuras, "cotovelo_silhueta")
    if cam:
        partes.append(imagem(cam, "Metodo do cotovelo e silhueta para a escolha de k"))
    cam = caminho_figura(figuras, "pca_clusters")
    if cam:
        partes.append(imagem(cam, "Dispersao das regioes (PCA) colorida por cluster"))
    cam = caminho_figura(figuras, "dendrograma")
    if cam:
        partes.append(imagem(cam, "Dendrograma da clusterizacao hierarquica"))

    classif = resultados["classificacao"]
    partes.append(titulo(3, "Classificacao"))
    partes.append(paragrafo(
        "A tabela compara os tres modelos pela media da validacao cruzada estratificada "
        "(k = 5). As metricas de precisao, recall e F1 usam media macro, que trata as tres "
        "classes com o mesmo peso."))
    metricas = classif["tabela_metricas"].rename(columns={
        "modelo": "Modelo", "acuracia": "Acuracia", "precisao": "Precisao",
        "recall": "Recall", "f1": "F1"})
    partes.append(tabela_df(metricas, casas=2))
    partes.append(paragrafo(
        f"O melhor modelo foi {classif['melhor_modelo']} (maior F1), que atingiu acuracia "
        f"de {classif['acuracia_teste']:.2f} no conjunto de teste."))

    partes.append(paragrafo("Matriz de confusao do melhor modelo (linhas = real, colunas = previsto):"))
    classes = classif["classes"]
    matriz = classif["matriz_confusao"]
    cabecalho_mc = ["Real / Previsto"] + list(classes)
    linhas_mc = []
    for i, classe in enumerate(classes):
        linha = [classe] + [int(matriz[i][j]) for j in range(len(classes))]
        linhas_mc.append(linha)
    partes.append(tabela_listas(cabecalho_mc, linhas_mc))

    cam = caminho_figura(figuras, "matriz_confusao")
    if cam:
        partes.append(imagem(cam, "Matriz de confusao do melhor classificador"))

    partes.append(paragrafo("Importancia das variaveis segundo a Arvore de Decisao:"))
    importancia = classif["importancia_variaveis"].rename(columns={
        "variavel": "Variavel", "importancia": "Importancia"})
    partes.append(tabela_df(importancia, casas=3))
    cam = caminho_figura(figuras, "importancia_variaveis")
    if cam:
        partes.append(imagem(cam, "Importancia das variaveis da Arvore de Decisao"))

    assoc = resultados["associacao"]
    partes.append(titulo(3, "Regras de associacao"))
    if assoc["n_regras"] > 0 and not assoc["regras"].empty:
        partes.append(paragrafo(
            f"Foram encontradas {assoc['n_regras']} regras com lift maior que 1. As "
            "principais (maior lift) aparecem abaixo."))
        top = assoc["regras"].head(10).copy()
        top["antecedents"] = top["antecedents"].apply(formatar_itens)
        top["consequents"] = top["consequents"].apply(formatar_itens)
        top = top.rename(columns={
            "antecedents": "Antecedente", "consequents": "Consequente",
            "support": "Suporte", "confidence": "Confianca", "lift": "Lift"})
        partes.append(tabela_df(top, casas=2))
    else:
        partes.append(paragrafo(
            "Nenhuma regra com lift maior que 1 foi encontrada com o suporte minimo definido."))
    return partes


def secao_conclusao(resultados, figuras):
    partes = []
    partes.append(titulo(2, "6. Implantacao e Conclusao"))

    partes.append(titulo(3, "Zonas climaticas identificadas"))
    partes.append(paragrafo(
        "Cada cluster pode ser lido como uma zona climatica, com implicacoes praticas para "
        "o manejo agricola. A tabela junta as regioes de cada grupo a sua interpretacao agronomica."))

    rotulado = resultados["cluster"]["perfil_rotulado"]
    interpretacao = resultados["cluster"]["interpretacao"]
    grupos = {}
    for _, linha in rotulado.iterrows():
        c = int(linha["cluster"])
        grupos.setdefault(c, []).append(linha["regiao"])

    linhas_clusters = []
    for c in sorted(grupos):
        regioes = ", ".join(grupos[c])
        texto = interpretacao.get(c, interpretacao.get(str(c), ""))
        linhas_clusters.append([f"Cluster {c}", regioes, texto])
    partes.append(tabela_listas(["Zona", "Regioes", "Interpretacao"], linhas_clusters))

    partes.append(titulo(3, "Tendencia de temperatura"))
    partes.append(paragrafo(
        "A analise da temperatura media anual ao longo dos 25 anos mostra a inclinacao da "
        "reta de regressao (em graus por decada), servindo como um indicio de aquecimento e "
        "gancho para a discussao de mudancas climaticas no campo."))
    cam = caminho_figura(figuras, "tendencia_temperatura")
    if cam:
        partes.append(imagem(cam, "Tendencia da temperatura media anual por regiao"))

    partes.append(titulo(3, "Recomendacoes para o agronegocio"))
    partes.append(lista([
        "Priorizar irrigacao e culturas resistentes a seca nas zonas quentes e com deficit hidrico elevado.",
        "Aproveitar as zonas com chuva bem distribuida e temperatura amena para culturas mais sensiveis, como o cafe.",
        "Usar as zonas climaticas para planejar janelas de plantio e dimensionar o risco de safra por regiao.",
        "Acompanhar a tendencia de temperatura para antecipar ajustes de manejo no medio prazo.",
    ]))

    partes.append(titulo(3, "Limitacoes e proximos passos"))
    partes.append(lista([
        "O perfil usa medias de 25 anos; eventos extremos e a variabilidade ano a ano ficam suavizados.",
        "Sao apenas 10 regioes, o que limita o tamanho da amostra para a classificacao.",
        "Proximos passos: incluir mais regioes, testar outras variaveis (solo, altitude) e validar com especialistas agronomos.",
    ]))

    cam = caminho_figura(figuras, "painel_resumo")
    if cam:
        partes.append(paragrafo("O painel resumo reune os principais achados em uma unica figura."))
        partes.append(imagem(cam, "Painel resumo dos principais achados"))
    return partes


# ---------------------------------------------------------------------------
# Funcao publica
# ---------------------------------------------------------------------------

def executar(tabelas, resultados, figuras):
    """Gera o relatorio final em Markdown e HTML a partir dos resultados."""
    config.garantir_pastas()

    partes = []
    partes.append(titulo(1, "Projeto C3 - Pipeline de Clima x Agronegocio"))
    partes.append(paragrafo(
        "Relatorio do projeto final de KDD, estruturado nas fases da metodologia CRISP-DM. "
        "Reune o entendimento do problema, os dados, o processo de ETL, a modelagem, a "
        "avaliacao e as conclusoes para o agronegocio."))

    partes.append(titulo(2, "Requisito -> Onde foi atendido"))
    partes.append(tabela_requisitos())
    partes.append(separador())

    partes.extend(secao_negocio())
    partes.append(separador())
    partes.extend(secao_dados(tabelas, figuras))
    partes.append(separador())
    partes.extend(secao_preparacao())
    partes.append(separador())
    partes.extend(secao_modelagem())
    partes.append(separador())
    partes.extend(secao_avaliacao(resultados, figuras))
    partes.append(separador())
    partes.extend(secao_conclusao(resultados, figuras))

    texto_md = "\n\n".join(parte[0] for parte in partes)
    corpo_html = "\n".join(parte[1] for parte in partes)
    texto_html = montar_html(corpo_html)

    with open(config.CAMINHO_RELATORIO_MD, "w", encoding="utf-8") as arquivo:
        arquivo.write(texto_md)
    with open(config.CAMINHO_RELATORIO_HTML, "w", encoding="utf-8") as arquivo:
        arquivo.write(texto_html)

    print(f"Relatorio Markdown salvo em: {config.CAMINHO_RELATORIO_MD}")
    print(f"Relatorio HTML salvo em: {config.CAMINHO_RELATORIO_HTML}")

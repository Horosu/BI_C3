# Projeto C3 - Pipeline de Clima x Agronegocio

Relatorio do projeto final de KDD, estruturado nas fases da metodologia CRISP-DM. Reune o entendimento do problema, os dados, o processo de ETL, a modelagem, a avaliacao e as conclusoes para o agronegocio.

## Requisito -> Onde foi atendido

| Requisito | Onde foi atendido |
| --- | --- |
| Extract (API + fallback sintetico + cache) | src/extract.py | Secao 3 |
| Transform (limpeza, variaveis derivadas, agregacoes) | src/transform.py | Secao 3 |
| Load (Data Warehouse em SQLite) | src/load.py | Secao 3 |
| Mineracao de dados | src/mining.py | Secoes 4 e 5 |
| Visualizacao e painel resumo | src/viz.py | Secoes 2, 5 e 6 |
| Relatorio final integrando o pipeline | src/report.py | este documento |
| Ciclo KDD completo | main.py + modulos de src/ | todo o relatorio |
| Metodologia CRISP-DM | estrutura deste relatorio (Secoes 1 a 6) |
| Pre-processamento (ausentes, normalizacao, discretizacao, PCA) | transform.py e mining.py | Secoes 3 e 5 |
| Clusterizacao (k-Means + hierarquica) | mining.py | Secoes 4 e 5 |
| Classificacao (Arvore, k-NN, Naive Bayes) | mining.py | Secao 5 |
| Regras de associacao (Apriori) | mining.py | Secao 5 |
| Silhueta e Davies-Bouldin | mining.py | Secao 5 |
| Matriz de confusao, acuracia, precisao, recall, F1 | mining.py e viz.py | Secao 5 |
| Reprodutibilidade (random_state = 42) | config.py |
| Ferramenta scikit-learn | mining.py |

---

## 1. Entendimento do Negocio

O agronegocio brasileiro convive com uma enorme diversidade de climas: do semiarido quente e seco do Nordeste ao subtropical do Sul, passando pelo Cerrado e pelo tropical de altitude. Esse contraste afeta diretamente a escolha da cultura, o manejo da agua (irrigacao) e o risco de cada safra. Entender o perfil climatico de cada regiao produtora e, portanto, uma informacao valiosa para o planejamento agricola.

O objetivo deste projeto e construir um pipeline de ETL e mineracao de dados que extrai series climaticas historicas de varias regioes agricolas, organiza essas informacoes em um Data Warehouse e aplica tecnicas de descoberta de conhecimento (KDD) para apoiar a decisao no campo.

As perguntas analiticas que guiam o trabalho sao:

- Quais regioes possuem perfil climatico parecido e podem ser agrupadas em zonas climaticas?
- E possivel prever se um ano sera seco, normal ou chuvoso a partir de variaveis como temperatura, radiacao e evapotranspiracao?
- Existem padroes que associem meses quentes e secos a ocorrencia de deficit hidrico?
- Ha tendencia de aquecimento ao longo dos 25 anos analisados?

---

## 2. Entendimento dos Dados

Os dados vem da API publica Open-Meteo (Historical Weather API), baseada na reanalise ERA5, que fornece series diarias globais sem lacunas, de forma gratuita e sem necessidade de cadastro.

Foram analisadas 10 regioes agricolas, escolhidas para cobrir o maior leque climatico possivel, no periodo de 2000-01-01 a 2024-12-31 (25 anos completos), totalizando 91320 registros diarios. Cada regiao tem cultura principal e bioma associados, conforme definido em config.py.

### Variaveis coletadas

| Variavel | Descricao |
| --- | --- |
| temperatura_media | Temperatura media diaria (graus Celsius) |
| temperatura_max | Temperatura maxima diaria (graus Celsius) |
| temperatura_min | Temperatura minima diaria (graus Celsius) |
| precipitacao | Precipitacao acumulada no dia (mm) |
| et0 | Evapotranspiracao de referencia FAO (mm) |
| radiacao | Radiacao solar de ondas curtas (MJ/m2) |
| vento_max | Velocidade maxima do vento a 10 m (km/h) |
| umidade | Umidade relativa media do ar (%) |

### Estatisticas descritivas do perfil climatico

A tabela abaixo resume as normais climatologicas das regioes (media dos 25 anos), trazendo a distribuicao de cada atributo usado na mineracao.

| Variavel | count | mean | std | min | 25% | 50% | 75% | max |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| temperatura_media | 10.0 | 23.3 | 3.4 | 17.7 | 21.1 | 25.0 | 25.4 | 27.0 |
| amplitude_termica | 10.0 | 7.3 | 2.8 | 3.7 | 5.4 | 6.1 | 8.7 | 12.9 |
| precipitacao_total | 10.0 | 1133.5 | 486.5 | 259.3 | 1082.3 | 1193.3 | 1341.0 | 1900.2 |
| et0_total | 10.0 | 1580.7 | 316.3 | 1155.4 | 1405.2 | 1580.4 | 1618.7 | 2171.1 |
| balanco_hidrico | 10.0 | -447.2 | 783.9 | -1765.7 | -478.8 | -355.1 | -195.1 | 704.2 |
| indice_sazonalidade_chuva | 10.0 | 0.9 | 0.3 | 0.4 | 0.9 | 1.0 | 1.0 | 1.4 |
| meses_secos | 10.0 | 5.3 | 3.1 | 0.4 | 4.7 | 5.6 | 5.9 | 10.0 |
| meses_deficit | 10.0 | 7.3 | 2.9 | 3.1 | 6.8 | 7.2 | 7.6 | 12.0 |
| gdd_anual | 10.0 | 4916.3 | 1246.6 | 2925.3 | 4061.7 | 5482.5 | 5773.9 | 6209.2 |
| radiacao_media | 10.0 | 18.1 | 1.8 | 14.7 | 17.2 | 18.5 | 18.7 | 20.7 |
| umidade_media | 10.0 | 69.4 | 6.6 | 58.0 | 68.9 | 70.0 | 72.6 | 78.1 |

### Perfil resumido por regiao

| regiao | uf | bioma | temperatura_media | precipitacao_total | et0_total | balanco_hidrico | meses_secos |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Sorriso | MT | Cerrado | 25.6 | 1352.3 | 1533.8 | -181.5 | 4.8 |
| Petrolina | PE | Semiarido | 26.6 | 405.4 | 2171.1 | -1765.7 | 9.1 |
| Passo Fundo | RS | Subtropical | 17.7 | 1900.2 | 1196.0 | 704.2 | 0.6 |
| Ribeirao Preto | SP | Tropical | 23.0 | 1307.3 | 1543.2 | -235.8 | 4.6 |
| Barreiras | BA | Cerrado | 25.0 | 1124.8 | 1618.8 | -494.0 | 6.0 |
| Varginha | MG | Sul de Minas | 20.5 | 1068.2 | 1362.3 | -294.1 | 5.4 |
| Rio Verde | GO | Cerrado | 25.0 | 1184.3 | 1617.7 | -433.3 | 5.7 |
| Chapeco | SC | Subtropical | 18.0 | 1531.0 | 1155.4 | 375.5 | 0.4 |
| Mossoro | RN | Semiarido | 27.0 | 259.3 | 1990.2 | -1730.8 | 10.0 |
| Dourados | MS | Cerrado/transicao | 25.0 | 1202.2 | 1618.4 | -416.2 | 5.8 |

O climograma mostra, para cada regiao, a chuva mensal (barras) e a temperatura media (linha), evidenciando os regimes de seca e de chuva.

![Climograma por regiao](figuras/climograma.png)

*Climograma por regiao*

O mapa de calor de correlacao ajuda a entender como as variaveis climaticas se relacionam entre si.

![Mapa de calor de correlacao entre variaveis](figuras/heatmap_correlacao.png)

*Mapa de calor de correlacao entre variaveis*

---

## 3. Preparacao dos Dados (ETL)

### Extract

A extracao baixa as series diarias de cada regiao via API Open-Meteo (ou gera dados sinteticos no modo offline), concatena tudo em um unico DataFrame longo e salva o bruto em data/raw/ como cache, evitando novas chamadas a cada execucao.

### Transform

Na transformacao a data e convertida para datetime, sao criadas as colunas de ano e mes e os valores ausentes sao tratados. Em seguida sao calculadas as variaveis derivadas e geradas as agregacoes mensal, anual e o perfil por regiao.

Principais variaveis derivadas:

- GDD (graus-dia de crescimento): max(0, (Tmax + Tmin) / 2 - Tbase), com Tbase = 10 C.
- dia_seco: indica se o dia teve chuva abaixo do limiar (1 mm).
- deficit_diario: max(0, ET0 - precipitacao), a falta de agua do dia.
- balanco_hidrico: chuva total menos ET0 (mensal e anual).
- indice_sazonalidade_chuva: coeficiente de variacao das 12 chuvas mensais.
- meses_secos e meses_deficit: contagens anuais de meses criticos.
- amplitude_termica: diferenca entre o mes mais quente e o mais frio.

### Load

A carga cria um Data Warehouse em SQLite (outputs/clima_agro.db) com um modelo dimensional simples: a dimensao dim_regiao e as tabelas de fato/agregacao fato_clima_diario, clima_mensal, clima_anual e perfil_regiao, todas ligadas a dimensao pelo regiao_id. Ao final, o modulo executa e imprime uma consulta SQL de exemplo (top 3 regioes por deficit hidrico medio), comprovando que o DW e consultavel.

---

## 4. Modelagem

Foram aplicadas tres tarefas de mineracao, todas com as variaveis numericas padronizadas (StandardScaler) quando o algoritmo depende de distancia.

### Clusterizacao (tarefa descritiva)

Agrupa as regioes pelo perfil climatico para descobrir zonas climaticas. Usa k-Means (com a escolha de k pelo metodo do cotovelo e pela silhueta) e tambem clusterizacao hierarquica (dendrograma). O PCA reduz os dados a duas dimensoes para visualizar os grupos. E a tarefa principal porque responde diretamente a pergunta sobre semelhanca entre regioes.

### Classificacao (tarefa preditiva)

Tenta prever o regime hidrico do ano (seco, normal ou chuvoso) a partir de variaveis climaticas. O alvo vem da discretizacao da chuva total anual em tercis. Para evitar vazamento de dados, as variaveis preditoras NAO incluem a chuva nem nada derivado dela: usa temperatura, amplitude termica, ET0, radiacao, umidade e GDD. Comparam-se Arvore de Decisao, k-NN e Naive Bayes, os tres modelos citados na ementa.

### Regras de associacao (descritiva)

Usa o algoritmo Apriori sobre os meses discretizados (temperatura, chuva, radiacao e deficit) para encontrar regras do tipo 'mes quente e seco -> deficit hidrico', medindo suporte, confianca e lift. Complementa a analise mostrando padroes interpretaveis entre as condicoes climaticas.

---

## 5. Avaliacao

### Clusterizacao

O numero de grupos escolhido foi k = 3. A qualidade do agrupamento ficou em silhueta de 0.67 (quanto mais perto de 1, melhor a separacao) e indice de Davies-Bouldin de 0.37 (quanto menor, melhor). As duas componentes principais do PCA explicam cerca de 97.2% da variancia dos dados.

| k | inercia | silhueta | davies_bouldin |
| --- | --- | --- | --- |
| 2.00 | 48.25 | 0.53 | 0.49 |
| 3.00 | 11.28 | 0.67 | 0.37 |
| 4.00 | 4.80 | 0.60 | 0.45 |
| 5.00 | 2.94 | 0.49 | 0.35 |
| 6.00 | 1.67 | 0.46 | 0.29 |

![Metodo do cotovelo e silhueta para a escolha de k](figuras/cotovelo_silhueta.png)

*Metodo do cotovelo e silhueta para a escolha de k*

![Dispersao das regioes (PCA) colorida por cluster](figuras/pca_clusters.png)

*Dispersao das regioes (PCA) colorida por cluster*

![Dendrograma da clusterizacao hierarquica](figuras/dendrograma.png)

*Dendrograma da clusterizacao hierarquica*

### Classificacao

A tabela compara os tres modelos pela media da validacao cruzada estratificada (k = 5). As metricas de precisao, recall e F1 usam media macro, que trata as tres classes com o mesmo peso.

| Modelo | Acuracia | Precisao | Recall | F1 |
| --- | --- | --- | --- | --- |
| Arvore de Decisao | 0.71 | 0.71 | 0.71 | 0.70 |
| k-NN | 0.74 | 0.78 | 0.74 | 0.75 |
| Naive Bayes | 0.69 | 0.75 | 0.69 | 0.69 |

O melhor modelo foi k-NN (maior F1), que atingiu acuracia de 0.65 no conjunto de teste.

Matriz de confusao do melhor modelo (linhas = real, colunas = previsto):

| Real / Previsto | seco | normal | chuvoso |
| --- | --- | --- | --- |
| seco | 15 | 10 | 0 |
| normal | 1 | 19 | 5 |
| chuvoso | 0 | 10 | 15 |

![Matriz de confusao do melhor classificador](figuras/matriz_confusao.png)

*Matriz de confusao do melhor classificador*

Importancia das variaveis segundo a Arvore de Decisao:

| Variavel | Importancia |
| --- | --- |
| umidade_media | 0.585 |
| amplitude_termica | 0.172 |
| et0_total | 0.068 |
| radiacao_media | 0.067 |
| gdd_anual | 0.055 |
| temperatura_media | 0.053 |

![Importancia das variaveis da Arvore de Decisao](figuras/importancia_variaveis.png)

*Importancia das variaveis da Arvore de Decisao*

### Regras de associacao

Foram encontradas 127 regras com lift maior que 1. As principais (maior lift) aparecem abaixo.

| Antecedente | Consequente | Suporte | Confianca | Lift |
| --- | --- | --- | --- | --- |
| d, e, f, i, c, i, t, _, n, a, o, ,,  , t, e, m, p, _, a, l, t, a | c, h, u, v, a, _, u, m, i, d, a, ,,  , r, a, d, _, a, l, t, a | 0.11 | 0.90 | 5.37 |
| c, h, u, v, a, _, u, m, i, d, a, ,,  , r, a, d, _, a, l, t, a | d, e, f, i, c, i, t, _, n, a, o, ,,  , t, e, m, p, _, a, l, t, a | 0.11 | 0.67 | 5.37 |
| d, e, f, i, c, i, t, _, n, a, o, ,,  , r, a, d, _, a, l, t, a | c, h, u, v, a, _, u, m, i, d, a, ,,  , t, e, m, p, _, a, l, t, a | 0.11 | 0.67 | 5.28 |
| c, h, u, v, a, _, u, m, i, d, a, ,,  , t, e, m, p, _, a, l, t, a | d, e, f, i, c, i, t, _, n, a, o, ,,  , r, a, d, _, a, l, t, a | 0.11 | 0.88 | 5.28 |
| c, h, u, v, a, _, u, m, i, d, a, ,,  , r, a, d, _, b, a, i, x, a | d, e, f, i, c, i, t, _, n, a, o, ,,  , t, e, m, p, _, m, e, d, i, a | 0.08 | 0.51 | 4.07 |
| d, e, f, i, c, i, t, _, n, a, o, ,,  , t, e, m, p, _, m, e, d, i, a | c, h, u, v, a, _, u, m, i, d, a, ,,  , r, a, d, _, b, a, i, x, a | 0.08 | 0.67 | 4.07 |
| c, h, u, v, a, _, s, e, c, a, ,,  , t, e, m, p, _, b, a, i, x, a | d, e, f, i, c, i, t, _, s, i, m, ,,  , r, a, d, _, b, a, i, x, a | 0.09 | 0.98 | 3.53 |
| c, h, u, v, a, _, u, m, i, d, a, ,,  , t, e, m, p, _, b, a, i, x, a | d, e, f, i, c, i, t, _, n, a, o, ,,  , r, a, d, _, b, a, i, x, a | 0.07 | 0.78 | 3.50 |
| c, h, u, v, a, _, u, m, i, d, a, ,,  , t, e, m, p, _, m, e, d, i, a | d, e, f, i, c, i, t, _, n, a, o, ,,  , r, a, d, _, b, a, i, x, a | 0.08 | 0.74 | 3.33 |
| c, h, u, v, a, _, m, o, d, e, r, a, d, a, ,,  , r, a, d, _, a, l, t, a | d, e, f, i, c, i, t, _, s, i, m, ,,  , t, e, m, p, _, a, l, t, a | 0.11 | 0.68 | 3.28 |

---

## 6. Implantacao e Conclusao

### Zonas climaticas identificadas

Cada cluster pode ser lido como uma zona climatica, com implicacoes praticas para o manejo agricola. A tabela junta as regioes de cada grupo a sua interpretacao agronomica.

| Zona | Regioes | Interpretacao |
| --- | --- | --- |
| Cluster 0 | Sorriso, Ribeirao Preto, Barreiras, Varginha, Rio Verde, Dourados | Clima quente, com estacao seca marcada e chuva concentrada no verao; pede atencao ao calendario de plantio e a veranicos; tipico de soja e milho de sequeiro. |
| Cluster 1 | Petrolina, Mossoro | Clima quente, com seca severa e forte deficit hidrico; depende de irrigacao; indicado para fruticultura irrigada e culturas resistentes a seca. |
| Cluster 2 | Passo Fundo, Chapeco | Clima mais frio, de perfil subtropical, com chuva bem distribuida o ano todo; favorece graos de inverno e culturas sensiveis a seca, como o cafe. |

### Tendencia de temperatura

A analise da temperatura media anual ao longo dos 25 anos mostra a inclinacao da reta de regressao (em graus por decada), servindo como um indicio de aquecimento e gancho para a discussao de mudancas climaticas no campo.

![Tendencia da temperatura media anual por regiao](figuras/tendencia_temperatura.png)

*Tendencia da temperatura media anual por regiao*

### Recomendacoes para o agronegocio

- Priorizar irrigacao e culturas resistentes a seca nas zonas quentes e com deficit hidrico elevado.
- Aproveitar as zonas com chuva bem distribuida e temperatura amena para culturas mais sensiveis, como o cafe.
- Usar as zonas climaticas para planejar janelas de plantio e dimensionar o risco de safra por regiao.
- Acompanhar a tendencia de temperatura para antecipar ajustes de manejo no medio prazo.

### Limitacoes e proximos passos

- O perfil usa medias de 25 anos; eventos extremos e a variabilidade ano a ano ficam suavizados.
- Sao apenas 10 regioes, o que limita o tamanho da amostra para a classificacao.
- Proximos passos: incluir mais regioes, testar outras variaveis (solo, altitude) e validar com especialistas agronomos.

O painel resumo reune os principais achados em uma unica figura.

![Painel resumo dos principais achados](figuras/painel_resumo.png)

*Painel resumo dos principais achados*
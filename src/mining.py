"""
Etapa de mineracao de dados do pipeline KDD.

Reune as tres tarefas de descoberta de conhecimento sobre as tabelas
climaticas: clusterizacao das regioes (descritiva), classificacao do regime
hidrico (preditiva) e regras de associacao entre categorias mensais (bonus).
"""

import numpy as np
import pandas as pd
from scipy.cluster.hierarchy import linkage

from sklearn.preprocessing import StandardScaler
from sklearn.cluster import KMeans
from sklearn.decomposition import PCA
from sklearn.metrics import (
    silhouette_score,
    davies_bouldin_score,
    confusion_matrix,
    accuracy_score,
)
from sklearn.model_selection import StratifiedKFold, cross_validate, train_test_split
from sklearn.tree import DecisionTreeClassifier
from sklearn.neighbors import KNeighborsClassifier
from sklearn.naive_bayes import GaussianNB
from sklearn.pipeline import Pipeline

from mlxtend.frequent_patterns import apriori, association_rules
from mlxtend.preprocessing import TransactionEncoder

import config


def executar(tabelas):
    """Roda as tres tarefas de mineracao e devolve um dicionario de resultados."""
    resultados = {
        "cluster": _clusterizar(tabelas["perfil"]),
        "classificacao": _classificar(tabelas["anual"]),
        "associacao": _regras_associacao(tabelas["mensal"]),
    }

    print(
        "Clusterizacao: k escolhido = {} (silhueta {:.3f})".format(
            resultados["cluster"]["k_escolhido"],
            resultados["cluster"]["silhueta"],
        )
    )
    print(
        "Classificacao: melhor modelo = {} (acuracia de teste {:.3f})".format(
            resultados["classificacao"]["melhor_modelo"],
            resultados["classificacao"]["acuracia_teste"],
        )
    )
    print(
        "Associacao: {} regras encontradas".format(
            resultados["associacao"]["n_regras"]
        )
    )

    return resultados


def _clusterizar(perfil):
    """Agrupa as regioes pelo perfil climatico usando k-Means."""
    dados = StandardScaler().fit_transform(perfil[config.FEATURES_CLUSTER])

    linhas = []
    for k in range(config.K_MIN, config.K_MAX + 1):
        km = KMeans(n_clusters=k, n_init=10, random_state=config.RANDOM_STATE)
        rotulos = km.fit_predict(dados)
        linhas.append({
            "k": k,
            "inercia": km.inertia_,
            "silhueta": silhouette_score(dados, rotulos),
            "davies_bouldin": davies_bouldin_score(dados, rotulos),
        })
    metricas_k = pd.DataFrame(linhas)

    # Melhor numero de grupos pela maior silhueta media.
    k_escolhido = int(metricas_k.loc[metricas_k["silhueta"].idxmax(), "k"])

    km_final = KMeans(n_clusters=k_escolhido, n_init=10, random_state=config.RANDOM_STATE)
    rotulos = km_final.fit_predict(dados)

    perfil_rotulado = perfil.copy()
    perfil_rotulado["cluster"] = rotulos.astype(int)

    silhueta = float(silhouette_score(dados, rotulos))
    davies_bouldin = float(davies_bouldin_score(dados, rotulos))

    pca = PCA(n_components=2, random_state=config.RANDOM_STATE)
    coords = pca.fit_transform(dados)
    pca_coords = pd.DataFrame({
        "regiao": perfil["regiao"].values,
        "pc1": coords[:, 0],
        "pc2": coords[:, 1],
        "cluster": rotulos.astype(int),
    })
    variancia_pca = [float(v) for v in pca.explained_variance_ratio_]

    matriz_ligacao = linkage(dados, method="ward")
    rotulos_regioes = list(perfil["regiao"].values)

    interpretacao = _interpretar_clusters(perfil_rotulado)

    return {
        "k_escolhido": k_escolhido,
        "perfil_rotulado": perfil_rotulado,
        "metricas_k": metricas_k,
        "silhueta": silhueta,
        "davies_bouldin": davies_bouldin,
        "pca_coords": pca_coords,
        "variancia_pca": variancia_pca,
        "linkage": matriz_ligacao,
        "rotulos_regioes": rotulos_regioes,
        "interpretacao": interpretacao,
    }


def _interpretar_clusters(perfil_rotulado):
    """Gera um texto agronomico curto e distinto para cada cluster.

    Combina a faixa de temperatura com a disponibilidade de agua (balanco
    hidrico e meses secos) para descrever cada zona e indicar vocacoes.
    """
    interpretacao = {}

    for cid in sorted(perfil_rotulado["cluster"].unique()):
        grupo = perfil_rotulado[perfil_rotulado["cluster"] == cid]
        temp = grupo["temperatura_media"].mean()
        balanco = grupo["balanco_hidrico"].mean()
        meses_secos = grupo["meses_secos"].mean()

        if temp >= 24:
            faixa_temp = "quente"
        elif temp >= 20:
            faixa_temp = "de temperatura amena"
        else:
            faixa_temp = "mais frio, de perfil subtropical"

        if balanco >= 0 and meses_secos <= 2:
            agua = "com chuva bem distribuida o ano todo"
            vocacao = ("favorece graos de inverno e culturas sensiveis a seca, "
                       "como o cafe.")
        elif balanco <= -1000 or meses_secos >= 8:
            agua = "com seca severa e forte deficit hidrico"
            vocacao = ("depende de irrigacao; indicado para fruticultura irrigada "
                       "e culturas resistentes a seca.")
        else:
            agua = "com estacao seca marcada e chuva concentrada no verao"
            vocacao = ("pede atencao ao calendario de plantio e a veranicos; "
                       "tipico de soja e milho de sequeiro.")

        interpretacao[int(cid)] = f"Clima {faixa_temp}, {agua}; {vocacao}"

    return interpretacao


def _construir_modelos():
    """Devolve os tres classificadores em instancias novas."""
    return {
        "Arvore de Decisao": DecisionTreeClassifier(random_state=config.RANDOM_STATE),
        "k-NN": Pipeline([
            ("escala", StandardScaler()),
            ("knn", KNeighborsClassifier()),
        ]),
        "Naive Bayes": GaussianNB(),
    }


def _classificar(anual):
    """Classifica o regime hidrico anual a partir de atributos sem chuva."""
    dados = anual.copy()

    # Alvo definido pelos tercis da chuva total; os preditores nao usam chuva
    # nem nada derivado dela, evitando vazamento de dados.
    dados[config.ALVO_CLASSIFICACAO] = pd.qcut(
        dados["precipitacao_total"], 3, labels=config.CLASSES_REGIME
    )
    X = dados[config.FEATURES_CLASSIFICACAO]
    y = dados[config.ALVO_CLASSIFICACAO]

    scoring = {
        "acuracia": "accuracy",
        "precisao": "precision_macro",
        "recall": "recall_macro",
        "f1": "f1_macro",
    }
    skf = StratifiedKFold(n_splits=5, shuffle=True, random_state=config.RANDOM_STATE)

    linhas = []
    for nome, modelo in _construir_modelos().items():
        scores = cross_validate(modelo, X, y, cv=skf, scoring=scoring)
        linhas.append({
            "modelo": nome,
            "acuracia": scores["test_acuracia"].mean(),
            "precisao": scores["test_precisao"].mean(),
            "recall": scores["test_recall"].mean(),
            "f1": scores["test_f1"].mean(),
        })
    tabela_metricas = pd.DataFrame(linhas)

    melhor_modelo = tabela_metricas.loc[tabela_metricas["f1"].idxmax(), "modelo"]

    # Avaliacao em um split de teste reservado para o melhor modelo.
    X_treino, X_teste, y_treino, y_teste = train_test_split(
        X, y, test_size=0.3, stratify=y, random_state=config.RANDOM_STATE
    )
    final = _construir_modelos()[melhor_modelo]
    final.fit(X_treino, y_treino)
    previsto = final.predict(X_teste)
    matriz_confusao = confusion_matrix(y_teste, previsto, labels=config.CLASSES_REGIME)
    acuracia_teste = float(accuracy_score(y_teste, previsto))

    # Importancia das variaveis pela arvore treinada no conjunto completo.
    arvore = DecisionTreeClassifier(random_state=config.RANDOM_STATE)
    arvore.fit(X, y)
    importancia_variaveis = pd.DataFrame({
        "variavel": config.FEATURES_CLASSIFICACAO,
        "importancia": arvore.feature_importances_,
    }).sort_values("importancia", ascending=False).reset_index(drop=True)

    return {
        "tabela_metricas": tabela_metricas,
        "melhor_modelo": melhor_modelo,
        "matriz_confusao": matriz_confusao,
        "classes": config.CLASSES_REGIME,
        "importancia_variaveis": importancia_variaveis,
        "acuracia_teste": acuracia_teste,
    }


def _tercis(serie, rotulos):
    """Divide a serie em tres faixas com os rotulos dados (robusto a empates)."""
    try:
        return pd.qcut(serie, 3, labels=rotulos)
    except ValueError:
        return pd.qcut(serie.rank(method="first"), 3, labels=rotulos)


def _regras_associacao(mensal):
    """Extrai regras de associacao entre categorias climaticas mensais."""
    colunas_saida = ["antecedents", "consequents", "support", "confidence", "lift"]

    cat_temp = _tercis(
        mensal["temperatura_media"], ["temp_baixa", "temp_media", "temp_alta"]
    ).astype(str).values
    cat_chuva = _tercis(
        mensal["precipitacao_total"], ["chuva_seca", "chuva_moderada", "chuva_umida"]
    ).astype(str).values

    mediana_rad = mensal["radiacao_media"].median()
    cat_rad = np.where(mensal["radiacao_media"] >= mediana_rad, "rad_alta", "rad_baixa")
    cat_def = np.where(mensal["balanco_hidrico"] < 0, "deficit_sim", "deficit_nao")

    # Converte para str nativo do Python: o mlxtend nao lida bem com os tipos
    # de string do numpy ao montar as regras.
    transacoes = []
    for i in range(len(mensal)):
        transacoes.append([
            str(cat_temp[i]), str(cat_chuva[i]),
            str(cat_rad[i]), str(cat_def[i]),
        ])

    codificador = TransactionEncoder()
    matriz = codificador.fit(transacoes).transform(transacoes)
    base = pd.DataFrame(matriz, columns=codificador.columns_)

    itens = apriori(base, min_support=config.SUPORTE_MINIMO, use_colnames=True)
    if itens.empty:
        return {"regras": pd.DataFrame(columns=colunas_saida), "n_regras": 0}

    # Em versoes recentes do mlxtend association_rules pede num_itemsets.
    try:
        regras = association_rules(
            itens, metric="confidence", min_threshold=0.5,
            num_itemsets=len(transacoes),
        )
    except TypeError:
        regras = association_rules(itens, metric="confidence", min_threshold=0.5)

    regras = regras[regras["lift"] > 1].sort_values("lift", ascending=False)
    if regras.empty:
        return {"regras": pd.DataFrame(columns=colunas_saida), "n_regras": 0}

    regras["antecedents"] = regras["antecedents"].apply(lambda x: ", ".join(sorted(x)))
    regras["consequents"] = regras["consequents"].apply(lambda x: ", ".join(sorted(x)))
    regras = regras[colunas_saida].reset_index(drop=True)

    return {"regras": regras, "n_regras": len(regras)}

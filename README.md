# Projeto C3 — Pipeline de ETL + Mineração de Dados Climáticos para o Agronegócio

Pipeline de Business Intelligence em Python que extrai dados climáticos
históricos de regiões agrícolas brasileiras, organiza-os em um Data Warehouse
(SQLite) e aplica técnicas de mineração de dados para descobrir padrões úteis ao
agronegócio. O trabalho segue o ciclo **KDD** e o relatório final é estruturado
na metodologia **CRISP-DM**.

## Objetivo

Regiões produtoras do Brasil enfrentam climas muito diferentes (semiárido,
cerrado, subtropical, tropical), o que afeta a escolha de cultura, o manejo da
água e o risco de safra. O projeto:

- agrupa as regiões por perfil climático ("zonas climáticas") com clusterização;
- prevê o regime hídrico do ano (seco, normal, chuvoso) com classificação;
- extrai regras de associação entre condições climáticas;
- gera gráficos e um relatório final para apoio à decisão.

## Como rodar

Pré-requisito: **Python 3.10 ou superior**.

```bash
# 1. criar e ativar um ambiente virtual
python3 -m venv .venv
source .venv/bin/activate        # no Windows: .venv\Scripts\activate

# 2. instalar as dependências
pip install -r requirements.txt

# 3. rodar o pipeline inteiro
python main.py
```

Um único comando (`python main.py`) executa todas as etapas na ordem
(Extract → Transform → Load → Mineração → Visualização → Relatório) e mostra o
progresso no terminal.

Ao terminar, abra o resultado principal:

- **`outputs/relatorio.html`** — relatório final completo, com texto e gráficos.

Também são gerados o banco `outputs/clima_agro.db`, os gráficos em
`outputs/figuras/` e as tabelas processadas em `data/processed/`.

### Dados reais ou offline

A extração é controlada pela flag `USAR_DADOS_REAIS` em `config.py`:

- `True` (padrão): baixa os dados da API pública **Open-Meteo** (gratuita, sem
  cadastro). Precisa de internet no primeiro run.
- `False`: gera dados sintéticos realistas, permitindo rodar **sem internet**.

No primeiro run os dados brutos ficam em cache em `data/raw/`, então as execuções
seguintes reaproveitam o cache e os resultados são reprodutíveis.

## Estrutura do projeto

```
config.py                 # parâmetros centrais (regiões, período, colunas, limiares)
main.py                   # orquestra o pipeline KDD
requirements.txt          # dependências
notebook.ipynb            # versão narrativa do KDD (pronta para o Google Colab)
src/
  extract.py              # Extract: coleta dos dados (Open-Meteo ou sintéticos) + cache
  transform.py            # Transform: limpeza, variáveis derivadas e agregações
  load.py                 # Load: carga no Data Warehouse SQLite
  mining.py               # Mineração: clusterização, classificação e regras de associação
  viz.py                  # Visualização: geração dos gráficos
  report.py               # Relatório final (Markdown e HTML)
data/
  raw/                    # dados brutos em cache
  processed/              # tabelas processadas (CSV)
outputs/
  figuras/                # gráficos em PNG
  clima_agro.db           # Data Warehouse SQLite
  relatorio.html / .md    # relatório final
dashboard/
  app.py                  # dashboard interativo em Streamlit (opcional)
```

## Dashboard opcional

Além do relatório, há um painel interativo em Streamlit. Ele **não** é necessário
para a entrega; para usá-lo:

```bash
pip install streamlit
streamlit run dashboard/app.py
```

## Onde cada requisito foi atendido

| Requisito | Arquivo |
|-----------|---------|
| ETL — Extract (API + fallback + cache) | `src/extract.py` |
| ETL — Transform (limpeza, variáveis derivadas, agregações) | `src/transform.py` |
| ETL — Load (Data Warehouse SQLite) | `src/load.py` |
| Pré-processamento (ausentes, normalização, discretização, PCA) | `src/transform.py`, `src/mining.py` |
| Clusterização (k-Means + hierárquica, silhueta e Davies-Bouldin) | `src/mining.py` |
| Classificação (Árvore de Decisão, k-NN, Naïve Bayes; matriz de confusão, acurácia, precisão, recall, F1) | `src/mining.py` |
| Regras de associação (Apriori: suporte, confiança, lift) | `src/mining.py` |
| Visualização e painel-resumo | `src/viz.py` |
| Relatório final em CRISP-DM | `src/report.py` → `outputs/relatorio.html` |
| Reprodutibilidade (random_state = 42, cache) | `config.py` |

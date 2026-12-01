# Avaliação de Desempenho de Busca Vetorial no PostgreSQL com pgvector

**Sequential Scan vs. IVFFlat vs. HNSW**

Este repositório contém o código, a configuração do ambiente e os resultados do experimento do TCC **"Avaliação de desempenho e eficiência de mecanismos de busca vetorial (Sequential Scan vs. IVFFlat vs. HNSW) em bancos de dados relacionais utilizando PostgreSQL e pgvector"**.

Com ele você consegue **reproduzir todo o experimento**: subir o banco de dados, carregar a base, executar o benchmark e gerar os gráficos apresentados no artigo.

> **Autor:** Matheus Ribeiro · **Orientador:** Vitor Amadeu · **Instituição:** Universidade Veiga de Almeida.

---

## Sumário

1. [Visão geral](#1-visão-geral)
2. [Conceitos rápidos](#2-conceitos-rápidos)
3. [A base de dados](#3-a-base-de-dados)
4. [Como o benchmark funciona](#4-como-o-benchmark-funciona)
5. [Estrutura do repositório](#5-estrutura-do-repositório)
6. [Pré-requisitos](#6-pré-requisitos)
7. [Passo a passo para executar](#7-passo-a-passo-para-executar)
8. [Reproduzindo tabelas e gráficos](#8-reproduzindo-tabelas-e-gráficos)
9. [Ambiente Docker](#9-ambiente-docker)
10. [Resultados de referência](#10-resultados-de-referência)
11. [Personalizando o experimento](#11-personalizando-o-experimento)
12. [Problemas comuns](#12-problemas-comuns)
13. [Reprodutibilidade e limitações](#13-reprodutibilidade-e-limitações)

---

## 1. Visão geral

O objetivo do trabalho é comparar, em um banco relacional (**PostgreSQL 16** com a extensão **pgvector**), três estratégias de busca por vizinhos mais próximos (*k-NN*):

| Estratégia | Tipo | Ideia central |
|---|---|---|
| **Sequential Scan** | Busca exata | Compara a consulta com **todos** os vetores da tabela. |
| **IVFFlat** | Busca aproximada (ANN) | Divide os vetores em grupos (*lists*) e pesquisa só em alguns deles (*probes*). |
| **HNSW** | Busca aproximada (ANN) | Navega por um grafo hierárquico de vizinhança. |

Os métodos são comparados quanto a:

- **Latência** (média, mediana, desvio padrão, p95 e p99);
- **Recall@10** (qualidade da resposta em relação à busca exata);
- **Tempo de construção** do índice;
- **Espaço em disco** ocupado pelo índice.

Os testes são feitos em **três escalas** de dados (N = tamanho real da base, 10.000 e 50.000 vetores).

---

## 2. Conceitos rápidos

Se você está chegando agora, estes termos aparecem o tempo todo:

- **Vetor (embedding):** uma lista de números que representa um item. Aqui, cada jogador é um vetor de **8 dimensões**.
- **Distância L2 (euclidiana):** mede o quão "parecidos" dois vetores são. Quanto menor, mais parecidos. No pgvector é o operador `<->`.
- **k-NN:** encontrar os *k* vetores mais próximos de uma consulta. Aqui, **k = 10**.
- **Recall@10:** de 0 a 1, indica quantos dos 10 vizinhos verdadeiros o índice aproximado conseguiu encontrar. `1.0` significa que acertou todos.
- **IVFFlat:** parâmetros `lists` (quantidade de grupos criados) e `probes` (quantos grupos são pesquisados por consulta). Mais `probes` = mais preciso e mais lento.
- **HNSW:** parâmetros `m` (conexões por nó do grafo), `ef_construction` (esforço na construção) e `ef_search` (esforço na busca). Valores maiores = mais preciso, mais lento e mais espaço.

---

## 3. A base de dados

Os dados vêm de arquivos CSV do **Campeonato Brasileiro** (Kaggle) com partidas, gols e cartões:

- `campeonato-brasileiro-full.csv`
- `campeonato-brasileiro-gols.csv`
- `campeonato-brasileiro-cartoes.csv`

> **Fonte dos dados:** [https://www.kaggle.com/datasets/adaoduque/campeonato-brasileiro-de-futebol]

O script `etp_kaggle.py` (ETL) consolida essas tabelas **por atleta** e gera **8 características determinísticas**:

| # | Dimensão | Descrição |
|---|---|---|
| 1 | `gols_totais` | Total de gols (excluindo gols contra) |
| 2 | `gols_penalti` | Gols de pênalti |
| 3 | `cartoes_amarelos` | Total de cartões amarelos |
| 4 | `cartoes_vermelhos` | Total de cartões vermelhos |
| 5 | `min_medio_gols` | Minuto médio em que o atleta marca |
| 6 | `min_medio_cartoes` | Minuto médio em que o atleta recebe cartão |
| 7 | `num_clubes` | Quantidade de clubes distintos |
| 8 | `num_temporadas` | Quantidade de temporadas ativas (mínimo 1) |

Todas as dimensões passam por **normalização Min-Max para o intervalo [0, 1]** e são gravadas na tabela `players_vectors_8d` (coluna `features vector(8)`). A base real resultante tem **2.455 atletas**.

### Escalas sintéticas

Para testar escalabilidade, o benchmark cria bases maiores a partir da base real:

1. sorteia vetores reais **com reposição**;
2. soma **ruído gaussiano** (média 0, desvio 0,02);
3. limita os valores ao intervalo [0, 1].

Isso gera as escalas de **10.000** e **50.000** vetores de forma reprodutível (sementes fixas).

---

## 4. Como o benchmark funciona

O script `benchmark_8d.py` executa, para **cada escala**:

1. **Carrega** os vetores e recria a tabela `bench_players_8d`.
2. Gera **200 vetores de consulta** (semente fixa `100`).
3. Executa o **Sequential Scan forçado** (`enable_indexscan = off`). Seus resultados são o *ground truth* (resposta exata) para calcular o recall.
4. Testa o **IVFFlat** para uma grade de `lists` (ver [seção 11](#11-personalizando-o-experimento)) combinada com `probes ∈ {1, 5, 10, 20}`.
5. Testa o **HNSW** com `(m, ef_construction) ∈ {(16, 64), (32, 128)}` combinado com `ef_search ∈ {10, 40, 100}`.

### Detalhes de medição

- **Warm-up:** 20 consultas antes de cada medição, para aquecer o cache.
- **Latência no cliente (`lat_*`):** tempo medido no Python (`time.perf_counter`) em torno de `execute` + `fetchall`.
- **Latência no motor (`lat_engine_avg`):** `Execution Time` retornado por `EXPLAIN (ANALYZE, FORMAT JSON)`.
- **Recall@10:** um resultado aproximado conta como acerto se sua distância é menor ou igual à distância do 10º vizinho da busca exata (tolerância de `1e-6`).
- **Auditoria do plano:** a coluna `audited_node_type` registra o tipo de nó que o PostgreSQL realmente usou (por exemplo `Index Scan` ou `Seq Scan`), para confirmar que o índice foi utilizado.

### Dois modos de execução

| Modo | Como funciona | O que mede |
|---|---|---|
| **Forced IndexScan** / **Forced SeqScan** | Desabilita o *seq scan* (ou o *index scan*) para forçar a estratégia testada | Desempenho puro de cada método (200 consultas) |
| **Natural Planner** | Deixa o planejador escolher livremente | Se o PostgreSQL escolhe o índice por conta própria. Usa **uma consulta** (a primeira) e o tempo do `EXPLAIN ANALYZE` |

> Os gráficos usam apenas os resultados do modo **forçado**, por terem 200 consultas por configuração.

---

## 5. Estrutura do repositório

```
.
├── arquivos/                    # CSVs do Kaggle (entrada do ETL)
│   ├── campeonato-brasileiro-full.csv
│   ├── campeonato-brasileiro-gols.csv
│   └── campeonato-brasileiro-cartoes.csv
├── docker-compose.yml           # Banco PostgreSQL 16 + pgvector
├── requirements.txt             # Dependências Python
├── etp_kaggle.py                # ETL: CSVs -> vetores 8D no PostgreSQL
├── benchmark_8d.py              # Benchmark (SeqScan, IVFFlat, HNSW)
├── gerar_graficos.py            # Gera os gráficos do artigo
├── results_8d_oficial.csv       # Resultados coletados (saída do benchmark)
├── graficos_tcc/                # Gráficos gerados (PNG)
└── README.md
```

---

## 6. Pré-requisitos

- **Git**
- **Docker** e **Docker Compose** (versão com o comando `docker compose`)
- **Python** 3.9 ou superior 
- Porta **5432** livre na sua máquina (ou ajuste, ver [Problemas comuns](#12-problemas-comuns))
- Recursos sugeridos: 2 CPUs e 4 GB de RAM livres para o contêiner do banco

---

## 7. Passo a passo para executar

> **A ordem importa:** cada etapa depende da anterior.

### Passo 1 — Clonar o repositório

```bash
git clone [URL-DO-REPOSITORIO]
cd [NOME-DA-PASTA]
```

### Passo 2 — Criar o ambiente virtual e instalar as dependências

**Linux / macOS**

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

**Windows (PowerShell)**

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

### Passo 3 — Colocar os dados do Kaggle na pasta `arquivos/`

Confirme que os três CSVs estão em `arquivos/` (se o repositório já os inclui, não precisa fazer nada; caso contrário, baixe-os em https://www.kaggle.com/datasets/adaoduque/campeonato-brasileiro-de-futebol:

```
arquivos/campeonato-brasileiro-full.csv
arquivos/campeonato-brasileiro-gols.csv
arquivos/campeonato-brasileiro-cartoes.csv
```

### Passo 4 — Subir o banco de dados (Docker)

```bash
docker compose up -d
```

Verifique se o banco está pronto:

```bash
docker exec tcc_postgres_vector pg_isready -U postgres
```

A resposta esperada é `accepting connections`. Se aparecer outra coisa, aguarde alguns segundos e repita.

### Passo 5 — Executar o ETL (criar e popular a base de vetores)

```bash
python etp_kaggle.py
```

Este passo lê os CSVs, calcula as 8 dimensões, cria a extensão `vector` e a tabela `players_vectors_8d`, e insere os atletas. Ao final, imprime algo como:

```
[OK] ETL Determinístico concluído! 2455 atletas em players_vectors_8d.
[INFO] Versão pgvector no banco: <versão>
```

### Passo 6 — Executar o benchmark

```bash
python benchmark_8d.py
```

O script percorre as três escalas, testa os três métodos e, ao final, grava o arquivo **`results_8d_oficial.csv`**.

> Esta etapa pode demorar, pois executa centenas de consultas para cada configuração, em três escalas. Deixe a máquina sem outras cargas pesadas para não distorcer as medições.

### Passo 7 — Gerar os gráficos

```bash
python gerar_graficos.py
```

Os gráficos são salvos em `graficos_tcc/`.

### Passo 8 — Encerrar o ambiente

```bash
docker compose down        # para o banco (mantém os dados no volume)
docker compose down -v     # para o banco e APAGA os dados (recomeçar do zero)
```

---

## 8. Reproduzindo tabelas e gráficos

### Gráficos

O script `gerar_graficos.py` lê `results_8d_oficial.csv` e produz, em `graficos_tcc/`:

| Arquivo | O que mostra |
|---|---|
| `grafico_tradeoff_latency_recall_50k.png` | Trade-off entre latência média e Recall@10 (N = 50.000) |
| `grafico_sensibilidade_hiperparametros.png` | Sensibilidade do recall aos hiperparâmetros (N = 50.000) |
| `grafico_tempo_construcao_50k.png` | Tempo de construção dos índices (N = 50.000) |
| `grafico_ocupacao_disco_50k.png` | Espaço em disco dos índices (N = 50.000) |

> Você **não precisa** rodar o benchmark de novo para gerar os gráficos: basta ter o `results_8d_oficial.csv` (já incluído neste repositório) e executar o Passo 7.

### Tabelas

Todos os números das tabelas do artigo vêm do `results_8d_oficial.csv`. Exemplo para listar os resultados de uma escala:

```python
import pandas as pd

df = pd.read_csv("results_8d_oficial.csv")
forced = df[df["mode"] != "Natural Planner"]

tabela = forced[forced["scale"] == 50000][
    ["method", "config", "lat_avg", "lat_p95", "recall", "build_time", "size_mb"]
]
print(tabela.to_string(index=False))
```

Troque `50000` por `2455` ou `10000` para as outras escalas.

### Colunas do `results_8d_oficial.csv`

| Coluna | Significado |
|---|---|
| `scale` | Número de vetores na tabela (N) |
| `table_size_mb` | Tamanho da tabela base em disco (MB) |
| `method` | Sequential Scan, IVFFlat ou HNSW |
| `mode` | Forced SeqScan, Forced IndexScan ou Natural Planner |
| `config` | Hiperparâmetros testados (ex.: `lists=100, probes=5`) |
| `audited_node_type` | Tipo de nó do plano de execução efetivamente usado |
| `lat_avg`, `lat_median`, `lat_std`, `lat_p95`, `lat_p99` | Latência no cliente (ms) |
| `lat_engine_avg` | Latência média reportada pelo motor via `EXPLAIN ANALYZE` (ms) |
| `recall` | Recall@10 médio |
| `build_time` | Tempo de construção do índice (s) |
| `size_mb` | Tamanho do índice em disco (MB) |

---

## 9. Ambiente Docker

O arquivo `docker-compose.yml` sobe um único serviço:

| Item | Valor |
|---|---|
| Imagem | `pgvector/pgvector:pg16` (PostgreSQL 16 com pgvector) |
| Contêiner | `tcc_postgres_vector` |
| Banco / usuário / senha | `tcc_sports` / `postgres` / `postgres` |
| Porta | `5432` |
| Limite de CPU | 2 CPUs |
| Limite de memória | 4 GB (sem uso adicional de swap) |
| Persistência | volume `pgdata` |

Parâmetros do PostgreSQL definidos no `command`:

- `max_parallel_workers_per_gather=0` e `max_parallel_maintenance_workers=0`: **desativam o paralelismo**, de modo que as comparações entre métodos sejam justas e menos sujeitas a variações de hardware;
- `maintenance_work_mem=512MB`: memória disponível para a construção dos índices.

> As credenciais são para uso **local de pesquisa**. Não use essa configuração em produção.

---

## 10. Resultados de referência

Exemplos obtidos com **N = 50.000** vetores, k = 10, no ambiente do autor (os valores variam conforme o hardware):

| Método | Configuração | Latência média (ms) | Recall@10 | Construção (s) | Índice (MB) |
|---|---|---:|---:|---:|---:|
| Sequential Scan | n/a | 9,29 | 1,0000 | n/a | n/a |
| IVFFlat | lists=100, probes=1 | 0,85 | 0,9060 | 0,236 | 2,90 |
| IVFFlat | lists=100, probes=5 | 1,62 | 1,0000 | 0,236 | 2,90 |
| IVFFlat | lists=200, probes=5 | 1,12 | 0,9985 | 0,322 | 3,33 |
| HNSW | m=16, efc=64, ef=40 | 0,81 | 1,0000 | 8,350 | 15,96 |
| HNSW | m=32, efc=128, ef=40 | 0,90 | 1,0000 | 26,497 | 26,08 |

O conjunto completo de resultados (todas as escalas e configurações) está em `results_8d_oficial.csv`.

---

## 11. Personalizando o experimento

Principais pontos de ajuste em `benchmark_8d.py`:

| O que alterar | Onde |
|---|---|
| Conexão com o banco | dicionário `DB_CONFIG` |
| Escalas testadas | `scales = [n_real, 10000, 50000]` em `run_benchmark()` |
| Quantidade de consultas | `n_queries=200` em `generate_query_vectors` |
| Valores de `lists` (IVFFlat) | `ivf_lists_grid` (varia conforme a escala) |
| Valores de `probes` | lista `[1, 5, 10, 20]` |
| Configurações do HNSW | `hnsw_configs` e lista de `ef_search` |
| Sementes aleatórias | parâmetro `seed` (dados: `42`, consultas: `100`) |

As grades de `lists` usadas são:

| Escala | `lists` testados |
|---|---|
| N < 10.000 | 10, 25, 50 |
| N = 10.000 | 10, 25, 50, 100 |
| N > 10.000 | 50, 100, 200 |

---

## 12. Problemas comuns

**`psycopg2.OperationalError: connection refused`**
O banco ainda não está de pé. Rode `docker compose ps`, confira se o contêiner está `running` e aguarde alguns segundos.

**Porta 5432 já em uso**
Você provavelmente tem outro PostgreSQL local. Pare-o ou troque o mapeamento em `docker-compose.yml` (por exemplo `"5433:5432"`) e ajuste `"port"` em `DB_CONFIG` nos scripts `etp_kaggle.py` e `benchmark_8d.py`.

**`FileNotFoundError` ao rodar o `etp_kaggle.py`**
Os CSVs não estão em `arquivos/`. Veja o [Passo 3](#passo-3--colocar-os-dados-do-kaggle-na-pasta-arquivos).

**`relation "players_vectors_8d" does not exist` ao rodar o benchmark**
O ETL (Passo 5) não foi executado. Rode `python etp_kaggle.py` antes.

**Erro ao instalar `psycopg2`**
Este projeto usa `psycopg2-binary`, que dispensa compilação. Se mesmo assim falhar, atualize o pip (`pip install --upgrade pip`).

**Quero recomeçar do zero**
`docker compose down -v` apaga o volume do banco. Depois repita a partir do Passo 4.

---

## 13. Reprodutibilidade e limitações

- **Sementes fixas** garantem os mesmos dados sintéticos e as mesmas consultas a cada execução.
- **Tempos absolutos mudam** de máquina para máquina (CPU, disco, outros processos). O que deve se manter é a **tendência** entre os métodos.
- O ambiente Docker limita CPU/memória e desativa o paralelismo para tornar a comparação mais controlada.
- Os dados sintéticos (10.000 e 50.000) derivam da base real com ruído gaussiano e **não** representam novos atletas.
- O modo **Natural Planner** usa **uma única consulta** por configuração; os resultados estatisticamente mais robustos são os do modo forçado (200 consultas).
- Os vetores têm **8 dimensões**; o comportamento dos índices pode ser diferente em dimensões mais altas.

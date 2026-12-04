# Avaliação de Desempenho de Busca Vetorial no PostgreSQL com pgvector

**Sequential Scan vs. IVFFlat vs. HNSW**

Este repositório contém o código, a configuração do ambiente e os resultados do experimento do TCC **"Avaliação de desempenho e eficiência de mecanismos de busca vetorial (Sequential Scan vs. IVFFlat vs. HNSW) em bancos de dados relacionais utilizando PostgreSQL e pgvector"**.

Com ele você consegue **reproduzir todo o experimento**: subir o banco de dados, carregar a base, executar o benchmark e gerar os gráficos apresentados no artigo.

> **TCC:** AVALIAÇÃO DE DESEMPENHO E EFICIÊNCIA DE MECANISMOS DE BUSCA VETORIAL (SEQUENTIAL SCAN VS. IVFFLAT VS. HNSW) EM BANCOS DE DADOS RELACIONAIS UTILIZANDO POSTGRESQL E PGVECTOR 
> **Autor:** Matheus Ribeiro · **Orientador:** Vitor Amadeu · **Instituição:** Universidade Veiga de Almeida.

---

## Sumário

1. [Objetivo](#objetivo)
2. [Estrutura do repositório](#estrutura-do-repositório)
3. [Pré-requisitos](#pré-requisitos)
4. [Como reproduzir](#como-reproduzir)
5. [Os dados: vetores de 8 dimensões](#os-dados-vetores-de-8-dimensões)
6. [Metodologia do benchmark](#metodologia-do-benchmark)
7. [Resultados](#resultados)
8. [Gráficos gerados](#gráficos-gerados)
9. [Formato do CSV de resultados](#formato-do-csv-de-resultados)
10. [Limitações e pontos de atenção](#limitações-e-pontos-de-atenção)
11. [Referências](#referências)

---

## Objetivo

Avaliar o trade-off entre **latência**, **qualidade da busca (Recall@10)**, **tempo de construção** e **ocupação em disco** de:

| Método | Tipo | Parâmetros avaliados |
|---|---|---|
| Sequential Scan | Busca exata (baseline / ground truth) | — |
| IVFFlat | Índice aproximado baseado em listas invertidas | `lists`, `probes` |
| HNSW | Índice aproximado baseado em grafo hierárquico | `m`, `ef_construction`, `ef_search` |

em três escalas de dados: **N = 2.455** (atletas reais), **N = 10.000** e **N = 50.000** (sintéticos).

---

## Estrutura do repositório

```
.
├── docker-compose.yml        # PostgreSQL 16 + pgvector com recursos limitados
├── etp_kaggle.py             # ETL: CSVs do Kaggle -> vetores 8D -> tabela players_vectors_8d
├── benchmark_8d.py           # Benchmark completo (gera results_8d_oficial.csv)
├── gerar_graficos.py         # Gera os gráficos do TCC a partir do CSV
├── results_8d_oficial.csv    # Resultados oficiais do benchmark
├── arquivos/                 # (não versionado) CSVs do Kaggle usados pelo ETL
│   ├── campeonato-brasileiro-full.csv
│   ├── campeonato-brasileiro-gols.csv
│   └── campeonato-brasileiro-cartoes.csv
└── graficos_tcc/             # Saída dos gráficos (criada automaticamente)
```

---

## Pré-requisitos

- **Docker** e **Docker Compose**
- **Python 3.9+**
- Bibliotecas Python:

```bash
pip install pandas numpy psycopg2-binary matplotlib seaborn
```

- Dataset **Campeonato Brasileiro** (Kaggle) com os três arquivos listados acima, colocados na pasta `arquivos/`.

---

## Como reproduzir

### 1. Subir o banco de dados

```bash
docker compose up -d
```

<img width="1464" height="153" alt="Captura de tela 2026-11-30 145102" src="https://github.com/user-attachments/assets/9e437ce5-43cb-4019-955d-c6a74466b3c1" />

Configuração do container (`docker-compose.yml`):

| Item | Valor |
|---|---|
| Imagem | `pgvector/pgvector:pg16` |
| Container | `tcc_postgres_vector` |
| Porta | `5432` |
| Banco / usuário / senha | `tcc_sports` / `postgres` / `postgres` |
| CPU | 2 |
| Memória / swap | 4 GB / 4 GB |
| `max_parallel_workers_per_gather` | `0` (sem paralelismo em consultas) |
| `max_parallel_maintenance_workers` | `0` (sem paralelismo na criação de índices) |
| `maintenance_work_mem` | `512MB` |

O paralelismo é desabilitado de propósito para que as medições sejam comparáveis e menos sujeitas a variação.

### 2. Executar o ETL

```bash
python etp_kaggle.py
```

<img width="665" height="75" alt="Captura de tela 2026-11-30 145049" src="https://github.com/user-attachments/assets/8871ac77-5f9f-44f5-a07e-6e6a73fea445" />

Lê os CSVs em `arquivos/`, calcula as 8 dimensões por atleta, normaliza (Min-Max) e popula a tabela `players_vectors_8d`. Ao final imprime o número de atletas e a versão do pgvector instalada (útil para a tabela de ambiente da monografia).

### 3. Executar o benchmark

```bash
python benchmark_8d.py
```

<img width="671" height="424" alt="image" src="https://github.com/user-attachments/assets/c25089b2-c609-44d9-b260-fd1fbc129859" />

Gera o arquivo `results_8d_oficial.csv`. A execução leva um tempo considerável, pois cada configuração roda 200 consultas com medição de tempo e `EXPLAIN ANALYZE`.

### 4. Gerar os gráficos

```bash
python gerar_graficos.py
```

<img width="696" height="88" alt="Captura de tela 2026-11-30 145018" src="https://github.com/user-attachments/assets/82c23a2c-6a6c-4c97-813c-6eaa2068a0ce" />

Os gráficos são salvos em `graficos_tcc/` (300 dpi).

---

## Os dados: vetores de 8 dimensões

O ETL (`etp_kaggle.py`) consolida, **por atleta**, as seguintes features a partir dos arquivos de gols e cartões (cruzados com o arquivo de partidas para obter o ano):

| # | Dimensão | Descrição |
|---|---|---|
| 1 | `gols_totais` | Total de gols (exclui gols contra) |
| 2 | `gols_penalti` | Gols de pênalti |
| 3 | `cartoes_amarelos` | Total de cartões amarelos |<img width="665" height="75" alt="Captura de tela 2026-11-30 145049" src="https://github.com/user-attachments/assets/1dbb224e-f706-4a04-9bdb-221753e815ff" />

| 4 | `cartoes_vermelhos` | Total de cartões vermelhos |
| 5 | `min_medio_gols` | Minuto médio dos gols |
| 6 | `min_medio_cartoes` | Minuto médio dos cartões |
| 7 | `num_clubes` | Nº de clubes distintos (união de gols e cartões) |
| 8 | `num_temporadas` | Nº de temporadas ativas (mínimo 1) |

Todas as dimensões são normalizadas com **Min-Max para o intervalo [0, 1]** e armazenadas na coluna `features vector(8)` da tabela `players_vectors_8d`. O processo é determinístico: não há componente aleatório no ETL.

O conjunto real contém **2.455 atletas** (atletas com ao menos um gol ou cartão registrado).

### Datasets sintéticos (escalas maiores)

Para N = 10.000 e N = 50.000, o `benchmark_8d.py` amostra com reposição (`seed = 42`) os vetores reais e adiciona ruído gaussiano (`média = 0`, `σ = 0,02`), com `clip` em [0, 1]. A tabela de trabalho é `bench_players_8d`, recriada a cada escala.

---

## Metodologia do benchmark

**Consultas:** 200 vetores de consulta (`seed = 100`), gerados da mesma forma (amostra dos vetores reais + ruído σ = 0,02). Consulta: `ORDER BY features <-> :q LIMIT 10`.

**Ground truth:** resultado exato do Sequential Scan para cada uma das 200 consultas.

**Recall@10:** para cada consulta, conta quantos dos 10 resultados aproximados têm distância ≤ à do 10º vizinho exato (com tolerância de `1e-6`), dividido por 10. Usar distância (e não ID) evita penalizar empates. O valor reportado é a média das 200 consultas.

**Latência:**
- `lat_avg`, `lat_median`, `lat_std`, `lat_p95`, `lat_p99`: tempo de parede medido no cliente (`time.perf_counter`), em ms, incluindo comunicação com o banco.
- `lat_engine_avg`: tempo de execução reportado pelo `EXPLAIN (ANALYZE, FORMAT JSON)`, em ms.
- Aquecimento (*warm-up*) de 20 consultas antes de cada medição.

**Grades de hiperparâmetros:**

| Escala | IVFFlat `lists` | IVFFlat `probes` | HNSW (`m`, `ef_construction`) | HNSW `ef_search` |
|---|---|---|---|---|
| 2.455 | 10, 25, 50 | 1, 5, 10, 20 | (16, 64), (32, 128) | 10, 40, 100 |
| 10.000 | 10, 25, 50, 100 | 1, 5, 10, 20 | (16, 64), (32, 128) | 10, 40, 100 |
| 50.000 | 50, 100, 200 | 1, 5, 10, 20 | (16, 64), (32, 128) | 10, 40, 100 |

**Modos de execução:**
- `Forced SeqScan` / `Forced IndexScan`: força o plano via `enable_seqscan` / `enable_indexscan`. É o modo usado nos gráficos e nas comparações.
- `Natural Planner`: deixa o planejador do PostgreSQL escolher livremente (medido com uma única consulta; ver [limitações](#limitações-e-pontos-de-atenção)).

**Índices:** o IVFFlat é construído após os dados serem carregados (necessário para bons centróides) e removido a cada nova configuração de `lists`. O tempo de construção e o tamanho (`pg_total_relation_size`) são registrados por índice.

---

## Resultados

Resumo para **N = 50.000** (modo forçado, 200 consultas). Latência = média no cliente.

| Método | Configuração | Latência (ms) | Recall@10 | Build (s) | Índice (MB) |
|---|---|---:|---:|---:|---:|
| Sequential Scan | — | 8,89 | 1,000 | — | — |
| IVFFlat | lists=50, probes=1 | 0,91 | 0,917 | 0,15 | 2,72 |
| IVFFlat | lists=50, probes=20 | 5,36 | 1,000 | 0,15 | 2,72 |
| IVFFlat | lists=100, probes=5 | 1,35 | 1,000 | 0,18 | 2,92 |
| IVFFlat | lists=200, probes=1 | 0,59 | 0,906 | 0,35 | 3,33 |
| IVFFlat | lists=200, probes=5 | 1,06 | 0,999 | 0,35 | 3,33 |
| IVFFlat | lists=200, probes=10 | 1,32 | 1,000 | 0,35 | 3,33 |
| HNSW | m=16, efc=64, ef=10 | 0,63 | 0,995 | 8,36 | 15,95 |
| HNSW | m=16, efc=64, ef=40 | 0,71 | 1,000 | 8,36 | 15,95 |
| HNSW | m=16, efc=64, ef=100 | 0,81 | 1,000 | 8,36 | 15,95 |
| HNSW | m=32, efc=128, ef=10 | 0,67 | 1,000 | 26,18 | 26,08 |
| HNSW | m=32, efc=128, ef=100 | 1,09 | 1,000 | 26,18 | 26,08 |

(A tabela completa, com todas as escalas e configurações, está em `results_8d_oficial.csv`.)

### Principais observações

- **Escala:** o Sequential Scan cresce de ~1,04 ms (N = 2.455) para ~2,29 ms (N = 10.000) e ~8,89 ms (N = 50.000); os índices aproximados mantêm latência abaixo de ~1,1 ms nas melhores configurações.
- **HNSW** alcança Recall@10 ≈ 1,0 já com `ef_search = 10~40`, com latência de 0,63–0,83 ms em N = 50.000 (cerca de 10× mais rápido que o Sequential Scan).
- **IVFFlat** exige ajuste de `probes`: com `probes = 1` o recall fica entre ~0,76 e ~0,92; com `probes ≥ 5–10` chega a ~1,0, mas a latência cresce de forma proporcional a `probes`. Em N = 50.000, `lists=200, probes=10` entrega recall 1,0 a 1,32 ms.
- **Custo de construção e espaço:** o HNSW é muito mais caro. Em N = 50.000, o índice HNSW (m=32, efc=128) leva ~26 s e ocupa ~26 MB, contra ~0,15–0,35 s e ~2,7–3,3 MB do IVFFlat.
- **Recall baixo-dimensional:** como os vetores têm apenas 8 dimensões, ambos os índices atingem recall alto com poucos recursos; os resultados não devem ser extrapolados diretamente para embeddings de alta dimensão.

---

## Gráficos gerados

`gerar_graficos.py` usa apenas as linhas em modo forçado (exclui `Natural Planner`) e gera, para N = 50.000:

| Arquivo | Conteúdo |
|---|---|
| `grafico_tradeoff_latency_recall_50k.png` | Dispersão Latência × Recall@10 por método, com linha de referência do Sequential Scan |
| `grafico_sensibilidade_hiperparametros.png` | Recall@10 por configuração (IVFFlat × HNSW) |
| `grafico_tempo_construcao_50k.png` | Tempo de construção do índice por configuração |
| `grafico_ocupacao_disco_50k.png` | Tamanho do índice em disco (MB) por configuração |

---

## Formato do CSV de resultados

`results_8d_oficial.csv` (uma linha por escala × método × configuração × modo):

| Coluna | Descrição |
|---|---|
| `scale` | Número de vetores (N) |
| `table_size_mb` | Tamanho total da tabela base (MB) |
| `method` | `Sequential Scan`, `IVFFlat` ou `HNSW` |
| `mode` | `Forced SeqScan`, `Forced IndexScan` ou `Natural Planner` |
| `config` | Hiperparâmetros (ex.: `lists=100, probes=5`; `m=16, efc=64, ef=40`) |
| `audited_node_type` | Nó raiz do plano obtido via `EXPLAIN` |
| `lat_avg`, `lat_median`, `lat_std`, `lat_p95`, `lat_p99` | Estatísticas da latência medida no cliente (ms) |
| `lat_engine_avg` | Tempo de execução médio reportado pelo `EXPLAIN ANALYZE` (ms) |
| `recall` | Recall@10 médio |
| `build_time` | Tempo de criação do índice (s) |
| `size_mb` | Tamanho do índice (MB) |

---

## Limitações e pontos de atenção

- **Dados sintéticos:** as escalas de 10.000 e 50.000 são derivadas de reamostragem + ruído dos 2.455 vetores reais; a distribuição não representa um conjunto real daquele tamanho.
- **Baixa dimensionalidade (8D):** o comportamento de IVFFlat/HNSW pode diferir bastante em dimensões maiores (ex.: 384, 768, 1536).
- **`audited_node_type`:** o script registra o nó **raiz** do plano, que é sempre `Limit`. Para confirmar o uso do índice, seria necessário inspecionar o nó filho (ex.: `Index Scan` vs. `Seq Scan`). Se for citar essa auditoria no texto, vale ajustar `audit_explain_plan` para descer na árvore (`plan_node['Plans']`).
- **Modo `Natural Planner`:** é medido com **uma única consulta** (`query_vecs_main[0]`) e reporta o tempo do `EXPLAIN ANALYZE`; o `recall` dessas linhas é copiado do modo forçado. Por isso não é comparável estatisticamente ao modo forçado e fica fora dos gráficos.
- **Overhead do `EXPLAIN ANALYZE`:** `lat_engine_avg` inclui a instrumentação do `EXPLAIN ANALYZE` e pode ser maior que a latência medida no cliente (ocorre no Sequential Scan em N = 50.000). A métrica principal para comparação é `lat_avg`.
- **Ambiente local:** a latência inclui o tempo de ida e volta ao container Docker na mesma máquina; resultados absolutos dependem do hardware.
- **Reprodutibilidade:** os *seeds* são fixos (`42` para o dataset e `100` para as consultas), mas tempos variam entre execuções.

---

## Referências

- pgvector — <https://github.com/pgvector/pgvector>
- Malkov, Y. A.; Yashunin, D. A. *Efficient and Robust Approximate Nearest Neighbor Search Using Hierarchical Navigable Small World Graphs* (HNSW), IEEE TPAMI, 2018.
- Jégou, H.; Douze, M.; Schmid, C. *Product Quantization for Nearest Neighbor Search*, IEEE TPAMI, 2011 (base do IVF).
- Dataset: *Campeonato Brasileiro de Futebol* (Kaggle).

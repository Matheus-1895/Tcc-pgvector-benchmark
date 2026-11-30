# TCC — Benchmark de Busca Vetorial com PostgreSQL e pgvector

> Projeto de Trabalho de Conclusão de Curso (TCC) em Engenharia da Computação, voltado à avaliação de desempenho de mecanismos de busca vetorial utilizando PostgreSQL e pgvector, além da exploração estatística de dados históricos do futebol brasileiro.

---

## Sobre o projeto

Este projeto tem como objetivo explorar, implementar e avaliar mecanismos de busca vetorial utilizando PostgreSQL e a extensão pgvector, investigando aspectos relacionados ao desempenho, escalabilidade, latência, consumo de memória e qualidade da recuperação de dados.

O trabalho está relacionado ao crescimento das aplicações de Inteligência Artificial, Machine Learning, Processamento de Linguagem Natural (PLN) e sistemas de recuperação de informações, nos quais embeddings são utilizados para representar dados em espaços vetoriais.

A busca vetorial permite identificar elementos semanticamente semelhantes por meio de comparações matemáticas entre vetores, sendo utilizada em aplicações como sistemas de recomendação, busca semântica, recuperação de documentos e arquiteturas RAG (Retrieval-Augmented Generation).

Além dos experimentos com busca vetorial, o projeto possui um módulo de análise estatística de dados do futebol, desenvolvido em Python, que permite investigar características de clubes, jogadores, gols e cartões a partir de arquivos CSV.

---

## Objetivos

### Objetivo geral

Investigar e avaliar o desempenho da utilização do PostgreSQL com a extensão pgvector para armazenamento, indexação e recuperação de dados vetoriais, analisando aspectos de desempenho, escalabilidade, consumo de recursos e qualidade dos resultados recuperados.

### Objetivos específicos

- Compreender o funcionamento dos embeddings e sua representação vetorial.
- Explorar a utilização da extensão pgvector no PostgreSQL.
- Implementar e executar experimentos de busca vetorial.
- Investigar mecanismos de indexação e recuperação de vetores.
- Avaliar o desempenho das consultas em diferentes cenários.
- Analisar aspectos relacionados à latência e consumo de memória.
- Investigar a relação entre desempenho e qualidade da recuperação.
- Gerar gráficos para visualização dos resultados experimentais.
- Desenvolver análises estatísticas complementares utilizando dados do futebol.
- Identificar características estatísticas de clubes e jogadores a partir de dados históricos.

---

## Tecnologias utilizadas

| Tecnologia | Aplicação |
|---|---|
| PostgreSQL | Armazenamento e gerenciamento dos dados. |
| pgvector | Extensão para armazenamento, indexação e busca vetorial. |
| Python | Execução dos benchmarks, processamento de dados, análises estatísticas e geração de gráficos. |
| Docker | Configuração e execução do ambiente do banco de dados. |
| Docker Compose | Gerenciamento dos serviços e ambiente PostgreSQL. |
| SQL | Consultas, manipulação e operações no banco de dados. |
| CSV | Armazenamento dos resultados experimentais e conjuntos de dados utilizados nas análises. |
| Git | Controle de versão. |
| GitHub | Versionamento, documentação e disponibilização do projeto. |

---

## Banco de dados vetorial

O pgvector é uma extensão do PostgreSQL que permite armazenar, manipular e consultar vetores diretamente no banco de dados.

Sua utilização possibilita integrar dados relacionais tradicionais com representações vetoriais, permitindo executar consultas de similaridade sem a necessidade de utilizar exclusivamente sistemas especializados em bancos de dados vetoriais.

Entre os recursos disponibilizados estão:

- Armazenamento de embeddings.
- Comparação de vetores.
- Busca por vizinhos mais próximos.
- Busca exata.
- Busca aproximada.
- Indexação vetorial.
- Utilização de diferentes métricas de distância.
- Integração com estruturas relacionais do PostgreSQL.

Documentação oficial:

https://github.com/pgvector/pgvector

---

## Busca vetorial

A busca vetorial utiliza representações numéricas de dados para identificar elementos semelhantes a partir de métricas matemáticas.

Embeddings podem representar textos, documentos, imagens ou outros tipos de dados, permitindo que elementos semelhantes sejam identificados por meio de suas posições em um espaço vetorial.

### Métricas utilizadas pelo pgvector

O pgvector disponibiliza diferentes operadores de comparação vetorial:

| Operador | Descrição |
|---|---|
| `<->` | Distância Euclidiana (L2). |
| `<#>` | Produto interno negativo (Negative Inner Product). |
| `<=>` | Distância de cosseno (Cosine Distance). |

A escolha da métrica influencia a maneira como os vetores são comparados e deve considerar as características do conjunto de dados e a representação utilizada.

---

## Indexação vetorial

Os mecanismos de indexação podem melhorar a eficiência da recuperação de vetores, especialmente em conjuntos de dados maiores, reduzindo a necessidade de comparar diretamente todos os elementos armazenados.

O pgvector disponibiliza diferentes estratégias de indexação para busca aproximada.

### HNSW

O HNSW (Hierarchical Navigable Small World) é um algoritmo de busca aproximada de vizinhos mais próximos baseado em grafos hierárquicos.

Sua estrutura utiliza diferentes camadas de grafos para facilitar a navegação entre vetores e localizar elementos semelhantes.

Entre seus parâmetros estão:

- **m:** controla o número de conexões utilizadas por elemento no grafo.
- **ef_construction:** controla o tamanho da lista de candidatos utilizada durante a construção do índice.
- **ef_search:** controla a quantidade de candidatos considerados durante a busca.

Esses parâmetros podem influenciar o desempenho da construção do índice, a latência das consultas e a qualidade dos resultados recuperados.

### IVFFlat

O IVFFlat é um mecanismo de indexação aproximada que utiliza agrupamentos de vetores para restringir a área pesquisada durante a recuperação de dados.

Os vetores são organizados em listas, permitindo que a consulta investigue determinados agrupamentos em vez de percorrer necessariamente todo o conjunto de dados.

Entre seus parâmetros estão:

- **lists:** quantidade de listas utilizadas na organização dos vetores.
- **probes:** quantidade de listas investigadas durante a consulta.

A configuração desses parâmetros pode influenciar o desempenho das consultas e a qualidade dos resultados recuperados.

---

## Benchmark

O projeto possui um módulo de benchmark destinado à execução de experimentos de busca vetorial, coleta de métricas e geração de dados para análise.

O benchmark permite avaliar o comportamento do sistema a partir dos resultados gerados durante os experimentos, possibilitando a análise de aspectos como escalabilidade, consumo de memória, latência e qualidade da recuperação.

### Métricas analisadas

| Métrica | Descrição |
|---|---|
| Latência média | Tempo médio necessário para executar as consultas experimentais. |
| Recall@10 | Métrica utilizada para avaliar a qualidade da recuperação, considerando os resultados relevantes entre os 10 primeiros retornados. |
| Ocupação de memória | Análise do consumo de memória observado durante os experimentos. |
| Escalabilidade | Análise do comportamento do desempenho conforme as condições ou dimensões experimentais são alteradas. |
| Trade-off | Investigação da relação entre latência e qualidade da recuperação, representada pelo Recall@10. |

### Análise de desempenho

Os resultados do benchmark são armazenados em arquivos CSV, permitindo posteriormente a análise dos dados e a geração de gráficos.

A avaliação busca compreender como o comportamento da busca vetorial pode variar conforme as condições experimentais, possibilitando investigar a relação entre eficiência, recursos computacionais e qualidade dos resultados.

---

## Análise estatística do futebol

Além do benchmark vetorial, o projeto possui um módulo de análise estatística desenvolvido em Python, utilizando arquivos CSV contendo dados históricos do futebol.

Esse módulo permite selecionar uma temporada e um clube para realizar análises específicas, filtrando os dados de acordo com os parâmetros definidos no código.

### Estatísticas analisadas

- Cartões recebidos por jogadores.
- Distribuição de cartões por posição.
- Gols por período da partida.
- Artilharia do clube selecionado.

### Configuração da análise

A análise permite definir a temporada e o clube que serão utilizados como filtros.

Exemplo de configuração:

```python
ANO_FILTRO = 2019
CLUBE_FILTRO = "Flamengo"
```

Os valores podem ser alterados para selecionar outra temporada ou clube, conforme os dados disponíveis nos arquivos CSV.

### Resultados da análise

A análise estatística permite explorar características de um determinado clube, investigando aspectos relacionados à disciplina dos jogadores, distribuição de gols ao longo da partida e desempenho ofensivo individual.

O objetivo desse módulo é permitir uma exploração dos dados históricos do futebol por meio de filtros e análises estatísticas, contribuindo para a compreensão de padrões relacionados às equipes e aos jogadores.

---

## Fluxo de execução

O projeto possui um fluxo de execução composto por etapas de configuração do ambiente, preparação dos dados, execução dos experimentos, geração de gráficos e análise estatística.

```mermaid
flowchart TD
    A[Docker Compose] --> B[PostgreSQL]
    B --> C[etp_kagle]
    C --> D[Preparação dos dados]
    D --> E[Benchmark vetorial]
    E --> F[Arquivo CSV de resultados]
    F --> G[Gerar gráficos]
    G --> H[Gráficos em graficos_tcc]
    I[Arquivos CSV de futebol] --> J[analise_estatistica_tcc]
    J --> K[Estatísticas do clube]
```

---

## Como executar o projeto

### 1. Inicializar o PostgreSQL

O primeiro passo é executar o `docker-compose`, responsável por configurar e iniciar o ambiente PostgreSQL utilizado pelo projeto.

O ambiente deve estar devidamente inicializado antes de executar os scripts Python que dependem do banco de dados.

### 2. Executar a preparação dos dados

Após iniciar o banco de dados, executar o script `etp_kagle`, responsável pela etapa de preparação dos dados utilizados no projeto.

### 3. Executar o benchmark

Depois da preparação dos dados, executar o script de benchmark.

Essa etapa realiza os experimentos e gera um arquivo CSV contendo os resultados coletados.

### 4. Gerar os gráficos

Após a geração do CSV pelo benchmark, executar o script `gerar_grafico`.

O script produz três gráficos, armazenados na pasta `graficos_tcc`:

- **Escalabilidade:** visualização dos resultados relacionados à escalabilidade dos experimentos.
- **Ocupação de memória:** visualização dos dados relacionados ao consumo de memória.
- **Trade-off entre latência média e Recall@10:** análise da relação entre tempo de consulta e qualidade da recuperação.

### 5. Executar a análise estatística

Por último, executar o script `analise_estatistica_tcc`.

Esse script utiliza os arquivos CSV armazenados na pasta `arquivos`, aplica os filtros definidos e gera análises estatísticas relacionadas ao clube selecionado.

As análises incluem:

- Cartões por jogador.
- Cartões por posição.
- Gols por período.
- Artilharia do clube.

---

## Organização dos resultados

Os resultados do benchmark são armazenados em arquivos CSV, que servem como base para a geração dos gráficos e análise experimental.

Os gráficos produzidos pelo script `gerar_grafico` são armazenados na pasta:

```text
graficos_tcc/
```

Os arquivos CSV utilizados na análise estatística do futebol estão organizados na pasta:

```text
arquivos/
```

Essa organização permite separar os dados utilizados na análise futebolística dos resultados produzidos pelos experimentos de busca vetorial.

---

## Resultados experimentais

Os resultados dos experimentos são utilizados para avaliar o comportamento da busca vetorial no ambiente configurado.

A análise dos resultados contempla aspectos relacionados a:

- Escalabilidade.
- Consumo de memória.
- Latência média.
- Recall@10.
- Relação entre desempenho e qualidade da recuperação.

Os gráficos gerados permitem visualizar o comportamento das métricas e auxiliar na interpretação dos resultados obtidos durante os experimentos.

As conclusões devem considerar as configurações utilizadas, as características do conjunto de dados e as condições do ambiente experimental.

---

## Limitações experimentais

Os resultados obtidos em benchmarks estão sujeitos às características do ambiente utilizado, incluindo:

- Hardware.
- Sistema operacional.
- Versão do PostgreSQL.
- Versão do pgvector.
- Configuração dos índices.
- Dimensão dos vetores.
- Volume de dados.
- Parâmetros de busca.
- Configuração do Docker.
- Condições de execução dos experimentos.

Essas características devem ser consideradas durante a interpretação e comparação dos resultados.

---

## Referências

- PostgreSQL — https://www.postgresql.org/
- pgvector — https://github.com/pgvector/pgvector
- Documentação oficial do PostgreSQL — https://www.postgresql.org/docs/
- Docker — https://www.docker.com/
- Docker Compose — https://docs.docker.com/compose/

---

## Autor

**Matheus Ribeiro**

Trabalho de Conclusão de Curso — Engenharia da Computação.

GitHub: https://github.com/Matheus-1895

---

## Licença

Projeto desenvolvido para fins acadêmicos e de pesquisa.

A definição de uma licença de distribuição poderá ser realizada posteriormente, conforme a finalidade e as condições de disponibilização do código.

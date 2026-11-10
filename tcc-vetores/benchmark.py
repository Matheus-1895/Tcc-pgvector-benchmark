"""
Benchmark pgvector: Sequential Scan vs IVFFlat vs HNSW (distancia L2, vector_l2_ops).
 
Uso:
    python benchmark.py                 # volumes padrao (SIZES)
    python benchmark.py 441 10000       # volumes escolhidos
Saida: results_<volumes>.csv
 
Protocolo:
- Base = tabela `players` (vetores reais, Min-Max [0,1]). Volumes maiores que a base real
  sao obtidos por ampliacao sintetica (amostra real + ruido gaussiano, recortado em [0,1]).
- Consultas: vetores reais + ruido (nao pertencem a base -> sem auto-correspondencia).
- Ground truth: busca exata (indices desligados, sem paralelismo).
- Cada configuracao: warm-up, REPS repeticoes por consulta.
- Metricas: latencia cliente (media, mediana, desvio, p95, p99), tempo no servidor
  (EXPLAIN ANALYZE), Recall@K por IDs e por distancia, tempo de build, tamanho do indice.
"""
import csv
import json
import re
import sys
import time
import statistics as st
 
import numpy as np
import psycopg2
from psycopg2.extras import execute_values
 
# ---------------- PARAMETROS DO EXPERIMENTO ----------------
SEED = 42
K = 10
N_QUERIES = 200
REPS = 3
WARMUP_QUERIES = 20
SERVER_TIME_QUERIES = 20
SIZES = [441, 10_000, 50_000]
NOISE_STD = 0.05                  # ruido: ampliacao sintetica e geracao das consultas
 
IVFFLAT_LISTS = [10, 25, 50, 100, 200]   # filtrado por lists <= size/10
IVFFLAT_PROBES = [1, 5, 10, 20]
HNSW_BUILD = [(16, 64), (32, 128)]       # (m, ef_construction)
HNSW_EF_SEARCH = [10, 40, 100]
MAINTENANCE_WORK_MEM = "512MB"
 
DB = dict(dbname="tcc_sports", user="postgres", password="postgres",
          host="localhost", port="5432")
# ------------------------------------------------------------
 
rng = np.random.default_rng(SEED)
 
FIELDS = ["size", "method", "lists", "probes", "m", "ef_construction", "ef_search",
          "build_s", "index_mb", "lat_mean_ms", "lat_median_ms", "lat_std_ms",
          "lat_p95_ms", "lat_p99_ms", "server_mean_ms",
          "recall_id", "recall_dist", "index_used"]
 
SQL = "SELECT id, features <-> %s::vector AS d FROM bench ORDER BY features <-> %s::vector LIMIT %s"
 
 
def vec_literal(v):
    return "[" + ",".join(f"{x:.6f}" for x in v) + "]"
 
 
def load_real(cur):
    cur.execute("SELECT features::text FROM players ORDER BY id")
    return np.array([json.loads(r[0]) for r in cur.fetchall()], dtype=np.float64)
 
 
def build_dataset(real, size):
    if size <= len(real):
        return real[rng.choice(len(real), size=size, replace=False)]
    base = real[rng.integers(0, len(real), size=size - len(real))]
    synth = np.clip(base + rng.normal(0, NOISE_STD, base.shape), 0, 1)
    return np.vstack([real, synth])
 
 
def make_queries(real, n):
    base = real[rng.integers(0, len(real), size=n)]
    q = np.clip(base + rng.normal(0, NOISE_STD, base.shape), 0, 1)
    return [vec_literal(v) for v in q]
 
 
def load_table(cur, data):
    cur.execute("DROP TABLE IF EXISTS bench CASCADE;")
    cur.execute(f"CREATE TABLE bench (id INT PRIMARY KEY, features vector({data.shape[1]}));")
    rows = [(i, vec_literal(v)) for i, v in enumerate(data)]
    execute_values(cur, "INSERT INTO bench (id, features) VALUES %s", rows,
                   template="(%s, %s::vector)", page_size=5000)
    cur.execute("ANALYZE bench;")
 
 
def run_query(cur, q):
    t0 = time.perf_counter()
    cur.execute(SQL, (q, q, K))
    rows = cur.fetchall()
    return (time.perf_counter() - t0) * 1000, [r[0] for r in rows], [r[1] for r in rows]
 
 
def server_ms(cur, q):
    cur.execute("EXPLAIN (ANALYZE) " + SQL, (q, q, K))
    plan = "\n".join(r[0] for r in cur.fetchall())
    m = re.search(r"Execution Time: ([\d.]+) ms", plan)
    return float(m.group(1)) if m else float("nan")
 
 
def uses_index(cur, q):
    cur.execute("EXPLAIN " + SQL, (q, q, K))
    return "Index Scan" in "\n".join(r[0] for r in cur.fetchall())
 
 
def measure(cur, queries, truth, labels, writer, extra):
    for q in queries[:WARMUP_QUERIES]:
        run_query(cur, q)
    lat, r_id, r_dist = [], [], []
    for q, (gt_ids, gt_d) in zip(queries, truth):
        ids, ds = [], []
        for _ in range(REPS):
            t, ids, ds = run_query(cur, q)
            lat.append(t)
        r_id.append(len(set(ids) & set(gt_ids)) / K)
        kth = gt_d[-1]
        r_dist.append(sum(1 for d in ds if d <= kth * (1 + 1e-6) + 1e-9) / K)
    srv = [server_ms(cur, q) for q in queries[:SERVER_TIME_QUERIES]]
    row = dict(labels)
    row.update(extra)
    row.update(
        lat_mean_ms=round(st.mean(lat), 4), lat_median_ms=round(st.median(lat), 4),
        lat_std_ms=round(st.pstdev(lat), 4),
        lat_p95_ms=round(float(np.percentile(lat, 95)), 4),
        lat_p99_ms=round(float(np.percentile(lat, 99)), 4),
        server_mean_ms=round(float(np.nanmean(srv)), 4),
        recall_id=round(st.mean(r_id), 4), recall_dist=round(st.mean(r_dist), 4),
        index_used=uses_index(cur, queries[0]),
    )
    writer.writerow(row)
    print(row, flush=True)
 
 
def index_mb(cur):
    cur.execute("SELECT pg_relation_size('bench_idx')/1024.0/1024.0")
    return round(float(cur.fetchone()[0]), 3)
 
 
def build_index(cur, ddl):
    cur.execute("DROP INDEX IF EXISTS bench_idx;")
    t0 = time.perf_counter()
    cur.execute(ddl)
    return round(time.perf_counter() - t0, 3), index_mb(cur)
 
 
def main():
    sizes = [int(a) for a in sys.argv[1:]] or SIZES
    out = "results_" + "_".join(str(s) for s in sizes) + ".csv"
 
    conn = psycopg2.connect(**DB)
    conn.autocommit = True
    cur = conn.cursor()
    cur.execute("CREATE EXTENSION IF NOT EXISTS vector;")
    cur.execute(f"SET maintenance_work_mem = '{MAINTENANCE_WORK_MEM}';")
    real = load_real(cur)
    print(f"Base real: {len(real)} vetores, dim={real.shape[1]} | volumes: {sizes} | saida: {out}")
 
    with open(out, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS, restval="")
        w.writeheader()
        for size in sizes:
            print(f"\n===== VOLUME {size} =====", flush=True)
            data = build_dataset(real, size)
            load_table(cur, data)
            queries = make_queries(real, N_QUERIES)
 
            # Ground truth e baseline: sem indices, sem paralelismo
            cur.execute("SET enable_indexscan = off;")
            cur.execute("SET enable_bitmapscan = off;")
            cur.execute("SET enable_seqscan = on;")
            cur.execute("SET max_parallel_workers_per_gather = 0;")
            truth = []
            for q in queries:
                _, ids, ds = run_query(cur, q)
                truth.append((ids, ds))
            measure(cur, queries, truth, dict(size=size, method="seqscan"), w, {})
 
            # Indices
            cur.execute("SET enable_indexscan = on;")
            cur.execute("SET enable_bitmapscan = on;")
            cur.execute("SET enable_seqscan = off;")
 
            for lists in [l for l in IVFFLAT_LISTS if l <= max(10, size // 10)]:
                build, mb = build_index(
                    cur, "CREATE INDEX bench_idx ON bench USING ivfflat "
                         f"(features vector_l2_ops) WITH (lists = {lists});")
                for probes in IVFFLAT_PROBES:
                    cur.execute(f"SET ivfflat.probes = {probes};")
                    measure(cur, queries, truth,
                            dict(size=size, method="ivfflat", lists=lists, probes=probes),
                            w, dict(build_s=build, index_mb=mb))
 
            for m, efc in HNSW_BUILD:
                build, mb = build_index(
                    cur, "CREATE INDEX bench_idx ON bench USING hnsw "
                         f"(features vector_l2_ops) WITH (m = {m}, ef_construction = {efc});")
                for efs in HNSW_EF_SEARCH:
                    cur.execute(f"SET hnsw.ef_search = {efs};")
                    measure(cur, queries, truth,
                            dict(size=size, method="hnsw", m=m, ef_construction=efc,
                                 ef_search=efs),
                            w, dict(build_s=build, index_mb=mb))
            f.flush()
 
    cur.close()
    conn.close()
    print(f"\nConcluido. Resultados em {out}")
 
 
if __name__ == "__main__":
    main()
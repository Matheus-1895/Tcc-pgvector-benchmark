import time
import json
import numpy as np
import pandas as pd
import psycopg2
from psycopg2.extras import execute_batch

DB_CONFIG = {
    "dbname": "tcc_sports",
    "user": "postgres",
    "password": "postgres",
    "host": "localhost",
    "port": 5432
}

def get_connection():
    conn = psycopg2.connect(**DB_CONFIG)
    conn.autocommit = True
    return conn

def fetch_base_vectors():
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("SELECT features FROM players_vectors_8d;")
    rows = cur.fetchall()
    cur.close()
    conn.close()
    return np.array([np.array(json.loads(r[0]), dtype=float) for r in rows])

def generate_synthetic_dataset(base_vecs, target_size, seed=42):
    np.random.seed(seed)
    n_base = len(base_vecs)
    if target_size <= n_base:
        return base_vecs[:target_size]
    indices = np.random.choice(n_base, size=target_size, replace=True)
    noise = np.random.normal(loc=0.0, scale=0.02, size=(target_size, 8))
    return np.clip(base_vecs[indices] + noise, 0.0, 1.0)

def populate_benchmark_table(conn, vectors):
    cur = conn.cursor()
    cur.execute("DROP TABLE IF EXISTS bench_players_8d CASCADE;")
    cur.execute("CREATE TABLE bench_players_8d (id SERIAL PRIMARY KEY, features vector(8));")
    insert_sql = "INSERT INTO bench_players_8d (features) VALUES (%s);"
    tuples = [(str([float(x) for x in v]),) for v in vectors]
    execute_batch(cur, insert_sql, tuples, page_size=1000)
    cur.execute("ANALYZE bench_players_8d;")
    cur.close()

def get_relation_size_mb(conn, relation_name):
    cur = conn.cursor()
    cur.execute("SELECT pg_total_relation_size(%s);", (relation_name,))
    size_bytes = cur.fetchone()[0]
    cur.close()
    return round(size_bytes / (1024 * 1024), 2)

def generate_query_vectors(base_vecs, n_queries=200, seed=100):
    np.random.seed(seed)
    indices = np.random.choice(len(base_vecs), size=n_queries, replace=True)
    noise = np.random.normal(0.0, 0.02, size=(n_queries, 8))
    queries = np.clip(base_vecs[indices] + noise, 0.0, 1.0)
    return [[float(x) for x in q] for q in queries]

def audit_explain_plan(cur, query_sql, query_params):
    explain_sql = f"EXPLAIN (ANALYZE, FORMAT JSON) {query_sql}"
    cur.execute(explain_sql, query_params)
    plan_json = cur.fetchone()[0]
    plan_node = plan_json[0]['Plan']
    node_type = plan_node.get('Node Type', 'Unknown')
    exec_time = plan_json[0]['Execution Time']
    return node_type, exec_time

def run_benchmark():
    print("--> Iniciando Benchmark Vetorial 8D Oficial (Atendendo todas as observações do orientador)...")
    base_vecs = fetch_base_vectors()
    n_real = len(base_vecs)
    scales = [n_real, 10000, 50000]

    results = []
    conn = get_connection()

    for scale in scales:
        print(f"\n=== AVALIANDO ESCALA N = {scale} VETORES ===")
        vecs_scale = generate_synthetic_dataset(base_vecs, scale)
        populate_benchmark_table(conn, vecs_scale)
        table_size_mb = get_relation_size_mb(conn, "bench_players_8d")
        print(f"   Tamanho da Tabela Base em Disco: {table_size_mb} MB")

        cur = conn.cursor()
        
        # 200 consultas de referência para Ground Truth e medição
        query_vecs_main = generate_query_vectors(base_vecs, n_queries=200, seed=100)

        # Grade de lists baseada na recomendação (rows/1000) e expandida para teste de variabilidade
        if scale < 10000:
            ivf_lists_grid = [10, 25, 50]
        elif scale == 10000:
            ivf_lists_grid = [10, 25, 50, 100]
        else:
            ivf_lists_grid = [50, 100, 200]

        # ---------------------------------------------------------
        # 1. GROUND TRUTH E SEQUENTIAL SCAN (FORÇADO)
        # ---------------------------------------------------------
        print("--> Executando Sequential Scan (Forçado)...")
        cur.execute("SET enable_indexscan = off; SET enable_seqscan = on;")
        
        # Warm-up
        for q in query_vecs_main[:20]:
            q_str = str([float(x) for x in q])
            cur.execute("SELECT id FROM bench_players_8d ORDER BY features <-> %s::vector LIMIT 10;", (q_str,))
            cur.fetchall()

        ground_truth = {}
        latencies_seq_wall = []
        latencies_seq_engine = []

        for idx, q in enumerate(query_vecs_main):
            q_str = str([float(x) for x in q])
            cur.execute("SELECT id, features <-> %s::vector AS dist FROM bench_players_8d ORDER BY features <-> %s::vector LIMIT 10;", (q_str, q_str))
            rows = cur.fetchall()
            ground_truth[idx] = rows

            node_type, eng_time = audit_explain_plan(cur, "SELECT id FROM bench_players_8d ORDER BY features <-> %s::vector LIMIT 10;", (q_str,))
            latencies_seq_engine.append(eng_time)

            # Execução independente com medição pontual
            t0 = time.perf_counter()
            cur.execute("SELECT id FROM bench_players_8d ORDER BY features <-> %s::vector LIMIT 10;", (q_str,))
            cur.fetchall()
            t1 = time.perf_counter()
            latencies_seq_wall.append((t1 - t0) * 1000.0)

        results.append({
            "scale": scale, "table_size_mb": table_size_mb, "method": "Sequential Scan", 
            "mode": "Forced SeqScan", "config": "N/A", "audited_node_type": node_type,
            "lat_avg": round(float(np.mean(latencies_seq_wall)), 2),
            "lat_engine_avg": round(float(np.mean(latencies_seq_engine)), 2),
            "lat_median": round(float(np.median(latencies_seq_wall)), 2),
            "lat_std": round(float(np.std(latencies_seq_wall)), 2),
            "lat_p95": round(float(np.percentile(latencies_seq_wall, 95)), 2),
            "lat_p99": round(float(np.percentile(latencies_seq_wall, 99)), 2),
            "recall": 1.000, "build_time": 0.0, "size_mb": 0.0
        })

        # ---------------------------------------------------------
        # 2. IVFFLAT (FORÇADO E MODOS DO PLANEJADOR)
        # ---------------------------------------------------------
        print("--> Avaliando IVFFlat...")
        for lists_val in ivf_lists_grid:
            t0_b = time.perf_counter()
            cur.execute(f"CREATE INDEX idx_ivfflat ON bench_players_8d USING ivfflat (features vector_l2_ops) WITH (lists = {lists_val});")
            t1_b = time.perf_counter()
            build_ivf = t1_b - t0_b
            size_ivf = get_relation_size_mb(conn, "idx_ivfflat")

            for probe in [1, 5, 10, 20]:
                cur.execute(f"SET ivfflat.probes = {probe};")
                
                # Teste 2.1: Modo Forçado (IndexScan ON, SeqScan OFF)
                cur.execute("SET enable_seqscan = off; SET enable_indexscan = on;")
                
                for q in query_vecs_main[:20]:
                    q_str = str([float(x) for x in q])
                    cur.execute("SELECT id FROM bench_players_8d ORDER BY features <-> %s::vector LIMIT 10;", (q_str,))
                    cur.fetchall()

                lats_wall, lats_engine, recalls = [], [], []
                for idx, q in enumerate(query_vecs_main):
                    q_str = str([float(x) for x in q])
                    gt_max_d = ground_truth[idx][-1][1]

                    cur.execute("SELECT id, features <-> %s::vector AS dist FROM bench_players_8d ORDER BY features <-> %s::vector LIMIT 10;", (q_str, q_str))
                    ann_rows = cur.fetchall()
                    hits = sum(1 for r in ann_rows if r[1] <= gt_max_d + 1e-6)
                    recalls.append(hits / 10.0)

                    node_type, eng_time = audit_explain_plan(cur, "SELECT id FROM bench_players_8d ORDER BY features <-> %s::vector LIMIT 10;", (q_str,))
                    lats_engine.append(eng_time)

                    t0 = time.perf_counter()
                    cur.execute("SELECT id FROM bench_players_8d ORDER BY features <-> %s::vector LIMIT 10;", (q_str,))
                    cur.fetchall()
                    t1 = time.perf_counter()
                    lats_wall.append((t1 - t0) * 1000.0)

                cfg_str = f"lists={lists_val}, probes={probe}"
                results.append({
                    "scale": scale, "table_size_mb": table_size_mb, "method": "IVFFlat", 
                    "mode": "Forced IndexScan", "config": cfg_str, "audited_node_type": node_type,
                    "lat_avg": round(float(np.mean(lats_wall)), 2),
                    "lat_engine_avg": round(float(np.mean(lats_engine)), 2),
                    "lat_median": round(float(np.median(lats_wall)), 2),
                    "lat_std": round(float(np.std(lats_wall)), 2),
                    "lat_p95": round(float(np.percentile(lats_wall, 95)), 2),
                    "lat_p99": round(float(np.percentile(lats_wall, 99)), 2),
                    "recall": round(float(np.mean(recalls)), 4),
                    "build_time": round(build_ivf, 3), "size_mb": size_ivf
                })

                # Teste 2.2: Modo Natural do Planejador (Default Planner)
                cur.execute("SET enable_seqscan = on; SET enable_indexscan = on;")
                q_str = str([float(x) for x in query_vecs_main[0]])
                node_type_natural, eng_time_nat = audit_explain_plan(cur, "SELECT id FROM bench_players_8d ORDER BY features <-> %s::vector LIMIT 10;", (q_str,))
                
                results.append({
                    "scale": scale, "table_size_mb": table_size_mb, "method": "IVFFlat", 
                    "mode": "Natural Planner", "config": cfg_str, "audited_node_type": node_type_natural,
                    "lat_avg": round(float(eng_time_nat), 2),
                    "lat_engine_avg": round(float(eng_time_nat), 2),
                    "lat_median": round(float(eng_time_nat), 2),
                    "lat_std": 0.0, "lat_p95": round(float(eng_time_nat), 2),
                    "lat_p99": round(float(eng_time_nat), 2),
                    "recall": round(float(np.mean(recalls)), 4),
                    "build_time": round(build_ivf, 3), "size_mb": size_ivf
                })

            cur.execute("DROP INDEX idx_ivfflat;")

        # ---------------------------------------------------------
        # 3. HNSW (FORÇADO E MODOS DO PLANEJADOR)
        # ---------------------------------------------------------
        print("--> Avaliando HNSW...")
        hnsw_configs = [(16, 64), (32, 128)]

        for (m_val, efc_val) in hnsw_configs:
            idx_name = f"idx_hnsw_m{m_val}_efc{efc_val}"
            t0_b = time.perf_counter()
            cur.execute(f"CREATE INDEX {idx_name} ON bench_players_8d USING hnsw (features vector_l2_ops) WITH (m = {m_val}, ef_construction = {efc_val});")
            t1_b = time.perf_counter()
            build_hnsw = t1_b - t0_b
            size_hnsw = get_relation_size_mb(conn, idx_name)

            for ef_search in [10, 40, 100]:
                cur.execute(f"SET hnsw.ef_search = {ef_search};")
                
                # Teste 3.1: Modo Forçado (IndexScan ON, SeqScan OFF)
                cur.execute("SET enable_seqscan = off; SET enable_indexscan = on;")
                
                for q in query_vecs_main[:20]:
                    q_str = str([float(x) for x in q])
                    cur.execute("SELECT id FROM bench_players_8d ORDER BY features <-> %s::vector LIMIT 10;", (q_str,))
                    cur.fetchall()

                lats_wall, lats_engine, recalls = [], [], []
                for idx, q in enumerate(query_vecs_main):
                    q_str = str([float(x) for x in q])
                    gt_max_d = ground_truth[idx][-1][1]

                    cur.execute("SELECT id, features <-> %s::vector AS dist FROM bench_players_8d ORDER BY features <-> %s::vector LIMIT 10;", (q_str, q_str))
                    ann_rows = cur.fetchall()
                    hits = sum(1 for r in ann_rows if r[1] <= gt_max_d + 1e-6)
                    recalls.append(hits / 10.0)

                    node_type, eng_time = audit_explain_plan(cur, "SELECT id FROM bench_players_8d ORDER BY features <-> %s::vector LIMIT 10;", (q_str,))
                    lats_engine.append(eng_time)

                    t0 = time.perf_counter()
                    cur.execute("SELECT id FROM bench_players_8d ORDER BY features <-> %s::vector LIMIT 10;", (q_str,))
                    cur.fetchall()
                    t1 = time.perf_counter()
                    lats_wall.append((t1 - t0) * 1000.0)

                cfg_str = f"m={m_val}, efc={efc_val}, ef={ef_search}"
                results.append({
                    "scale": scale, "table_size_mb": table_size_mb, "method": "HNSW", 
                    "mode": "Forced IndexScan", "config": cfg_str, "audited_node_type": node_type,
                    "lat_avg": round(float(np.mean(lats_wall)), 2),
                    "lat_engine_avg": round(float(np.mean(lats_engine)), 2),
                    "lat_median": round(float(np.median(lats_wall)), 2),
                    "lat_std": round(float(np.std(lats_wall)), 2),
                    "lat_p95": round(float(np.percentile(lats_wall, 95)), 2),
                    "lat_p99": round(float(np.percentile(lats_wall, 99)), 2),
                    "recall": round(float(np.mean(recalls)), 4),
                    "build_time": round(build_hnsw, 3), "size_mb": size_hnsw
                })

                # Teste 3.2: Modo Natural do Planejador (Default Planner)
                cur.execute("SET enable_seqscan = on; SET enable_indexscan = on;")
                q_str = str([float(x) for x in query_vecs_main[0]])
                node_type_natural, eng_time_nat = audit_explain_plan(cur, "SELECT id FROM bench_players_8d ORDER BY features <-> %s::vector LIMIT 10;", (q_str,))
                
                results.append({
                    "scale": scale, "table_size_mb": table_size_mb, "method": "HNSW", 
                    "mode": "Natural Planner", "config": cfg_str, "audited_node_type": node_type_natural,
                    "lat_avg": round(float(eng_time_nat), 2),
                    "lat_engine_avg": round(float(eng_time_nat), 2),
                    "lat_median": round(float(eng_time_nat), 2),
                    "lat_std": 0.0, "lat_p95": round(float(eng_time_nat), 2),
                    "lat_p99": round(float(eng_time_nat), 2),
                    "recall": round(float(np.mean(recalls)), 4),
                    "build_time": round(build_hnsw, 3), "size_mb": size_hnsw
                })

            cur.execute(f"DROP INDEX {idx_name};")

        cur.close()

    conn.close()
    pd.DataFrame(results).to_csv("results_8d_oficial.csv", index=False)
    print("\n[OK] Benchmark 8D oficial concluído e salvo em 'results_8d_oficial.csv'!")

if __name__ == "__main__":
    run_benchmark()
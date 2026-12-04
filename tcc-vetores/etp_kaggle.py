import os
import pandas as pd
import numpy as np
import psycopg2
from psycopg2.extras import execute_batch

DB_CONFIG = {
    "dbname": "tcc_sports",
    "user": "postgres",
    "password": "postgres",
    "host": "localhost",
    "port": 5432
}

def process_kaggle_data_deterministic(base_path="arquivos"):
    print("--> Lendo CSVs do Kaggle para consolidação 100% determinística das 8D...")
    
    df_matches = pd.read_csv(os.path.join(base_path, "campeonato-brasileiro-full.csv"))
    df_gols = pd.read_csv(os.path.join(base_path, "campeonato-brasileiro-gols.csv"))
    df_cartoes = pd.read_csv(os.path.join(base_path, "campeonato-brasileiro-cartoes.csv"))

    # Padronização de colunas (remove espaços e converte para minúsculas)
    for df in [df_matches, df_gols, df_cartoes]:
        df.columns = df.columns.str.strip().str.lower()

    # Normalização de nomes de atletas
    c_atleta_g = 'Atleta' if 'Atleta' in df_gols.columns else 'atleta'
    c_atleta_c = 'Atleta' if 'Atleta' in df_cartoes.columns else 'atleta'
    
    # 1. Gols e Gols de Pênalti
    df_gols_validos = df_gols.copy()
    if 'tipo_de_gol' in df_gols_validos.columns:
        df_gols_validos = df_gols_validos[~df_gols_validos['tipo_de_gol'].astype(str).str.contains('contra', case=False, na=False)]

    gols_totais = df_gols_validos.groupby(c_atleta_g).size().rename('gols_totais')
    
    # Pênalti
    c_tipo_g = 'tipo_de_gol' if 'tipo_de_gol' in df_gols_validos.columns else None
    if c_tipo_g:
        gols_penalti = df_gols_validos[df_gols_validos[c_tipo_g].astype(str).str.contains('Pênalti|penalti|Penalty', case=False, na=False)].groupby(c_atleta_g).size().rename('gols_penalti')
    else:
        gols_penalti = pd.Series(0, index=gols_totais.index, name='gols_penalti')

    # Minuto Médio dos Gols
    c_min_g = 'Minuto' if 'Minuto' in df_gols_validos.columns else 'minuto'
    df_gols_validos['min_num'] = df_gols_validos[c_min_g].astype(str).str.extract(r'(\d+)').fillna(0).astype(float)
    min_medio_gols = df_gols_validos.groupby(c_atleta_g)['min_num'].mean().rename('min_medio_gols')

    # Clubes nos Gols
    c_clube_g = 'Clube' if 'Clube' in df_gols_validos.columns else 'clube'
    clubes_gols = df_gols_validos.groupby(c_atleta_g)[c_clube_g].unique()

    # 2. Cartões Amarelos e Vermelhos
    c_cartao_c = 'Cartao' if 'Cartao' in df_cartoes.columns else 'cartao'
    amarelos = df_cartoes[df_cartoes[c_cartao_c].astype(str).str.contains('Amarelo|amarelo|yellow', na=False)].groupby(c_atleta_c).size().rename('cartoes_amarelos')
    vermelhos = df_cartoes[df_cartoes[c_cartao_c].astype(str).str.contains('Vermelho|vermelho|red', na=False)].groupby(c_atleta_c).size().rename('cartoes_vermelhos')

    # Minuto Médio dos Cartões
    c_min_c = 'Minuto' if 'Minuto' in df_cartoes.columns else 'minuto'
    df_cartoes['min_num'] = df_cartoes[c_min_c].astype(str).str.extract(r'(\d+)').fillna(0).astype(float)
    min_medio_cartoes = df_cartoes.groupby(c_atleta_c)['min_num'].mean().rename('min_medio_cartoes')

    # Clubes nos Cartões
    c_clube_c = 'Clube' if 'Clube' in df_cartoes.columns else 'clube'
    clubes_cartoes = df_cartoes.groupby(c_atleta_c)[c_clube_c].unique()

    # 3. Temporadas Ativas (cruzamento com campeonato-brasileiro-full via partida_id)
    c_id_m = 'ID' if 'ID' in df_matches.columns else 'id'
    c_data_m = 'Data' if 'Data' in df_matches.columns else 'data'
    df_matches['Ano'] = pd.to_datetime(df_matches[c_data_m], format='mixed', dayfirst=True, errors='coerce').dt.year

    c_id_g = 'partida_id' if 'partida_id' in df_gols_validos.columns else 'ID'
    c_id_c = 'partida_id' if 'partida_id' in df_cartoes.columns else 'ID'

    gols_com_ano = pd.merge(df_gols_validos, df_matches[[c_id_m, 'Ano']], left_on=c_id_g, right_on=c_id_m, how='left')
    cartoes_com_ano = pd.merge(df_cartoes, df_matches[[c_id_m, 'Ano']], left_on=c_id_c, right_on=c_id_m, how='left')

    anos_gols = gols_com_ano.groupby(c_atleta_g)['Ano'].unique()
    anos_cartoes = cartoes_com_ano.groupby(c_atleta_c)['Ano'].unique()

    # Consolidação dos Atletas
    todos_atletas = sorted(list(set(gols_totais.index).union(set(amarelos.index)).union(set(vermelhos.index))))
    df_p = pd.DataFrame({'atleta_nome': todos_atletas}).set_index('atleta_nome')

    df_p = df_p.join(gols_totais).join(gols_penalti).join(amarelos).join(vermelhos)
    df_p = df_p.join(min_medio_gols).join(min_medio_cartoes)

    df_p['gols_totais'] = df_p['gols_totais'].fillna(0)
    df_p['gols_penalti'] = df_p['gols_penalti'].fillna(0)
    df_p['cartoes_amarelos'] = df_p['cartoes_amarelos'].fillna(0)
    df_p['cartoes_vermelhos'] = df_p['cartoes_vermelhos'].fillna(0)
    df_p['min_medio_gols'] = df_p['min_medio_gols'].fillna(0)
    df_p['min_medio_cartoes'] = df_p['min_medio_cartoes'].fillna(0)

    # Cálculo do Número de Clubes Únicos e Temporadas Ativas
    num_clubes = []
    num_temporadas = []

    for atleta in df_p.index:
        cg = set(clubes_gols.get(atleta, []))
        cc = set(clubes_cartoes.get(atleta, []))
        clubes_unicos = len(cg.union(cc))
        num_clubes.append(clubes_unicos)

        ag = set([x for x in anos_gols.get(atleta, []) if pd.notna(x)])
        ac = set([x for x in anos_cartoes.get(atleta, []) if pd.notna(x)])
        temp_unicas = len(ag.union(ac))
        num_temporadas.append(max(temp_unicas, 1))

    df_p['num_clubes'] = num_clubes
    df_p['num_temporadas'] = num_temporadas

    # As 8 dimensões determinísticas
    features = ['gols_totais', 'gols_penalti', 'cartoes_amarelos', 'cartoes_vermelhos', 
                'min_medio_gols', 'min_medio_cartoes', 'num_clubes', 'num_temporadas']

    # Normalização Min-Max [0, 1]
    df_norm = df_p[features].copy()
    for col in features:
        min_v, max_v = df_norm[col].min(), df_norm[col].max()
        df_norm[col] = (df_norm[col] - min_v) / (max_v - min_v) if max_v > min_v else 0.0

    df_p['vector_8d'] = df_norm[features].values.tolist()
    df_p['vector_8d_str'] = df_p['vector_8d'].apply(lambda v: str([round(float(x), 4) for x in v]))

    return df_p.reset_index()

def populate_postgresql(df_players):
    conn = psycopg2.connect(**DB_CONFIG)
    cursor = conn.cursor()

    cursor.execute("CREATE EXTENSION IF NOT EXISTS vector;")
    cursor.execute("DROP TABLE IF EXISTS players_vectors_8d CASCADE;")
    cursor.execute("""
        CREATE TABLE players_vectors_8d (
            id SERIAL PRIMARY KEY,
            player_name VARCHAR(255),
            features vector(8)
        );
    """)

    insert_players = "INSERT INTO players_vectors_8d (player_name, features) VALUES (%s, %s);"
    tuples_p = [(row['atleta_nome'], row['vector_8d_str']) for _, row in df_players.iterrows()]
    execute_batch(cursor, insert_players, tuples_p)

    conn.commit()
    cursor.execute("ANALYZE players_vectors_8d;")
    conn.commit()
    
    # Verificação de versões para a Tabela 1 da Monografia
    cursor.execute("SELECT extversion FROM pg_extension WHERE extname='vector';")
    pgv_version = cursor.fetchone()[0]
    cursor.close()
    conn.close()

    print(f"[OK] ETL Determinístico concluído! {len(df_players)} atletas em players_vectors_8d.")
    print(f"[INFO] Versão pgvector no banco: {pgv_version}")

if __name__ == "__main__":
    df = process_kaggle_data_deterministic("arquivos")
    populate_postgresql(df)
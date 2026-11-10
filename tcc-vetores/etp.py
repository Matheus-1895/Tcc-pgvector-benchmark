"""
ETL- usa SOMENTE dados reais da base propria (Brasileirao 2024, 20 jogos).
Nada e sorteado ou inventado a partir do ID.

Fontes:
  InsertJogadores.sql -> Jogador(nacionalidade, idade[data de nascimento], clube, nome_jogador)
  Inserts.sql         -> Gols(id_jogo, id_jogador, clube)

Vetor do atleta (editar FEATURES para mudar a composicao):
  idade        : anos completos na data de referencia (fim da amostra de jogos)
  gols         : gols marcados nos 20 jogos da amostra
  estrangeiro  : 1 se nacionalidade != Brasileiro, senao 0
  gols_clube   : total de gols do clube do atleta na amostra (contexto ofensivo)
Normalizacao: Min-Max em [0, 1] por coluna.
"""
import os
import re
from collections import Counter, defaultdict
from datetime import date

import numpy as np
import pandas as pd

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
REF_DATE = date(2024, 4, 20)          # ultimo jogo da amostra
FEATURES = ["idade", "gols", "estrangeiro", "gols_clube"]


def read_sql(name):
    for p in (os.path.join(BASE_DIR, name), name, os.path.join(r"E:\tcc-vetores", name)):
        if os.path.exists(p):
            with open(p, "r", encoding="utf-8", errors="ignore") as f:
                return f.read()
    raise FileNotFoundError(name)


def parse_players(sql):
    block = re.search(r"INSERT INTO Jogador.*?;", sql, re.I | re.S).group(0)
    rows = re.findall(
        r"\(\s*'([^']*)'\s*,\s*'([^']*)'\s*,\s*'([^']*)'\s*,\s*'((?:[^']|'')*)'\s*\)", block)
    players = []
    for i, (nac, nasc, clube, nome) in enumerate(rows, start=1):  # id = ordem do SERIAL
        players.append(dict(player_id=i, nacionalidade=nac, nascimento=nasc,
                            clube=clube, nome=nome.replace("''", "'")))
    return players


def parse_goals(sql):
    block = re.search(r"INSERT INTO Gols.*?;", sql, re.I | re.S).group(0)
    ids = [int(x) for x in re.findall(r"\(\s*'?\d+'?\s*,\s*'?(\d+)'?\s*,", block)]
    return Counter(ids)


def build_dataframe():
    players = parse_players(read_sql("InsertJogadores.sql"))
    goals = parse_goals(read_sql("Inserts.sql"))

    club_goals = defaultdict(int)
    for p in players:
        club_goals[p["clube"]] += goals.get(p["player_id"], 0)

    rows = []
    for p in players:
        y, m, d = map(int, p["nascimento"].split("-"))
        idade = (REF_DATE - date(y, m, d)).days / 365.25
        rows.append(dict(
            player_id=p["player_id"],
            name=p["nome"],
            club=p["clube"],
            nationality=p["nacionalidade"],
            idade=idade,
            gols=goals.get(p["player_id"], 0),
            estrangeiro=int(p["nacionalidade"].strip().lower() != "brasileiro"),
            gols_clube=club_goals[p["clube"]],
        ))
    return pd.DataFrame(rows)


def minmax(df, cols):
    X = df[cols].astype(float).to_numpy()
    lo, hi = X.min(axis=0), X.max(axis=0)
    span = np.where(hi - lo == 0, 1.0, hi - lo)
    return (X - lo) / span, lo, hi


def main():
    import psycopg2
    from psycopg2.extras import execute_values

    df = build_dataframe()
    print(f"Atletas: {len(df)} | clubes: {df['club'].nunique()} | "
          f"gols (soma): {int(df['gols'].sum())} | sem gol: {(df['gols'] == 0).sum()}")

    X, lo, hi = minmax(df, FEATURES)
    print("Min/Max usados na normalizacao:")
    for c, a, b in zip(FEATURES, lo, hi):
        print(f"  {c:12s} min={a:.3f} max={b:.3f}")

    conn = psycopg2.connect(dbname="tcc_sports", user="postgres", password="postgres",
                            host="localhost", port="5432")
    cur = conn.cursor()
    cur.execute("CREATE EXTENSION IF NOT EXISTS vector;")
    cur.execute("DROP TABLE IF EXISTS players CASCADE;")
    cur.execute(f"""
        CREATE TABLE players (
            id SERIAL PRIMARY KEY,
            player_id INT,
            name TEXT,
            club TEXT,
            nationality TEXT,
            features vector({len(FEATURES)})
        );""")
    recs = [(int(r.player_id), r.name, r.club, r.nationality, [float(v) for v in x])
            for r, x in zip(df.itertuples(), X)]
    execute_values(cur, "INSERT INTO players (player_id, name, club, nationality, features) VALUES %s",
                   recs)
    conn.commit()
    cur.execute("SELECT count(*), count(DISTINCT features) FROM players;")
    print("Linhas / vetores unicos no banco:", cur.fetchone())
    cur.close()
    conn.close()
    print("Concluido.")


if __name__ == "__main__":
    main()
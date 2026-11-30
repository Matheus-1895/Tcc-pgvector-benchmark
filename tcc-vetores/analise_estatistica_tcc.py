import os
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import seaborn as sns

# Estilo acadêmico ABNT
sns.set_theme(style="whitegrid")
plt.rcParams.update({'font.size': 10, 'figure.titlesize': 12, 'font.family': 'sans-serif'})
os.makedirs("graficos_estatisticos_filtrados", exist_ok=True)

# =========================================================
# ⚙️ PARÂMETROS DE FILTRO (Scout Tático)
# =========================================================
ANO_FILTRO = 2019        # Ajuste para a temporada desejada (ex: 2024, 2023...)
CLUBE_FILTRO = "Flamengo" # Ajuste para o clube adversário (ex: "Flamengo", "Botafogo"...)


def load_datasets(base_path="arquivos"):
    print("--> Carregando arquivos CSV do Kaggle...")
    df_matches = pd.read_csv(os.path.join(base_path, "campeonato-brasileiro-full.csv"))
    df_stats = pd.read_csv(os.path.join(base_path, "campeonato-brasileiro-estatisticas-full.csv"))
    df_gols = pd.read_csv(os.path.join(base_path, "campeonato-brasileiro-gols.csv"))
    df_cartoes = pd.read_csv(os.path.join(base_path, "campeonato-brasileiro-cartoes.csv"))

    for df in [df_matches, df_stats, df_gols, df_cartoes]:
        df.columns = df.columns.str.strip()

    return df_matches, df_stats, df_gols, df_cartoes

def find_col(df, possible_names):
    for p in possible_names:
        for c in df.columns:
            if c.lower().replace(" ", "_") == p.lower().replace(" ", "_"):
                return c
    raise KeyError(f"Nenhuma das colunas {possible_names} foi encontrada no CSV. Colunas disponíveis: {list(df.columns)}")

def apply_filters(df_matches, df_stats, df_gols, df_cartoes, ano=None, clube=None):
    print(f"--> Aplicando Filtros | Ano: {ano if ano else 'Todos'} | Clube: {clube if clube else 'Todos'}...")

    c_data = find_col(df_matches, ['Data', 'data'])
    c_mandante_m = find_col(df_matches, ['Mandante', 'mandante'])
    c_visitante_m = find_col(df_matches, ['Visitante', 'visitante'])
    c_id_m = find_col(df_matches, ['ID', 'id', 'partida_id'])

    df_matches['Ano'] = pd.to_datetime(df_matches[c_data], errors='coerce', dayfirst=True).dt.year

    # 1. Filtro por Ano nas partidas
    if ano is not None:
        df_matches = df_matches[df_matches['Ano'] == ano].copy()

    # 2. Filtro por Clube nas partidas
    if clube is not None:
        df_matches = df_matches[(df_matches[c_mandante_m].str.contains(clube, case=False, na=False)) | 
                                (df_matches[c_visitante_m].str.contains(clube, case=False, na=False))].copy()

    # IDs das partidas resultantes do filtro de Ano + Clube
    partidas_validas = df_matches[c_id_m].unique()

    c_id_s = find_col(df_stats, ['partida_id', 'ID', 'id'])
    c_id_g = find_col(df_gols, ['partida_id', 'ID', 'id'])
    c_id_c = find_col(df_cartoes, ['partida_id', 'ID', 'id'])

    # Filtra por ID de partida em todos os DataFrames secundários
    df_stats = df_stats[df_stats[c_id_s].isin(partidas_validas)].copy()
    df_gols = df_gols[df_gols[c_id_g].isin(partidas_validas)].copy()
    df_cartoes = df_cartoes[df_cartoes[c_id_c].isin(partidas_validas)].copy()

    # Se um clube foi especificado, filtra os eventos pertencentes ao clube nos arquivos que possuem coluna de clube
    if clube is not None:
        c_clube_s = find_col(df_stats, ['Clube', 'clube'])
        c_clube_g = find_col(df_gols, ['Clube', 'clube'])
        c_clube_c = find_col(df_cartoes, ['Clube', 'clube'])

        df_stats = df_stats[df_stats[c_clube_s].str.contains(clube, case=False, na=False)].copy()
        df_gols = df_gols[df_gols[c_clube_g].str.contains(clube, case=False, na=False)].copy()
        df_cartoes = df_cartoes[df_cartoes[c_clube_c].str.contains(clube, case=False, na=False)].copy()

    print(f"   [Filtro Concluído] Partidas: {len(df_matches)} | Stats: {len(df_stats)} | Gols: {len(df_gols)} | Cartões: {len(df_cartoes)}")
    return df_matches, df_stats, df_gols, df_cartoes

def analyze_filtered_data(df_matches, df_stats, df_gols, df_cartoes, ano, clube):
    tag_titulo = f"({clube if clube else 'Geral'} - {ano if ano else 'Todos os Anos'})"

    # 1. Distribuição dos Gols por Minuto
    if len(df_gols) > 0:
        c_minuto = find_col(df_gols, ['Minuto', 'minuto'])
        df_gols['minuto_num'] = df_gols[c_minuto].astype(str).str.extract(r'(\d+)').fillna(0).astype(int)
        bins = [-1, 15, 30, 45, 60, 75, 130]
        labels = ['Início 1T (0-15)', 'Meio 1T (16-30)', 'Final 1T (31-45+)', 'Início 2T (46-60)', 'Meio 2T (61-75)', 'Final 2T (76-90+)']
        df_gols['Periodo'] = pd.cut(df_gols['minuto_num'], bins=bins, labels=labels)

        plt.figure(figsize=(9, 5))
        ax = sns.countplot(data=df_gols, x='Periodo', hue='Periodo', palette='Blues_d', legend=False)
        plt.title(f"Distribuição do Momento dos Gols {tag_titulo}", fontweight='bold')
        plt.xlabel("Período do Jogo (Minutos)")
        plt.ylabel("Quantidade Total de Gols")
        plt.xticks(rotation=20, ha='right')
        for p in ax.patches:
            if p.get_height() > 0:
                ax.annotate(f"{int(p.get_height())}", (p.get_x() + p.get_width() / 2., p.get_height()), ha='center', va='bottom', fontsize=9, fontweight='bold')
        plt.tight_layout()
        plt.savefig("graficos_estatisticos_filtrados/gols_por_periodo_filtrado.png", dpi=300)
        plt.close()

    # 2. Top Artilheiros do Recorte
    if len(df_gols) > 0:
        c_atleta_g = find_col(df_gols, ['Atleta', 'atleta'])
        top_artilheiros = df_gols[c_atleta_g].value_counts().head(10).reset_index()
        top_artilheiros.columns = ['Atleta', 'Gols']

        plt.figure(figsize=(9, 5))
        ax = sns.barplot(data=top_artilheiros, x='Gols', y='Atleta', hue='Atleta', palette='Greens_r', legend=False)
        plt.title(f"Top 10 Artilheiros {tag_titulo}", fontweight='bold')
        plt.xlabel("Gols Marcados")
        plt.ylabel("Atleta")
        for p in ax.patches:
            if p.get_width() > 0:
                ax.annotate(f"{int(p.get_width())}", (p.get_width(), p.get_y() + p.get_height() / 2.), ha='left', va='center', xytext=(3, 0), textcoords='offset points', fontweight='bold')
        plt.tight_layout()
        plt.savefig("graficos_estatisticos_filtrados/top_artilheiros_filtrado.png", dpi=300)
        plt.close()

    # 3. Disciplina por Posição em Campo
    if len(df_cartoes) > 0:
        c_posicao = find_col(df_cartoes, ['Posicao', 'posicao'])
        plt.figure(figsize=(8, 5))
        top_pos = df_cartoes[c_posicao].value_counts().head(8).reset_index()
        top_pos.columns = ['Posicao', 'Total_Cartoes']
        ax2 = sns.barplot(data=top_pos, x='Total_Cartoes', y='Posicao', hue='Posicao', palette='Reds_r', legend=False)
        plt.title(f"Distribuição de Cartões por Posição {tag_titulo}", fontweight='bold')
        plt.xlabel("Total de Cartões")
        plt.ylabel("Posição")
        for p in ax2.patches:
            if p.get_width() > 0:
                ax2.annotate(f"{int(p.get_width())}", (p.get_width(), p.get_y() + p.get_height() / 2.), ha='left', va='center', xytext=(3, 0), textcoords='offset points', fontweight='bold')
        plt.tight_layout()
        plt.savefig("graficos_estatisticos_filtrados/cartoes_por_posicao_filtrado.png", dpi=300)
        plt.close()

    # 4. CARTÕES INDIVIDUAIS POR JOGADOR (Amarelos e Vermelhos)
    if len(df_cartoes) > 0:
        c_atleta_c = find_col(df_cartoes, ['Atleta', 'atleta'])
        c_cartao_c = find_col(df_cartoes, ['Cartao', 'cartao'])

        df_cartoes['is_amarelo'] = df_cartoes[c_cartao_c].astype(str).str.contains('Amarelo|amarelo|yellow', na=False).astype(int)
        df_cartoes['is_vermelho'] = df_cartoes[c_cartao_c].astype(str).str.contains('Vermelho|vermelho|red', na=False).astype(int)

        cartoes_jogadores = df_cartoes.groupby(c_atleta_c).agg(
            Amarelos=('is_amarelo', 'sum'),
            Vermelhos=('is_vermelho', 'sum'),
            Total=('is_amarelo', 'count')
        ).reset_index().sort_values(by='Total', ascending=False)

        print("\n" + "="*65)
        print(f"🟨🟥 RANKING DISCIPLINAR DE JOGADORES {tag_titulo}:")
        print("="*65)
        print(f"{'Atleta':<30} | {'Amarelos':<10} | {'Vermelhos':<10} | {'Total':<6}")
        print("-" * 65)
        for _, row in cartoes_jogadores.head(15).iterrows():
            print(f"{row[c_atleta_c]:<30} | {row['Amarelos']:<10} | {row['Vermelhos']:<10} | {row['Total']:<6}")
        print("="*65)

        # Gráfico Stacked Bar dos Cartões por Jogador
        plt.figure(figsize=(10, 6))
        top_jogadores_plot = cartoes_jogadores.head(10).set_index(c_atleta_c)[['Amarelos', 'Vermelhos']]
        ax_c = top_jogadores_plot.plot(kind='barh', stacked=True, color=['#f39c12', '#e74c3c'], figsize=(10, 6))
        plt.title(f"Top 10 Jogadores Mais Advertidos {tag_titulo}", fontweight='bold')
        plt.xlabel("Quantidade de Cartões")
        plt.ylabel("Atleta")
        plt.gca().invert_yaxis()
        plt.legend(["Amarelos", "Vermelhos"])
        plt.tight_layout()
        plt.savefig("graficos_estatisticos_filtrados/cartoes_jogadores_filtrado.png", dpi=300)
        plt.close()

    # 5. MÉDIAS DE SCOUT E CARTÕES DO CLUBE POR PARTIDA
    if len(df_stats) > 0:
        c_chutes = find_col(df_stats, ['Chutes', 'chutes'])
        c_chutes_gol = find_col(df_stats, ['Chutes a gol', 'chutes_no_alvo'])
        c_passes = find_col(df_stats, ['Passes', 'passes'])
        c_precisao = find_col(df_stats, ['precisao_passes'])
        c_faltas = find_col(df_stats, ['Faltas', 'faltas'])
        c_escanteios = find_col(df_stats, ['Escanteios', 'escanteios'])
        c_cartao_am = find_col(df_stats, ['cartao_amarelo'])
        c_cartao_vm = find_col(df_stats, ['cartao_vermelho'])

        df_stats['precisao_passes_num'] = df_stats[c_precisao].astype(str).str.replace('%', '').astype(float)
        df_stats['cartao_total_jogo'] = df_stats[c_cartao_am] + df_stats[c_cartao_vm]

        medias = df_stats[[c_chutes, c_chutes_gol, c_passes, 'precisao_passes_num', c_faltas, c_escanteios, c_cartao_am, c_cartao_vm, 'cartao_total_jogo']].mean()

        print("\n" + "="*65)
        print(f"📊 MÉDIAS DE DESEMPENHO E CARTÕES DO CLUBE POR PARTIDA {tag_titulo}:")
        print("="*65)
        print(f"  • Finalizações Totais       : {medias[c_chutes]:.2f}")
        print(f"  • Finalizações no Alvo      : {medias[c_chutes_gol]:.2f}")
        print(f"  • Passes Totais            : {medias[c_passes]:.2f}")
        print(f"  • Precisão dos Passes (%)   : {medias['precisao_passes_num']:.2f}%")
        print(f"  • Faltas Cometidas         : {medias[c_faltas]:.2f}")
        print(f"  • Escanteios Conquistados  : {medias[c_escanteios]:.2f}")
        print(f"  • Cartões Amarelos / Jogo  : {medias[c_cartao_am]:.2f}")
        print(f"  • Cartões Vermelhos / Jogo : {medias[c_cartao_vm]:.2f}")
        print(f"  • Cartões TOTAIS / Jogo    : {medias['cartao_total_jogo']:.2f}")
        print("="*65 + "\n")

# ---------------------------------------------------------
# EXECUÇÃO PRINCIPAL
# ---------------------------------------------------------
if __name__ == "__main__":
    try:
        df_m, df_s, df_g, df_c = load_datasets("arquivos")
        df_m_f, df_s_f, df_g_f, df_c_f = apply_filters(df_m, df_s, df_g, df_c, ano=ANO_FILTRO, clube=CLUBE_FILTRO)
        analyze_filtered_data(df_m_f, df_s_f, df_g_f, df_c_f, ano=ANO_FILTRO, clube=CLUBE_FILTRO)
        print(f"[OK] Análise filtrada concluída com sucesso! Confira na pasta 'graficos_estatisticos_filtrados/'.")
    except Exception as e:
        print(f"[ERRO] Falha ao executar análise filtrada: {e}")
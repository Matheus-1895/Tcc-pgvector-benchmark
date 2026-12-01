import os
import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns

sns.set_theme(style="whitegrid")
plt.rcParams.update({'font.size': 11, 'figure.titlesize': 13, 'font.family': 'sans-serif'})
os.makedirs("graficos_tcc", exist_ok=True)

def generate_tcc_plots():
    print("--> Lendo 'results_8d_oficial.csv' e gerando gráficos oficiais...")
    df = pd.read_csv("results_8d_oficial.csv")
    df_forced = df[df['mode'] != 'Natural Planner'].copy()

    # 1. Trade-off Latência vs Recall@10 (N = 50.000)
    plt.figure(figsize=(9, 5.5))
    df_50k = df_forced[df_forced['scale'] == 50000].copy()

    sns.scatterplot(
        data=df_50k, x='recall', y='lat_avg', hue='method', style='method',
        s=120, palette={'Sequential Scan': '#e74c3c', 'IVFFlat': '#3498db', 'HNSW': '#2ecc71'}
    )
    plt.title("Trade-off: Latência Média vs. Recall@10 (N = 50.000)", fontweight='bold')
    plt.xlabel("Recall@10 (Precisão da Busca)")
    plt.ylabel("Latência Média no Cliente (ms)")
    plt.axhline(y=df_50k[df_50k['method'] == 'Sequential Scan']['lat_avg'].values[0], color='#e74c3c', linestyle='--', alpha=0.6, label='Sequential Scan')
    plt.legend(title="Método", loc='upper left')
    plt.tight_layout()
    plt.savefig("graficos_tcc/grafico_tradeoff_latency_recall_50k.png", dpi=300)
    plt.close()

    # 2. Sensibilidade dos Hiperparâmetros (Probes no IVFFlat vs EF_Search no HNSW em N = 50.000)
    plt.figure(figsize=(9, 5.5))
    df_sens = df_forced[(df_forced['scale'] == 50000) & (df_forced['method'] != 'Sequential Scan')].copy()
    
    ax = sns.barplot(data=df_sens, x='config', y='recall', hue='method', palette={'IVFFlat': '#3498db', 'HNSW': '#2ecc71'})
    plt.title("Sensibilidade do Recall@10 aos Hiperparâmetros (N = 50.000)", fontweight='bold')
    plt.xlabel("Configuração do Índice")
    plt.ylabel("Recall@10 (Precisão)")
    plt.xticks(rotation=45, ha='right')
    plt.ylim(0.5, 1.02)
    plt.tight_layout()
    plt.savefig("graficos_tcc/grafico_sensibilidade_hiperparametros.png", dpi=300)
    plt.close()

    # 3. Tempo de Construção do Índice (N = 50.000)
    plt.figure(figsize=(8, 5))
    df_build = df_forced[(df_forced['scale'] == 50000) & (df_forced['method'] != 'Sequential Scan')].groupby(['method', 'config'])['build_time'].mean().reset_index()
    
    ax_b = sns.barplot(data=df_build, x='build_time', y='config', hue='method', palette={'IVFFlat': '#3498db', 'HNSW': '#2ecc71'})
    plt.title("Tempo de Construção do Índice em Segundo (N = 50.000)", fontweight='bold')
    plt.xlabel("Tempo de Construção (Segundos)")
    plt.ylabel("Configuração")
    for p in ax_b.patches:
        w = p.get_width()
        if w > 0:
            ax_b.annotate(f"{w:.2f}s", (w, p.get_y() + p.get_height()/2.), ha='left', va='center', xytext=(3,0), textcoords='offset points', fontweight='bold')
    plt.tight_layout()
    plt.savefig("graficos_tcc/grafico_tempo_construcao_50k.png", dpi=300)
    plt.close()

    # 4. Ocupação de Espaço em Disco (MB em N = 50.000)
    plt.figure(figsize=(8, 5))
    df_size = df_forced[(df_forced['scale'] == 50000) & (df_forced['method'] != 'Sequential Scan')].groupby(['method', 'config'])['size_mb'].mean().reset_index()

    ax_s = sns.barplot(data=df_size, x='size_mb', y='config', hue='method', palette={'IVFFlat': '#3498db', 'HNSW': '#2ecc71'})
    plt.title("Ocupação de Espaço em Disco do Índice (N = 50.000)", fontweight='bold')
    plt.xlabel("Tamanho do Índice em Disco (MB)")
    plt.ylabel("Configuração")
    for p in ax_s.patches:
        w = p.get_width()
        if w > 0:
            ax_s.annotate(f"{w:.2f} MB", (w, p.get_y() + p.get_height()/2.), ha='left', va='center', xytext=(3,0), textcoords='offset points', fontweight='bold')
    plt.tight_layout()
    plt.savefig("graficos_tcc/grafico_ocupacao_disco_50k.png", dpi=300)
    plt.close()

    print("[OK] Todos os gráficos do TCC gerados com sucesso na pasta 'graficos_tcc/'!")

if __name__ == "__main__":
    generate_tcc_plots()
import os
import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns

# Configuração visual ABNT em alta resolução (300 DPI)
sns.set_theme(style="whitegrid")
plt.rcParams.update({'font.size': 11, 'figure.titlesize': 13, 'font.family': 'sans-serif'})
os.makedirs("graficos_tcc", exist_ok=True)

def generate_tcc_plots():
    print("--> Lendo 'results_8d.csv' e gerando gráficos do TCC...")
    df = pd.read_csv("results_8d.csv")

    # ---------------------------------------------------------
    # GRÁFICO 1: Trade-off Latência Média vs. Recall@10 (Escala N = 50.000)
    # ---------------------------------------------------------
    plt.figure(figsize=(9, 5.5))
    df_50k = df[df['scale'] == 50000].copy()

    # Define marcadores por método
    sns.scatterplot(
        data=df_50k, 
        x='recall', 
        y='lat_avg', 
        hue='method', 
        style='method',
        s=120, 
        palette={'Sequential Scan': '#e74c3c', 'IVFFlat': '#3498db', 'HNSW': '#2ecc71'}
    )

    plt.title("Trade-off entre Latência Média (ms) e Recall@10 (N = 50.000)", fontweight='bold')
    plt.xlabel("Recall@10 (Precisão da Busca Aproximada)")
    plt.ylabel("Latência Média por Consulta (ms)")
    plt.axhline(y=df_50k[df_50k['method'] == 'Sequential Scan']['lat_avg'].values[0], color='#e74c3c', linestyle='--', alpha=0.6, label='Baseline (Seq Scan)')
    plt.legend(title="Estratégia de Busca", loc='upper left')
    plt.tight_layout()
    plt.savefig("graficos_tcc/grafico_tradeoff_latency_recall_50k.png", dpi=300)
    plt.close()

    # ---------------------------------------------------------
    # GRÁFICO 2: Escalabilidade da Latência (N = 2.455 vs 10.000 vs 50.000)
    # ---------------------------------------------------------
    plt.figure(figsize=(9, 5.5))
    
    # Filtra configurações representativas de produção
    seq = df[df['method'] == 'Sequential Scan']
    ivf = df[(df['method'] == 'IVFFlat') & (df['config'].str.contains('probes=10'))]
    hnsw = df[(df['method'] == 'HNSW') & (df['config'].str.contains('m=16, efc=64, ef=40'))]
    
    df_scale = pd.concat([seq, ivf, hnsw])

    ax = sns.barplot(
        data=df_scale, 
        x='scale', 
        y='lat_avg', 
        hue='method', 
        palette={'Sequential Scan': '#e74c3c', 'IVFFlat': '#3498db', 'HNSW': '#2ecc71'}
    )

    plt.title("Escalabilidade da Latência Média por Tamanho de Base (8D)", fontweight='bold')
    plt.xlabel("Tamanho da Base de Dados (N Vetores)")
    plt.ylabel("Latência Média por Consulta (ms)")
    
    for p in ax.patches:
        height = p.get_height()
        if height > 0:
            ax.annotate(f"{height:.2f}ms", (p.get_x() + p.get_width() / 2., height), ha='center', va='bottom', fontsize=9, fontweight='bold')

    plt.legend(title="Método de Busca")
    plt.tight_layout()
    plt.savefig("graficos_tcc/grafico_escalabilidade_latencia.png", dpi=300)
    plt.close()

    # ---------------------------------------------------------
    # GRÁFICO 3: Custo Computacional (Tamanho do Índice em MB)
    # ---------------------------------------------------------
    plt.figure(figsize=(8, 5))
    df_index_size = df[(df['scale'] == 50000) & (df['method'] != 'Sequential Scan')].groupby(['method', 'config'])['size_mb'].mean().reset_index()

    ax_size = sns.barplot(data=df_index_size, x='size_mb', y='config', hue='method', palette={'IVFFlat': '#3498db', 'HNSW': '#2ecc71'})
    plt.title("Ocupação de Memória RAM/Disco por Índice (N = 50.000, 8D)", fontweight='bold')
    plt.xlabel("Tamanho do Índice (MB)")
    plt.ylabel("Configuração do Índice")
    
    for p in ax_size.patches:
        width = p.get_width()
        if width > 0:
            ax_size.annotate(f"{width:.2f} MB", (width, p.get_y() + p.get_height() / 2.), ha='left', va='center', xytext=(3, 0), textcoords='offset points', fontweight='bold')

    plt.tight_layout()
    plt.savefig("graficos_tcc/grafico_ocupacao_memoria_50k.png", dpi=300)
    plt.close()

    print("[OK] Gráficos do TCC gerados com sucesso na pasta 'graficos_tcc/'!")

if __name__ == "__main__":
    generate_tcc_plots()
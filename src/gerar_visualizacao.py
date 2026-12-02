"""
Laboratório 3 - Visualização de Dados (INF01047 - INF/UFRGS)

Gera uma visualização coordenada em dois painéis comparando economias
desenvolvidas e países em desenvolvimento (Sul Global) entre 1990 e 2024:
- Painel A: trajetória relativa (escala logarítmica base 2, índice 1990 = 1×)
  do PIB per capita (PPP) frente às emissões de CO₂ por produção e por consumo.
- Painel B: nível absoluto em 2024 (tCO₂/hab) e saldo comercial de carbono
  embutido (importação vs. exportação líquida) em 12 países.

Fontes oficiais utilizadas:
1. Global Carbon Budget (via Our World in Data - owid-co2-data.csv):
   https://github.com/owid/co2-data
2. Banco Mundial (World Development Indicators - NY.GDP.PCAP.PP.KD):
   https://data.worldbank.org/indicator/NY.GDP.PCAP.PP.KD
"""

from __future__ import annotations

import argparse
import io
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path

import matplotlib.gridspec as gridspec
import matplotlib.lines as mlines
import matplotlib.patches as mpatches
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import requests

# ---------------------------------------------------------------------------
# Configurações gerais e constantes
# ---------------------------------------------------------------------------
ROOT_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT_DIR / "dados"
DATA_CSV = DATA_DIR / "co2_pib_1990_2024.csv"
OUT_SVG = ROOT_DIR / "visualizacao_co2_pib.svg"
OUT_PNG = ROOT_DIR / "visualizacao_co2_pib.png"

OWID_CO2_URL = "https://owid-public.owid.io/data/co2/owid-co2-data.csv"
WB_API_TEMPLATE = (
    "https://api.worldbank.org/v2/country/{isos}/indicator/NY.GDP.PCAP.PP.KD"
    "?format=json&per_page=2000&date=1990:2024"
)
HTTP_HEADERS = {"User-Agent": "lab3-visualizacao-ufrgs/1.0"}

START_YEAR = 1990
END_YEAR = 2024

# Painel A: Linha 1 = Desenvolvidos | Linha 2 = Em desenvolvimento (Ásia, AL, África)
PANEL_A_DEV = ["GBR", "SWE", "DEU", "USA"]
PANEL_A_GLOBAL_SOUTH = ["CHN", "IND", "BRA", "NGA"]
PANEL_A_ISOS = PANEL_A_DEV + PANEL_A_GLOBAL_SOUTH

# Painel B: 5 desenvolvidos + 7 em desenvolvimento (12 países no total)
DEVELOPED_ISOS = {"USA", "JPN", "DEU", "GBR", "SWE"}
DEVELOPING_ISOS = {"CHN", "ZAF", "IDN", "VNM", "BRA", "IND", "NGA"}
PANEL_B_ISOS = [
    "USA", "JPN", "DEU", "CHN", "GBR", "SWE",
    "ZAF", "IDN", "VNM", "BRA", "IND", "NGA",
]
ALL_ISOS = list(dict.fromkeys(PANEL_A_ISOS + PANEL_B_ISOS))

COUNTRY_PT = {
    "GBR": "Reino Unido",
    "SWE": "Suécia",
    "DEU": "Alemanha",
    "USA": "Estados Unidos",
    "JPN": "Japão",
    "CHN": "China",
    "IND": "Índia",
    "BRA": "Brasil",
    "NGA": "Nigéria",
    "ZAF": "África do Sul",
    "IDN": "Indonésia",
    "VNM": "Vietnã",
}

# Paleta editorial acessível a daltonismo (alto contraste de matiz e luminância)
COLOR_BG = "#FAFAF8"
COLOR_NEG_ZONE = "#EFF3F8"
COLOR_SOUTH_BAND = "#F2EDE3"
COLOR_GRID = "#E2E8F0"
COLOR_ZERO = "#94A3B8"
COLOR_TEXT = "#111827"
COLOR_MUTED = "#4B5563"
COLOR_SUBTLE = "#6B7280"

COLOR_GDP = "#1D4ED8"   # Azul royal: PIB per capita (PPP)
COLOR_PROD = "#0F766E"  # Teal escuro: CO₂ por produção (territorial)
COLOR_CONS = "#D95F02"  # Laranja queimado: CO₂ por consumo (ajustado por comércio)


# ---------------------------------------------------------------------------
# Utilitários numéricos e de formatação
# ---------------------------------------------------------------------------
def round_half_up(val: float) -> int:
    """Arredondamento padrão (meio afastando de zero) para consistência visual."""
    return int(Decimal(str(val)).quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def fmt_pct_int(val: float) -> str:
    """Formata percentual inteiro com sinal tipográfico (− para negativo)."""
    n = round_half_up(val)
    if n > 0:
        return f"+{n}%"
    if n < 0:
        return f"\u2212{abs(n)}%"
    return "0%"


def fmt_pt(val: float, decimals: int = 1) -> str:
    """Formata número no padrão brasileiro (vírgula decimal)."""
    return format(val, f".{decimals}f").replace(".", ",")


def fmt_mult(ratio: float) -> str:
    """Formata fator multiplicativo (ex.: 14,3×, 1,6×, 0,44×)."""
    if ratio >= 10.0:
        return f"{fmt_pt(ratio, 1)}\u00d7"
    if ratio >= 1.0:
        return f"{fmt_pt(ratio, 1)}\u00d7"
    return f"{fmt_pt(ratio, 2)}\u00d7"


def resolver_colisoes_log2(
    valores_ratio: list[float],
    min_gap_log2: float = 0.56,
    ymin_ratio: float = 0.38,
    ymax_ratio: float = 17.0,
) -> list[float]:
    """Ajusta posições verticais de rótulos no espaço log2 para evitar colisões."""
    pos_log = np.log2(np.array(valores_ratio, dtype=float))
    ordem = np.argsort(pos_log)
    ajustadas = pos_log[ordem].copy()
    lo, hi = np.log2(ymin_ratio), np.log2(ymax_ratio)

    for _ in range(50):
        moveu = False
        for i in range(len(ajustadas) - 1):
            diff = ajustadas[i + 1] - ajustadas[i]
            if diff < min_gap_log2:
                shift = (min_gap_log2 - diff) / 2.0
                ajustadas[i] -= shift
                ajustadas[i + 1] += shift
                moveu = True
        ajustadas = np.clip(ajustadas, lo, hi)
        if not moveu:
            break

    resultado = [0.0] * len(valores_ratio)
    for idx_ord, orig_idx in enumerate(ordem):
        resultado[orig_idx] = float(2.0 ** ajustadas[idx_ord])
    return resultado


# ---------------------------------------------------------------------------
# Coleta e preparação de dados
# ---------------------------------------------------------------------------
def carregar_dados(forcar_download: bool = False) -> pd.DataFrame:
    """Baixa (ou carrega do CSV local) os dados de CO₂ e PIB per capita (1990-2024)."""
    if DATA_CSV.exists() and not forcar_download:
        df_local = pd.read_csv(DATA_CSV)
        if set(ALL_ISOS).issubset(set(df_local["iso_code"].unique())):
            return df_local

    DATA_DIR.mkdir(parents=True, exist_ok=True)
    print("Baixando dataset Global Carbon Budget / Our World in Data...")
    r_co2 = requests.get(OWID_CO2_URL, headers=HTTP_HEADERS, timeout=60)
    r_co2.raise_for_status()

    cols = [
        "country",
        "iso_code",
        "year",
        "population",
        "co2_per_capita",
        "consumption_co2_per_capita",
    ]
    co2 = pd.read_csv(io.StringIO(r_co2.text), usecols=cols)
    co2 = co2[
        co2["iso_code"].isin(ALL_ISOS) & co2["year"].between(START_YEAR, END_YEAR)
    ].copy()

    print("Baixando PIB per capita (PPP, US$ 2021) da API do Banco Mundial...")
    wb_url = WB_API_TEMPLATE.format(isos=";".join(ALL_ISOS))
    r_wb = requests.get(wb_url, headers=HTTP_HEADERS, timeout=30)
    r_wb.raise_for_status()
    wb_json = r_wb.json()
    wb_rows = [
        {
            "iso_code": item["countryiso3code"],
            "year": int(item["date"]),
            "gdp_per_capita_ppp": float(item["value"]),
        }
        for item in wb_json[1]
        if item["value"] is not None
    ]
    wb = pd.DataFrame(wb_rows)

    df = co2.merge(wb, on=["iso_code", "year"], how="inner")
    df["pais_pt"] = df["iso_code"].map(COUNTRY_PT)
    df["grupo"] = df["iso_code"].apply(
        lambda x: "Desenvolvido" if x in DEVELOPED_ISOS else "Em desenvolvimento"
    )
    df = df.sort_values(["iso_code", "year"]).reset_index(drop=True)

    # Índice multiplicativo (1990 = 1,0×) e variação percentual acumulada
    base_1990 = (
        df[df["year"] == START_YEAR]
        .set_index("iso_code")[
            ["gdp_per_capita_ppp", "co2_per_capita", "consumption_co2_per_capita"]
        ]
        .rename(
            columns={
                "gdp_per_capita_ppp": "gdp_1990",
                "co2_per_capita": "prod_1990",
                "consumption_co2_per_capita": "cons_1990",
            }
        )
    )
    df = df.merge(base_1990, on="iso_code", how="left")
    df["gdp_ratio"] = df["gdp_per_capita_ppp"] / df["gdp_1990"]
    df["prod_ratio"] = df["co2_per_capita"] / df["prod_1990"]
    df["cons_ratio"] = df["consumption_co2_per_capita"] / df["cons_1990"]
    df["gdp_pct_chg"] = (df["gdp_ratio"] - 1.0) * 100.0
    df["prod_pct_chg"] = (df["prod_ratio"] - 1.0) * 100.0
    df["cons_pct_chg"] = (df["cons_ratio"] - 1.0) * 100.0
    df["trade_gap_t"] = df["consumption_co2_per_capita"] - df["co2_per_capita"]
    df["trade_gap_pct"] = (df["trade_gap_t"] / df["co2_per_capita"]) * 100.0

    df.to_csv(DATA_CSV, index=False)
    print(f"Dados salvos em: {DATA_CSV}")
    return df


# ---------------------------------------------------------------------------
# Construção da visualização coordenada (Painel A + Painel B)
# ---------------------------------------------------------------------------
def gerar_visualizacao(df: pd.DataFrame) -> None:
    plt.rcParams.update(
        {
            "font.family": "sans-serif",
            "font.sans-serif": ["Segoe UI", "Arial", "DejaVu Sans"],
            "axes.edgecolor": COLOR_GRID,
            "axes.linewidth": 0.8,
            "xtick.color": COLOR_MUTED,
            "ytick.color": COLOR_MUTED,
            "svg.fonttype": "none",  # Mantém texto vetorial nítido no SVG
        }
    )

    fig = plt.figure(figsize=(18.4, 10.4), facecolor=COLOR_BG)

    # -----------------------------------------------------------------------
    # Cabeçalho global (Título, Subtítulo e Legenda Unificada)
    # -----------------------------------------------------------------------
    fig.text(
        0.044,
        0.955,
        "Países ricos desacoplaram PIB e CO₂ — mas ainda consomem bem mais por habitante que o Sul Global",
        fontsize=18.8,
        fontweight="bold",
        color=COLOR_TEXT,
        ha="left",
        va="top",
    )
    fig.text(
        0.044,
        0.912,
        "À esquerda: evolução multiplicativa (escala log₂, 1990 = 1×) de PIB per capita e CO₂ por produção e consumo (1990–2024). "
        "À direita: nível absoluto e saldo comercial em 2024.",
        fontsize=10.8,
        color=COLOR_MUTED,
        ha="left",
        va="top",
    )

    leg_handles = [
        mlines.Line2D(
            [], [], color=COLOR_GDP, lw=2.4, marker="s", markersize=5.2,
            label="PIB per capita (PPP, US$ 2021)"
        ),
        mlines.Line2D(
            [], [], color=COLOR_PROD, lw=2.2, marker="o", markersize=6.2,
            label="CO₂ por produção (territorial)"
        ),
        mlines.Line2D(
            [], [], color=COLOR_CONS, lw=2.2, marker="D", markersize=5.6,
            markeredgecolor="white", markeredgewidth=0.6,
            label="CO₂ por consumo (ajustado por comércio)"
        ),
        mpatches.Patch(
            facecolor=COLOR_NEG_ZONE, edgecolor=COLOR_GRID, lw=0.8,
            label="Redução abaixo de 1990 (< 1×)"
        ),
        mpatches.Patch(
            facecolor=COLOR_SOUTH_BAND, edgecolor=COLOR_GRID, lw=0.8,
            label="País em desenvolvimento (Painel B)"
        ),
    ]
    fig.legend(
        handles=leg_handles,
        loc="upper left",
        bbox_to_anchor=(0.039, 0.880),
        ncol=5,
        frameon=False,
        fontsize=9.4,
        handlelength=2.0,
        columnspacing=1.35,
        labelcolor=COLOR_TEXT,
    )

    # Títulos das duas seções principais
    fig.text(
        0.044,
        0.824,
        "A. Trajetória relativa (1990–2024): múltiplo em relação a 1990 (escala log₂)",
        fontsize=12.0,
        fontweight="bold",
        color=COLOR_TEXT,
        ha="left",
        va="top",
    )
    fig.text(
        0.608,
        0.824,
        "B. Nível absoluto em 2024: produção vs. consumo (tCO₂/hab)",
        fontsize=12.0,
        fontweight="bold",
        color=COLOR_TEXT,
        ha="left",
        va="top",
    )

    # Separador vertical sutil entre Painel A e Painel B
    sep_line = mlines.Line2D(
        [0.590, 0.590],
        [0.100, 0.824],
        transform=fig.transFigure,
        color=COLOR_GRID,
        lw=1.1,
    )
    fig.add_artist(sep_line)

    # -----------------------------------------------------------------------
    # PAINEL A: 2 linhas (Desenvolvidos vs. Em desenvolvimento) x 4 colunas
    # -----------------------------------------------------------------------
    # Subtítulos de grupo acima de cada linha do Painel A
    fig.text(
        0.044,
        0.783,
        "Países desenvolvidos — desacoplamento absoluto (PIB cresce, CO₂ de produção e consumo caem)",
        fontsize=9.5,
        fontweight="bold",
        color=COLOR_PROD,
        ha="left",
        va="top",
    )
    fig.text(
        0.044,
        0.436,
        "Países em desenvolvimento (Sul Global) — crescimento acoplado ou desacoplamento relativo (PIB cresce mais rápido que CO₂)",
        fontsize=9.5,
        fontweight="bold",
        color=COLOR_CONS,
        ha="left",
        va="top",
    )

    gs_a_row1 = gridspec.GridSpec(
        nrows=1,
        ncols=4,
        left=0.044,
        right=0.542,
        top=0.735,
        bottom=0.478,
        wspace=0.34,
    )
    gs_a_row2 = gridspec.GridSpec(
        nrows=1,
        ncols=4,
        left=0.044,
        right=0.542,
        top=0.388,
        bottom=0.115,
        wspace=0.34,
    )

    ymin_a, ymax_a = 0.34, 20.0
    yticks_a = [0.5, 1.0, 2.0, 4.0, 8.0, 16.0]
    yticklabels_a = ["0,5×", "1×", "2×", "4×", "8×", "16×"]

    rows_spec = [
        (0, PANEL_A_DEV, gs_a_row1),
        (1, PANEL_A_GLOBAL_SOUTH, gs_a_row2),
    ]

    for row_idx, isos_row, gs_row in rows_spec:
        for col, iso in enumerate(isos_row):
            ax = fig.add_subplot(gs_row[0, col])
            ax.set_facecolor(COLOR_BG)
            ax.set_yscale("log", base=2)

            sub = df[df["iso_code"] == iso].sort_values("year")
            years = sub["year"].to_numpy()
            gdp_r = sub["gdp_ratio"].to_numpy()
            prod_r = sub["prod_ratio"].to_numpy()
            cons_r = sub["cons_ratio"].to_numpy()

            # Zona de redução (< 1×) sombreada suavemente
            ax.axhspan(ymin_a, 1.0, color=COLOR_NEG_ZONE, zorder=0)
            ax.axhline(1.0, color=COLOR_ZERO, lw=1.0, ls="-", zorder=1)

            # Grade horizontal discreta em potências de 2
            for yt in yticks_a:
                if yt != 1.0:
                    ax.axhline(yt, color=COLOR_GRID, lw=0.65, zorder=0)

            # Curvas principais
            ax.plot(years, gdp_r, color=COLOR_GDP, lw=2.15, zorder=3)
            ax.plot(years, prod_r, color=COLOR_PROD, lw=1.95, zorder=4)
            ax.plot(years, cons_r, color=COLOR_CONS, lw=1.95, zorder=5)

            # Marcadores no ano final (2024)
            end_ratios = [float(gdp_r[-1]), float(prod_r[-1]), float(cons_r[-1])]
            ax.scatter([END_YEAR], [end_ratios[0]], color=COLOR_GDP, marker="s", s=22, zorder=6)
            ax.scatter([END_YEAR], [end_ratios[1]], color=COLOR_PROD, marker="o", s=26, zorder=7)
            ax.scatter(
                [END_YEAR], [end_ratios[2]], color=COLOR_CONS, marker="D", s=22,
                edgecolors="white", linewidths=0.5, zorder=8
            )

            # Rótulos finais sem colisão (formato multiplicativo, ex.: 14,3× ou 0,44×)
            label_ys = resolver_colisoes_log2(
                end_ratios, min_gap_log2=0.62, ymin_ratio=0.38, ymax_ratio=17.5
            )
            label_colors = [COLOR_GDP, COLOR_PROD, COLOR_CONS]
            for orig_y, adj_y, clr in zip(end_ratios, label_ys, label_colors):
                if abs(np.log2(adj_y) - np.log2(orig_y)) > 0.12:
                    ax.plot(
                        [END_YEAR + 0.6, END_YEAR + 1.8],
                        [orig_y, adj_y],
                        color=clr,
                        lw=0.72,
                        alpha=0.75,
                        clip_on=False,
                    )
                ax.text(
                    END_YEAR + 2.1,
                    adj_y,
                    fmt_mult(orig_y),
                    fontsize=8.1,
                    fontweight="bold",
                    color=clr,
                    va="center",
                    ha="left",
                    clip_on=False,
                )

            ax.set_title(
                COUNTRY_PT[iso],
                fontsize=10.5,
                fontweight="bold",
                color=COLOR_TEXT,
                loc="left",
                pad=6,
            )

            # Micro-anotações editoriais pontuais
            if iso == "GBR":
                ax.text(
                    1991.5, 4.6, "Maior queda\nterritorial (−56%)",
                    fontsize=7.3, color=COLOR_MUTED, va="top", ha="left", linespacing=1.18
                )
            elif iso == "CHN":
                ax.text(
                    1991.5, 0.40, "PIB 14,3× vs. CO₂ 3,7×\n(desacoplamento relativo)",
                    fontsize=7.2, color=COLOR_MUTED, va="bottom", ha="left", linespacing=1.18
                )
            elif iso == "NGA":
                prod_90 = float(sub.iloc[0]["co2_per_capita"])
                prod_24 = float(sub.iloc[-1]["co2_per_capita"])
                ax.text(
                    1991.5, 5.2, f"Base mínima:\n{fmt_pt(prod_90, 1)} → {fmt_pt(prod_24, 1)} t/hab",
                    fontsize=7.3, color=COLOR_MUTED, va="top", ha="left", linespacing=1.18
                )

            ax.set_xlim(1990, 2024.8)
            ax.set_ylim(ymin_a, ymax_a)
            ax.set_xticks([1990, 2005, 2024])
            ax.set_yticks(yticks_a)
            ax.minorticks_off()

            if col == 0:
                ax.set_yticklabels(yticklabels_a, fontsize=8.4)
            else:
                ax.set_yticklabels([])

            if row_idx == 1:
                ax.set_xticklabels(["1990", "2005", "2024"], fontsize=8.4)
            else:
                ax.set_xticklabels([])

            ax.spines["top"].set_visible(False)
            ax.spines["right"].set_visible(False)
            ax.spines["left"].set_visible(col == 0)
            ax.tick_params(axis="both", length=3, width=0.7)

    # -----------------------------------------------------------------------
    # PAINEL B: Gráfico de Halteres Direcional (12 países, 2024 absoluto)
    # -----------------------------------------------------------------------
    gs_b = gridspec.GridSpec(
        nrows=1,
        ncols=1,
        left=0.680,
        right=0.980,
        top=0.760,
        bottom=0.115,
    )
    ax_b = fig.add_subplot(gs_b[0, 0])
    ax_b.set_facecolor(COLOR_BG)

    df24 = (
        df[(df["year"] == END_YEAR) & (df["iso_code"].isin(PANEL_B_ISOS))]
        .sort_values("consumption_co2_per_capita", ascending=True)
        .reset_index(drop=True)
    )

    y_pos = np.arange(len(df24))

    # Faixa suave de fundo para distinguir países em desenvolvimento (Sul Global)
    for i, r in df24.iterrows():
        if r["iso_code"] in DEVELOPING_ISOS:
            ax_b.axhspan(i - 0.42, i + 0.42, color=COLOR_SOUTH_BAND, zorder=0)

    # Grade vertical até 16 tCO₂/hab
    for xt in [0, 4, 8, 12, 16]:
        ax_b.axvline(xt, color=COLOR_GRID, lw=0.75, zorder=1)

    # Linha divisória vertical entre área de dados e coluna de saldo (%)
    DIV_X = 18.2
    ax_b.axvline(DIV_X, color=COLOR_GRID, lw=1.0, ls="--", zorder=2)
    ax_b.text(
        DIV_X + 0.45,
        len(df24) - 0.05,
        "Saldo comercial\n(Cons. vs. Prod.)",
        fontsize=8.3,
        fontweight="bold",
        color=COLOR_MUTED,
        ha="left",
        va="bottom",
        linespacing=1.15,
    )

    # Mini-legenda direcional desenhada com marcadores reais
    leg_y = len(df24) + 0.22
    ax_b.scatter([0.35], [leg_y], color=COLOR_PROD, marker="o", s=34, zorder=6)
    ax_b.annotate(
        "", xy=(1.55, leg_y), xytext=(0.45, leg_y),
        arrowprops=dict(arrowstyle="-|>,head_length=0.35,head_width=0.22", color=COLOR_CONS, lw=2.0),
        zorder=5,
    )
    ax_b.scatter([1.70], [leg_y], color=COLOR_CONS, marker="D", s=28, edgecolors="white", linewidths=0.5, zorder=6)
    ax_b.text(2.25, leg_y, "Importa CO₂", fontsize=8.4, fontweight="bold", color=COLOR_CONS, va="center", ha="left")

    ax_b.scatter([8.55], [leg_y], color=COLOR_CONS, marker="D", s=28, edgecolors="white", linewidths=0.5, zorder=6)
    ax_b.annotate(
        "", xy=(8.70, leg_y), xytext=(9.80, leg_y),
        arrowprops=dict(arrowstyle="-|>,head_length=0.35,head_width=0.22", color=COLOR_PROD, lw=2.0),
        zorder=5,
    )
    ax_b.scatter([9.90], [leg_y], color=COLOR_PROD, marker="o", s=34, zorder=6)
    ax_b.text(10.45, leg_y, "Exporta CO₂", fontsize=8.4, fontweight="bold", color=COLOR_PROD, va="center", ha="left")

    for i, r in df24.iterrows():
        prod = float(r["co2_per_capita"])
        cons = float(r["consumption_co2_per_capita"])
        pct = float(r["trade_gap_pct"])
        iso = r["iso_code"]
        is_importer = cons > prod
        seg_color = COLOR_CONS if is_importer else COLOR_PROD

        # Trilha leve saindo do zero até o menor valor (ancoragem visual)
        ax_b.plot([0, min(prod, cons)], [i, i], color="#D6D3CD", lw=2.0, zorder=2)

        # Segmento/seta conectando Produção -> Consumo
        if abs(cons - prod) >= 0.28:
            ax_b.annotate(
                "",
                xy=(cons, i),
                xytext=(prod, i),
                arrowprops=dict(
                    arrowstyle="-|>,head_length=0.42,head_width=0.24",
                    color=seg_color,
                    lw=2.6,
                    shrinkA=4,
                    shrinkB=5,
                ),
                zorder=4,
            )
        else:
            ax_b.plot([prod, cons], [i, i], color=seg_color, lw=2.6, zorder=4)

        # Marcadores
        ax_b.scatter([prod], [i], color=COLOR_PROD, marker="o", s=54, zorder=5)
        ax_b.scatter(
            [cons], [i], color=COLOR_CONS, marker="D", s=44,
            edgecolors="white", linewidths=0.7, zorder=6
        )

        # Rótulos numéricos sem sobreposição
        if abs(cons - prod) < 0.35:
            ax_b.text(
                max(prod, cons) + 0.42, i, fmt_pt(cons, 1),
                fontsize=8.2, fontweight="bold", color=COLOR_TEXT, va="center", ha="left"
            )
        else:
            left_val, left_clr = (prod, COLOR_PROD) if prod < cons else (cons, COLOR_CONS)
            right_val, right_clr = (cons, COLOR_CONS) if prod < cons else (prod, COLOR_PROD)
            if left_val > 1.3:
                ax_b.text(
                    left_val - 0.38, i, fmt_pt(left_val, 1),
                    fontsize=8.1, color=left_clr, va="center", ha="right"
                )
            ax_b.text(
                right_val + 0.38, i, fmt_pt(right_val, 1),
                fontsize=8.1, fontweight="bold", color=right_clr, va="center", ha="left"
            )

        # Coluna direita: saldo percentual alinhado
        badge_txt = fmt_pct_int(pct)
        badge_clr = COLOR_CONS if pct > 3 else (COLOR_PROD if pct < -3 else COLOR_SUBTLE)
        ax_b.text(
            DIV_X + 0.45,
            i,
            badge_txt,
            fontsize=8.9,
            fontweight="bold",
            color=badge_clr,
            va="center",
            ha="left",
        )

        if iso == "SWE":
            ax_b.text(DIV_X + 2.45, i, "importa", fontsize=7.8, color=COLOR_CONS, va="center", ha="left")
        elif iso in ("CHN", "ZAF", "VNM", "IND"):
            ax_b.text(DIV_X + 2.45, i, "exporta", fontsize=7.8, color=COLOR_PROD, va="center", ha="left")

    # Anotações editoriais estritamente dentro da área de dados (x < DIV_X)
    chn_row = df24.index[df24["iso_code"] == "CHN"][0]
    chn_prod = float(df24.loc[chn_row, "co2_per_capita"])
    ax_b.annotate(
        "China produz mais por hab.\nque a Alemanha (8,7 vs. 6,8 t),\nmas consome menos (7,7 t)",
        xy=(chn_prod + 0.35, chn_row - 0.14),
        xytext=(10.2, 4.9),
        fontsize=7.9,
        color=COLOR_TEXT,
        ha="left",
        va="center",
        linespacing=1.22,
        bbox=dict(boxstyle="round,pad=0.38", facecolor="white", edgecolor=COLOR_GRID, lw=0.9),
        arrowprops=dict(arrowstyle="->", color=COLOR_PROD, lw=1.1, connectionstyle="arc3,rad=0.18"),
        zorder=7,
    )

    nga_row = df24.index[df24["iso_code"] == "NGA"][0]
    usa_cons = float(df24.loc[df24["iso_code"] == "USA", "consumption_co2_per_capita"].iloc[0])
    nga_cons = float(df24.loc[df24["iso_code"] == "NGA", "consumption_co2_per_capita"].iloc[0])
    ind_cons = float(df24.loc[df24["iso_code"] == "IND", "consumption_co2_per_capita"].iloc[0])
    bra_cons = float(df24.loc[df24["iso_code"] == "BRA", "consumption_co2_per_capita"].iloc[0])
    ax_b.annotate(
        f"Consumo per capita:\n"
        f"Nigéria ({fmt_pt(nga_cons, 1)} t) é {round_half_up(usa_cons / nga_cons)}× menor que EUA;\n"
        f"Índia ({fmt_pt(ind_cons, 1)} t) é {round_half_up(usa_cons / ind_cons)}×; "
        f"Brasil ({fmt_pt(bra_cons, 1)} t) é {round_half_up(usa_cons / bra_cons)}×",
        xy=(1.95, nga_row + 0.08),
        xytext=(8.6, 1.35),
        fontsize=7.9,
        color=COLOR_TEXT,
        ha="left",
        va="center",
        linespacing=1.24,
        bbox=dict(boxstyle="round,pad=0.38", facecolor="white", edgecolor=COLOR_GRID, lw=0.9),
        arrowprops=dict(arrowstyle="->", color=COLOR_SUBTLE, lw=1.0, connectionstyle="arc3,rad=-0.14"),
        zorder=7,
    )

    # Eixos do Painel B (países exibidos no Painel A em negrito)
    ax_b.set_yticks(y_pos)
    ax_b.set_yticklabels(df24["pais_pt"], fontsize=9.4)
    for tick_label, iso in zip(ax_b.get_yticklabels(), df24["iso_code"]):
        if iso in PANEL_A_ISOS:
            tick_label.set_fontweight("bold")
            tick_label.set_color(COLOR_TEXT)
        else:
            tick_label.set_color(COLOR_MUTED)

    ax_b.set_xlim(0, 23.3)
    ax_b.set_ylim(-0.75, len(df24) + 0.85)
    ax_b.set_xticks([0, 4, 8, 12, 16])
    ax_b.set_xticklabels(["0", "4", "8", "12", "16 t/hab"], fontsize=8.6)
    ax_b.set_xlabel(
        "Toneladas de CO₂ por habitante em 2024",
        fontsize=9.1,
        color=COLOR_MUTED,
        labelpad=6,
        loc="left",
    )

    ax_b.spines["top"].set_visible(False)
    ax_b.spines["right"].set_visible(False)
    ax_b.spines["left"].set_visible(False)
    ax_b.spines["bottom"].set_bounds(0, 16.8)
    ax_b.tick_params(axis="y", length=0, pad=6)
    ax_b.tick_params(axis="x", length=3, width=0.7)

    # -----------------------------------------------------------------------
    # Rodapé com fontes e nota metodológica
    # -----------------------------------------------------------------------
    fig.text(
        0.044,
        0.024,
        "Fontes: Global Carbon Budget (via Our World in Data, owid-co2-data.csv) para emissões de CO₂ territoriais e ajustadas por comércio; "
        "Banco Mundial (WDI, indicador NY.GDP.PCAP.PP.KD) para PIB per capita em PPP (US$ internacionais constantes de 2021).\n"
        "Nota: No Painel A, a escala logarítmica base 2 permite comparar na mesma régua economias de crescimento moderado e acelerado (distâncias verticais iguais = mesma taxa de multiplicação). "
        "No Painel B, nomes em negrito correspondem aos países do Painel A; faixas bege destacam países em desenvolvimento.",
        fontsize=8.1,
        color=COLOR_SUBTLE,
        ha="left",
        va="bottom",
        linespacing=1.35,
    )

    fig.savefig(OUT_SVG, format="svg", facecolor=COLOR_BG)
    fig.savefig(OUT_PNG, format="png", dpi=300, facecolor=COLOR_BG)
    plt.close(fig)
    print(f"Visualização salva em:\n  - {OUT_SVG}\n  - {OUT_PNG}")


def imprimir_resumo(df: pd.DataFrame) -> None:
    """Imprime tabela resumo auditável no terminal."""
    print("\nResumo numérico (1990 -> 2024):")
    print("-" * 108)
    print(
        f"{'País':15s} | {'Grupo':18s} | {'PIB':>6s} | {'Prod':>6s} | {'Cons':>6s} | "
        f"{'Prod 24':>7s} | {'Cons 24':>7s} | {'Saldo 24':>8s}"
    )
    print("-" * 108)
    df24 = df[df["year"] == END_YEAR].set_index("iso_code")
    for iso in ALL_ISOS:
        r = df24.loc[iso]
        print(
            f"{COUNTRY_PT[iso]:15s} | {r['grupo']:18s} | "
            f"{r['gdp_ratio']:5.2f}x | {r['prod_ratio']:5.2f}x | {r['cons_ratio']:5.2f}x | "
            f"{r['co2_per_capita']:6.2f}t | {r['consumption_co2_per_capita']:6.2f}t | "
            f"{r['trade_gap_pct']:+7.1f}%"
        )
    print("-" * 108)


def main() -> None:
    parser = argparse.ArgumentParser(description="Gera visualização CO₂ vs PIB (1990-2024).")
    parser.add_argument(
        "--redownload",
        action="store_true",
        help="Baixa novamente os datasets originais mesmo que o CSV local já exista.",
    )
    args = parser.parse_args()

    df = carregar_dados(forcar_download=args.redownload)
    imprimir_resumo(df)
    gerar_visualizacao(df)


if __name__ == "__main__":
    main()

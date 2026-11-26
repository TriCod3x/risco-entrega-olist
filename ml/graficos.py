"""Estilo único dos gráficos do projeto (notebooks e relatórios).

Regras seguidas: uma cor por papel (azul = série principal, laranja = comparação), texto
sempre em tinta neutra, grade recessiva, marcas finas, nunca dois eixos y no mesmo gráfico.
"""
from __future__ import annotations

from pathlib import Path

import matplotlib
import matplotlib.pyplot as plt

AZUL = "#257de0"      # série 1
LARANJA = "#f47230"   # série 2
VERDE_AGUA = "#00b894"  # série 3
AMARELO = "#f2a600"   # série 4
CINZA = "#9c9c9c"
TEXTO = "#191919"
TEXTO_2 = "#666666"
SERIES = [AZUL, LARANJA, VERDE_AGUA, AMARELO, "#ee7fac", "#008a17", "#6a4ce2", "#ec4647"]

FIG_DIR = Path(__file__).resolve().parents[1] / "reports" / "figuras"


def aplicar_estilo() -> None:
    plt.rcParams.update({
        "figure.dpi": 110, "savefig.dpi": 130, "figure.facecolor": "white", "axes.facecolor": "white",
        "axes.edgecolor": "#d0d0d0", "axes.linewidth": 0.8, "axes.labelcolor": TEXTO_2,
        "axes.titlecolor": TEXTO, "axes.titlesize": 12, "axes.titleweight": "semibold", "axes.titlelocation": "left",
        "axes.spines.top": False, "axes.spines.right": False, "axes.grid": True, "axes.axisbelow": True,
        "grid.color": "#ececec", "grid.linewidth": 0.8, "xtick.color": TEXTO_2, "ytick.color": TEXTO_2,
        "font.size": 10, "legend.frameon": False, "legend.labelcolor": TEXTO_2, "lines.linewidth": 2,
        "axes.prop_cycle": matplotlib.cycler(color=SERIES), "figure.constrained_layout.use": True,
    })


def salvar(fig, nome: str) -> Path:
    FIG_DIR.mkdir(parents=True, exist_ok=True)
    caminho = FIG_DIR / f"{nome}.png"
    fig.savefig(caminho, bbox_inches="tight")
    return caminho


def barras_taxa(ax, rotulos, taxas, ns=None, media=None, titulo="", cor=AZUL, horizontal=True):
    """Barras de taxa (%) com rótulo do valor na ponta e linha da média geral para referência."""
    y = range(len(rotulos))
    vals = [100 * t for t in taxas]
    if horizontal:
        ax.barh(list(y), vals, color=cor, height=0.6)
        ax.set_yticks(list(y), rotulos)
        ax.invert_yaxis()
        for i, v in enumerate(vals):
            extra = f"  (n={ns[i]:,})".replace(",", ".") if ns is not None else ""
            ax.text(v, i, f" {v:.1f}%{extra}", va="center", color=TEXTO_2, fontsize=9)
        if media is not None:
            ax.axvline(100 * media, color=CINZA, lw=1, ls="--")
        ax.set_xlabel("% de pedidos atrasados" + (f"   (tracejado = média geral, {100 * media:.1f}%)" if media is not None else ""))
        ax.grid(axis="y", visible=False)
        ax.set_xlim(0, max(vals) * 1.45)
    ax.set_title(titulo)
    return ax

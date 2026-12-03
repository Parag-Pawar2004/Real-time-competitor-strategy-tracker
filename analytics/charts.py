"""Shared chart style for the static report figures (matplotlib).

Colour follows the entity, never its rank: Amazon is always slot 1 (blue),
Flipkart slot 2 (orange); categories use slots 1-3, which stay
distinguishable for colour-blind readers in every pairing. Thin 2px lines,
8px markers, recessive grid, a legend whenever there are two or more series.
"""

from __future__ import annotations

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

SURFACE = "#ffffff"
TEXT = "#191919"
TEXT_2 = "#666666"
GRID = "#e6e6e6"
SLOTS = ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17", "#6a4ce2", "#ec4647"]
RETAILER = {"Amazon": SLOTS[0], "Flipkart": SLOTS[1]}
STATUS = {"ok": "#008a17", "warn": "#f2a600", "fail": "#ec4647"}


def style(ax, title: str, ylabel: str = "") -> None:
    ax.set_facecolor(SURFACE)
    ax.set_title(title, loc="left", fontsize=12, color=TEXT, pad=10, fontweight="semibold")
    ax.set_ylabel(ylabel, color=TEXT_2, fontsize=9)
    ax.tick_params(colors=TEXT_2, labelsize=8, length=0)
    ax.grid(axis="y", color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)
    for side in ("top", "right", "left"):
        ax.spines[side].set_visible(False)
    ax.spines["bottom"].set_color(GRID)


def rupees(ax) -> None:
    ax.yaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: f"₹{v:,.0f}"))


def save(fig, path) -> str:
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.patch.set_facecolor(SURFACE)
    fig.tight_layout()
    fig.savefig(path, dpi=160)
    plt.close(fig)
    return path.name


def figure(width=8, height=3.6):
    return plt.subplots(figsize=(width, height))

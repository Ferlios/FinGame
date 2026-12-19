"""Графики matplotlib в base64 PNG для встраивания в HTML."""
from __future__ import annotations

import base64
import io

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt  # noqa: E402

CHART_BG = "#fffaf2"
TEXT_COLOR = "#243042"
GRID_COLOR = "#e9dfd0"


def _fig_to_base64(fig) -> str:
    buffer = io.BytesIO()
    fig.savefig(buffer, format="png", dpi=130, bbox_inches="tight", facecolor=CHART_BG)
    plt.close(fig)
    return base64.b64encode(buffer.getvalue()).decode("ascii")


def category_chart(categories: list[dict]) -> str | None:
    """Кольцевая диаграмма расходов по категориям."""
    if not categories:
        return None
    labels = [item["name"] for item in categories]
    values = [item["amount"] for item in categories]
    colors = [item["color"] for item in categories]

    fig, ax = plt.subplots(figsize=(7.2, 4.2))
    fig.patch.set_facecolor(CHART_BG)
    ax.set_facecolor(CHART_BG)
    total = sum(values)

    def autopct(pct: float) -> str:
        return f"{pct:.0f}%" if pct >= 7 else ""

    wedges, _texts, _autotexts = ax.pie(
        values,
        colors=colors,
        startangle=90,
        counterclock=False,
        wedgeprops={"width": 0.42, "edgecolor": CHART_BG, "linewidth": 2},
        autopct=autopct,
        pctdistance=0.78,
        textprops={"color": "white", "fontsize": 9, "fontweight": "bold"},
    )
    ax.text(0, 0.08, f"{total:.0f}", ha="center", va="center", fontsize=20, fontweight="bold", color=TEXT_COLOR)
    ax.text(0, -0.18, "₽ за период", ha="center", va="center", fontsize=9, color="#7b8794")
    ax.legend(
        wedges,
        [f"{name} — {value:.0f} ₽" for name, value in zip(labels, values, strict=True)],
        loc="center left",
        bbox_to_anchor=(1.02, 0.5),
        frameon=False,
        fontsize=9,
        labelcolor=TEXT_COLOR,
    )
    ax.set_aspect("equal")
    return _fig_to_base64(fig)


def daily_chart(daily_series: list[dict], daily_limit: float) -> str | None:
    """Столбцы трат по дням и линия дневного лимита."""
    if not daily_series or not any(item["amount"] > 0 for item in daily_series):
        return None
    labels = [item["label"] for item in daily_series]
    amounts = [item["amount"] for item in daily_series]
    colors = ["#e8894a" if item["over"] else "#3aa17e" for item in daily_series]

    fig, ax = plt.subplots(figsize=(7.6, 3.4))
    fig.patch.set_facecolor(CHART_BG)
    ax.set_facecolor(CHART_BG)
    positions = list(range(len(labels)))
    ax.bar(positions, amounts, color=colors, width=0.72, zorder=3)
    ax.axhline(daily_limit, color="#d95f76", linestyle="--", linewidth=1.4, zorder=4,
               label=f"Лимит {daily_limit:.0f} ₽/день")
    ax.set_xticks(positions)
    step = max(1, len(labels) // 10)
    ax.set_xticklabels([label if i % step == 0 else "" for i, label in enumerate(labels)], fontsize=8)
    ax.tick_params(axis="y", labelsize=8, colors="#5b6675")
    ax.tick_params(axis="x", colors="#5b6675")
    ax.yaxis.grid(True, color=GRID_COLOR, linewidth=0.8, zorder=0)
    ax.set_axisbelow(True)
    for spine in ("top", "right", "left"):
        ax.spines[spine].set_visible(False)
    ax.spines["bottom"].set_color(GRID_COLOR)
    ax.set_ylabel("₽ в день", fontsize=9, color="#5b6675")
    ax.legend(frameon=False, fontsize=8, loc="upper right", labelcolor=TEXT_COLOR)
    return _fig_to_base64(fig)

"""Grouped bar chart rendering. Only the 2023 series colour differs between levels."""
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from matplotlib.patches import Patch  # noqa: E402
from matplotlib.ticker import FuncFormatter  # noqa: E402

from . import config  # noqa: E402

plt.rcParams.update({
    "font.family": "DejaVu Sans",
    "axes.edgecolor": "#555555",
    "axes.labelcolor": "#222222",
    "xtick.color": "#222222",
    "ytick.color": "#222222",
})


def render_case(case, colour_2023, out_path):
    """Render one case with the given 2023 colour. The 2022 colour, data, axis,
    labels, legend order, size and background are identical for every level."""
    names = [c["name"] for c in case["cities"]]
    v22 = [c["p2022"] for c in case["cities"]]
    v23 = [c["p2023"] for c in case["cities"]]
    x = np.arange(len(names))
    width = 0.38

    fig, ax = plt.subplots(figsize=config.FIG_SIZE, dpi=config.DPI,
                           facecolor=config.BACKGROUND)
    ax.set_facecolor(config.BACKGROUND)
    ax.grid(axis="y", color=config.GRID_COLOUR, linewidth=1.0, zorder=0)
    ax.set_axisbelow(True)
    # Which series is on the left is fixed per case (case["series_left"]), identical in every colour level.
    left_is_2022 = case["series_left"] == "2022"
    left_vals, right_vals = (v22, v23) if left_is_2022 else (v23, v22)
    left_col, right_col = ((config.SERIES_2022, colour_2023) if left_is_2022
                           else (colour_2023, config.SERIES_2022))
    ax.bar(x - width / 2, left_vals, width, color=left_col, zorder=3)
    ax.bar(x + width / 2, right_vals, width, color=right_col, zorder=3)

    ax.set_xticks(x)
    ax.set_xticklabels(names, fontsize=13)
    ax.set_ylim(0, case["axis_max"])
    ax.yaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{int(v):,}"))
    ax.tick_params(axis="y", labelsize=12)
    ax.set_ylabel("Population estimate", fontsize=13)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.set_title("Population estimates by city, 2022 vs 2023", fontsize=16,
                 loc="left", pad=36)
    ax.legend(handles=[Patch(color=config.SERIES_2022, label="2022"),
                       Patch(color=colour_2023, label="2023")],
              loc="lower right", bbox_to_anchor=(1.0, 1.01), ncol=2,
              frameon=False, fontsize=13)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    # no bbox_inches="tight": keeps the canvas size identical across levels
    fig.savefig(out_path, dpi=config.DPI, facecolor=config.BACKGROUND,
                metadata={"Software": None})
    plt.close(fig)
    return out_path

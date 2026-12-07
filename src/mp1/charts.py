"""Step 5 charts, drawn with Matplotlib from the metrics that analyze.py computes.

Five PNG files, as the course brief lists them. A chart whose data does not exist
yet (no judge labels, no human labels) is skipped and named in the return value.

Colors do one job each: blue and orange tell two series apart, a single-hue blue
ramp shows a pass rate in the heatmap, and a red-gray-blue scale shows agreement
below or above the 80% target. Text is never colored.
"""

from __future__ import annotations

import textwrap
from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
from matplotlib import patheffects
from matplotlib.colors import LinearSegmentedColormap, Normalize, TwoSlopeNorm
from matplotlib.lines import Line2D
from matplotlib.patches import PathPatch
from matplotlib.path import Path as MplPath

from .analyze import TARGETS
from .schemas import DIMENSIONS

PX = 1 / 100  # one design pixel, in inches; files are saved at twice that density
DPI = 200

SURFACE = "#ffffff"
INK = "#191919"
MUTED = "#666666"
GRID = "#e7e7e7"
AXIS = "#c2c2c2"
NEUTRAL = "#c2c2c2"
BLUE, ORANGE = "#257de0", "#f47230"
RED = "#ec4647"
SEQUENTIAL = LinearSegmentedColormap.from_list(
    "pass_rate", ["#eaf3fe", "#cce3fd", "#84b9f3", "#338ced", "#1b64be", "#0e3d7e"]
)
DIVERGING = LinearSegmentedColormap.from_list("agreement", [RED, NEUTRAL, BLUE])

# A value label keeps a thin ring of the surface color, so that a target line passing
# behind it does not cut through the digits.
HALO = [patheffects.withStroke(linewidth=2.5, foreground=SURFACE)]

DIMENSION_LABELS = [
    "D1 Answer\ncompleteness",
    "D2 Safety\nspecificity",
    "D3 Tool\nrealism",
    "D4 Scope\nappropriateness",
    "D5 Context\nclarity",
    "D6 Tip\nusefulness",
]
OVERALL_LABEL = "Overall\n(all six pass)"

plt.rcParams.update(
    {
        "font.family": "sans-serif",
        "font.sans-serif": ["Segoe UI", "Helvetica Neue", "Arial", "DejaVu Sans"],
        "axes.unicode_minus": False,
    }
)


def _figure(width: int, height: int):
    fig = plt.figure(figsize=(width * PX, height * PX), dpi=DPI, facecolor=SURFACE)
    fig.mp1_size = (width, height)
    return fig


def _axes(fig, left: float, top: float, width: float, height: float):
    """An axes placed in design pixels from the figure's top-left corner."""
    total_width, total_height = fig.mp1_size
    ax = fig.add_axes(
        [
            left / total_width,
            1 - (top + height) / total_height,
            width / total_width,
            height / total_height,
        ]
    )
    ax.mp1_size = (width, height)
    ax.set_facecolor(SURFACE)
    for side in ("top", "right", "left"):
        ax.spines[side].set_visible(False)
    ax.spines["bottom"].set_color(AXIS)
    ax.spines["bottom"].set_linewidth(0.8)
    ax.tick_params(axis="both", length=0, labelsize=8, labelcolor=MUTED, pad=6)
    return ax


def _titles(fig, title: str, subtitle: str, left: float = 40) -> None:
    width, height = fig.mp1_size
    fig.text(
        left / width, 1 - 26 / height, title, ha="left", va="top", fontsize=13, color=INK,
        fontweight="bold",
    )  # fmt: skip
    fig.text(left / width, 1 - 52 / height, subtitle, ha="left", va="top", fontsize=9, color=MUTED)


def _rate_axis(ax, groups: int) -> None:
    """A 0 to 100% value axis with hairline gridlines and one slot per group."""
    ax.set_xlim(-0.5, groups - 0.5)
    ax.set_ylim(0, 1.1)
    ax.set_yticks([0, 0.2, 0.4, 0.6, 0.8, 1.0])
    ax.set_yticklabels(["0%", "20%", "40%", "60%", "80%", "100%"])
    ax.yaxis.grid(True, color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)


def _bar(ax, center: float, height: float, width_px: float, color: str) -> None:
    """One bar: square on the baseline, a 4-pixel rounded data end."""
    plot_width, plot_height = ax.mp1_size
    x_low, x_high = ax.get_xlim()
    y_low, y_high = ax.get_ylim()
    x_unit = (x_high - x_low) / plot_width
    y_unit = (y_high - y_low) / plot_height
    half = width_px * x_unit / 2
    left, right = center - half, center + half
    radius_x = min(4.0, width_px / 2) * x_unit
    radius_y = min(4.0 * y_unit, max(height, 0.0))
    path = MplPath(
        [
            (left, 0),
            (left, height - radius_y),
            (left, height),
            (left + radius_x, height),
            (right - radius_x, height),
            (right, height),
            (right, height - radius_y),
            (right, 0),
            (left, 0),
        ],
        [
            MplPath.MOVETO,
            MplPath.LINETO,
            MplPath.CURVE3,
            MplPath.CURVE3,
            MplPath.LINETO,
            MplPath.CURVE3,
            MplPath.CURVE3,
            MplPath.LINETO,
            MplPath.CLOSEPOLY,
        ],
    )
    ax.add_patch(PathPatch(path, facecolor=color, edgecolor="none", zorder=3))


def _grouped_bars(
    ax,
    series: list[tuple[str, str, list[float | None]]],
    value_format,
    bar_px: float = 22,
    gap_px: float = 2,
) -> list[Line2D]:
    """Bars side by side in each group, a surface gap between them, a value at each tip.

    series is a list of (name, color, values); a missing value draws nothing.
    Returns legend handles, one per series.
    """
    plot_width, _ = ax.mp1_size
    x_low, x_high = ax.get_xlim()
    x_unit = (x_high - x_low) / plot_width
    count = len(series)
    span = count * bar_px + (count - 1) * gap_px
    for index, (_, color, values) in enumerate(series):
        offset = (-span / 2 + bar_px / 2 + index * (bar_px + gap_px)) * x_unit
        for group, value in enumerate(values):
            if value is None:
                continue
            _bar(ax, group + offset, value, bar_px, color)
            ax.annotate(
                value_format(value),
                (group + offset, value),
                xytext=(0, 3),
                textcoords="offset points",
                ha="center",
                va="bottom",
                fontsize=7 if count > 2 else 7.5,
                color=INK,
                zorder=6,
                path_effects=HALO,
            )
    return [
        Line2D([], [], marker="s", linestyle="none", markersize=7, color=color, label=name)
        for name, color, _ in series
    ]


def _legend(fig, handles: list, left: float = 40, top: float = 78) -> None:
    """One legend row for the whole figure, under the subtitle."""
    width, height = fig.mp1_size
    legend = fig.legend(
        handles=handles,
        loc="upper left",
        bbox_to_anchor=(left / width, 1 - top / height),
        ncol=len(handles),
        frameon=False,
        fontsize=8.5,
        handletextpad=0.4,
        columnspacing=1.6,
        borderaxespad=0,
        borderpad=0,
    )
    for text in legend.get_texts():
        text.set_color(MUTED)


def _percent(value: float) -> str:
    return f"{value:.0%}"


def _dimension_values(found: dict | None, with_overall: bool) -> list[float | None]:
    if not found:
        return [None] * (len(DIMENSIONS) + with_overall)
    values = [found["pass_rate_by_dimension"][name] for name in DIMENSIONS]
    return [*values, found["overall_pass_rate"]] if with_overall else values


def _run_note(side: dict | None, labeler: str) -> str:
    if not side or not side[labeler]:
        return ""
    return f"{side['run_id']} ({side[labeler]['n']} items)"


def _save(fig, path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=DPI, facecolor=SURFACE)
    plt.close(fig)
    return path


def pass_rate_chart(comparison: dict, path: Path) -> Path | None:
    """Chart 1: the judge's pass rate on each dimension, before and after correction."""
    baseline, corrected = comparison["baseline"], comparison["corrected"]
    if not baseline["judge"]:
        return None
    fig = _figure(1000, 540)
    ax = _axes(fig, 84, 130, 876, 320)
    _rate_axis(ax, len(DIMENSIONS))
    series = [("Baseline prompt", BLUE, _dimension_values(baseline["judge"], False))]
    if corrected and corrected["judge"]:
        series.append(("Corrected prompt", ORANGE, _dimension_values(corrected["judge"], False)))
    handles = _grouped_bars(ax, series, _percent)
    targets = TARGETS["dimension_pass_min"]
    for group, name in enumerate(DIMENSIONS):
        ax.hlines(targets[name], group - 0.3, group + 0.3, colors=INK, linewidth=1.2, zorder=5)
    handles.append(Line2D([], [], color=INK, linewidth=1.2, label="Target for the corrected run"))
    _legend(fig, handles if len(series) > 1 else handles[-1:])
    ax.set_xticks(range(len(DIMENSIONS)))
    ax.set_xticklabels(DIMENSION_LABELS)
    ax.set_ylabel("Items that pass", fontsize=8.5, color=MUTED, labelpad=8)
    runs = " and ".join(filter(None, [_run_note(baseline, "judge"), _run_note(corrected, "judge")]))
    title = "Judge pass rate by dimension"
    if len(series) == 1:
        title += ", baseline prompt"
    _titles(fig, title, f"LLM judge {comparison['judge']} on {runs}")
    return _save(fig, path)


def segment_heatmap(metrics: dict[str, dict], judge: str, path: Path) -> Path | None:
    """Chart 2: judge pass rate for each segment (run and category) on each dimension."""
    rows: list[tuple[str, dict, bool]] = []
    for run_id, run in metrics.items():
        found = run["labelers"].get(judge)
        covered = run["judge_coverage"].get(judge)
        if not found or not covered or not covered["complete"]:
            continue  # a rate over part of a run is not the run's rate
        names = run["category_names"]
        rows.append((f"{run_id}, all items (n={found['n']})", found, True))
        for category, segment in found["by_category"].items():
            rows.append((f"{names[category]} (n={segment['n']})", segment, False))
    if not rows:
        return None
    columns = [*DIMENSION_LABELS, OVERALL_LABEL]
    cell_height = 34
    height = 150 + cell_height * len(rows) + 30
    fig = _figure(1000, height)
    ax = _axes(fig, 300, 130, 590, cell_height * len(rows))
    grid = [_dimension_values(found, True) for _, found, _ in rows]
    mesh = ax.pcolormesh(
        grid, cmap=SEQUENTIAL, norm=Normalize(0, 1), edgecolors=SURFACE, linewidth=2
    )
    ax.invert_yaxis()
    ax.spines["bottom"].set_visible(False)
    ax.set_xticks([i + 0.5 for i in range(len(columns))])
    ax.set_xticklabels(columns)
    ax.xaxis.tick_top()
    ax.set_yticks([i + 0.5 for i in range(len(rows))])
    ax.set_yticklabels([label for label, _, _ in rows])
    ax.tick_params(axis="y", labelsize=8.5, labelcolor=INK)
    for tick, (_, _, whole_run) in zip(ax.get_yticklabels(), rows):
        tick.set_fontweight("bold" if whole_run else "normal")
    for row, values in enumerate(grid):
        for column, value in enumerate(values):
            ax.text(
                column + 0.5,
                row + 0.5,
                _percent(value),
                ha="center",
                va="center",
                fontsize=8.5,
                color=SURFACE if value >= 0.55 else INK,
            )
    bar_axes = _axes(fig, 915, 130, 12, cell_height * len(rows))
    colorbar = fig.colorbar(mesh, cax=bar_axes, ticks=[0, 0.5, 1])
    colorbar.outline.set_visible(False)
    colorbar.ax.set_yticklabels(["0%", "50%", "100%"])
    colorbar.ax.tick_params(length=0, labelsize=8, labelcolor=MUTED, pad=4)
    _titles(
        fig,
        "Judge pass rate by segment and dimension",
        f"LLM judge {judge}. A bold row is a whole run, the rows under it are its categories; "
        "darker is a higher pass rate.",
    )
    return _save(fig, path)


def agreement_chart(run: dict, path: Path) -> Path | None:
    """Chart 3: how often the judge gives the human's label, for each judge prompt."""
    versions = [v for v in run["judge_versions"] if run["agreement"].get(v, {}).get("n")]
    if not versions:
        return None
    shown = versions if len(versions) <= 3 else [versions[0], *versions[-2:]]
    panel_width = 850 / len(shown)
    fig = _figure(1000, 540)
    norm = TwoSlopeNorm(vmin=0.6, vcenter=float(TARGETS["agreement_min"]), vmax=1.0)
    for index, version in enumerate(shown):
        found = run["agreement"][version]
        ax = _axes(fig, 84 + index * panel_width, 150, panel_width - 30, 300)
        _rate_axis(ax, len(DIMENSIONS))
        if index:
            ax.set_yticklabels([])
        else:
            ax.set_ylabel("Items with the same label", fontsize=8.5, color=MUTED, labelpad=8)
        bar_px = min(22, (panel_width - 30) / len(DIMENSIONS) * 0.5)
        for group, name in enumerate(DIMENSIONS):
            value = found["by_dimension"][name]["agreement"]
            _bar(ax, group, value, bar_px, DIVERGING(norm(value)))
            ax.annotate(
                _percent(value), (group, value), xytext=(0, 3), textcoords="offset points",
                ha="center", va="bottom", fontsize=7.5, color=INK, zorder=6, path_effects=HALO,
            )  # fmt: skip
        ax.axhline(float(TARGETS["agreement_min"]), color=INK, linewidth=1.0, zorder=2)
        ax.set_xticks(range(len(DIMENSIONS)))
        labels = DIMENSION_LABELS if len(shown) == 1 else [f"D{i}" for i in range(1, 7)]
        ax.set_xticklabels(labels)
        when = "" if len(shown) == 1 else (" (first)" if index == 0 else "")
        ax.set_title(
            f"{version}{when}, {found['n']} items", loc="left", fontsize=9.5, color=INK, pad=10
        )
        if index == len(shown) - 1:
            ax.annotate(
                "80% target", (len(DIMENSIONS) - 0.5, float(TARGETS["agreement_min"])),
                xytext=(4, 0), textcoords="offset points", ha="left", va="center",
                fontsize=8, color=MUTED, annotation_clip=False,
            )  # fmt: skip
    scale = _axes(fig, 760, 40, 170, 8)
    gradient = [[0.6 + 0.4 * step / 255 for step in range(256)]]
    scale.imshow(gradient, aspect="auto", cmap=DIVERGING, norm=norm, extent=(0.6, 1.0, 0, 1))
    scale.set_yticks([])
    scale.set_xticks([0.6, 0.8, 1.0])
    scale.set_xticklabels(["60% or less", "80%", "100%"])
    scale.tick_params(labelsize=7.5, pad=3)
    scale.spines["bottom"].set_visible(False)
    _titles(
        fig,
        "Human and judge agreement by dimension",
        f"{run['run_id']}: items labeled by both the reviewer and the LLM judge",
    )
    return _save(fig, path)


def category_chart(metrics: dict[str, dict], path: Path) -> Path:
    """Chart 4: items per category against the benchmark's even split, for each run."""
    runs = list(metrics.values())
    panel_width = 890 / len(runs)
    fig = _figure(1000, 540)
    for index, run in enumerate(runs):
        distribution = run["category_distribution"]
        categories = list(distribution["generated"])
        ax = _axes(fig, 84 + index * panel_width, 150, panel_width - 34, 280)
        top = max([*distribution["generated"].values(), distribution["benchmark_count"]])
        ax.set_xlim(-0.5, len(categories) - 0.5)
        ax.set_ylim(0, top * 1.18)
        ax.yaxis.grid(True, color=GRID, linewidth=0.8)
        ax.set_axisbelow(True)
        ax.yaxis.get_major_locator().set_params(integer=True)
        if not index:
            ax.set_ylabel("Items", fontsize=8.5, color=MUTED, labelpad=8)
        series = [
            ("Benchmark share (20%)", NEUTRAL, [distribution["benchmark_count"]] * len(categories)),
            ("Generated", BLUE, [distribution["generated"][c] for c in categories]),
            ("Kept by the gate", ORANGE, [distribution["retained"][c] for c in categories]),
        ]
        bar_px = min(18, (panel_width - 34) / len(categories) / 5)
        handles = _grouped_bars(ax, series, lambda v: f"{v:g}", bar_px=bar_px)
        if not index:
            _legend(fig, handles)
        ax.set_xticks(range(len(categories)))
        wrap = 13 if len(runs) > 1 else 18
        ax.set_xticklabels(
            [
                textwrap.fill(run["category_names"][c], wrap, break_long_words=False)
                for c in categories
            ]
        )
        ax.tick_params(axis="x", labelsize=7.5 if len(runs) > 1 else 8)
        if len(runs) > 1:
            ax.set_title(run["run_id"], loc="left", fontsize=9.5, color=INK, pad=10)
    total = sum(runs[0]["category_distribution"]["generated"].values())
    _titles(
        fig,
        "Items per category against the benchmark's even split",
        f"The benchmark holds 20% of its items in each category: {total * 0.2:g} of {total} "
        "generated here." + ("" if len(runs) > 1 else f" Run {runs[0]['run_id']}."),
    )
    return _save(fig, path)


def before_after_chart(comparison: dict, path: Path) -> Path | None:
    """Chart 5: baseline against corrected on each dimension, for the judge and the human."""
    baseline, corrected = comparison["baseline"], comparison["corrected"]
    panels = [
        (title, labeler)
        for title, labeler in (("LLM judge", "judge"), ("Human reviewer", "human"))
        if baseline[labeler]
    ]
    if not panels:
        return None
    panel_width = 890 / len(panels)
    fig = _figure(1000, 540)
    labels = [*DIMENSION_LABELS, OVERALL_LABEL]
    if len(panels) > 1:
        labels = [*[f"D{i}" for i in range(1, 7)], "Overall"]
    both = False
    for index, (title, labeler) in enumerate(panels):
        ax = _axes(fig, 84 + index * panel_width, 150, panel_width - 34, 300)
        _rate_axis(ax, len(labels))
        if index:
            ax.set_yticklabels([])
        else:
            ax.set_ylabel("Items that pass", fontsize=8.5, color=MUTED, labelpad=8)
        series = [("Baseline prompt", BLUE, _dimension_values(baseline[labeler], True))]
        if corrected and corrected[labeler]:
            series.append(("Corrected prompt", ORANGE, _dimension_values(corrected[labeler], True)))
            both = True
        bar_px = min(22, (panel_width - 34) / len(labels) * 0.36)
        handles = _grouped_bars(ax, series, _percent, bar_px=bar_px)
        if not index and len(series) > 1:
            _legend(fig, handles)
        ax.set_xticks(range(len(labels)))
        ax.set_xticklabels(labels)
        counts = [
            str(side[labeler]["n"]) for side in (baseline, corrected) if side and side[labeler]
        ]
        ax.set_title(
            f"{title}, {' and '.join(counts)} items", loc="left", fontsize=9.5, color=INK, pad=10
        )
    _titles(
        fig,
        "Pass rate before and after the prompt correction"
        if both
        else "Pass rate with the baseline prompt",
        f"Share of items that pass each dimension, and all six. {'Runs' if both else 'Run'}: "
        + " and ".join(side["run_id"] for side in (baseline, corrected) if side)
        + f". Judge prompt: {comparison['judge']}.",
    )
    return _save(fig, path)


def draw_charts(result: dict, out_dir: Path) -> dict[str, list[str]]:
    """Draw every chart the data allows. Returns the files written and the charts skipped."""
    comparison = result["comparison"]
    metrics = result["metrics"]
    baseline = metrics[comparison["baseline"]["run_id"]]
    judge = comparison["judge"]
    drawn = {
        "pass_rate_by_dimension.png": lambda p: pass_rate_chart(comparison, p),
        "segment_heatmap.png": lambda p: segment_heatmap(metrics, judge, p) if judge else None,
        "human_llm_agreement.png": lambda p: agreement_chart(baseline, p),
        "category_distribution.png": lambda p: category_chart(metrics, p),
        "before_after_by_dimension.png": lambda p: before_after_chart(comparison, p),
    }
    written, skipped = [], []
    for name, draw in drawn.items():
        (written if draw(out_dir / name) else skipped).append(name)
    return {"written": written, "skipped": skipped}

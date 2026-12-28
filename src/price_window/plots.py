"""Plot the experiment summaries without rerunning the simulations."""

import csv

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.backends.backend_pdf import PdfPages
from matplotlib.ticker import PercentFormatter

from price_window.experiments import OUTPUT, RATIOS, RATES, STRATEGIES

COLORS = ("#174778", "#C04924", "#008271")
ASSETS = ("BTC", "ETH")
YEARS = range(2018, 2027)
PERIOD = "January 2018 to 28 December 2026, 14:00 UTC"


def select(rows, asset, strategy, ratio, rate, external=False):
    window, cost = (0, rate) if external else (rate, 0)
    return {
        row["period"]: row for row in rows
        if row["asset"] == asset and row["strategy"] == strategy
        and float(row["reserve_to_capital"]) == ratio
        and int(row["window_pct"]) == window and int(row["external_pct"]) == cost
    }


def wealth(rows):
    fig, axes = plt.subplots(2, 2, figsize=(11, 7.5), sharex=True, sharey=True)
    fig.suptitle("Trading costs compound over repeated trades", fontsize=17, weight="bold")
    for col, asset in enumerate(ASSETS):
        for idx, fee_type in enumerate(("Protocol window", "External fee")):
            ax = axes[idx, col]
            for name, color in zip(STRATEGIES, COLORS):
                values = []
                for rate in RATES:
                    row = select(rows, asset, name, 100, rate, idx == 1)["full"]
                    values.append(float(row["end_value"]))
                ax.plot(RATES, values, color=color, marker="o", linewidth=2, label=name + ("\u03c3" if name != "Naive" else ""))
            ax.set_title(f"{asset}  /  {fee_type}", loc="left", weight="bold")
            ax.set_yscale("log")
            ax.set_xticks(RATES, [f"{rate}%" for rate in RATES])
            ax.grid(axis="y", alpha=0.25)
    fig.supylabel("Final wealth in backing coins (log scale)", x=0.02)
    fig.supxlabel("Fee per transaction", y=0.105)
    fig.legend(*axes[0, 0].get_legend_handles_labels(), loc="lower center", ncol=3, frameon=False)
    fig.text(0.5, 0.062, f"{PERIOD}  |  Continuous run, 100:1 initial reserves, one coin of capital", ha="center")
    fig.tight_layout(rect=(0.04, 0.13, 1, 0.93))
    return fig


def failures(rows):
    fig, axes = plt.subplots(2, 3, figsize=(12, 7), sharex=True, sharey=True)
    fig.suptitle("Failed redemptions by starting reserve and fee", fontsize=16, weight="bold")
    max_count = max(
        sum(int(row["failed"]) for row in select(rows, asset, name, ratio, rate).values()
            if row["period"] != "full")
        for asset in ASSETS for name in STRATEGIES for ratio in RATIOS for rate in RATES
    )
    for i, asset in enumerate(ASSETS):
        for j, name in enumerate(STRATEGIES):
            ax = axes[i, j]
            for rate, color in zip(RATES, ("#174778", "#C04924", "#008271", "#855896")):
                counts = []
                for ratio in RATIOS:
                    runs = select(rows, asset, name, ratio, rate)
                    counts.append(sum(int(runs[str(year)]["failed"]) for year in YEARS))
                ax.plot(range(len(RATIOS)), counts, color=color, marker="o", markersize=5,
                        linestyle=("-", "--", ":", "-.")[rate], label=f"{rate}%")
            ax.set_title(f"{asset}  /  {name}" + ("\u03c3" if name != "Naive" else ""), loc="left")
            ax.set_xticks(range(len(RATIOS)), [f"{ratio:g}" for ratio in RATIOS])
            ax.set_yticks(range(max_count + 1), [f"{n}/9" for n in range(max_count + 1)])
            ax.set_ylim(-0.25, max_count + 0.4)
            ax.grid(axis="y", alpha=0.25)
    fig.supylabel("Annual runs with a failed redemption", x=0.02)
    fig.supxlabel("Starting reserve per coin of trader capital", y=0.14)
    fig.legend(*axes[0, 0].get_legend_handles_labels(), title="Protocol fee per transaction",
               loc="lower center", ncol=4, frameon=False)
    fig.text(0.5, 0.10, "Each year starts with one coin. Runs stop at the first shortfall. "
             "Nine starts from 2018 to 2026, with the last year ending on 28 December.", ha="center")
    fig.tight_layout(rect=(0.05, 0.17, 1, 0.93))
    return fig


def reserve_needed(rows):
    fig, axes = plt.subplots(1, 2, figsize=(11, 5.4), sharey=True)
    fig.suptitle("How much reserve did each trader need?", fontsize=17, weight="bold")
    for asset, ax in zip(ASSETS, axes):
        for i, (name, color) in enumerate(zip(STRATEGIES, COLORS)):
            values = [100 - float(select(rows, asset, name, 100, rate)["full"]["min_reserve"])
                      for rate in RATES]
            positions = [r + (i - 1) * 0.26 for r in RATES]
            ax.bar(positions, values, width=0.25, color=color, label=name + ("\u03c3" if i else ""))
            for x, value in zip(positions, values):
                label = f"{value:.2f}" if value else "0"
                ax.text(x, value + 0.07, label, fontsize=9, ha="center", color=color)
        ax.set_title(asset, loc="left", weight="bold")
        ax.set_xticks(RATES, [f"{r}%" for r in RATES])
        ax.set_ylim(0, 6.5)
        ax.set_xlabel("Protocol fee per transaction")
        ax.grid(axis="y", alpha=0.25)
        ax.set_axisbelow(True)
    axes[0].set_ylabel("Minimum initial reserve in backing coins")
    fig.legend(*axes[0].get_legend_handles_labels(), loc="lower center", ncol=3, frameon=False)
    fig.text(0.5, 0.10, "One coin of trader capital. A value of 3.83 means a 3:1 reserve would fail and a 4:1 reserve would cover all requests.", ha="center")
    fig.text(0.5, 0.065, f"{PERIOD}  |  Continuous run, no external costs. Zero means deposits covered every payout.", ha="center")
    fig.tight_layout(rect=(0, 0.14, 1, 0.92))
    return fig


def lookback_returns(rows):
    from price_window.lookbacks import LOOKBACKS

    fig, axes = plt.subplots(2, 2, figsize=(11, 7.5), sharex=True)
    fig.suptitle("Bollinger lookback versus holding one coin", fontsize=17, weight="bold")
    for j, asset in enumerate(ASSETS):
        for i, rate in enumerate((0, 1)):
            ax = axes[i, j]
            subset = [r for r in rows if r["asset"] == asset and r["period"] == "full"
                      and int(r["window_pct"]) == rate]
            for name, color in zip(("Bollinger 1", "Bollinger 2"), COLORS[1:]):
                values = [float(r["end_value"]) for r in subset if r["strategy"] == name]
                ax.plot(LOOKBACKS, values, color=color, marker="o", label=name + "\u03c3")
            naive = next(float(r["end_value"]) for r in subset if r["strategy"] == "Naive")
            ax.axhline(naive, color=COLORS[0], linestyle="--", label="Naive")
            ax.axhline(1, color="#444444", linestyle=":", label="Buy and hold")
            ax.set_title(f"{asset}  /  {rate}% protocol fee", loc="left", weight="bold")
            ax.set_xscale("log")
            ax.set_xticks(LOOKBACKS, [str(h) for h in LOOKBACKS])
            ax.minorticks_off()
            ax.set_yscale("log")
            ax.grid(axis="y", alpha=0.25)
    fig.supylabel("Final wealth in backing coins (log scale)", x=0.02)
    fig.supxlabel("Lookback in hours (log scale)", y=0.105)
    fig.legend(*axes[0, 0].get_legend_handles_labels(), loc="lower center", ncol=4, frameon=False)
    fig.text(0.5, 0.062, f"{PERIOD}  |  Continuous run, 100:1 initial reserves, one coin of capital", ha="center")
    fig.tight_layout(rect=(0.04, 0.13, 1, 0.93))
    return fig


def annual_returns(rows):
    fig, axes = plt.subplots(2, 1, figsize=(11, 7.5), sharex=True, sharey=True)
    fig.suptitle("Returns depend on the starting year", fontsize=17, weight="bold")
    for ax, asset in zip(axes, ASSETS):
        for i, (name, color) in enumerate(zip(STRATEGIES, COLORS)):
            runs = select(rows, asset, name, 100, 0)
            values = [float(runs[str(year)]["return_pct"]) for year in YEARS]
            ax.bar([year + (i - 1) * 0.25 for year in YEARS], values, width=0.24,
                   color=color, label=name + ("\u03c3" if name != "Naive" else ""))
        ax.set_title(asset, loc="left", weight="bold")
        ax.axhline(0, color="#222222", linewidth=0.8)
        ax.set_xticks(list(YEARS))
        ax.yaxis.set_major_formatter(PercentFormatter())
        ax.grid(axis="y", alpha=0.2)
        ax.set_axisbelow(True)
    fig.supylabel("Return in backing coins", x=0.02)
    fig.legend(*axes[0].get_legend_handles_labels(), loc="lower center", ncol=3, frameon=False)
    fig.text(0.5, 0.065, "No fees  |  100:1 initial reserves  |  Annual resets  |  "
             "Open positions valued at the redemption quote  |  2026 through 28 December", ha="center")
    fig.tight_layout(rect=(0.05, 0.1, 1, 0.93))
    return fig


def main():
    with (OUTPUT / "summary.csv").open(encoding="utf-8") as file:
        rows = list(csv.DictReader(file))
    with (OUTPUT / "lookbacks.csv").open(encoding="utf-8") as file:
        lookbacks = list(csv.DictReader(file))
    with PdfPages(OUTPUT / "comparison.pdf") as pdf:
        for plot in (reserve_needed, failures, annual_returns, wealth, lookback_returns):
            fig = plot(lookbacks if plot is lookback_returns else rows)
            fig.savefig(OUTPUT / f"{plot.__name__}.png", dpi=180)
            pdf.savefig(fig)
            plt.close(fig)


if __name__ == "__main__":
    main()

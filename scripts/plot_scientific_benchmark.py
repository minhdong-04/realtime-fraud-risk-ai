"""Render publication-quality ablation and PR-curve figures from benchmark_results.json."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

ROOT_DIR = Path(__file__).resolve().parent.parent
REPORT_PATH = ROOT_DIR / "backend" / "ml" / "artifacts" / "benchmark_results.json"
ASSETS_DIR = ROOT_DIR / "assets"

LABEL_OFFSETS: dict[str, tuple[str, tuple[int, int], str]] = {
    "Logistic Regression": ("LogReg", (8, -3), "#64748B"),
    "XGBoost + Platt": ("XGBoost + Platt\n(0.44ms, 0.1341)", (4, 14), "#2563EB"),
    "XGBoost (Raw)": ("XGB (Raw)", (-18, -20), "#F59E0B"),
    "LightGBM": ("LightGBM", (9, -4), "#10B981"),
    "HistGradientBoosting": ("HistGB", (-22, -18), "#8B5CF6"),
    "Hybrid (XGB+Platt+IF)": ("Hybrid (XGB+IF)", (-22, 12), "#EF4444"),
    "Random Forest": ("Random Forest\n(31.5ms)", (-54, -26), "#0EA5E9"),
    "IEEE Offline Rich (71 feat)": ("Offline Rich 71-feat\n(1.50ms, 0.4398)", (10, -6), "#0F766E"),
}


def render_figures(report: dict[str, Any]) -> None:
    """Export publication-ready ablation/latency figure (and PR curve when curve points exist)."""
    ASSETS_DIR.mkdir(parents=True, exist_ok=True)
    baselines: list[dict[str, Any]] = report["baselines_ieee_16_causal"]
    ablations: dict[str, Any] = report["ablations"]
    rich = ablations["ieee_offline_rich_71_features"]
    fraud_rate = float(report["ieee_cis_split"]["test_fraud_rate"])
    plt.rcParams.update({"font.size": 10, "axes.edgecolor": "#CBD5E1", "axes.grid": True, "grid.alpha": 0.25})

    if any(r.get("pr_curve") for r in baselines):
        fig, ax = plt.subplots(figsize=(8.4, 5.2), dpi=160)
        palette = ["#64748B", "#0EA5E9", "#8B5CF6", "#10B981", "#F59E0B", "#2563EB", "#EF4444"]
        for row, col in zip(baselines, palette):
            if curve := row.get("pr_curve"):
                ax.plot(curve["recall"], curve["precision"], lw=2.0, color=col, label=f"{row['model']} (PR-AUC={row['pr_auc']:.4f})")
        if rich.get("pr_curve"):
            ax.plot(rich["pr_curve"]["recall"], rich["pr_curve"]["precision"], lw=1.9, ls="--", color="#0F172A", label=f"Offline Rich 71-feat Ref (PR-AUC={rich['pr_auc']:.4f})")
        ax.axhline(fraud_rate, color="#94A3B8", ls=":", lw=1.3, label=f"Random Baseline ({fraud_rate:.4f})")
        ax.set(title="IEEE-CIS Temporal Split: Precision-Recall Curves (16 Causal Online Features)", xlabel="Recall", ylabel="Precision", xlim=(0, 1), ylim=(0, 1.02))
        ax.legend(loc="upper right", fontsize=8.3, frameon=True, facecolor="white", framealpha=0.94)
        fig.tight_layout()
        fig.savefig(ASSETS_DIR / "benchmark-pr-curves.png", facecolor="white")
        plt.close(fig)

    xgb_16 = next(r for r in baselines if r["model"] == "XGBoost + Platt")
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12.2, 4.9), dpi=160)
    labels = ["IEEE\n8-Feat", "IEEE\n16-Feat\n(Online)", "IEEE\nRandom\n(Leaky)", "IEEE\n71-Feat\n(Offline)", "PaySim\nCausal\n(8-Feat)", "PaySim\nPost-Bal\n(Leaky)"]
    vals = [
        ablations["ieee_8_core_features"]["pr_auc"], xgb_16["pr_auc"], ablations["ieee_random_split_leaky"]["pr_auc"],
        rich["pr_auc"], ablations["paysim_pre_txn_causal"]["pr_auc"], ablations["paysim_post_balance_leaky"]["pr_auc"],
    ]
    colors = ["#64748B", "#2563EB", "#DC2626", "#0F766E", "#16A34A", "#DC2626"]
    bars = ax1.bar(labels, vals, color=colors, width=0.56)
    for b, v in zip(bars, vals):
        ax1.text(b.get_x() + b.get_width() / 2, v + 0.02, f"{v:.3f}", ha="center", va="bottom", fontsize=8.6, fontweight="bold")
    ax1.set(title="A. Leakage & Feature Ablation (PR-AUC)", ylabel="PR-AUC", ylim=(0, 1.14))

    lat_rows = [r for r in [*baselines, rich] if r["latency_p95_ms"] > 0]
    for r in lat_rows:
        tag, offset, col = LABEL_OFFSETS.get(r["model"], (r["model"], (6, 4), "#2563EB"))
        ax2.scatter(r["latency_p95_ms"], r["pr_auc"], s=82, color=col, edgecolors="white", linewidths=0.8, zorder=4)
        ax2.annotate(tag, (r["latency_p95_ms"], r["pr_auc"]), textcoords="offset points", xytext=offset, fontsize=8.0, color="#0F172A")
    ax2.set_xscale("log")
    ax2.set(title="B. Single-Txn Latency p95 (log ms) vs PR-AUC", xlabel="Single-Transaction Inference Latency p95 (ms, log scale)", ylabel="PR-AUC", xlim=(0.25, 65), ylim=(0.04, 0.51))
    fig.tight_layout()
    fig.savefig(ASSETS_DIR / "benchmark-ablation.png", facecolor="white")
    plt.close(fig)
    print(f"Updated -> {ASSETS_DIR / 'benchmark-ablation.png'}")


def main() -> None:
    """Load benchmark_results.json and render clean PNG figures."""
    with open(REPORT_PATH, encoding="utf-8") as f:
        render_figures(json.load(f))


if __name__ == "__main__":
    main()

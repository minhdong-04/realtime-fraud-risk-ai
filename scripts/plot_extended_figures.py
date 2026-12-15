"""Generate extended Q1 figures (Fig 5: Imbalance/CS calibration collapse; Fig 6: BAF fairness & IBM AML graph)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import matplotlib.pyplot as plt
import numpy as np

ROOT_DIR = Path(__file__).resolve().parent.parent
ARTIFACTS_DIR = ROOT_DIR / "backend" / "ml" / "artifacts"
OUT_DIR = ROOT_DIR / "paper" / "figures"

C_BLUE = "#0072B2"
C_VERMILION = "#D55E00"
C_TEAL = "#009E73"
C_AMBER = "#E69F00"
C_PURPLE = "#CC79A7"
C_SLATE = "#4A5568"


def _apply_style() -> None:
    plt.rcParams.update({
        "font.family": "DejaVu Sans",
        "font.size": 9.2,
        "axes.titlesize": 10.2,
        "axes.titleweight": "bold",
        "axes.labelsize": 9.2,
        "axes.edgecolor": "#CBD5E1",
        "axes.linewidth": 0.9,
        "axes.grid": True,
        "grid.color": "#E2E8F0",
        "grid.linestyle": "--",
        "grid.linewidth": 0.6,
        "xtick.color": "#334155",
        "ytick.color": "#334155",
        "legend.frameon": True,
        "legend.facecolor": "#FFFFFF",
        "legend.edgecolor": "#CBD5E1",
        "legend.fontsize": 8.2,
        "figure.facecolor": "#FFFFFF",
        "savefig.facecolor": "#FFFFFF",
        "pdf.fonttype": 42,
        "ps.fonttype": 42,
    })


def _save(fig: plt.Figure, stem: str) -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    fig.savefig(OUT_DIR / f"{stem}.png", dpi=300, bbox_inches="tight")
    fig.savefig(OUT_DIR / f"{stem}.pdf", bbox_inches="tight")
    plt.close(fig)


def plot_fig5_imbalance_calibration(ci_data: dict[str, Any], j_data: dict[str, Any]) -> None:
    """Fig 5: Predict-then-Optimize vs. Cost-Sensitive Training & Resampling (ECE explosion & $10 savings)."""
    reg = {r["regime"]: r for r in ci_data["regimes"]}
    raw_xgb = next(r for r in j_data["calibration_ablation"] if "Uncalibrated" in r["method"])
    hyb = next(r for r in j_data["calibration_ablation"] if "Hybrid" in r["method"])

    groups = [
        ("XGB\n(Unwtd)", raw_xgb["ece"], reg["XGBoost + Platt (Champion)"]["ece"],
         raw_xgb["bahnsen_c10"]["savings_pct"],
         reg["XGBoost + Platt (Champion)"]["bahnsen_c10_bayes"]["savings_pct"]),
        ("scale_pos\n_weight", reg["XGBoost (scale_pos_weight, Raw)"]["ece"], reg["XGBoost (scale_pos_weight + Platt)"]["ece"],
         reg["XGBoost (scale_pos_weight, Raw)"]["bahnsen_c10_bayes"]["savings_pct"],
         reg["XGBoost (scale_pos_weight + Platt)"]["bahnsen_c10_bayes"]["savings_pct"]),
        ("Under-\nsamp 1:4", reg["XGBoost + Undersampling 1:4 (Raw)"]["ece"], reg["XGBoost + Undersampling 1:4 + Platt"]["ece"],
         reg["XGBoost + Undersampling 1:4 (Raw)"]["bahnsen_c10_bayes"]["savings_pct"],
         reg["XGBoost + Undersampling 1:4 + Platt"]["bahnsen_c10_bayes"]["savings_pct"]),
        ("SMOTE\n(k=5)", reg["XGBoost + SMOTE (Raw)"]["ece"], reg["XGBoost + SMOTE + Platt"]["ece"],
         reg["XGBoost + SMOTE (Raw)"]["bahnsen_c10_bayes"]["savings_pct"],
         reg["XGBoost + SMOTE + Platt"]["bahnsen_c10_bayes"]["savings_pct"]),
        ("CS-XGB\n(Amt-Wtd)", reg["CS-XGBoost (Amount-Weighted, Raw)"]["ece"], reg["CS-XGBoost (Amount-Weighted + Platt)"]["ece"],
         reg["CS-XGBoost (Amount-Weighted, Raw)"]["bahnsen_c10_bayes"]["savings_pct"],
         reg["CS-XGBoost (Amount-Weighted + Platt)"]["bahnsen_c10_bayes"]["savings_pct"]),
        ("Hybrid\n(XGB+IF)", hyb["ece"], reg["XGBoost + Platt (Champion)"]["ece"],
         hyb["bahnsen_c10"]["savings_pct"], reg["XGBoost + Platt (Champion)"]["bahnsen_c10_bayes"]["savings_pct"]),
    ]

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12.2, 4.4))
    x = np.arange(len(groups))
    w = 0.37
    labels = [g[0] for g in groups]

    raw_ece = [g[1] for g in groups]
    cal_ece = [g[2] for g in groups]
    b1 = ax1.bar(x - w / 2, raw_ece, width=w, color=C_VERMILION, edgecolor="#1E293B", lw=0.7, label="Raw / Blended Output", zorder=3)
    b2 = ax1.bar(x + w / 2, cal_ece, width=w, color=C_BLUE, edgecolor="#1E293B", lw=0.7, label="After Platt / Decoupled Gate", zorder=3)
    ax1.set_yscale("log")
    ax1.set_ylim(0.0008, 1.35)
    for idx, (bar, v) in enumerate(zip(b1, raw_ece)):
        fmt = f"{v:.4f}" if idx == 0 else f"{v:.3f}"
        ax1.text(bar.get_x() + bar.get_width() / 2 - (0.04 if idx == 0 else 0.0), v * 1.18, fmt,
                 ha="center", va="bottom", fontsize=6.7, fontweight="bold", color=C_VERMILION)
    for idx, (bar, v) in enumerate(zip(b2, cal_ece)):
        ax1.text(bar.get_x() + bar.get_width() / 2 + (0.06 if idx == 0 else 0.0), v * 1.18, f"{v:.4f}",
                 ha="center", va="bottom", fontsize=6.7, color=C_BLUE)
    ax1.set_xticks(x)
    ax1.set_xticklabels(labels, fontsize=8.0)
    ax1.set_ylabel("Expected Calibration Error — ECE (log scale, ↓ better)")
    ax1.set_title("(a) Calibration Destruction (55×–159× ECE) & Platt Rescue")
    ax1.legend(loc="upper right")

    raw_sav = [g[3] for g in groups]
    cal_sav = [g[4] for g in groups]
    b3 = ax2.bar(x - w / 2, raw_sav, width=w, color=C_VERMILION, edgecolor="#1E293B", lw=0.7, label="Raw / Blended (Bayes @$10)", zorder=3)
    b4 = ax2.bar(x + w / 2, cal_sav, width=w, color=C_TEAL, edgecolor="#1E293B", lw=0.7, label="Platt / Decoupled (Bayes @$10)", zorder=3)
    ax2.axhline(0.0, color="#0F172A", lw=1.0)
    for idx, (bar, v) in enumerate(zip(b3, raw_sav)):
        va = "bottom" if v >= 0 else "top"
        dy = 2.0 if v >= 0 else -2.5
        ax2.text(bar.get_x() + bar.get_width() / 2 - (0.05 if idx == 0 else 0.0), v + dy, f"{v:.1f}%",
                 ha="center", va=va, fontsize=6.9, fontweight="bold", color=C_VERMILION)
    for idx, (bar, v) in enumerate(zip(b4, cal_sav)):
        ax2.text(bar.get_x() + bar.get_width() / 2 + (0.05 if idx == 0 else 0.0), v + 2.0, f"{v:.1f}%",
                 ha="center", va="bottom", fontsize=6.9, fontweight="bold", color="#0F5132")
    ax2.set_xticks(x)
    ax2.set_xticklabels(labels, fontsize=8.0)
    ax2.set_ylabel("Bahnsen Financial Cost Savings at $C_a = \\$10$ (%)")
    ax2.set_ylim(-62, 60)
    ax2.set_title("(b) Realized Financial Loss vs. Predict-then-Optimize Recovery")
    ax2.legend(loc="lower right")

    fig.tight_layout(w_pad=2.2)
    _save(fig, "fig5_imbalance_and_cost_calibration")


def plot_fig6_baf_and_aml(ext: dict[str, Any]) -> None:
    """Fig 6: (a) Feedzai BAF 1M Demographic Fairness Mitigation, (b) IBM AML 5.08M Real Entity-Graph Uplift."""
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11.8, 4.4))

    baf = ext["baf_neurips_2022"]
    bm = {r["model"]: r for r in baf["models"]}
    mit = baf["group_calibrated_fairness_xgb_platt"]
    fair_items = [
        ("LogReg", bm["Logistic Regression"]["fairness_5pct_fpr"]),
        ("MLP", bm["MLP (Neural Net)"]["fairness_5pct_fpr"]),
        ("CatBoost", bm["CatBoost"]["fairness_5pct_fpr"]),
        ("LightGBM", bm["LightGBM"]["fairness_5pct_fpr"]),
        ("XGB+Platt\n(Global)", bm["XGBoost + Platt"]["fairness_5pct_fpr"]),
        ("XGB+Platt\n(Group-Cal)", mit),
    ]
    x = np.arange(len(fair_items))
    w = 0.27
    fpr_old = [f[1]["fpr_age_ge50_pct"] for f in fair_items]
    fpr_yng = [f[1]["fpr_age_lt50_pct"] for f in fair_items]
    pe_pct = [f[1]["predictive_equality_ratio"] * 100.0 for f in fair_items]

    ax1.bar(x - w, fpr_old, width=w, color=C_VERMILION, edgecolor="#1E293B", lw=0.6, label="FPR Age ≥ 50 (%)", zorder=3)
    ax1.bar(x, fpr_yng, width=w, color=C_BLUE, edgecolor="#1E293B", lw=0.6, label="FPR Age < 50 (%)", zorder=3)
    ax1.set_xticks(x)
    ax1.set_xticklabels([f[0] for f in fair_items], fontsize=7.9)
    ax1.set_ylabel("Realized False Positive Rate (%)")
    ax1.set_ylim(0, 18.5)

    ax1_r = ax1.twinx()
    ax1_r.plot(x + w * 0.4, pe_pct, "-D", color=C_TEAL, lw=2.0, markersize=5.5, label="Predictive Equality Ratio (%)")
    for xi, v in zip(x + w * 0.4, pe_pct):
        ax1_r.text(xi, v + 3.5, f"{v:.1f}%", ha="center", va="bottom", fontsize=7.4, fontweight="bold", color=C_TEAL)
    ax1_r.set_ylabel("Predictive Equality Ratio (FPR min/max, %)", color=C_TEAL)
    ax1_r.set_ylim(0, 115)
    ax1_r.grid(False)
    h1, l1 = ax1.get_legend_handles_labels()
    h2, l2 = ax1_r.get_legend_handles_labels()
    ax1.legend(h1 + h2, l1 + l2, loc="upper left", fontsize=7.6)
    ax1.set_title("(a) Feedzai BAF (1M): Demographic Fairness Audit & Mitigation")

    aml = ext["ibm_aml_hi_small"]
    tab_row, grp_row = aml["ablations"][0], aml["ablations"][1]
    bx = np.arange(len(tab_row["alert_budgets_usd"]))
    b_lbls = [f"{r['budget_pct']}%" for r in tab_row["alert_budgets_usd"]]
    ax2.plot(bx, [r["recall_pct"] for r in grp_row["alert_budgets_usd"]], "-o", color=C_BLUE, lw=2.3, markersize=6,
             label=f"18 Tab + Real Entity-Graph (PR-AUC={grp_row['pr_auc']:.4f})")
    ax2.plot(bx, [r["recall_pct"] for r in tab_row["alert_budgets_usd"]], "--s", color=C_AMBER, lw=2.0, markersize=5.5,
             label=f"14 Causal Tabular Only (PR-AUC={tab_row['pr_auc']:.4f})")
    ax2.plot(bx, [r["precision_pct"] for r in grp_row["alert_budgets_usd"]], ":^", color=C_TEAL, lw=1.9, markersize=5.5,
             label="18 Entity-Graph Precision@k%")
    ax2.plot(bx, [r["precision_pct"] for r in tab_row["alert_budgets_usd"]], ":v", color=C_SLATE, lw=1.6, markersize=5.0,
             label="14 Tabular Precision@k%")
    ax2.annotate(
        "+84.2% PR-AUC (p = 0.002)\nRecall@1%: 79.6% vs. 67.4%\nPrecision@0.1%: 71.8% vs. 45.9%",
        xy=(2.0, 79.61), xytext=(1.55, 34.0),
        arrowprops={"arrowstyle": "->", "color": C_BLUE, "lw": 1.2},
        fontsize=7.8, fontweight="bold", color=C_BLUE,
        bbox={"boxstyle": "round,pad=0.28", "fc": "#EFF6FF", "ec": C_BLUE, "lw": 0.8},
    )
    ax2.set_xticks(bx)
    ax2.set_xticklabels(b_lbls)
    ax2.set_xlabel("HITL Investigation Budget (% of USD Transfers Reviewed)")
    ax2.set_ylabel("Illicit Laundering Recall / Precision (%)")
    ax2.set_ylim(0, 122)
    ax2.set_title("(b) IBM AML (5.08M): Real Counterparty Entity-Graph Lift")
    ax2.legend(loc="upper left", ncol=2, fontsize=7.1, columnspacing=0.9)

    fig.tight_layout(w_pad=2.4)
    _save(fig, "fig6_baf_fairness_and_aml_graph")


def main() -> None:
    """Render Fig 5 and Fig 6 (300 DPI PNG + vector PDF) from verified experiment JSON artifacts."""
    _apply_style()
    ci_data = json.loads((ARTIFACTS_DIR / "cost_imbalance_ablation.json").read_text(encoding="utf-8"))
    j_data = json.loads((ARTIFACTS_DIR / "journal_experiments.json").read_text(encoding="utf-8"))
    ext = json.loads((ARTIFACTS_DIR / "extended_journal_experiments.json").read_text(encoding="utf-8"))
    plot_fig5_imbalance_calibration(ci_data, j_data)
    plot_fig6_baf_and_aml(ext)
    print(f"[DONE] Fig 5 and Fig 6 saved -> {OUT_DIR}")


if __name__ == "__main__":
    main()

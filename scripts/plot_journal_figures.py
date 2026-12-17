"""Generate 4 publication-grade 300 DPI PNG + vector PDF figures for the Elsevier ESWA/DSS manuscript."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import matplotlib.pyplot as plt
import numpy as np

ROOT_DIR = Path(__file__).resolve().parent.parent
ARTIFACTS_DIR = ROOT_DIR / "backend" / "ml" / "artifacts"
OUT_DIR = ROOT_DIR / "paper" / "figures"

# Colorblind-safe Okabe-Ito academic palette
C_BLUE = "#0072B2"
C_VERMILION = "#D55E00"
C_TEAL = "#009E73"
C_PURPLE = "#CC79A7"
C_AMBER = "#E69F00"
C_SLATE = "#4A5568"
C_SKY = "#56B4E9"


def _apply_academic_style() -> None:
    plt.rcParams.update({
        "font.family": "DejaVu Sans",
        "font.size": 9.5,
        "axes.titlesize": 10.5,
        "axes.titleweight": "bold",
        "axes.labelsize": 9.5,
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
        "legend.fontsize": 8.5,
        "figure.facecolor": "#FFFFFF",
        "savefig.facecolor": "#FFFFFF",
    })


def _save_fig(fig: plt.Figure, stem: str) -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    fig.savefig(OUT_DIR / f"{stem}.png", dpi=300, bbox_inches="tight")
    fig.savefig(OUT_DIR / f"{stem}.pdf", bbox_inches="tight")
    plt.close(fig)


def plot_fig1_ablation_and_pareto(data: dict[str, Any]) -> None:
    """Figure 1: (a) Granular feature-group ablation with 95% CI, (b) 9-model PR-AUC vs Latency Pareto."""
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11.5, 4.4))

    abls = [r for r in data["feature_and_rich_ablations"] if r["num_features"] <= 20]
    label_map = {
        "8 Core Features": "8 Core\nOnly",
        "16 Causal Tabular": "16 Causal\nTabular",
        "18 Tabular + Device-Graph": "18 Tab +\nDevice-Graph",
        "18 Tabular + Merchant-Graph": "18 Tab +\nMerch-Graph",
        "20 Full Causal (Tab + Graph)": "20 Full\n(Tab+Graph)",
    }
    color_map = {
        "8 Core Features": C_SLATE,
        "16 Causal Tabular": C_SKY,
        "18 Tabular + Device-Graph": C_TEAL,
        "18 Tabular + Merchant-Graph": C_AMBER,
        "20 Full Causal (Tab + Graph)": C_BLUE,
    }
    labels = [label_map[r["model"]] for r in abls]
    vals = [r["pr_auc"] for r in abls]
    lo = [r["pr_auc"] - r["pr_auc_ci95"][0] for r in abls]
    hi = [r["pr_auc_ci95"][1] - r["pr_auc"] for r in abls]
    colors = [color_map[r["model"]] for r in abls]

    x = np.arange(len(labels))
    bars = ax1.bar(x, vals, width=0.56, color=colors, edgecolor="#1E293B", linewidth=0.7, zorder=3)
    ax1.errorbar(x, vals, yerr=[lo, hi], fmt="none", ecolor="#0F172A", elinewidth=1.2, capsize=4, zorder=4)
    for bar, r in zip(bars, abls):
        ax1.text(
            bar.get_x() + bar.get_width() / 2, r["pr_auc_ci95"][1] + 0.0025,
            f"{r['pr_auc']:.4f}", ha="center", va="bottom", fontsize=8.3, fontweight="bold",
        )
    ax1.annotate(
        "+16.5% (p=0.001)", xy=(2, abls[2]["pr_auc_ci95"][1] + 0.011), xytext=(2.0, 0.193),
        arrowprops={"arrowstyle": "->", "color": C_TEAL, "lw": 1.1},
        fontsize=8.0, fontweight="bold", color=C_TEAL, ha="center",
    )
    ax1.annotate(
        "+14.6% (p=0.001)", xy=(4, abls[4]["pr_auc_ci95"][1] + 0.011), xytext=(3.75, 0.193),
        arrowprops={"arrowstyle": "->", "color": C_BLUE, "lw": 1.1},
        fontsize=8.0, fontweight="bold", color=C_BLUE, ha="center",
    )
    ax1.set_xticks(x)
    ax1.set_xticklabels(labels, fontsize=8.2)
    ax1.set_ylabel("PR-AUC (IEEE-CIS Chronological Test)")
    ax1.set_ylim(0.08, 0.212)
    ax1.set_title("(a) Online Causal Feature & Entity-Graph Ablation")

    models = data["baselines_9_models"]
    offsets = {
        "XGBoost + Platt": (-2, 13), "XGBoost (Raw)": (-2, -15), "CatBoost": (4, -15),
        "LightGBM": (8, 8), "Random Forest": (-10, 9), "HistGradientBoosting": (0, -16),
        "Hybrid (XGB+Platt+IF)": (-12, -13), "MLP (Neural Net)": (8, 3), "Logistic Regression": (8, 3),
    }
    aligns = {
        "XGBoost + Platt": "left", "XGBoost (Raw)": "left", "CatBoost": "left",
        "LightGBM": "left", "Random Forest": "right", "HistGradientBoosting": "center",
        "Hybrid (XGB+Platt+IF)": "right", "MLP (Neural Net)": "left", "Logistic Regression": "left",
    }
    for r in models:
        is_champ = r["model"] == "XGBoost + Platt"
        is_hyb = "Hybrid" in r["model"]
        color = C_BLUE if is_champ else (C_VERMILION if is_hyb else C_SLATE)
        marker = "*" if is_champ else ("X" if is_hyb else "o")
        size = 175 if is_champ else (85 if is_hyb else 60)
        ax2.scatter(r["latency_p95_ms"], r["pr_auc"], s=size, color=color, marker=marker, edgecolor="#0F172A", linewidth=0.7, zorder=4)
        dx, dy = offsets.get(r["model"], (6, 4))
        short_lbl = (
            r["model"]
            .replace("XGBoost (Raw)", "XGB (Raw)")
            .replace(" (Neural Net)", "")
            .replace(" (XGB+Platt+IF)", " (XGB+IF)")
            .replace("HistGradientBoosting", "HistGB")
        )
        ax2.annotate(
            short_lbl, (r["latency_p95_ms"], r["pr_auc"]), xytext=(dx, dy), textcoords="offset points",
            fontsize=8.0, fontweight="bold" if is_champ else "normal", color=color, ha=aligns.get(r["model"], "left"),
        )
    ax2.set_xscale("log")
    ax2.set_xlim(0.22, 32.0)
    ax2.set_ylim(0.068, 0.175)
    ax2.set_xlabel("Single-Transaction Inference Latency p95 (ms, log scale)")
    ax2.set_ylabel("PR-AUC (20 Causal Features)")
    ax2.set_title("(b) Accuracy–Latency Pareto Frontier (9 Models)")

    fig.tight_layout(w_pad=2.2)
    _save_fig(fig, "fig1_ablation_and_pareto")


def plot_fig2_financial_and_budget(data: dict[str, Any]) -> None:
    """Figure 2: (a) Bahnsen financial savings vs C_a & friction, (b) HITL Alert-Budget VDR & Recall curves."""
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11.5, 4.4))

    sens0 = [r for r in data["financial_sensitivity_ieee"] if r["friction_rate"] == 0.0]
    sens2 = [r for r in data["financial_sensitivity_ieee"] if r["friction_rate"] == 0.02]
    cas = [r["c_admin"] for r in sens0]

    ax1.plot(cas, [r["bayes_calibrated"]["savings_pct"] for r in sens0], "-o", color=C_BLUE, lw=2.2, label="Bayes Calibrated ($\\gamma=0$)")
    ax1.plot(cas, [r["global_threshold"]["savings_pct"] for r in sens0], "--s", color=C_AMBER, lw=1.9, label="Global Optimal $\\tau^*$ ($\\gamma=0$)")
    ax1.plot(cas, [r["bayes_calibrated"]["savings_pct"] for r in sens2], "-^", color=C_TEAL, lw=2.0, label="Bayes Calibrated ($\\gamma=0.02$)")
    ax1.plot(cas, [r["global_threshold"]["savings_pct"] for r in sens2], ":d", color=C_PURPLE, lw=1.8, label="Global Optimal $\\tau^*$ ($\\gamma=0.02$)")
    ax1.plot(cas, [r["naive_050"]["savings_pct"] for r in sens0], "-x", color=C_VERMILION, lw=1.6, label="Naive Threshold ($\\tau=0.50$)")
    ax1.set_xticks(cas)
    ax1.set_xticklabels([f"${int(c)}" for c in cas])
    ax1.set_xlabel("Investigation Administrative Cost $C_a$ (USD / alert)")
    ax1.set_ylabel("Bahnsen Financial Cost Savings (%)")
    ax1.set_ylim(-2, 92)
    ax1.set_title("(a) Instance-Dependent Cost Savings Sensitivity")
    ax1.legend(loc="upper right")

    by_name = {r["model"]: r["alert_budgets"] for r in data["baselines_9_models"]}
    bx = np.arange(5)
    for name, color, ls in [
        ("XGBoost + Platt", C_BLUE, "-o"), ("CatBoost", C_TEAL, "--s"),
        ("MLP (Neural Net)", C_AMBER, "-.^"), ("Logistic Regression", C_SLATE, ":d"),
    ]:
        pts = by_name[name]
        ax2.plot(bx, [p["vdr_pct"] for p in pts], ls, color=color, lw=2.0, label=f"{name} (VDR%)")
    xgb_pts = by_name["XGBoost + Platt"]
    ax2.plot(bx, [p["recall_pct"] for p in xgb_pts], "--", color=C_PURPLE, lw=1.7, label="XGBoost + Platt (Recall%)")
    ax2.set_xticks(bx)
    ax2.set_xticklabels(["0.5%", "1.0%", "2.0%", "5.0%", "10.0%"])
    ax2.set_xlabel("HITL Analyst Review Capacity (% of Transactions Flagged)")
    ax2.set_ylabel("Fraud Value / Count Captured (%)")
    ax2.set_ylim(0, 48)
    ax2.set_title("(b) Alert-Budget Operating Curves (VDR & Recall)")
    ax2.legend(loc="upper left")

    fig.tight_layout(w_pad=2.2)
    _save_fig(fig, "fig2_financial_cost_sensitivity")


def plot_fig3_calibration_reliability(data: dict[str, Any]) -> None:
    """Figure 3: (a) Reliability diagram across calibration regimes, (b) Financial collapse of Hybrid blend."""
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11.5, 4.4))

    cals = data["calibration_ablation"]
    ax1.plot([0, 0.35], [0, 0.35], "--", color="#94A3B8", lw=1.2, label="Perfect Calibration")
    styles = [
        ("Platt Scaling (Logit)", C_BLUE, "-o"),
        ("Uncalibrated (XGB Raw)", C_TEAL, "--s"),
        ("Isotonic Regression", C_AMBER, "-.^"),
        ("Hybrid Blend (0.7 XGB + 0.3 IF)", C_VERMILION, "-X"),
    ]
    cal_map = {r["method"]: r for r in cals}
    for key, color, style in styles:
        row = cal_map[key]
        xs = [b["mean_pred"] for b in row["reliability_bins"]]
        ys = [b["mean_true"] for b in row["reliability_bins"]]
        short = key.replace(" (0.7 XGB + 0.3 IF)", " (XGB+IF)")
        ax1.plot(xs, ys, style, color=color, lw=1.9, markersize=5, label=f"{short} (ECE={row['ece']:.4f})")
    ax1.set_xlim(0.0, 0.34)
    ax1.set_ylim(0.0, 0.34)
    ax1.set_xlabel("Mean Predicted Fraud Probability")
    ax1.set_ylabel("Observed Empirical Fraud Rate")
    ax1.set_title("(a) Quantile Reliability Diagram (IEEE-CIS Test)")
    ax1.legend(loc="upper left", fontsize=8.0)

    short_names = ["XGB\nRaw", "Platt\nScaling", "Isotonic\nReg.", "Temp.\nScaling", "Hybrid\n(XGB+IF)"]
    sav5 = [r["bahnsen_c5"]["savings_pct"] for r in cals]
    sav10 = [r["bahnsen_c10"]["savings_pct"] for r in cals]
    x = np.arange(len(short_names))
    w = 0.36
    b1 = ax2.bar(x - w / 2, sav5, width=w, color=C_BLUE, edgecolor="#1E293B", linewidth=0.7, label="$C_a = \\$5$", zorder=3)
    b2 = ax2.bar(x + w / 2, sav10, width=w, color=C_VERMILION, edgecolor="#1E293B", linewidth=0.7, label="$C_a = \\$10$", zorder=3)
    ax2.axhline(0.0, color="#0F172A", lw=1.0)
    for bar, v in list(zip(b1, sav5)) + list(zip(b2, sav10)):
        va = "bottom" if v >= 0 else "top"
        dy = 1.5 if v >= 0 else -1.8
        ax2.text(bar.get_x() + bar.get_width() / 2, v + dy, f"{v:.1f}%", ha="center", va=va, fontsize=7.8, fontweight="bold")
    ax2.set_xticks(x)
    ax2.set_xticklabels(short_names, fontsize=8.5)
    ax2.set_ylabel("Bayes-Optimal Bahnsen Savings (%)")
    ax2.set_ylim(-16, 68)
    ax2.set_title("(b) Calibration Impact on Realized Dollar Savings")
    ax2.legend(loc="lower left")

    fig.tight_layout(w_pad=2.2)
    _save_fig(fig, "fig3_calibration_reliability")


def plot_fig4_concept_drift(drift: dict[str, Any]) -> None:
    """Figure 4: 6-month chronological IEEE-CIS concept drift (Static vs Page-Hinkley Adaptive Refit)."""
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11.5, 4.2))
    static = drift["static_champion_months"]
    adapt = drift["adaptive_refit_months"]
    months = [f"Month {r['month']}" for r in static]
    x = np.arange(len(months))

    ax1.plot(x, [r["pr_auc"] for r in static], "--o", color=C_VERMILION, lw=2.2, markersize=6, label="Static Champion (Trained M1–M3)")
    ax1.plot(x, [r["pr_auc"] for r in adapt], "-s", color=C_BLUE, lw=2.3, markersize=6, label="PH-Triggered / Monthly Refit")
    for xi, rs, ra in zip(x, static, adapt):
        ax1.text(xi, rs["pr_auc"] - 0.0022, f"{rs['pr_auc']:.4f}", ha="center", va="top", fontsize=8.2, color=C_VERMILION)
        ax1.text(xi, ra["pr_auc"] + 0.0018, f"{ra['pr_auc']:.4f}", ha="center", va="bottom", fontsize=8.2, fontweight="bold", color=C_BLUE)
    ax1.annotate("PH alarms (M4 & M5)\ntrigger M5 & M6 refits", xy=(0, 0.1702), xytext=(0.45, 0.1740), arrowprops={"arrowstyle": "->", "color": C_TEAL, "lw": 1.2}, fontsize=7.9, fontweight="bold", color=C_TEAL)
    ax1.set_xticks(x)
    ax1.set_xticklabels(months)
    ax1.set_ylabel("Monthly PR-AUC")
    ax1.set_ylim(0.146, 0.179)
    ax1.set_title("(a) Chronological PR-AUC Decay & Adaptive Recovery")
    ax1.legend(loc="lower left")

    w = 0.32
    s_ece = [r["ece"] * 1000 for r in static]
    a_ece = [r["ece"] * 1000 for r in adapt]
    psi = [r["score_psi_vs_m3"] for r in static]
    ax2.bar(x - w / 2, s_ece, width=w, color=C_VERMILION, alpha=0.85, edgecolor="#1E293B", linewidth=0.7, label="Static ECE ($\\times 10^{-3}$)", zorder=3)
    ax2.bar(x + w / 2, a_ece, width=w, color=C_BLUE, alpha=0.90, edgecolor="#1E293B", linewidth=0.7, label="Adaptive ECE ($\\times 10^{-3}$)", zorder=3)
    ax2.set_xticks(x)
    ax2.set_xticklabels(months)
    ax2.set_ylabel("Expected Calibration Error ($\\times 10^{-3}$)")
    ax2.set_ylim(0, 7.2)

    ax2_r = ax2.twinx()
    ax2_r.plot(x, psi, ":^", color=C_TEAL, lw=2.0, markersize=6, label="Unlabeled Score PSI (threshold=0.20)")
    ax2_r.set_ylabel("Unlabeled Score PSI", color=C_TEAL)
    ax2_r.set_ylim(0, 0.025)
    ax2_r.grid(False)
    ax2.set_title("(b) Calibration Drift (-52.1% in M6) vs Silent PSI")
    h1, l1 = ax2.get_legend_handles_labels()
    h2, l2 = ax2_r.get_legend_handles_labels()
    ax2.legend(h1 + h2, l1 + l2, loc="upper left", fontsize=8.0)

    fig.tight_layout(w_pad=2.2)
    _save_fig(fig, "fig4_concept_drift_timeline")


def main() -> None:
    """Load JSON benchmark artifacts and emit all 4 manuscript figures (300 DPI PNG + vector PDF)."""
    _apply_academic_style()
    jdata = json.loads((ARTIFACTS_DIR / "journal_experiments.json").read_text(encoding="utf-8"))
    ddata = json.loads((ARTIFACTS_DIR / "drift_evaluation.json").read_text(encoding="utf-8"))
    plot_fig1_ablation_and_pareto(jdata)
    plot_fig2_financial_and_budget(jdata)
    plot_fig3_calibration_reliability(jdata)
    plot_fig4_concept_drift(ddata)
    print(f"[DONE] 4 journal figures (PNG + PDF) saved -> {OUT_DIR}")


if __name__ == "__main__":
    main()

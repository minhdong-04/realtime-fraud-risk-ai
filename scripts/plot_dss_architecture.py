"""Generate publication-grade vector architecture diagram (Fig 0) for the DSS manuscript."""

from __future__ import annotations

from pathlib import Path

import matplotlib.patches as mpatches
import matplotlib.pyplot as plt

ROOT_DIR = Path(__file__).resolve().parent.parent
OUT_DIR = ROOT_DIR / "paper" / "figures"

plt.rcParams.update({
    "font.family": "sans-serif",
    "font.sans-serif": ["DejaVu Sans", "Arial", "Helvetica"],
    "font.size": 8.2,
    "pdf.fonttype": 42,
    "ps.fonttype": 42,
})


def _box(
    ax: plt.Axes, x: float, y: float, w: float, h: float, title: str, body: str,
    fc: str, ec: str, title_color: str = "#111827", lw: float = 1.3,
) -> None:
    patch = mpatches.FancyBboxPatch(
        (x, y), w, h, boxstyle="round,pad=0.008,rounding_size=0.015",
        facecolor=fc, edgecolor=ec, linewidth=lw, zorder=3,
    )
    ax.add_patch(patch)
    ax.text(
        x + w / 2, y + h - 0.026, title, ha="center", va="top",
        fontsize=8.4, fontweight="bold", color=title_color, zorder=4,
    )
    ax.text(
        x + w / 2, y + h - 0.064, body, ha="center", va="top",
        fontsize=7.1, color="#1F2937", linespacing=1.32, zorder=4,
    )


def _arrow(
    ax: plt.Axes, x1: float, y1: float, x2: float, y2: float,
    color: str = "#374151", ls: str = "-", rad: float = 0.0, label: str = "",
    lx: float | None = None, ly: float | None = None,
) -> None:
    ax.annotate(
        "", xy=(x2, y2), xytext=(x1, y1),
        arrowprops=dict(
            arrowstyle="-|>,head_length=0.55,head_width=0.28",
            color=color, lw=1.3, linestyle=ls,
            connectionstyle=f"arc3,rad={rad}",
        ),
        zorder=5,
    )
    if label:
        tx = (x1 + x2) / 2 if lx is None else lx
        ty = (y1 + y2) / 2 if ly is None else ly
        ax.text(
            tx, ty, label, ha="center", va="center", fontsize=6.9, fontweight="bold",
            color=color, bbox=dict(boxstyle="round,pad=0.14", fc="white", ec="none", alpha=0.95),
            zorder=6,
        )


def build_architecture_figure() -> None:
    """Draw SentinelRisk AI end-to-end causal scoring, Bayes decisioning, and drift-recovery diagram."""
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    fig, ax = plt.subplots(figsize=(12.2, 5.5))
    ax.set_xlim(0.0, 1.0)
    ax.set_ylim(0.0, 1.0)
    ax.axis("off")

    # Background swimlanes with generous middle corridor (0.375..0.465) for cross-lane arrows
    top_lane = mpatches.FancyBboxPatch(
        (0.010, 0.480), 0.980, 0.490, boxstyle="round,pad=0.006,rounding_size=0.014",
        facecolor="#F8FAFC", edgecolor="#CBD5E1", linewidth=1.0, zorder=1,
    )
    bot_lane = mpatches.FancyBboxPatch(
        (0.010, 0.025), 0.980, 0.345, boxstyle="round,pad=0.006,rounding_size=0.014",
        facecolor="#FFFBEB", edgecolor="#FDE68A", linewidth=1.0, zorder=1,
    )
    ax.add_patch(top_lane)
    ax.add_patch(bot_lane)

    ax.text(0.022, 0.945, "ONLINE REAL-TIME AUTHORIZATION & DECISIONING PATH  (4 Uvicorn Workers, nthread=1, 138.8 TPS, 0.0% Errors)",
            fontsize=8.2, fontweight="bold", color="#1E3A8A", zorder=2)
    ax.text(0.185, 0.345, "CLOSED-LOOP GOVERNANCE, LEAKAGE AUDITING & SILENT-DRIFT RECOVERY  (Offline / Async)",
            fontsize=8.2, fontweight="bold", color="#92400E", zorder=2)

    # Top Lane Boxes (wider gaps = 0.052 between boxes so arrow labels sit cleanly outside borders)
    _box(
        ax, 0.022, 0.525, 0.165, 0.375,
        "1. Payment Stream",
        "FastAPI / Kafka Ingest\nPre-auth fields only:\n$(t_i, A_i, u_i, d_i, m_i)$\nJWT + Rate Limiter\nIdempotent Outbox",
        fc="#EFF6FF", ec="#2563EB", title_color="#1E3A8A",
    )
    _box(
        ax, 0.235, 0.525, 0.215, 0.375,
        "2. O(1) Causal Feature Store",
        "Strictly $\\mathcal{H}_{<t_i}$ (post-extract update)\n• 16 Account Windows (5m/1h/24h/30d)\n• 4 Causal Entity-Graph (Eqs. 2–5):\n  Device shared-acct 24h & vel 1h\n  Merchant / Counterparty fan-in 1h\nIndexed PostgreSQL 15 + Redis LRU",
        fc="#ECFEFF", ec="#0891B2", title_color="#155E75",
    )
    _box(
        ax, 0.505, 0.525, 0.218, 0.375,
        "3. Calibrated Risk Engine",
        "Primary ($\\alpha=1.0$, 0.33 ms p95):\nXGBoost + Platt Scaling (Eq. 6)\n\nDecoupled Zero-Day Gate ($\\beta=0.0$):\nIsolation Forest ($a_{\\mathrm{IF}} \\geq 0.85$)\nNo blend (avoids 55$\\times$ ECE spike)\n+ Deterministic Dynamic Rules",
        fc="#EEF2FF", ec="#4F46E5", title_color="#312E81",
    )
    _box(
        ax, 0.775, 0.525, 0.203, 0.375,
        "4. Bayes Cost & Cond. XAI",
        "Friction-Aware Bayes Rule (Eq. 8):\n$\\hat{p}_i > (C_a + \\gamma A_i) / ((1+\\gamma)A_i)$\n\n• LOW: Approve (skip TreeSHAP)\n• MED/HIGH: Conditional TreeSHAP\n  Top-10 + Bipartite Entity-Link UI\n  → Keyset HITL Review Queue",
        fc="#F0FDF4", ec="#16A34A", title_color="#14532D",
    )

    # Bottom Lane Boxes (wider gaps = 0.055 between boxes)
    _box(
        ax, 0.022, 0.055, 0.270, 0.255,
        "5. LeakageGuard & CI Parity",
        "sentinelrisk audit CLI (exit 2 on fail)\n• Chronological split invariant (Eq. 1)\n• Ban post-auth balance/outcome cols\n• Flag proxy leakage $|r| \\geq 0.85$\n• Offline–online parity ($\\mathrm{rtol}=10^{-5}$)",
        fc="#FFFFFF", ec="#D97706", title_color="#92400E",
    )
    _box(
        ax, 0.348, 0.055, 0.295, 0.255,
        "6. Dual Drift Monitor (PSI + PH)",
        "• Unlabeled Score PSI (covariate shift)\n• Supervised Page-Hinkley (Eq. 10) on\n  Brier errors $e_t = (y_t - \\hat{p}_t)^2$\n• Catches silent drift when PSI $< 0.008$\n• Triggers rolling refit + Platt recalib.",
        fc="#FFFFFF", ec="#DC2626", title_color="#991B1B",
    )
    _box(
        ax, 0.698, 0.055, 0.280, 0.255,
        "7. HITL Console & Shadow MLOps",
        "Analyst Dispositions (Next.js 16.5):\nCONFIRMED_FRAUD / LEGITIMATE / INFO\n• Audited ground-truth labels → DB\n• Shadow challenger eval (BR-08)\n• Atomic promote/rollback + Platt JSON",
        fc="#FFFFFF", ec="#7C3AED", title_color="#5B21B6",
    )

    # Top horizontal arrows (cleanly centered inside 0.052 gaps)
    _arrow(ax, 0.195, 0.712, 0.227, 0.712, color="#1D4ED8")
    _arrow(ax, 0.458, 0.712, 0.497, 0.712, color="#0E7490", label="$\\mathbf{x}_i \\in \\mathbb{R}^{20}$", lx=0.478, ly=0.758)
    _arrow(ax, 0.731, 0.712, 0.767, 0.712, color="#4338CA", label="$\\hat{p}_i, a_{\\mathrm{IF}}$", lx=0.749, ly=0.758)

    # Bottom horizontal arrows (cleanly centered inside 0.055 gaps)
    _arrow(ax, 0.690, 0.182, 0.651, 0.182, color="#7C3AED", label="$y_t$", lx=0.671, ly=0.224)
    _arrow(ax, 0.340, 0.182, 0.300, 0.182, color="#DC2626", label="Refit", lx=0.320, ly=0.224)

    # Cross-lane arrows routed strictly inside the clean middle corridor (y = 0.425)
    _arrow(ax, 0.876, 0.517, 0.876, 0.318, color="#15803D", label="Flagged Cases", lx=0.930, ly=0.425)
    # Stepped/elbow dashed path from Box 5 top-left -> corridor -> Box 3 bottom (zero overlap with banner!)
    ax.plot([0.110, 0.110, 0.614], [0.318, 0.425, 0.425], color="#B45309", lw=1.35, ls="--", zorder=5)
    _arrow(ax, 0.614, 0.425, 0.614, 0.517, color="#B45309", ls="--")
    ax.text(
        0.362, 0.425, "Audited Model + Platt $(a, b)$ Promotion",
        ha="center", va="center", fontsize=7.2, fontweight="bold", color="#92400E",
        bbox=dict(boxstyle="round,pad=0.22", fc="#FFFFFF", ec="#F59E0B", lw=0.8), zorder=6,
    )

    fig.tight_layout(pad=0.15)
    for ext in ("pdf", "png"):
        fig.savefig(OUT_DIR / f"fig0_architecture.{ext}", dpi=300, bbox_inches="tight")
    plt.close(fig)
    print(f"[DONE] Saved {OUT_DIR / 'fig0_architecture.pdf'} and .png")


if __name__ == "__main__":
    build_architecture_figure()

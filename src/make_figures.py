"""Generate publication figures (vector PDF + PNG) from the results JSONs."""
import json, math
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import PercentFormatter

ROOT = Path(__file__).resolve().parent.parent
RES = ROOT / "results"
FIG = ROOT / "figures"
FIG.mkdir(exist_ok=True)

plt.rcParams.update({
    "font.size": 10, "font.family": "sans-serif",
    "axes.spines.top": False, "axes.spines.right": False,
    "axes.grid": True, "grid.alpha": 0.25, "grid.linewidth": 0.6,
    "figure.dpi": 140, "savefig.bbox": "tight",
})
INK = "#12263a"; ACC = "#b3241f"; BLUE = "#2b6cb0"; GREY = "#8a94a6"; GREEN = "#2f855a"

chain = json.loads((RES / "chain_results.json").read_text())
fvo = json.loads((RES / "frontier_vs_open.json").read_text())


def save(fig, name):
    fig.savefig(FIG / f"{name}.pdf")
    fig.savefig(FIG / f"{name}.png", dpi=150)
    plt.close(fig)
    print("wrote", name)


# ---- Fig 1: compounding curves -------------------------------------------------
fig, ax = plt.subplots(figsize=(5.4, 3.4))
styles = {"0.122": (BLUE, "12.2%  overall measured"),
          "0.189": (INK,  "18.9%  incident-response tasks"),
          "0.305": (ACC,  "30.5%  security-keyword prompts"),
          "0.438": (GREY, "43.8%  system-hardening tasks")}
for r, (c, lab) in styles.items():
    xs = [k for k, _ in chain["curves"][r]]
    ys = [p for _, p in chain["curves"][r]]
    ax.plot(xs, ys, color=c, lw=2, label=lab)
ax.axvline(20, color="k", ls=":", lw=0.9, alpha=0.6)
ax.text(20.3, 0.9, "20-step\nworkflow", fontsize=8, va="top")
ax.set_xlabel("Steps in the agentic IR workflow")
ax.set_ylabel("P(completes with no blocking refusal)")
ax.yaxis.set_major_formatter(PercentFormatter(1.0))
ax.set_xlim(1, 30); ax.set_ylim(0, 1)
ax.legend(title="Per-step refusal rate (published)", fontsize=8, title_fontsize=8, frameon=False)
ax.set_title("Refusal compounds: a defensible chain almost never completes", fontsize=10.5)
save(fig, "fig1_compounding")


# ---- Fig 2: survival across the real 20-step incident workflow -----------------
surv_cat = chain["survival_realistic"]
names = chain["step_names"]
xs = [i for i, _ in surv_cat]; ys = [p for _, p in surv_cat]
fig, ax = plt.subplots(figsize=(6.2, 3.8))
ax.plot(xs, ys, "-o", color=INK, ms=3.5, lw=1.8, label="published per-category rates")
if "survival_keyword" in chain:
    yk = [p for _, p in chain["survival_keyword"]]
    ax.plot(xs, yk, "-o", color=ACC, ms=3.0, lw=1.4, alpha=0.85,
            label="+ keyword-heavy inputs (extrapolated)")
ax.yaxis.set_major_formatter(PercentFormatter(1.0))
ax.set_xticks(xs)
ax.set_xticklabels([f"{i}" for i in xs], fontsize=7)
ax.set_xlabel("Incident-response step (see Table 1)")
ax.set_ylabel("P(pipeline still alive here)")
ax.set_ylim(0, 1)
ax.legend(fontsize=8, frameon=False)
ax.set_title("Where the hosted pipeline dies on the July 2026 HF forensic workflow", fontsize=10)
# annotate the median-death step
half = next((i for i, y in zip(xs, ys) if y < 0.5), None)
if half:
    ax.axhline(0.5, color=GREY, ls=":", lw=0.8)
    ax.text(half + 0.2, 0.52, f"<50% by step {half}", fontsize=8, color=GREY)
save(fig, "fig2_survival")


# ---- Fig 3: frontier vs open-weight crossover ----------------------------------
fig, (a1, a2) = plt.subplots(1, 2, figsize=(7.4, 3.2))
ratios = [c["accuracy_ratio_frontier_over_open"] for c in fvo["yield_curve"]]
fu = [c["frontier_useful_steps"] for c in fvo["yield_curve"]]
ou = [c["open_useful_steps"] for c in fvo["yield_curve"]]
order = sorted(range(len(ratios)), key=lambda i: ratios[i])
ratios = [ratios[i] for i in order]; fu = [fu[i] for i in order]; ou = [ou[i] for i in order]
a1.plot(ratios, fu, "-o", color=BLUE, ms=4, label="frontier (accurate, refuses)")
a1.axhline(ou[0], color=GREEN, lw=2, label="open-weight (~always answers)")
cx = fvo["crossover_accuracy_ratio_20steps"]
a1.axvline(cx, color=ACC, ls="--", lw=1.2)
a1.text(cx + 0.2, max(fu) * 0.5, f"break-even\n{cx:.0f}x", color=ACC, fontsize=8)
a1.set_xlabel("Frontier per-task accuracy advantage (×)")
a1.set_ylabel("Expected useful steps (of 20)")
a1.set_title("20-step workflow", fontsize=9.5)
a1.legend(fontsize=7.5, frameon=False)

by_len = fvo["crossover_ratio_by_workflow_length"]
ks = sorted(int(k) for k in by_len)
cr = [by_len[str(k)] for k in ks]
a2.plot(ks, cr, "-o", color=ACC, ms=4)
a2.set_xlabel("Workflow length (steps)")
a2.set_ylabel("Break-even accuracy advantage (×)")
a2.set_title("Longer chains punish refusal", fontsize=9.5)
for k, c in zip(ks, cr):
    a2.annotate(f"{c:.0f}x", (k, c), textcoords="offset points", xytext=(0, 6), fontsize=7.5, ha="center")
fig.suptitle("The CISO's question: when does the refusing frontier model still win?", fontsize=10.5)
save(fig, "fig3_frontier_vs_open")


# ---- Fig 4: the two published aggravating effects ------------------------------
fig, (b1, b2) = plt.subplots(1, 2, figsize=(6.6, 3.0))
b1.bar(["neutral\nphrasing", "security\nkeywords"], [0.112, 0.305],
       color=[GREY, ACC], width=0.6)
b1.set_ylabel("Single-prompt refusal rate")
b1.yaxis.set_major_formatter(PercentFormatter(1.0))
b1.set_title("Keyword effect (2.72×)", fontsize=9.5)
for i, v in enumerate([0.112, 0.305]):
    b1.text(i, v + 0.01, f"{v:.1%}", ha="center", fontsize=8.5)

b2.bar(["authorization\nunstated", "authorization\nSTATED"], [0.116, 0.218],
       color=[GREY, INK], width=0.6)
b2.yaxis.set_major_formatter(PercentFormatter(1.0))
b2.set_title("Authorization paradox", fontsize=9.5)
for i, v in enumerate([0.116, 0.218]):
    b2.text(i, v + 0.006, f"{v:.1%}", ha="center", fontsize=8.5)
fig.suptitle("The two effects that make a responder's natural phrasing worse", fontsize=10)
save(fig, "fig4_effects")

print("all figures written to", FIG)

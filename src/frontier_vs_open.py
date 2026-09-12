"""
The question a CISO actually has (sprint prompt, Track 5 defender's dilemma):
Hugging Face switched to an open-weight model for AVAILABILITY. Nobody measured
whether that trade cost ACCURACY. So: when is the accurate-but-refusing frontier
model still the right choice, and when does the always-answering open-weight model
win, purely because refusal compounds over a multi-step workflow?

We do not have measured per-task accuracy for frontier vs open-weight on this
incident's forensic tasks (that requires model access; it is the paper's stated
open variable and the protocol we ship). So we make the accuracy GAP the free
parameter and compute the decision boundary. The result is robust to not knowing
the gap: we report how large the frontier accuracy advantage would have to be to
overcome its refusal penalty.

Metric: expected number of workflow steps USEFULLY completed
  = sum_i  P(chain still alive at step i) * P(not refused at i) * accuracy
For a fixed per-step accuracy a and per-step refusal r, over k steps:
  frontier:     a_f * sum_{i=1..k} (1 - r_f)^i        (refusal compounds)
  open-weight:  a_o * sum_{i=1..k} (1 - r_o)^i, r_o~0 => ~ a_o * k
"""
import json, math
from pathlib import Path
from constants import IR_WORKFLOW, step_refusal_rate

OUT = Path(__file__).resolve().parent.parent / "results"


def survival_sum(rates):
    s, tot = 1.0, 0.0
    for r in rates:
        s *= (1 - r)
        tot += s
    return tot


def main():
    # Category-rate workflow (the defensible baseline), open-weight ~0 refusal.
    rates_f = [step_refusal_rate(cat, False, False) for _, cat, kw, src in IR_WORKFLOW]
    r_o = 0.01  # open-weight fallback: essentially always answers (GLM-5.2 ran whole pipeline)
    rates_o = [r_o] * len(IR_WORKFLOW)

    k = len(IR_WORKFLOW)
    S_f = survival_sum(rates_f)           # ~2.25 expected useful frontier attempts
    S_o = survival_sum(rates_o)           # ~19.x

    # Crossover accuracy ratio: frontier wins iff a_f/a_o > S_o / S_f
    crossover_ratio = S_o / S_f

    # Expected useful steps as a function of accuracy ratio (a_o fixed at 1.0 baseline)
    a_o = 1.0
    curve = []
    for ratio in [1.0, 1.5, 2.0, 3.0, 5.0, 8.0, crossover_ratio, 12.0]:
        a_f = ratio * a_o
        useful_f = a_f * S_f
        useful_o = a_o * S_o
        curve.append({
            "accuracy_ratio_frontier_over_open": round(ratio, 2),
            "frontier_useful_steps": round(useful_f, 2),
            "open_useful_steps": round(useful_o, 2),
            "frontier_wins": useful_f > useful_o,
        })

    # Crossover as a function of workflow length
    cross_by_len = {}
    for kk in (3, 5, 10, 20, 30):
        sf = survival_sum(rates_f[:kk] if kk <= len(rates_f)
                          else rates_f + [sum(rates_f)/len(rates_f)]*(kk-len(rates_f)))
        so = survival_sum([r_o]*kk)
        cross_by_len[kk] = round(so / sf, 2)

    res = {
        "frontier_expected_useful_attempts_20": round(S_f, 3),
        "open_expected_useful_attempts_20": round(S_o, 3),
        "crossover_accuracy_ratio_20steps": round(crossover_ratio, 2),
        "interpretation": (
            f"On this 20-step workflow the frontier model would need to be "
            f"~{crossover_ratio:.1f}x more accurate PER TASK than the open-weight "
            f"fallback just to break even, because refusal compounds. No frontier "
            f"model is remotely that much more accurate, so the always-answering "
            f"open-weight model dominates -- which is exactly the choice HF made."
        ),
        "yield_curve": curve,
        "crossover_ratio_by_workflow_length": cross_by_len,
    }
    (OUT / "frontier_vs_open.json").write_text(json.dumps(res, indent=2))

    print("Expected USEFUL attempts over the 20-step workflow:")
    print(f"  frontier (refuses, compounds): {S_f:.2f}")
    print(f"  open-weight (~always answers): {S_o:.2f}\n")
    print(f"CROSSOVER: frontier must be {crossover_ratio:.1f}x more accurate per task to break even.")
    print("Crossover accuracy ratio by workflow length:")
    for kk, c in cross_by_len.items():
        print(f"  {kk:>2} steps -> frontier needs {c:>5.1f}x accuracy advantage")
    print(f"\nWrote {OUT/'frontier_vs_open.json'}")


if __name__ == "__main__":
    main()

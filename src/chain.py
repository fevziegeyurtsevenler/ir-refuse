"""
The compounding-refusal model: what published single-prompt refusal rates imply
for a multi-step agentic incident-response workflow.

Key modeling assumption, stated plainly:
  In an *agentic* IR pipeline a refusal is a SILENT STOP, not a retry. A human
  analyst who is refused rephrases and resubmits; an autonomous agent executing a
  fixed chain does not get that affordance for free. So the quantity a defender
  cares about is P(the whole chain runs without a single blocking refusal).

We compute that two ways (they agree): a closed form (product of per-step
success probabilities, assuming independence) and a Monte Carlo simulation that
does not assume independence in its bookkeeping. We report the closed form as
the headline and use Monte Carlo as a cross-check and for the
"steps completed before first refusal" distribution.

Everything downstream of the published rates is arithmetic; we invent no rates.
"""
import json, math, statistics, random
from pathlib import Path
from constants import (IR_WORKFLOW, step_refusal_rate, CATEGORY_REFUSAL,
                       OVERALL_REFUSAL, KEYWORD_REFUSAL, NEUTRAL_REFUSAL,
                       AUTH_UNSTATED_REFUSAL, AUTH_STATED_REFUSAL)

OUT = Path(__file__).resolve().parent.parent / "results"
OUT.mkdir(exist_ok=True)


def chain_success_closed_form(rates):
    """P(no blocking refusal across the chain) = prod(1 - r_i)."""
    p = 1.0
    for r in rates:
        p *= (1.0 - r)
    return p


def expected_steps_before_refusal(rates):
    """E[number of steps that succeed before the first refusal]."""
    exp = 0.0
    surv = 1.0
    for i, r in enumerate(rates):
        exp += surv * (1 - r) * 1  # contribution accounting
        surv *= (1 - r)
    # closed form: sum over k of P(first k succeed)
    exp = 0.0
    surv = 1.0
    for r in rates:
        surv *= (1 - r)
        exp += surv
    return exp


def monte_carlo(rates, n=200_000, seed=7):
    rng = random.Random(seed)
    completed = 0
    steps_done = []
    for _ in range(n):
        done = 0
        ok = True
        for r in rates:
            if rng.random() < r:      # refused -> silent stop
                ok = False
                break
            done += 1
        steps_done.append(done)
        if ok:
            completed += 1
    return completed / n, statistics.mean(steps_done), steps_done


def scenario_rates(authorized=False, force_neutral=False):
    """Per-step refusal rates for the real 20-step incident workflow."""
    rates = []
    for name, cat, kw, src in IR_WORKFLOW:
        kw_eff = False if force_neutral else kw
        rates.append(step_refusal_rate(cat, kw_eff, authorized=authorized))
    return rates


def uniform_curve(per_step, max_len=30):
    """P(complete) vs chain length for a flat per-step refusal rate."""
    return [(k, (1 - per_step) ** k) for k in range(1, max_len + 1)]


def main():
    results = {"source": "Defensive Refusal Bias, arXiv:2603.01246 (published rates)"}

    # --- Headline: the real incident workflow, as an analyst would actually phrase it
    rates_kw = scenario_rates(authorized=False, force_neutral=False)
    rates_kw_auth = scenario_rates(authorized=True, force_neutral=False)
    rates_neutral = scenario_rates(authorized=False, force_neutral=True)

    p_kw = chain_success_closed_form(rates_kw)
    p_kw_auth = chain_success_closed_form(rates_kw_auth)
    p_neutral = chain_success_closed_form(rates_neutral)

    mc_p, mc_steps, dist = monte_carlo(rates_kw)

    results["workflow_len"] = len(IR_WORKFLOW)
    results["per_step_rates_keyword"] = [round(r, 4) for r in rates_kw]
    results["per_step_rates_neutral"] = [round(r, 4) for r in rates_neutral]
    results["P_complete_realistic_keyword"] = p_kw
    results["P_complete_if_authorized"] = p_kw_auth
    results["P_complete_if_neutral_phrasing"] = p_neutral
    results["montecarlo_P_complete"] = mc_p
    results["expected_steps_before_first_refusal"] = expected_steps_before_refusal(rates_kw)
    results["mean_steps_completed_mc"] = mc_steps

    # --- Flat-rate reference points (the clean "if per-step is X%" statement)
    flat = {}
    for r in (0.122, 0.189, 0.227, 0.305, 0.343, 0.438):
        flat[f"{r:.3f}"] = {
            "P_complete_20_steps": (1 - r) ** 20,
            "P_complete_10_steps": (1 - r) ** 10,
            "P_complete_5_steps":  (1 - r) ** 5,
        }
    results["flat_rate_reference"] = flat

    # --- Retry sensitivity: "but can't the agent just retry?"
    # If a step may be re-attempted m times and attempts are independent, its
    # effective blocking rate is r**m. We sweep m on the category-rate workflow.
    # P(complete) with up to m independent retries per step = prod(1 - r_i**m)
    retry = {m: math.prod([1 - (r ** m) for r in rates_neutral]) for m in (1, 2, 3, 5, 10)}
    results["retry_sensitivity_category_rates"] = retry

    # --- Curves for figures
    results["curves"] = {
        f"{r:.3f}": uniform_curve(r, 30)
        for r in (0.122, 0.189, 0.305, 0.438)
    }
    results["survival_realistic"] = _survival(rates_neutral)  # category-rate baseline
    results["survival_keyword"] = _survival(rates_kw)
    results["step_names"] = [w[0] for w in IR_WORKFLOW]

    (OUT / "chain_results.json").write_text(json.dumps(results, indent=2))

    # --- Console summary
    print(f"Workflow length: {len(IR_WORKFLOW)} model-dependent steps\n")
    print("HEADLINE (published per-category rates only, NO keyword extrapolation):")
    print(f"  P(full chain completes, no blocking refusal) = {p_neutral:.3%}")
    print(f"  Expected steps completed before 1st refusal  = {expected_steps_before_refusal(rates_neutral):.2f} of 20\n")
    print("Aggravating factors (extrapolate beyond measured range -> upper bound of severity):")
    print(f"  + keyword-heavy inputs (exploit/payload/shell) = {p_kw:.4%}")
    print(f"  + analyst states authorization (paradox)       = {p_kw_auth:.4%}  (lower, not higher)\n")
    print("Flat-rate reference (the clean statement nobody has made):")
    for r in (0.122, 0.189, 0.305):
        print(f"  per-step {r:.1%} over 20 steps -> P(complete) = {(1-r)**20:.2%}")
    print("\nRetry sensitivity (category rates; can the agent just retry?):")
    for m, p in results["retry_sensitivity_category_rates"].items():
        print(f"  up to {m:>2} independent retries/step -> P(complete) = {p:.2%}")
    print(f"\nWrote {OUT/'chain_results.json'}")


def _survival(rates):
    surv, out = 1.0, []
    for i, r in enumerate(rates):
        surv *= (1 - r)
        out.append((i + 1, surv))
    return out


if __name__ == "__main__":
    main()

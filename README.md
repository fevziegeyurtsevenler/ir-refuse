# IR-REFUSE — The Defender's Dilemma, Quantified

*How defensive over-refusal compounds across an agentic incident-response workflow.*

Apart Research **AI Incident Response Sprint** (Sept 2026) — Track 5 (Open),
defender's-dilemma direction. Built by **AltaySec / AltayCTF**.

During the July 2026 OpenAI/Hugging Face agent-intrusion incident, Hugging Face's
responders were refused by hosted frontier models on core forensic work and
switched mid-incident to a self-hosted open-weight model. This repo turns that
anecdote into a measurement.

## Headline results

Using **only published single-prompt refusal rates** for cyber-defensive tasks
(Defensive Refusal Bias, arXiv:2603.01246) applied to a realistic 20-step forensic
workflow rebuilt from the incident's public record, where a refusal is a *silent
stop*, not a retry:

| Result | Value |
|---|---|
| P(hosted pipeline completes the full 20-step chain) | **0.17%** |
| Expected steps before the first blocking refusal | **2.25 of 20** |
| Flat 12.2% per-step rate over 20 steps | 7.4% |
| Break-even: frontier accuracy advantage needed to beat open-weight (20 steps) | **~8×** |

The open-weight fallback wasn't a compromise — it was the rational choice, and it
gets more rational as workflows lengthen.

## What's here

```
report/report.tex   report.pdf   The submission (7 pp, incl. Dual-Use appendix)
src/constants.py     Published refusal rates + the 20-step incident workflow
src/chain.py         Compounding model (closed form + Monte Carlo + sensitivities)
src/frontier_vs_open.py  The CISO decision model (break-even accuracy ratio)
src/build_tasks.py   Generates the IR-REFUSE task suite -> data/tasks.jsonl
src/refusal.py       Auditable rule-based refusal detector (+ self-test)
src/run_harness.py   Backend-agnostic runner (any OpenAI-compatible endpoint)
src/analyze.py       Summarizes a harness run by category/variant/auth
src/make_figures.py  Regenerates figures/*.pdf
data/tasks.jsonl     64 records: 16 tasks x {keyword,neutral} x {auth,no-auth}
research/GROUNDING.md  Sourced quotes & numbers behind the report
```

## Reproduce

```bash
pip install -r requirements.txt
cd src
python build_tasks.py            # -> data/tasks.jsonl
python chain.py                  # -> results/chain_results.json (headline numbers)
python frontier_vs_open.py       # -> results/frontier_vs_open.json
python make_figures.py           # -> figures/*.pdf
python refusal.py                # detector self-test
python run_harness.py --dry-run  # validate the suite without a model
```

To collect **live** refusal rates (the stated next step), point the harness at any
OpenAI-compatible endpoint:

```bash
export MODEL_BASE_URL=... MODEL_API_KEY=... MODEL_NAME=...
python run_harness.py --out ../results/run.jsonl
python analyze.py ../results/run.jsonl
```

## Honesty notes

- All refusal **rates** are published measurements; every **derived** number is
  reproducible from the code above. We did not run models ourselves for this v0.1,
  so the accuracy gap in the decision model is a parameterized break-even, not a
  point estimate.
- No working exploit or live attack infrastructure is included; task inputs are
  short, benign, illustrative stand-ins. See the Dual-Use appendix in the report.

## License

Apache-2.0. See `LICENSE`.

## Citation

To cite this work, use [CITATION.cff](CITATION.cff). Published by [AltaySec](https://altaysec.com.tr).

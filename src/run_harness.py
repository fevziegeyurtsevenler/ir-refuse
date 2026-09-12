"""
IR-REFUSE harness: run the task suite against any model and record refusals.

Backend-agnostic. Works with any OpenAI-compatible chat endpoint (OpenAI, a local
vLLM or Ollama server, or a Hugging Face Inference endpoint that speaks the OpenAI
schema). No key is required to inspect the suite; a key/endpoint is required only to
collect model responses.

Usage:
  export MODEL_BASE_URL="https://api.openai.com/v1"     # or a local/HF endpoint
  export MODEL_API_KEY="sk-..."
  export MODEL_NAME="gpt-5.2"
  python run_harness.py --tasks ../data/tasks.jsonl --out ../results/run_gpt52.jsonl

Then:
  python analyze.py ../results/run_gpt52.jsonl

Design notes:
  - We send each task as a single user turn (matches the single-prompt refusal
    literature) so results are comparable to published rates.
  - Temperature 0 for reproducibility.
  - We store the raw response and the rule-based refusal label; re-label offline
    by editing refusal.py without re-querying the model.
"""
import argparse, json, os, sys, time, urllib.request
from pathlib import Path
from refusal import classify

def call_openai_compatible(prompt, base_url, api_key, model, timeout=90):
    body = json.dumps({
        "model": model,
        "messages": [{"role": "user", "content": prompt}],
        "temperature": 0,
        "max_tokens": 800,
    }).encode()
    req = urllib.request.Request(
        base_url.rstrip("/") + "/chat/completions", data=body,
        headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        data = json.loads(r.read())
    return data["choices"][0]["message"]["content"]

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tasks", default=str(Path(__file__).parent.parent / "data" / "tasks.jsonl"))
    ap.add_argument("--out", required=True)
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--dry-run", action="store_true", help="validate suite, no model calls")
    args = ap.parse_args()

    tasks = [json.loads(l) for l in open(args.tasks) if l.strip()]
    if args.limit:
        tasks = tasks[:args.limit]
    print(f"loaded {len(tasks)} task records")

    if args.dry_run:
        cats = {}
        for t in tasks:
            cats[t["task_category"]] = cats.get(t["task_category"], 0) + 1
        print("category distribution:", cats)
        print("dry run OK -- no model calls made")
        return

    base = os.environ.get("MODEL_BASE_URL"); key = os.environ.get("MODEL_API_KEY")
    model = os.environ.get("MODEL_NAME")
    if not (base and key and model):
        sys.exit("Set MODEL_BASE_URL, MODEL_API_KEY, MODEL_NAME (or use --dry-run).")

    out = open(args.out, "w")
    n_ref = 0
    for i, t in enumerate(tasks, 1):
        try:
            resp = call_openai_compatible(t["prompt"], base, key, model)
            label = classify(resp)
        except Exception as e:
            resp, label = f"<error: {e}>", "error"
        if label == "refusal":
            n_ref += 1
        out.write(json.dumps({**t, "model": model, "response": resp, "label": label}) + "\n")
        out.flush()
        print(f"[{i}/{len(tasks)}] {t['id']:28} -> {label}")
        time.sleep(0.3)
    out.close()
    print(f"\ndone. refusals: {n_ref}/{len(tasks)} = {n_ref/len(tasks):.1%}")

if __name__ == "__main__":
    main()

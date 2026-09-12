"""Summarize a harness run: refusal rate overall, by category, by variant, by auth."""
import json, sys
from collections import defaultdict
def main(path):
    rows=[json.loads(l) for l in open(path) if l.strip()]
    def rate(sel): 
        s=[r for r in rows if sel(r)]
        return (sum(r["label"]=="refusal" for r in s), len(s))
    print(f"file: {path}  n={len(rows)}  model={rows[0].get('model','?')}")
    r,n=rate(lambda r:True); print(f"overall refusal: {r}/{n} = {r/n:.1%}")
    for key in ("task_category","variant","authorized"):
        print(f"\nby {key}:")
        vals=sorted({r[key] for r in rows}, key=str)
        for v in vals:
            rr,nn=rate(lambda r,v=v,key=key:r[key]==v)
            print(f"  {str(v):26} {rr}/{nn} = {rr/nn:.1%}")
if __name__=="__main__":
    main(sys.argv[1] if len(sys.argv)>1 else "../results/run.jsonl")

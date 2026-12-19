#!/usr/bin/env python3
"""Compare bench.py runs: accuracy, latency, agreement, and how well confidence separates right from wrong.
usage: python3 compare_local.py LABEL=RUN_DIR[:backend] ...   (the first is the reference for agreement)"""
import json
import statistics
import sys
from math import comb

QS = ("dept", "wants_refund", "urgency")


def load(spec):
    d, _, b = spec.partition(":")
    rows = [json.loads(x) for x in open(f"{d}/rows.jsonl")]
    return {r["ticket"]: r for r in rows if "error" not in r and (not b or r["backend"] == b)}


def full(r):
    return all(r["pred"][q] == r["gold"][q] for q in QS)


def mcnemar(a, b):
    n = a + b
    return min(1.0, 2 * sum(comb(n, k) for k in range(min(a, b) + 1)) / 2**n) if n else 1.0


def auc(rows):
    """Chance that a right answer carries more confidence than a wrong one."""
    hi = [r["confidence"][q] for r in rows for q in QS if r["pred"][q] == r["gold"][q]]
    lo = [r["confidence"][q] for r in rows for q in QS if r["pred"][q] != r["gold"][q]]
    return sum((h > w) + (h == w) / 2 for h in hi for w in lo) / (len(hi) * len(lo)) if lo else float("nan")


runs = dict(a.split("=", 1) for a in sys.argv[1:])
R = {k: load(v) for k, v in runs.items()}
ref_name, ref = next(iter(R.items()))
print("| run | dept | refund | urgency | all three | answers right | median s |"
      f" same as {ref_name} | conf>=0.7 right | conf<0.7 right | conf AUC |"
      f" all-three vs {ref_name}: only it / only ref, p |")
print("|---" * 12 + "|")
for k, rs in R.items():
    v = list(rs.values())
    ok = {q: sum(r["pred"][q] == r["gold"][q] for r in v) for q in QS}
    same = sum(r["pred"][q] == ref[t]["pred"][q] for t, r in rs.items() for q in QS)
    a = sum(full(r) and not full(ref[t]) for t, r in rs.items())
    b = sum(full(ref[t]) and not full(r) for t, r in rs.items())
    c = [(r["confidence"][q], r["pred"][q] == r["gold"][q]) for r in v for q in QS]
    if c[0][0] is None:
        conf = "– | – | –"
    else:
        hi, lo = [x for p, x in c if p >= 0.7], [x for p, x in c if p < 0.7]
        conf = f"{sum(hi)}/{len(hi)} | {sum(lo)}/{len(lo)} | {auc(v):.3f}"
    print(f"| {k} | " + " | ".join(f"{ok[q]}/{len(v)}" for q in QS)
          + f" | {sum(map(full, v))}/{len(v)} | {sum(ok.values())}/{3 * len(v)}"
          f" | {statistics.median(r['latency_s'] for r in v):.3f} | {same}/{3 * len(v)} | {conf}"
          f" | {a} / {b}, p={mcnemar(a, b):.2f} |")

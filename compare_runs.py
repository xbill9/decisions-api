"""Compare repeated decisions-only bench runs, grouped by decision model.

    python3 compare_runs.py results/2026-12-16-*/          # writes nothing, prints markdown
    python3 compare_runs.py --json out.json results/...    # also dumps the numbers

Per model: accuracy per run (min..max), whether every run gave the same answer
on every ticket, latency pooled over all runs, and the confidence-0.7 split.
Between the two models: an exact McNemar test on per-ticket correctness, using
each model's majority answer per ticket (identical to every run when runs agree).
"""

from __future__ import annotations

import argparse
import json
import statistics
from collections import Counter, defaultdict
from math import comb
from pathlib import Path

QS = ("dept", "wants_refund", "urgency")
CONF = 0.7


def correct(row: dict, q: str) -> bool:
    if q == "all_three":
        return all(row["pred"][k] == row["gold"][k] for k in QS)
    return row["pred"][q] == row["gold"][q]


def pct(xs, p):
    xs = sorted(xs)
    k = (len(xs) - 1) * p
    lo, hi = int(k), min(int(k) + 1, len(xs) - 1)
    return xs[lo] + (xs[hi] - xs[lo]) * (k - lo)


def mcnemar_exact(b: int, c: int) -> float:
    """Two-sided exact McNemar p-value: binomial test on b vs c discordant pairs."""
    n = b + c
    if n == 0:
        return 1.0
    k = min(b, c)
    p = 2 * sum(comb(n, i) for i in range(k + 1)) / 2**n
    return min(1.0, p)


def load(dirs):
    runs = defaultdict(list)  # model -> [(run_id, rows)]
    for d in map(Path, dirs):
        meta = json.loads((d / "summary.json").read_text())["meta"]
        if meta["backends"] != ["decisions"]:
            continue
        rows = [json.loads(line) for line in (d / "rows.jsonl").open()]
        runs[meta["decision_model"]].append((meta["when"], rows))
    return runs


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("dirs", nargs="+")
    ap.add_argument("--json")
    a = ap.parse_args()
    runs = load(a.dirs)
    out = {}
    for model, rs in sorted(runs.items()):
        m = {"runs": [w for w, _ in rs], "n_runs": len(rs)}
        errors = sum(1 for _, rows in rs for r in rows if "error" in r)
        m["errors"] = errors
        good = [(w, [r for r in rows if "error" not in r]) for w, rows in rs]
        for q in (*QS, "all_three"):
            per_run = [sum(correct(r, q) for r in rows) for _, rows in good]
            m[q] = {"min": min(per_run), "max": max(per_run), "per_run": per_run,
                    "n": len(good[0][1])}
        # determinism: same prediction on every ticket in every run?
        by_ticket = defaultdict(list)
        for _, rows in good:
            for r in rows:
                by_ticket[r["ticket"]].append(tuple(r["pred"][k] for k in QS))
        m["tickets_with_differing_answers"] = sorted(
            t for t, ps in by_ticket.items() if len(set(ps)) > 1)
        m["majority"] = {t: dict(zip(QS, Counter(ps).most_common(1)[0][0], strict=True))
                         for t, ps in by_ticket.items()}
        m["gold"] = {r["ticket"]: r["gold"] for r in good[0][1]}
        lat = [r["latency_s"] * 1000 for _, rows in good for r in rows]
        m["latency_ms"] = {"n": len(lat), "median": statistics.median(lat),
                           "p90": pct(lat, 0.9),
                           "run_medians": [statistics.median(r["latency_s"] * 1000 for r in rows)
                                           for _, rows in good]}
        m["input_tokens_per_run"] = sorted({sum(r["usage"]["total_input_tokens"] for r in rows)
                                            for _, rows in good})
        split = {}
        for q in QS:
            hi = [correct(r, q) for _, rows in good for r in rows if r["confidence"][q] >= CONF]
            lo = [correct(r, q) for _, rows in good for r in rows if r["confidence"][q] < CONF]
            split[q] = {"hi_correct": sum(hi), "hi_n": len(hi), "lo_correct": sum(lo), "lo_n": len(lo)}
        m["by_confidence"] = split
        rc = [r["confidence"]["wants_refund"] for _, rows in good for r in rows]
        m["wants_refund_conf"] = {"max": max(rc), "over_0.99": sum(v > 0.99 for v in rc), "n": len(rc)}
        out[model] = m

    models = sorted(out)
    L = ["Runs: " + "; ".join(f"`{k}` x{out[k]['n_runs']}" for k in models), ""]
    L += ["| | " + " | ".join(f"`{k}`" for k in models) + " |", "|---" * (len(models) + 1) + "|"]
    for q in (*QS, "all_three"):
        cells = []
        for k in models:
            v = out[k][q]
            rng = f"{v['min']}" if v["min"] == v["max"] else f"{v['min']}–{v['max']}"
            cells.append(f"{rng}/{v['n']}")
        L.append(f"| {q} correct (every run) | " + " | ".join(cells) + " |")
    L.append("| tickets whose answer changed between runs | "
             + " | ".join(str(len(out[k]["tickets_with_differing_answers"])) for k in models) + " |")
    L.append("| median latency, all runs pooled | "
             + " | ".join(f"{out[k]['latency_ms']['median']:.0f} ms" for k in models) + " |")
    L.append("| p90 latency, all runs pooled | "
             + " | ".join(f"{out[k]['latency_ms']['p90']:.0f} ms" for k in models) + " |")
    L.append("| per-run median latency range | "
             + " | ".join(f"{min(out[k]['latency_ms']['run_medians']):.0f}–"
                          f"{max(out[k]['latency_ms']['run_medians']):.0f} ms" for k in models) + " |")
    L.append("| input tokens per run | "
             + " | ".join("/".join(f"{x:,}" for x in out[k]["input_tokens_per_run"]) for k in models) + " |")
    L.append("| errors | " + " | ".join(str(out[k]["errors"]) for k in models) + " |")
    L.append("| wants_refund confidence > 0.99 | "
             + " | ".join(f"{out[k]['wants_refund_conf']['over_0.99']}/{out[k]['wants_refund_conf']['n']}"
                          f" (max {out[k]['wants_refund_conf']['max']:.4f})" for k in models) + " |")
    L += ["", f"Confidence split at {CONF}, all runs pooled (correct/n):", "",
          "| question | " + " | ".join(f"`{k}` ≥{CONF} | `{k}` <{CONF}" for k in models) + " |",
          "|---" * (1 + 2 * len(models)) + "|"]
    for q in QS:
        cells = []
        for k in models:
            s = out[k]["by_confidence"][q]
            cells += [f"{s['hi_correct']}/{s['hi_n']}", f"{s['lo_correct']}/{s['lo_n']}"]
        L.append(f"| {q} | " + " | ".join(cells) + " |")

    if len(models) == 2:
        A, B = models
        L += ["", f"Paired per ticket (majority answer per model), `{A}` vs `{B}`, exact McNemar:", "",
              ("| question | only A right | only B right | p (two-sided) "
              "| tickets only A right | tickets only B right |"),
              "|---|---|---|---|---|---|"]
        out["paired"] = {}
        for q in (*QS, "all_three"):
            def ok(k, t, q=q):
                return correct({"pred": out[k]["majority"][t], "gold": out[k]["gold"][t]}, q)
            ts = sorted(out[A]["gold"])
            only_a = [t for t in ts if ok(A, t) and not ok(B, t)]
            only_b = [t for t in ts if ok(B, t) and not ok(A, t)]
            p = mcnemar_exact(len(only_a), len(only_b))
            out["paired"][q] = {"only_a": only_a, "only_b": only_b, "p": p}
            L.append(f"| {q} | {len(only_a)} | {len(only_b)} | {p:.4g} | {only_a} | {only_b} |")
    print("\n".join(L))
    if a.json:
        for k in models:
            out[k].pop("majority"), out[k].pop("gold")
        Path(a.json).write_text(json.dumps(out, indent=2, default=str))


if __name__ == "__main__":
    main()

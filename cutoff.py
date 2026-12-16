"""Confidence-cutoff sweep for one decisions-only bench run.

    python3 cutoff.py results/2026-12-16-141221

For each question and each cutoff, counts answers at or above it (sent
straight through) and how many of those are right, and answers below it (sent
to a person). "lowest clean cutoff" is the lowest cutoff, among the observed
confidence values, at which every answer at or above it is right.

The cutoff is chosen on the same tickets it is scored on, so it describes
these 48 tickets; it is not a held-out estimate.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

QS = ("dept", "wants_refund", "urgency")
GRID = (0.5, 0.55, 0.6, 0.65, 0.7, 0.75, 0.8, 0.85, 0.9, 0.95)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("run")
    ap.add_argument("--json")
    a = ap.parse_args()
    d = Path(a.run)
    meta = json.loads((d / "summary.json").read_text())["meta"]
    rows = [json.loads(line) for line in (d / "rows.jsonl").open() if "error" not in json.loads(line)]
    out = {"run": meta["when"], "model": meta["decision_model"], "n": len(rows), "questions": {}}
    L = [f"Run {meta['when']}, model `{meta['decision_model']}`, {len(rows)} tickets.", ""]
    for q in QS:
        pts = [(r["confidence"][q], r["pred"][q] == r["gold"][q]) for r in rows]
        wrong_conf = [c for c, ok in pts if not ok]
        # lowest observed confidence c such that nothing wrong sits at or above c
        clean = sorted(c for c, _ in pts if all(w < c for w in wrong_conf))
        lowest = clean[0] if clean else None
        sweep = []
        for t in GRID:
            hi = [ok for c, ok in pts if c >= t]
            lo = [ok for c, ok in pts if c < t]
            sweep.append({"cutoff": t, "through": len(hi), "through_right": sum(hi),
                          "to_person": len(lo), "to_person_right": sum(lo)})
        out["questions"][q] = {"max_wrong_confidence": max(wrong_conf) if wrong_conf else None,
                               "lowest_clean_cutoff": lowest, "sweep": sweep}
        L += [f"#### {q}", "",
              f"Highest confidence on a wrong answer: "
              f"{max(wrong_conf):.3f}" if wrong_conf else "No wrong answers.",
              f"Lowest clean cutoff: {lowest:.3f}" if lowest is not None else "No clean cutoff.", "",
              "| cutoff | sent through | right of those | to a person | right of those |",
              "|---|---|---|---|---|"]
        for s in sweep:
            L.append(f"| {s['cutoff']} | {s['through']} | {s['through_right']} | "
                     f"{s['to_person']} | {s['to_person_right']} |")
        L.append("")
    print("\n".join(L))
    if a.json:
        Path(a.json).write_text(json.dumps(out, indent=2))


if __name__ == "__main__":
    main()

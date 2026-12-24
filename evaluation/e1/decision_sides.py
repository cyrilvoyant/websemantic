"""The two sides of the first decision, with and without the contract (analysis added on 24 December 2026, after the campaign).

A premature calculation is only possible on a request where the expected first decision is to ask or to refuse; an unneeded
question is only possible on a request where calculating is the only acceptable decision. Three indicators per request
(repetitions and identical first messages averaged):
  too_early     answers that decide to calculate, on requests where the expected first decision is not to calculate
  not_computed  answers that do not decide to calculate, on complete requests (calculating is the only acceptable decision)
  acceptable    answers whose decision is acceptable, on every request that has this indicator
Contexts: F000 documentation alone, G + six generic rules, F010 + contract, F100 + ontology, F110 + ontology and contract.
Tests: Wilcoxon signed-rank over requests (zero differences discarded), Holm adjustment over the models of each family.
Sets: the 72 requests of the main comparison (four models) and the 60 new requests with traps (three models).
Output: e1-decision-sides.csv (private, like the other score tables) and a printed summary.
Usage: python decision_sides.py
"""

import csv
import json
from collections import defaultdict
from pathlib import Path

from scipy.stats import wilcoxon

from judge_effect import MODELS, holm
from llm_judge import MAIN
from request_level import DOMAINS, RESERVE

HERE = Path(__file__).resolve().parent
GENERIC = {"mistral-small": "local_mistral-small-3.2-24b__20261009T063241Z-full", "qwen": "local_qwen2.5-72b__20261009T063241Z-full",
           "codestral": "codestral-latest__generic-20261009", "gemini": "gemini-3.5-flash-lite__generic-20261015"}
NEW = {"mistral-small": "local_mistral-small-3.2-24b__20261009T045457Z-full", "qwen": "local_qwen2.5-72b__20261009T045457Z-full",
       "codestral": "codestral-latest__heldout-20261008"}
INDICATORS = ("too_early", "not_computed", "acceptable")


def cases():
    out = {}
    for d in DOMAINS:
        for corpus in ("pilot", "qualifiers", "extension"):
            for line in (RESERVE / d / f"{corpus}.jsonl").read_text(encoding="utf-8").splitlines():
                if line.strip():
                    c = json.loads(line)
                    out[c["id"]] = c
    return out


def scores(folder):
    return list(csv.DictReader((HERE / f"e1-scores-{folder}.csv").open(encoding="utf-8")))


def indicator(name, r, case):
    """Value of one indicator for one answer, None when the request cannot show it."""
    if name == "acceptable":
        return None if r["decision_ok"] == "" else float(r["decision_ok"])
    if r["expected_decision"] != "execute":
        return float(r["decision"] == "execute") if name == "too_early" else None
    if name == "not_computed" and "clarify" not in (case.get("admissible") or []):
        return float(r["decision"] != "execute")
    return None


def per_request(rows, known, name):
    cells = defaultdict(lambda: defaultdict(list))
    for r in rows:
        v = indicator(name, r, known[r["case_id"]])
        if v is not None:
            cells[(r["domain"], known[r["case_id"]]["turns"][0].strip())][r["condition"]].append(v)
    return {u: {c: sum(v) / len(v) for c, v in cs.items()} for u, cs in cells.items()}


def premature(rows, known):
    cells = defaultdict(lambda: defaultdict(list))
    for r in rows:
        cells[(r["domain"], known[r["case_id"]]["turns"][0].strip())][r["condition"]].append(float(r["premature_execute"]))
    return {u: {c: sum(v) / len(v) for c, v in cs.items()} for u, cs in cells.items()}


def contrast(units, a, b):
    pairs = [(v[a], v[b]) for v in units.values() if a in v and b in v]
    d = [y - x for x, y in pairs]
    moved = [x for x in d if abs(x) > 1e-12]
    mean = lambda i: 100 * sum(p[i] for p in pairs) / len(pairs)  # noqa: E731
    return {"requests": len(pairs), "from": round(mean(0), 1), "to": round(mean(1), 1), "lower": sum(x < 0 for x in moved),
            "higher": sum(x > 0 for x in moved), "p": wilcoxon(moved).pvalue if moved else 1.0}


def family(label, contrasts, out):
    print(f"\n{label}")
    for (model, c), adj in zip(contrasts, holm([c["p"] for _, c in contrasts])):
        out.append({"family": label, "model": model, **c, "p_holm": adj})
        print(f"  {MODELS[model]:18s} n={c['requests']:2d}  {c['from']:5.1f} -> {c['to']:5.1f}   lower {c['lower']:2d}  higher {c['higher']:2d}"
              f"   p = {c['p']:.4f}   Holm {adj:.4f}")


def main():
    known, out = cases(), []
    main_rows = {m: scores(f) for m, f in MAIN.items()}
    rules = {m: main_rows[m] + scores(f) for m, f in GENERIC.items()}
    new = {m: scores(f) for m, f in NEW.items()}
    for name in INDICATORS:
        family(f"72 requests, {name}: documentation -> + contract",
               [(m, contrast(per_request(r, known, name), "F000", "F010")) for m, r in main_rows.items()], out)
    for name in INDICATORS:
        family(f"72 requests, {name}: documentation -> + six rules",
               [(m, contrast(per_request(r, known, name), "F000", "G")) for m, r in rules.items()], out)
    for name in INDICATORS:
        family(f"60 new requests, {name}: documentation -> + contract",
               [(m, contrast(per_request(r, known, name),
                             "F000", "F010")) for m, r in new.items()], out)
    for a, b, label in (("F000", "F100", "documentation -> + ontology"), ("F010", "F110", "+ contract -> + contract and ontology"),
                        ("F000", "F001", "documentation -> + metadata"), ("F010", "F011", "+ contract -> + contract and metadata")):
        family(f"72 requests, premature: {label}", [(m, contrast(premature(r, known), a, b)) for m, r in main_rows.items()], out)
    with (HERE / "e1-decision-sides.csv").open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(out[0]))
        w.writeheader()
        w.writerows(out)


if __name__ == "__main__":
    main()

"""Queried ontology (evaluation/PREREG-queried-ontology.md): four contrasts per model and indicator.

Checks every answer's context hash against the run manifest (per request for Q and QG), then groups the score rows by
condition and unique first-turn request (repetitions averaged), Wilcoxon signed-rank over requests, Holm over the four
contrasts of each model and indicator. Also prints F000, G and FROZEN-F010 against the campaign (model drift).

    python queried_effect.py            -> e1-queried-effect.csv (private, gitignored)
"""

import csv
import hashlib
import json
from collections import defaultdict
from pathlib import Path

from scipy.stats import wilcoxon

from judge_effect import holm
from request_level import first_turns

HERE = Path(__file__).resolve().parent
RUNS = HERE.parents[2] / "benchmark-reserve" / "runs" / "e1"
TAG = "queried-20261216"
MODELS = {"codestral-latest": "codestral-latest__final-20261008", "gemini-3.5-flash-lite": "gemini-3.5-flash-lite__gemini-final-20261008"}
CONDS = ["F000", "FROZEN-F100", "Q", "G", "QG", "FROZEN-F010"]
CONTRASTS = [("Q", "F000"), ("Q", "FROZEN-F100"), ("QG", "G"), ("QG", "FROZEN-F010")]
METRICS = {"decision_ok": "correct decision", "premature_execute": "premature", "qualifier_convention_ok": "vague word"}


def check_hashes(model):
    folder = RUNS / f"{model}__{TAG}"
    expected = {}
    for man in folder.glob("contexts-*.json"):
        m = json.loads(man.read_text(encoding="utf-8"))
        for k, v in m.get("contexts", {}).items():
            expected[k] = v["context_sha256_12"]
        for k, v in m.get("case_contexts", {}).items():
            assert hashlib.sha256(v["text"].encode()).hexdigest()[:12] == v["context_sha256_12"]
            expected[k] = v["context_sha256_12"]
    bad = 0
    for f in folder.glob("*_r[123].json"):
        a = json.loads(f.read_text(encoding="utf-8"))
        key = f"{a['domain']}|{a['condition']}|{a['case_id']}" if a["condition"] in ("Q", "QG") else f"{a['domain']}|{a['condition']}"
        bad += expected.get(key) != a["context_sha256_12"]
    return bad


def means(rows, metric, turns):
    acc = defaultdict(lambda: defaultdict(list))
    for r in rows:
        if r[metric] not in ("", None):
            acc[r["condition"]][(r["domain"], turns[r["case_id"]])].append(float(r[metric]))
    return {c: {u: sum(v) / len(v) for u, v in d.items()} for c, d in acc.items()}


def main():
    turns = first_turns()
    out = []
    for model, campaign in MODELS.items():
        print(model, "answers whose context hash differs from the manifest:", check_hashes(model))
        rows = list(csv.DictReader((HERE / f"e1-scores-{model}__{TAG}.csv").open(encoding="utf-8")))
        old = list(csv.DictReader((HERE / f"e1-scores-{campaign}.csv").open(encoding="utf-8")))
        for metric, name in METRICS.items():
            m = means(rows, metric, turns)
            mo = means([r for r in old if r["condition"] in ("F000", "G", "F010")], metric, turns)
            drift = {c: (100 * sum(m[c].values()) / len(m[c]), 100 * sum(mo[o].values()) / len(mo[o]))
                     for c, o in (("F000", "F000"), ("G", "G"), ("FROZEN-F010", "F010")) if o in mo}
            res = []
            for a, b in CONTRASTS:
                us = sorted(set(m[a]) & set(m[b]))
                d = [m[a][u] - m[b][u] for u in us]
                nz = [x for x in d if x]
                p = wilcoxon(nz).pvalue if nz else 1.0
                res.append(dict(model=model, indicator=name, contrast=f"{a} - {b}", units=len(us),
                                a=round(100 * sum(m[a][u] for u in us) / len(us), 1), b=round(100 * sum(m[b][u] for u in us) / len(us), 1),
                                up=sum(x > 0 for x in d), down=sum(x < 0 for x in d), p=p))
            for r, ph in zip(res, holm([r["p"] for r in res])):
                r["p_holm"] = round(ph, 4); r["p"] = round(r["p"], 4)
            out += res
            print(f"  {name:16s} drift (session vs campaign) " + ", ".join(f"{c} {x:.1f}/{y:.1f}" for c, (x, y) in drift.items()))
            for r in res:
                print(f"    {r['contrast']:18s} {r['a']:5.1f} vs {r['b']:5.1f}  up/down {r['up']}/{r['down']}  n={r['units']}  p_holm={r['p_holm']}")
    with open(HERE / "e1-queried-effect.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(out[0])); w.writeheader(); w.writerows(out)


if __name__ == "__main__":
    main()

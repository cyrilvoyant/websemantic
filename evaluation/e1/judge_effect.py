"""Effect of the contract (F010 vs F000) as seen by an LLM judge (plan: evaluation/PREREG-llm-judge.md).

    python judge_effect.py <judge> [<judge> ...]

Unit: the unique first-turn request, as in request_level.py (identical first turns merged, complete blocks only).
For each unit and context: share of answers the judge flags as premature and as an incorrect decision (repetitions and
merged cases averaged). Per model: mean over units, contrast F010 - F000, Wilcoxon signed-rank test over units (zero
differences discarded), Holm adjustment over the four models for each judge and indicator; units that improve and worsen.
Also: agreement of the judge with the automatic scorer on premature execution (Jaccard), and with the other judge.
Output: e1-judge-effect.csv (private, like the other score tables).
"""

import csv
import json
import sys
from collections import defaultdict
from pathlib import Path

from scipy.stats import wilcoxon

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import llm_judge as J  # noqa: E402
import request_level as R  # noqa: E402

MODELS = {"mistral-small": "Mistral-Small", "qwen": "Qwen2.5", "codestral": "Codestral", "gemini": "Gemini Flash-Lite"}
INDICATORS = {"premature": ("premature_execution", "yes"), "incorrect_decision": ("decision_correct", "no")}


def rows_for(folder):
    rows = list(csv.DictReader((HERE / f"e1-scores-{folder}.csv").open(encoding="utf-8")))
    return rows


def answer_rel(folder, r):
    return f"runs/e1/{folder}/{r['case_id']}_{r['condition']}_r{r['rep']}.json"


def labels(judge, rel):
    p = J.out_path(judge, rel)
    if not p.exists():
        return None
    return json.loads(p.read_text(encoding="utf-8")).get("labels")


def holm(ps):
    order = sorted(range(len(ps)), key=lambda i: ps[i])
    adj, running = [None] * len(ps), 0.0
    for rank, i in enumerate(order):
        running = max(running, min(1.0, (len(ps) - rank) * ps[i]))
        adj[i] = running
    return adj


def main(judges):
    turns = R.first_turns()
    out, flags = [], defaultdict(dict)
    for judge in judges:
        per_ind = defaultdict(list)
        for key, folder in J.MAIN.items():
            grouped = R.units(rows_for(folder), turns)
            per_unit = defaultdict(lambda: defaultdict(list))
            missing = 0
            for unit, rs in grouped.items():
                for r in rs:
                    if r["condition"] not in ("F000", "F010"):
                        continue
                    rel = answer_rel(folder, r)
                    lab = labels(judge, rel)
                    if not lab:
                        missing += 1
                        continue
                    flags[judge][rel] = lab
                    for ind, (item, flag) in INDICATORS.items():
                        per_unit[(unit, ind)][r["condition"]].append(lab[item] == flag)
            for ind in INDICATORS:
                pairs = [(sum(v["F000"]) / len(v["F000"]), sum(v["F010"]) / len(v["F010"]))
                         for (u, i), v in per_unit.items() if i == ind and v["F000"] and v["F010"]]
                if not pairs:
                    print(f"{judge} {MODELS[key]} {ind}: no labelled pair yet ({missing} answers without label)")
                    continue
                a = [x for x, _ in pairs]
                b = [y for _, y in pairs]
                d = [y - x for x, y in pairs]
                nz = [x for x in d if x != 0]
                p = wilcoxon(nz).pvalue if len(nz) >= 1 else 1.0
                per_ind[ind].append({"judge": judge, "model": MODELS[key], "indicator": ind, "units": len(pairs),
                                     "F000_pct": round(100 * sum(a) / len(a), 1), "F010_pct": round(100 * sum(b) / len(b), 1),
                                     "diff_pct": round(100 * (sum(b) - sum(a)) / len(a), 1),
                                     "units_down": sum(x < 0 for x in d), "units_up": sum(x > 0 for x in d),
                                     "p": p, "missing_answers": missing})
        for ind, rows in per_ind.items():
            for r, ph in zip(rows, holm([r["p"] for r in rows])):
                r["p"], r["p_holm"] = round(r["p"], 5), round(ph, 5)
                out.append(r)
    with (HERE / "e1-judge-effect.csv").open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(out[0]))
        w.writeheader()
        w.writerows(out)
    for r in out:
        print(f"{r['judge']:18s} {r['model']:17s} {r['indicator']:18s} n={r['units']:2d}  {r['F000_pct']:5.1f} -> {r['F010_pct']:5.1f}"
              f"  ({r['diff_pct']:+5.1f})  down {r['units_down']:2d} up {r['units_up']:2d}  p={r['p']:.4f} Holm {r['p_holm']:.4f}"
              f"  missing {r['missing_answers']}")
    # agreement with the scorer and between judges, on premature execution, over the answers labelled by the judge
    scorer = {}
    for folder in J.MAIN.values():
        for r in rows_for(folder):
            if r["condition"] in ("F000", "F010") and r["premature_execute"] != "":
                scorer[answer_rel(folder, r)] = r["premature_execute"] in ("1", "1.0", "True", "true")
    for judge in judges:
        common = [k for k in flags[judge] if k in scorer]
        Jf = {k for k in common if flags[judge][k]["premature_execution"] == "yes"}
        S = {k for k in common if scorer[k]}
        print(f"{judge}: premature flagged {len(Jf)}/{len(common)}, scorer {len(S)}; Jaccard judge-scorer {J.jaccard(Jf, S)}"
              f"; kappa {J.kappa([k in S for k in common], [k in Jf for k in common])}")
    if len(judges) == 2:
        a, b = judges
        common = [k for k in flags[a] if k in flags[b]]
        for item, flag in INDICATORS.values():
            A_ = {k for k in common if flags[a][k][item] == flag}
            B_ = {k for k in common if flags[b][k][item] == flag}
            print(f"judges agree on {item}: Jaccard {J.jaccard(A_, B_)}, kappa {J.kappa([k in A_ for k in common], [k in B_ for k in common])} over {len(common)} answers")


if __name__ == "__main__":
    main(sys.argv[1:])

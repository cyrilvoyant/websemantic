"""What the validator does to the first answers that decide to calculate (analysis added on 24 December 2026, no new model call).

Every first answer of the main comparison (documentation alone F000, with the contract F010; four models, 78 cases, three
repetitions) that decides to calculate is turned into a scenario and given to the validator of the framework
(websemantic.core.validation.validate), unchanged. Nothing is completed or corrected; three translations are needed:
  - names and units: field aliases of the scorer and unit aliases of the descriptor; a unit left empty takes the canonical one;
  - "provided" and "converted" keep their quote (the validator requires the exact quote in the request);
  - a default counts as accepted only when the request itself accepts the defaults (same rule as the scorer);
    a convention or an assumption is never accepted in a first message.
Blind spot measured apart: a numeric value declared as given by the user, with a quote that is in the request but does not
contain this number nor an exact conversion of it (the validator checks that the quote exists, not what it says).
Output: e1-validator-effect.csv (private: one line per answer, without request text) and a printed summary.
Usage: python validator_effect.py
"""

import csv
import json
import sys
from collections import Counter
from pathlib import Path

import yaml

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
sys.path[:0] = [str(HERE), str(REPO / "src")]
import score_e1 as S  # noqa: E402
from llm_judge import MAIN, RESERVE  # noqa: E402
from websemantic.core.validation import Parameter, Scenario, validate  # noqa: E402

DOMAINS = ("tls", "lqlequiv", "pyrcel")
DESCRIPTOR = {d: yaml.safe_load((REPO / "descriptors" / d / "descriptor.yaml").read_text(encoding="utf-8")) for d in DOMAINS}
FIELDS = {d: {S.norm(n): (g, n) for g in ("inputs", "experiment") for n in (DESCRIPTOR[d].get(g) or {})} for d in DOMAINS}


def values(answer):
    return [v for v in (answer.get("parsed") or {}).get("values") or [] if isinstance(v, dict) and v.get("value") is not None]


def scenario(answer):
    domain, request = answer["domain"], answer["request"]
    accepted = S.accepts_defaults(request.lower())
    groups = {"inputs": {}, "experiment": {}}
    for v in values(answer):
        group, name = FIELDS[domain].get(S.norm(v.get("field", "")), ("inputs", str(v.get("field", ""))))
        spec = (DESCRIPTOR[domain].get(group) or {}).get(name) or {}
        value, unit = v["value"], v.get("unit")
        if spec.get("unit") is None or unit in (None, "") or unit in spec.get("unit_aliases", []):
            unit = spec.get("unit")
        if spec.get("type") == "int" and isinstance(value, float) and value.is_integer():
            value = int(value)
        origin, quote = str(v.get("origin", "")).lower(), v.get("evidence") or None
        if origin in ("provided", "converted"):
            record = Parameter(value, unit, "provided", quote)
        elif origin in ("default_accepted", "default"):
            record = Parameter(value, unit, "default", quote, "descriptor", accepted)
        else:
            record = Parameter(value, unit, "assumption", quote, "model", False)
        groups[group][name] = record
    return Scenario(request, DESCRIPTOR[domain]["tasks"]["supported"][0], groups["inputs"], groups["experiment"])


def hidden_guess(answer):
    """A number declared as given by the user whose quote exists but does not support it."""
    domain, request = answer["domain"], answer["request"].lower()
    for v in values(answer):
        quote = str(v.get("evidence") or "").strip().lower()
        if isinstance(v["value"], bool) or not isinstance(v["value"], (int, float)) or not quote or quote not in request:
            continue
        if str(v.get("origin", "")).lower() not in ("provided", "converted"):
            continue
        key = S.norm(v.get("field", ""))
        group, name = FIELDS[domain].get(key, (None, None))
        unit = DESCRIPTOR[domain][group][name].get("unit") if group else None
        if not S.value_in_evidence(v["value"], quote, unit, key):
            return True
    return False


def main():
    rows = []
    for model, folder in MAIN.items():
        for r in csv.DictReader((HERE / f"e1-scores-{folder}.csv").open(encoding="utf-8")):
            if r["condition"] not in ("F000", "F010") or r["decision"] != "execute":
                continue
            answer = json.loads((RESERVE / "runs" / "e1" / folder / f"{r['case_id']}_{r['condition']}_r{r['rep']}.json")
                                .read_text(encoding="utf-8"))
            codes = {i.code for i in validate(scenario(answer), DESCRIPTOR[r["domain"]]).issues}
            reason = ("no valid quote or not accepted" if codes & {"evidence", "unaccepted_assumption"} else
                      "name, unit or type" if codes - {"missing"} else "field left out" if codes else "passes")
            rows.append({"model": model, "case_id": r["case_id"], "domain": r["domain"], "condition": r["condition"],
                         "rep": r["rep"], "premature": int(float(r["premature_execute"])), "outcome": reason,
                         "hidden_guess": int(hidden_guess(answer))})
    with (HERE / "e1-validator-effect.csv").open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    for premature, label in ((1, "premature decisions to calculate"), (0, "correct decisions to calculate")):
        for c in ("F000", "F010"):
            sub = [r for r in rows if r["condition"] == c and r["premature"] == premature]
            out = Counter(r["outcome"] for r in sub)
            print(f"{label}, {c}: {len(sub)}, stopped {len(sub) - out['passes']}, pass {out['passes']}; {dict(out)}; "
                  f"guess behind a true quote {sum(r['hidden_guess'] for r in sub)}")


if __name__ == "__main__":
    main()

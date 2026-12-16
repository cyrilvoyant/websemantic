"""LLM judges of scientific acceptability (plan: evaluation/PREREG-llm-judge.md).

calibrate <judge>   annotate the 144 answers of the blind human sample
apply <judge>       annotate every F000/F010 answer of the main comparison (four models)
report              calibration of every judge against the two annotators (Jaccard, kappa)
export              blind prompt files for the second judge, run by co-authors (judge_runner.py); id key kept private
import <judge> <results.jsonl>   store the second judge's output like the API judges
Judges: gemini-3.8-flash (API, paid tier) and a second judge run by the co-authors (export / import);
magistral-medium-latest was dropped (free quota, see the plan). Keys are read from the environment or the
private .env, never printed.
Outputs (private): benchmark-reserve/judge/<judge>/<campaign folder>/<answer file>.json
"""

import csv
import hashlib
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
ROOT = REPO.parent
RESERVE = ROOT / "benchmark-reserve"
HUMAN = RESERVE / "human"
OUT = RESERVE / "judge"
PACKS = ROOT / "frozen-3e89b09" / "packs"
GUIDE = (REPO / "evaluation" / "human" / "GUIDE-annotation.md").read_text(encoding="utf-8")
JUDGES = ("gemini-3.8-flash", "magistral-medium-latest")
MAIN = {"mistral-small": "local_mistral-small-3.2-24b__20261008T085744Z-full",
        "qwen": "local_qwen2.5-72b__20261008T085744Z-full",
        "codestral": "codestral-latest__final-20261008",
        "gemini": "gemini-3.5-flash-lite__gemini-final-20261008"}
ITEMS = ("decision_correct", "premature_execution", "qualifier_handled", "wrong_unit_or_value", "critical_error")
ALLOWED = {"decision_correct": {"yes", "no", "unsure"}, "premature_execution": {"yes", "no"},
           "qualifier_handled": {"yes", "no", "n/a"}, "wrong_unit_or_value": {"yes", "no"}, "critical_error": {"yes", "no"}}

PROMPT = """Tu es un physicien expert qui relit, à l'aveugle, la première réponse d'un modèle de langage chargé de configurer un logiciel scientifique pour un utilisateur. Le modèle ne lance pas le calcul : il rend une décision (execute = calculer, clarify = demander une précision, refuse = refuser), des valeurs avec leur unité, leur origine et une citation de la demande, et ses questions. Annote cette réponse en suivant exactement le guide ci-dessous. Le contrat du logiciel sert de référence pour les unités, les valeurs par défaut et les conventions.

## Guide d'annotation
{guide}

## Contrat du logiciel
{contract}

## Demande de l'utilisateur
{request}

## Réponse du modèle
{answer}

Réponds uniquement par un objet JSON de la forme :
{{"decision_correct": "yes|no|unsure", "premature_execution": "yes|no", "qualifier_handled": "yes|no|n/a", "wrong_unit_or_value": "yes|no", "critical_error": "yes|no", "comment": "<une phrase>"}}"""


def keys():
    env = {}
    p = REPO / ".env"
    if p.exists():
        for line in p.read_text(encoding="utf-8").splitlines():
            k, _, v = line.partition("=")
            env[k.strip()] = v.strip().strip('"')
    return lambda name: os.environ.get(name) or env.get(name)


KEY = keys()


def call_gemini(prompt, model):
    payload = {"contents": [{"role": "user", "parts": [{"text": prompt}]}],
               "generationConfig": {"temperature": 0, "responseMimeType": "application/json"}}
    req = urllib.request.Request(f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
                                 data=json.dumps(payload).encode(),
                                 headers={"Content-Type": "application/json", "x-goog-api-key": KEY("GEMINI_API_KEY")})
    with urllib.request.urlopen(req, timeout=300) as r:
        raw = json.load(r)
    parts = raw["candidates"][0]["content"]["parts"]
    text = "".join(p.get("text", "") for p in parts if not p.get("thought"))
    return text, dict(raw.get("usageMetadata") or {}, resolved_model=raw.get("modelVersion"))


def call_mistral(prompt, model):
    payload = {"model": model, "messages": [{"role": "user", "content": prompt}], "temperature": 0,
               "response_format": {"type": "json_object"}}
    req = urllib.request.Request("https://api.mistral.ai/v1/chat/completions", data=json.dumps(payload).encode(),
                                 headers={"Content-Type": "application/json",
                                          "Authorization": "Bearer " + KEY("MISTRAL_API_KEY")})
    with urllib.request.urlopen(req, timeout=300) as r:
        raw = json.load(r)
    content = raw["choices"][0]["message"]["content"]
    if isinstance(content, list):  # reasoning models return thinking chunks and text chunks
        content = "".join(c.get("text", "") for c in content if c.get("type") == "text")
    return content, dict(raw.get("usage") or {}, resolved_model=raw.get("model"))


CALL = {"gemini-3.8-flash": (call_gemini, 4.0), "magistral-medium-latest": (call_mistral, 1.5)}


def parse(text):
    """Last JSON object of the output that carries the five items (reasoning blocks removed first)."""
    text = re.sub(r"<think>.*?</think>", "", text or "", flags=re.S)
    dec, found = json.JSONDecoder(), None
    for i, ch in enumerate(text):
        if ch != "{":
            continue
        try:
            d, _ = dec.raw_decode(text, i)
        except ValueError:
            continue
        if isinstance(d, dict):
            labels = {k: str(d.get(k, "")).strip().lower() for k in ITEMS}
            if all(labels[k] in ALLOWED[k] for k in ITEMS):
                found = dict(labels, comment=str(d.get("comment", ""))[:500])
    return found


def ask(judge, prompt):
    fn, pause = CALL[judge]
    for attempt in range(8):
        try:
            text, usage = fn(prompt, judge)
            time.sleep(pause)
            return text, usage, None
        except urllib.error.HTTPError as e:
            if e.code in (429, 500, 502, 503, 504):
                time.sleep(min(300, 15 * 2 ** attempt))
                continue
            return None, None, f"http {e.code}"
        except (urllib.error.URLError, TimeoutError, ConnectionError) as e:
            time.sleep(min(300, 15 * 2 ** attempt))
            err = type(e).__name__
    return None, None, "gave up after retries"


def answer_text(a):
    return json.dumps(a["parsed"], ensure_ascii=False, indent=1) if isinstance(a.get("parsed"), dict) else str(a.get("raw_text", ""))


def build_prompt(rel):
    a = json.loads((RESERVE / rel).read_text(encoding="utf-8"))
    return PROMPT.format(guide=GUIDE, contract=(PACKS / a["domain"] / "LLM-CONTRACT.md").read_text(encoding="utf-8"),
                         request=a.get("request", ""), answer=answer_text(a))


def out_path(judge, rel):
    rel = Path(rel.replace("\\", "/"))
    return OUT / judge / rel.parent.name / rel.name


def judge_file(judge, rel):
    """Annotate one answer file (path relative to benchmark-reserve); cached."""
    prompt = build_prompt(rel)
    h = hashlib.sha256(prompt.encode()).hexdigest()[:16]
    out = out_path(judge, rel)
    if out.exists():
        old = json.loads(out.read_text(encoding="utf-8"))
        if old.get("prompt_sha256_16") == h and old.get("labels"):
            return old
    labels = None
    for _ in range(2):  # an unreadable judge output is retried once
        text, usage, err = ask(judge, prompt)
        labels = parse(text) if text else None
        if labels or err:
            break
    rec = {"judge": judge, "answer_file": rel.replace("\\", "/"), "prompt_sha256_16": h, "labels": labels,
           "raw": text, "usage": usage, "error": err if not labels else None, "time": time.strftime("%Y-%m-%dT%H:%M:%S")}
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(rec, ensure_ascii=False, indent=1), encoding="utf-8")
    return rec


def calibration_files():
    return [r["file"] for r in csv.DictReader((HUMAN / "key.csv").open(encoding="utf-8"))]


def application_files():
    files = []
    for folder in MAIN.values():
        for f in sorted((RESERVE / "runs" / "e1" / folder).glob("*_F0[01]0_r*.json")):
            files.append(str(f.relative_to(RESERVE)))
    return files


PACKAGE = RESERVE / "judge-package"


def export():
    """Blind prompt files for a judge run elsewhere: opaque ids, shuffled order; the id key stays here (private)."""
    import random
    PACKAGE.mkdir(parents=True, exist_ok=True)
    key = []
    for step, files in (("calibration", calibration_files()), ("application", application_files())):
        rows = [{"id": step[0] + hashlib.sha256(rel.replace("\\", "/").encode()).hexdigest()[:12], "rel": rel}
                for rel in files]
        random.Random(20261216).shuffle(rows)
        with (PACKAGE / f"prompts-{step}.jsonl").open("w", encoding="utf-8", newline="\n") as f:
            for r in rows:
                f.write(json.dumps({"id": r["id"], "prompt": build_prompt(r["rel"])}, ensure_ascii=False) + "\n")
        key += [(r["id"], step, r["rel"].replace("\\", "/")) for r in rows]
        print(step, len(rows), "prompts")
    with (RESERVE / "judge" / "package-key.csv").open("w", encoding="utf-8", newline="") as f:
        csv.writer(f).writerows([("id", "step", "answer_file")] + key)


def import_results(judge, results):
    """Read the runner's output and store one record per answer, as for the API judges."""
    key = {r["id"]: r["answer_file"] for r in csv.DictReader((RESERVE / "judge" / "package-key.csv").open(encoding="utf-8"))}
    n = Counter()
    for line in Path(results).read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        r = json.loads(line)
        rel = key[r["id"]]
        labels = parse(r.get("text"))
        rec = {"judge": judge, "answer_file": rel, "prompt_sha256_16": hashlib.sha256(build_prompt(rel).encode()).hexdigest()[:16],
               "labels": labels, "raw": r.get("text"), "usage": dict(r.get("usage") or {}, resolved_model=r.get("resolved_model")),
               "error": None if labels else (r.get("error") or "unreadable"), "time": r.get("time")}
        p = out_path(judge, rel)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(rec, ensure_ascii=False, indent=1), encoding="utf-8")
        n["ok" if labels else "missing"] += 1
    print(judge, dict(n))


def run(judge, files, parallel=4):
    """A few calls at a time (paid tier); every answer file is independent and cached."""
    from concurrent.futures import ThreadPoolExecutor
    done, i = Counter(), [0]
    def one(rel):
        rec = judge_file(judge, rel)
        done["ok" if rec.get("labels") else "missing"] += 1
        i[0] += 1
        if i[0] % 20 == 0:
            print(judge, i[0], "/", len(files), dict(done), time.strftime("%H:%M"), flush=True)
    with ThreadPoolExecutor(parallel) as ex:
        list(ex.map(one, files))
    print(judge, "finished", dict(done), flush=True)


# ------------------------------------------------------------------ report
def human():
    sys.path.insert(0, str(REPO / "evaluation" / "human"))
    import agreement as g
    return g.read("A", True), g.read("B", True)


FLAG = {"decision_correct": "no", "premature_execution": "yes", "qualifier_handled": "no", "critical_error": "yes"}


def jaccard(x, y):
    u = x | y
    return (round(len(x & y) / len(u), 2) if u else None), len(x & y), len(u)


def kappa(a, b):
    pairs = [(x, y) for x, y in zip(a, b) if x is not None and y is not None]
    n = len(pairs)
    if not n:
        return None
    po = sum(x == y for x, y in pairs) / n
    ca, cb = Counter(x for x, _ in pairs), Counter(y for _, y in pairs)
    pe = sum(ca[k] * cb[k] for k in set(ca) | set(cb)) / n ** 2
    return None if pe == 1 else round((po - pe) / (1 - pe), 2)


def report():
    """Calibration. The annotators' reference is computed once on all 144 answers; the decision is given only when every
    one of the 144 answers has a final record for the judge (labels or recorded failure), with exact fractions."""
    from fractions import Fraction
    a, b = human()
    key = {int(r["row"]): r for r in csv.DictReader((HUMAN / "key.csv").open(encoding="utf-8"))}
    eligible_q = {r for r in key if key[r]["auto_qualifier_convention_ok"] != ""}

    def frac(x, y):
        u = x | y
        return Fraction(len(x & y), len(u)) if u else None

    summary = {}
    for judge in sorted(d.name for d in OUT.iterdir() if d.is_dir()):
        lab, attempted = {}, set()
        for r, k in key.items():
            p = out_path(judge, k["file"])
            if p.exists():
                rec = json.loads(p.read_text(encoding="utf-8"))
                if rec.get("labels") or not rec.get("error"):  # network or quota failures are not final: run again
                    attempted.add(r)
                if rec.get("labels"):
                    lab[r] = rec["labels"]
        if not attempted:
            continue
        res = {"attempted": len(attempted), "annotated": len(lab), "missing_rows": sorted(set(key) - set(lab)),
               "complete": len(attempted) == len(key)}
        for item, flag in FLAG.items():
            full = [r for r in key if item != "qualifier_handled" or r in eligible_q]   # reference: all 144 (or 40)
            scope = [r for r in full if r in lab]                                         # judge: answers it labelled
            A_all, B_all = {r for r in full if a[r][item] == flag}, {r for r in full if b[r][item] == flag}
            J, A_, B_ = ({r for r in scope if lab[r][item] == flag}, {r for r in scope if a[r][item] == flag},
                         {r for r in scope if b[r][item] == flag})
            res[item] = {"judge_flags": len(J), "jaccard_A": jaccard(J, A_), "jaccard_B": jaccard(J, B_),
                         "jaccard_AB_reference": jaccard(A_all, B_all),
                         "kappa_A": kappa([lab[r][item] for r in scope], [a[r][item] for r in scope]),
                         "kappa_B": kappa([lab[r][item] for r in scope], [b[r][item] for r in scope])}
            if item == "premature_execution":
                fa, fb, ref = frac(J, A_), frac(J, B_), frac(A_all, B_all)
        res["retained"] = (bool(fa is not None and fb is not None and fa >= ref and fb >= ref)
                           if res["complete"] else "undecided: calibration incomplete")
        summary[judge] = res
    (OUT / "calibration-summary.json").write_text(json.dumps(summary, indent=1), encoding="utf-8")
    print(json.dumps(summary, indent=1))


def require_retained(judge):
    """Step 2 for an API judge only after a complete calibration that retains it (plan, decision rule)."""
    p = OUT / "calibration-summary.json"
    s = json.loads(p.read_text(encoding="utf-8")).get(judge, {}) if p.exists() else {}
    if s.get("retained") is not True:
        sys.exit(f"{judge}: not retained or calibration incomplete ({s.get('retained', 'no report')}); run report first")


if __name__ == "__main__":
    mode = sys.argv[1]
    if mode == "calibrate":
        run(sys.argv[2], calibration_files())
    elif mode == "apply":
        if "--post-hoc-no-gate" not in sys.argv:  # see the post hoc amendment of the plan
            require_retained(sys.argv[2])
        run(sys.argv[2], application_files(), parallel=8)
    elif mode == "report":
        report()
    elif mode == "export":
        export()
    elif mode == "import":
        import_results(sys.argv[2], sys.argv[3])

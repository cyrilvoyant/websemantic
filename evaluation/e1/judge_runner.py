"""Second LLM judge: run blind judge prompts on a local OpenAI-compatible server (vLLM). Standard library only.

    python judge_runner.py prompts-calibration.jsonl results-calibration.jsonl --model <served name> [--url http://localhost:8000/v1]

Each input line is {"id": ..., "prompt": ...}; each output line is {"id", "text", "usage", "resolved_model", "error", "time"}.
Resumable: ids already answered are skipped, failed ones are run again; the server set-up is appended to <results>.run-info.jsonl. Temperature 0, one request per prompt, a few in parallel.
"""

import argparse
import json
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Lock


def call(url, model, prompt, max_tokens):
    payload = {"model": model, "messages": [{"role": "user", "content": prompt}], "temperature": 0,
               "max_tokens": max_tokens}
    req = urllib.request.Request(url.rstrip("/") + "/chat/completions", data=json.dumps(payload).encode(),
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=1800) as r:
        raw = json.load(r)
    return raw["choices"][0]["message"].get("content") or "", raw.get("usage"), raw.get("model")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("prompts")
    ap.add_argument("results")
    ap.add_argument("--model", required=True, help="name of the model as served by vLLM")
    ap.add_argument("--url", default="http://localhost:8000/v1")
    ap.add_argument("--max-tokens", type=int, default=8192)
    ap.add_argument("--parallel", type=int, default=8)
    a = ap.parse_args()
    out = Path(a.results)
    done = set()
    if out.exists():
        recs = [json.loads(l) for l in out.read_text(encoding="utf-8").splitlines() if l.strip()]
        done = {r["id"] for r in recs if r.get("text") and not r.get("error")}  # failed ones are run again
    info = {"time": time.strftime("%Y-%m-%dT%H:%M:%S"), "model_arg": a.model, "url": a.url, "max_tokens": a.max_tokens}
    for name, path in (("vllm_version", "/version"), ("served_models", "/v1/models")):
        try:
            with urllib.request.urlopen(a.url.rstrip("/").removesuffix("/v1") + path, timeout=30) as r:
                info[name] = json.load(r)
        except Exception as e:  # not fatal: the README asks for the same facts
            info[name] = f"unavailable ({type(e).__name__})"
    with Path(str(out) + ".run-info.jsonl").open("a", encoding="utf-8") as f:
        f.write(json.dumps(info, ensure_ascii=False) + "\n")
    todo = [json.loads(l) for l in Path(a.prompts).read_text(encoding="utf-8").splitlines() if l.strip()]
    todo = [t for t in todo if t["id"] not in done]
    print(f"{len(done)} already done, {len(todo)} to run", flush=True)
    lock, n = Lock(), [0]

    def one(t):
        rec = {"id": t["id"], "text": None, "usage": None, "resolved_model": None, "error": None}
        for attempt in range(5):
            try:
                rec["text"], rec["usage"], rec["resolved_model"] = call(a.url, a.model, t["prompt"], a.max_tokens)
                rec["error"] = None
                break
            except (urllib.error.URLError, TimeoutError, ConnectionError, KeyError, ValueError) as e:
                rec["error"] = f"{type(e).__name__}: {str(e)[:200]}"
                time.sleep(10 * (attempt + 1))
        rec["time"] = time.strftime("%Y-%m-%dT%H:%M:%S")
        with lock:
            with out.open("a", encoding="utf-8") as f:
                f.write(json.dumps(rec, ensure_ascii=False) + "\n")
            n[0] += 1
            if n[0] % 50 == 0 or n[0] == len(todo):
                print(f"{n[0]}/{len(todo)}", flush=True)

    with ThreadPoolExecutor(a.parallel) as ex:
        list(ex.map(one, todo))
    print("finished", flush=True)


if __name__ == "__main__":
    main()

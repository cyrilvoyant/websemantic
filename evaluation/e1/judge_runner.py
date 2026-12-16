"""Second LLM judge: run blind judge prompts on any OpenAI-compatible endpoint (local vLLM or online API). Standard library only.

    python judge_runner.py prompts-calibration.jsonl results-calibration.jsonl --model <name> [--url http://localhost:8000/v1]
    online: add --url <provider>/v1 --api-key-env <NAME OF THE VARIABLE HOLDING THE KEY>

Each input line is {"id": ..., "prompt": ...}; each output line is {"id", "text", "usage", "resolved_model", "error", "time"}.
Resumable: ids already answered are skipped, failed ones are run again; the server set-up is appended to <results>.run-info.jsonl. Temperature 0, one request per prompt, a few in parallel.
"""

import argparse
import json
import os
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Lock


def headers(key_env):
    h = {"Content-Type": "application/json"}
    if key_env:
        h["Authorization"] = "Bearer " + os.environ[key_env]
    return h


def call(url, model, prompt, max_tokens, temperature, key_env):
    payload = {"model": model, "messages": [{"role": "user", "content": prompt}]}
    if temperature != "none":  # some reasoning models refuse the parameter
        payload["temperature"] = float(temperature)
    if max_tokens:
        payload["max_tokens"] = max_tokens
    req = urllib.request.Request(url.rstrip("/") + "/chat/completions", data=json.dumps(payload).encode(),
                                 headers=headers(key_env))
    with urllib.request.urlopen(req, timeout=1800) as r:
        raw = json.load(r)
    return raw["choices"][0]["message"].get("content") or "", raw.get("usage"), raw.get("model")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("prompts")
    ap.add_argument("results")
    ap.add_argument("--model", required=True, help="name of the model as served by vLLM")
    ap.add_argument("--url", default="http://localhost:8000/v1")
    ap.add_argument("--max-tokens", type=int, default=8192, help="0 = not sent")
    ap.add_argument("--temperature", default="0", help="0 by default; 'none' if the model refuses the parameter")
    ap.add_argument("--api-key-env", default=None, help="name of the environment variable holding the API key")
    ap.add_argument("--parallel", type=int, default=8)
    a = ap.parse_args()
    out = Path(a.results)
    done = set()
    if out.exists():
        recs = [json.loads(l) for l in out.read_text(encoding="utf-8").splitlines() if l.strip()]
        done = {r["id"] for r in recs if r.get("text") and not r.get("error")}  # failed ones are run again
    info = {"time": time.strftime("%Y-%m-%dT%H:%M:%S"), "model_arg": a.model, "url": a.url, "max_tokens": a.max_tokens,
            "temperature": a.temperature}
    for name, path in (("vllm_version", "/version"), ("served_models", "/v1/models")):
        try:
            req = urllib.request.Request(a.url.rstrip("/").removesuffix("/v1") + path, headers=headers(a.api_key_env))
            with urllib.request.urlopen(req, timeout=30) as r:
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
                rec["text"], rec["usage"], rec["resolved_model"] = call(a.url, a.model, t["prompt"], a.max_tokens,
                                                                        a.temperature, a.api_key_env)
                rec["error"] = None
                break
            except urllib.error.HTTPError as e:
                rec["error"] = f"HTTP {e.code}: {e.read()[:300]!r}"
                if e.code not in (408, 429, 500, 502, 503, 504):
                    break  # request refused (parameter, model name, key): see the error, fix the command, run again
                time.sleep(30 * (attempt + 1))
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

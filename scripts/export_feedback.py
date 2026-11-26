"""Export chats you rated in the Gradio UI (👍 = 1, 👎 = 0) from Langfuse to a JSONL file.

Uses Langfuse's public REST API with the keys in .env (same ones the gateway uses).

    python scripts/export_feedback.py               # only  -> data/feedback/feedback_good.jsonl
    python scripts/export_feedback.py --value 0     # only  -> data/feedback/feedback_bad.jsonl
    python scripts/export_feedback.py --value all   # both

Each line: trace_id, rating, timestamp, query (PII-masked), reply, raw model output, tool calls, mode, guardrail.
"""
import argparse
import json
import os
from pathlib import Path

import httpx
from dotenv import load_dotenv

load_dotenv()
HOST = os.getenv("LANGFUSE_HOST", "https://cloud.langfuse.com").rstrip("/")
AUTH = (os.environ["LANGFUSE_PUBLIC_KEY"], os.environ["LANGFUSE_SECRET_KEY"])


def get(client, path, **params):
    r = client.get(f"{HOST}{path}", params={k: v for k, v in params.items() if v is not None})
    r.raise_for_status()
    return r.json()


def feedback_scores(client, value):
    """All user_feedback scores, page by page (optionally only value 1 or 0)."""
    page = 1
    while True:
        res = get(client, "/api/public/scores", name="user_feedback", page=page, limit=100,
                  value=value, operator="=" if value is not None else None)
        yield from res["data"]
        if page >= res["meta"]["totalPages"]:
            break
        page += 1


def row_from_trace(trace, score):
    obs = {o.get("name"): o for o in trace.get("observations", [])}
    model_obs = obs.get("toolcaller") or {}          # the LLM call ("generation") inside call_model
    validate_obs = obs.get("validate") or {}
    meta = trace.get("metadata") or {}
    return {
        "trace_id": trace["id"],
        "rating": score["value"],                     # 1 = 👍, 0 = 👎
        "comment": score.get("comment"),
        "timestamp": trace.get("timestamp"),
        "query": (trace.get("input") or {}).get("query"),     # masked: no real PII
        "reply": (trace.get("output") or {}).get("reply"),
        "raw_model_output": (model_obs.get("output") or {}).get("content")
                            if isinstance(model_obs.get("output"), dict) else model_obs.get("output"),
        "tool_calls": (validate_obs.get("output") or {}).get("tool_calls"),
        "path": meta.get("path"),
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--value", default="1", choices=["1", "0", "all"])
    ap.add_argument("--out", default=None)
    args = ap.parse_args()

    value = None if args.value == "all" else float(args.value)
    name = {"1": "good", "0": "bad", "all": "all"}[args.value]
    out = Path(args.out or f"data/feedback/feedback_{name}.jsonl")
    out.parent.mkdir(parents=True, exist_ok=True)

    seen, rows = set(), []
    with httpx.Client(auth=AUTH, timeout=30) as client:
        for score in feedback_scores(client, value):
            tid = score.get("traceId")
            if not tid or tid in seen:                # clicked twice -> keep one
                continue
            seen.add(tid)
            rows.append(row_from_trace(get(client, f"/api/public/traces/{tid}"), score))

    with out.open("w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    print(f"{len(rows)} rated chats -> {out}")


if __name__ == "__main__":
    main()

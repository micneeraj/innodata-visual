"""Vision model client, response parsing and deterministic grading.

Each request is independent: one image, one question, no history.
Statuses recorded per request:
  ok           - JSON with a string "city" field was returned
  refusal      - the API blocked the prompt or the candidate for safety/policy reasons
  unparseable  - a response arrived but no usable {"city": ...} JSON could be read
                 (including truncation at MAX_TOKENS and empty text)
  api_error    - no usable response after the retry budget (HTTP or network failure)
"""
import base64
import hashlib
import json
import os
import re
import time
import unicodedata
import urllib.error
import urllib.request
import uuid
from datetime import datetime, timezone

from . import config

REFUSAL_FINISH_REASONS = {"SAFETY", "PROHIBITED_CONTENT", "BLOCKLIST", "SPII", "IMAGE_SAFETY"}
RESPONSE_SCHEMA = {
    "type": "OBJECT",
    "properties": {"city": {"type": "STRING"}},
    "required": ["city"],
}

# Explicit aliases applied after normalisation (model answer -> canonical form).
ALIASES = {
    "nyc": "new york",
    "la": "los angeles",
    "sf": "san francisco",
    "philly": "philadelphia",
    "dc": "washington",
}
_DESIGNATOR_WORDS = ("city", "town", "village", "borough", "municipality", "cdp", "township")


def normalise_name(text):
    """Deterministic normalisation used for grading both expected and model answers."""
    s = unicodedata.normalize("NFKD", str(text)).encode("ascii", "ignore").decode().lower()
    s = s.replace("&", " and ")
    s = re.sub(r"\bst\.?\s+", "saint ", s)
    s = re.sub(r"\bste\.?\s+", "sainte ", s)
    s = re.sub(r"\bft\.?\s+", "fort ", s)
    s = re.sub(r"[^a-z0-9 ]+", " ", s)
    s = re.sub(r"\s+", " ", s).strip()
    s = re.sub(r"^the ", "", s)
    changed = True
    while changed:  # strip trailing place designators such as "city" or "town"
        changed = False
        for w in _DESIGNATOR_WORDS:
            if s.endswith(" " + w) and len(s) > len(w) + 1:
                s = s[: -(len(w) + 1)].strip()
                changed = True
    return ALIASES.get(s, s)


def grade(expected, status, answer):
    """Return dict with scored, correct and reason. Only api_error (and not_run) are unscored."""
    if status in ("api_error", "not_run"):
        return {"scored": False, "correct": None, "reason": status}
    if status != "ok":
        return {"scored": True, "correct": False, "reason": status}
    if normalise_name(answer) == normalise_name(expected):
        return {"scored": True, "correct": True, "reason": "match"}
    return {"scored": True, "correct": False, "reason": "wrong_answer"}


def load_api_key():
    """Environment variables first, then the .env file in the project folder.
    Returns (variable_name, key, source). Uses the first of the three names found."""
    names = ["GEMINI_API_KEY", "OPENAI_API_KEY", "ANTHROPIC_API_KEY"]
    for name in names:
        if os.environ.get(name):
            return name, os.environ[name], "environment"
    env_file = config.ROOT / ".env"
    if env_file.exists():
        found = {}
        for line in env_file.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, v = line.split("=", 1)
            found[k.strip()] = v.strip().strip('"').strip("'")
        for name in names:
            if found.get(name):
                return name, found[name], ".env file"
    raise RuntimeError("No GEMINI_API_KEY, OPENAI_API_KEY or ANTHROPIC_API_KEY found.")


def prompt_text(question):
    return config.ANSWER_PROMPT.format(question=question)


def prompt_hash():
    return hashlib.sha256(json.dumps({
        "prompt": config.ANSWER_PROMPT, "model": config.MODEL_ID,
        "temperature": config.TEMPERATURE, "schema": RESPONSE_SCHEMA,
        "max_tokens": config.MAX_OUTPUT_TOKENS,
    }, sort_keys=True).encode()).hexdigest()[:16]


def _build_payload(image_bytes, question):
    return {
        "contents": [{
            "role": "user",
            "parts": [
                {"inline_data": {"mime_type": "image/png",
                                 "data": base64.b64encode(image_bytes).decode()}},
                {"text": prompt_text(question)},
            ],
        }],
        "generationConfig": {
            "temperature": config.TEMPERATURE,
            "maxOutputTokens": config.MAX_OUTPUT_TOKENS,
            "responseMimeType": "application/json",
            "responseSchema": RESPONSE_SCHEMA,
            "thinkingConfig": {"thinkingBudget": 0},
        },
    }


def _post(payload, api_key):
    req = urllib.request.Request(
        config.API_URL,
        data=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json", "x-goog-api-key": api_key},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=config.REQUEST_TIMEOUT) as resp:
            return resp.status, json.loads(resp.read().decode("utf-8")), None
    except urllib.error.HTTPError as e:
        detail = e.read().decode("utf-8", "replace")[:300]
        return e.code, None, detail
    except Exception as e:  # network, timeout, DNS
        return None, None, f"{type(e).__name__}: {e}"


def parse_response(data):
    """Turn a successful HTTP body into (status, answer, finish_reason, raw_text)."""
    feedback = data.get("promptFeedback") or {}
    if feedback.get("blockReason"):
        return "refusal", None, feedback["blockReason"], ""
    candidates = data.get("candidates") or []
    if not candidates:
        return "unparseable", None, "NO_CANDIDATES", ""
    cand = candidates[0]
    finish = cand.get("finishReason")
    if finish in REFUSAL_FINISH_REASONS:
        return "refusal", None, finish, ""
    parts = (cand.get("content") or {}).get("parts") or []
    text = "".join(p.get("text", "") for p in parts if not p.get("thought"))
    if not text.strip():
        return "unparseable", None, finish, text
    try:
        obj = json.loads(text)
    except json.JSONDecodeError:
        return "unparseable", None, finish, text
    if not isinstance(obj, dict) or not isinstance(obj.get("city"), str):
        return "unparseable", None, finish, text
    return "ok", obj["city"].strip(), finish, text


def ask_model(image_path, question, api_key, sleep=time.sleep):
    """One fresh request with up to MAX_RETRIES retries on transient failures."""
    image_bytes = image_path.read_bytes()
    payload = _build_payload(image_bytes, question)
    attempts = 0
    last_detail = None
    while True:
        attempts += 1
        http_status, data, detail = _post(payload, api_key)
        if http_status == 200 and data is not None:
            status, answer, finish, raw = parse_response(data)
            usage = data.get("usageMetadata", {})
            return {"status": status, "answer": answer, "finish_reason": finish,
                    "raw_text": raw, "http_status": 200, "attempts": attempts,
                    "error_detail": None, "usage": usage,
                    "response_id": data.get("responseId")}
        last_detail = detail
        retryable = http_status is None or http_status in config.RETRYABLE_HTTP
        if not retryable or attempts > config.MAX_RETRIES:
            return {"status": "api_error", "answer": None, "finish_reason": None,
                    "raw_text": "", "http_status": http_status, "attempts": attempts,
                    "error_detail": last_detail, "usage": {}, "response_id": None}
        sleep(config.BACKOFF_SECONDS[min(attempts - 1, len(config.BACKOFF_SECONDS) - 1)])


def new_record(case, level, result):
    return {
        "request_id": str(uuid.uuid4()),
        "case_id": case["case_id"],
        "level": level,
        "provider": config.PROVIDER,
        "model": config.MODEL_ID,
        "temperature": config.TEMPERATURE,
        "prompt_hash": prompt_hash(),
        "question": case["question"],
        "prompt": prompt_text(case["question"]),
        "timestamp_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        **result,
    }

"""Three ways to answer the same closed-set questions.

Every backend takes the same arguments as the Decisions API -- one shared
`input` string and a `questions` dict of noul / choice / score specs -- and
returns the same answer shape, so the benchmark and the agent can swap them.

  decisions  POST /v1beta/decisions, model gemini-decision-2 (scores options,
             returns probabilities; no text generation)
  gemma      Gemma 4 E2B on a local llama-server, JSON constrained to the
             allowed answers
  gemma_qf     same, with the questions ahead of the ticket so the server's
               prompt cache covers them
  gemma_probs  same model and prompt order, no text generated: one read per
               question of the probabilities of the allowed answer labels
  gemma_jp, gemma_jp_qf  the JSON answers of gemma / gemma_qf, with only the
               values read, as probabilities
  flashlite  Gemini 3.5 Flash-Lite via generateContent, JSON constrained the same way
  flash      Gemini 3.8 Flash, same
  hydrogen   Gemini 4 Hydrogen, same

REST is used for the Decisions API so latency stays comparable across runs. The
SDK's client.decisions (google-genai>=3.2) also works: google-adk 2.16.1 accepts
google-genai>=2.34,<4.
"""

from __future__ import annotations

import json
import math
import os
import time
from functools import lru_cache
from pathlib import Path

import httpx

API = "https://generativelanguage.googleapis.com/v1beta"
DECISION_MODEL = os.environ.get("DECISION_MODEL", "gemini-decision-2")
FLASHLITE_MODEL = os.environ.get("FLASHLITE_MODEL", "gemini-3.5-flash-lite")
FLASH_MODEL = os.environ.get("FLASH_MODEL", "gemini-3.8-flash")
HYDROGEN_MODEL = os.environ.get("HYDROGEN_MODEL", "gemini-4-hydrogen")
GEMMA_URL = os.environ.get("GEMMA_URL", "http://127.0.0.1:8080")
# Scale of adapter 0 on servers started with --lora; unset sends no "lora" field.
GEMMA_LORA = os.environ.get("GEMMA_LORA")

_http = httpx.Client(timeout=120)


def api_key() -> str:
    key = os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY")
    if not key:
        f = Path.home() / "gemini.key"
        if f.exists():
            key = f.read_text().strip()
    if not key:
        raise RuntimeError("set GEMINI_API_KEY (or put it in ~/gemini.key)")
    return key


# --------------------------------------------------------------------------
# 1. Decisions API
# --------------------------------------------------------------------------
def decisions(input_text: str, questions: dict, model: str | None = None) -> dict:
    """Returns {"answers": {...}, "usage": {...}, "latency_s": float}."""
    t0 = time.perf_counter()
    r = _http.post(
        f"{API}/decisions",
        headers={"x-goog-api-key": api_key()},
        json={"model": model or DECISION_MODEL, "input": input_text, "questions": questions},
    )
    dt = time.perf_counter() - t0
    if r.status_code != 200:
        raise RuntimeError(f"decisions {r.status_code}: {r.text[:400]}")
    out = r.json()
    out["latency_s"] = dt
    return out


# --------------------------------------------------------------------------
# Shared prompt + schema for the two generative backends
# --------------------------------------------------------------------------
def _options(q: dict) -> list:
    if q["type"] == "noul":
        return [True, False]
    if q["type"] == "choice":
        return list(q["criteria"].keys())
    return list(range(len(q["criteria"])))  # score: level indices


def _prompt(input_text: str, questions: dict) -> str:
    lines = [
        "Read the INPUT and answer every question. Reply with JSON only.",
        "",
        "INPUT:",
        input_text,
        "",
        "QUESTIONS:",
    ]
    for key, q in questions.items():
        lines.append(f'- "{key}": {q["instructions"]}')
        if q["type"] == "noul":
            c = q.get("criteria") or {}
            lines.append("    answer true or false")
            if c.get("true_description"):
                lines.append(f"    true = {c['true_description']}")
            if c.get("false_description"):
                lines.append(f"    false = {c['false_description']}")
        elif q["type"] == "choice":
            lines.append("    answer exactly one of:")
            for opt, desc in q["criteria"].items():
                lines.append(f'      "{opt}"' + (f": {desc}" if desc else ""))
        else:
            lines.append("    answer the level number:")
            for i, desc in enumerate(q["criteria"]):
                lines.append(f"      {i} = {desc}")
    return "\n".join(lines)


def _schema(questions: dict) -> dict:
    props = {}
    for key, q in questions.items():
        if q["type"] == "noul":
            props[key] = {"type": "boolean"}
        elif q["type"] == "choice":
            props[key] = {"type": "string", "enum": _options(q)}
        else:
            props[key] = {"type": "integer", "enum": _options(q)}
    return {
        "type": "object",
        "properties": props,
        "required": list(questions),
        "additionalProperties": False,
    }


def _to_answers(raw: dict, questions: dict) -> dict:
    """Map a generated JSON object onto the Decisions answer shape.

    Generative backends give one pick and no probabilities, so noul becomes
    1.0 / 0.0 and confidence is None.
    """
    answers = {}
    for key, q in questions.items():
        v = raw.get(key)
        if q["type"] == "noul":
            answers[key] = {"type": "noul", "noul": 1.0 if v else 0.0, "confidence": None}
        elif q["type"] == "choice":
            answers[key] = {"type": "choice", "choice": v, "confidence": None}
        else:
            answers[key] = {"type": "score", "score": v, "confidence": None}
    return answers


# --------------------------------------------------------------------------
# 2. Gemma 4 E2B on llama-server (OpenAI-compatible chat endpoint)
# --------------------------------------------------------------------------
def gemma(input_text: str, questions: dict, prompt: str | None = None) -> dict:
    t0 = time.perf_counter()
    r = _http.post(
        f"{GEMMA_URL}/v1/chat/completions",
        json={
            "messages": [{"role": "user", "content": prompt or _prompt(input_text, questions)}],
            "temperature": 0,
            "max_tokens": 64 + 16 * len(questions),
            "response_format": {
                "type": "json_schema",
                "json_schema": {"name": "answers", "schema": _schema(questions)},
            },
            "chat_template_kwargs": {"enable_thinking": False},
            **_lora(),
        },
    )
    dt = time.perf_counter() - t0
    r.raise_for_status()
    body = r.json()
    raw = json.loads(body["choices"][0]["message"]["content"])
    u = body.get("usage", {})
    return {
        "answers": _to_answers(raw, questions),
        "usage": {
            "total_input_tokens": u.get("prompt_tokens"),
            "total_output_tokens": u.get("completion_tokens"),
        },
        "latency_s": dt,
    }


def _lora() -> dict:
    return {} if GEMMA_LORA is None else {"lora": [{"id": 0, "scale": float(GEMMA_LORA)}]}


def _questions_first(questions: dict) -> str:
    """Everything that does not change between tickets, as one prefix."""
    return _prompt("\0", questions).split("QUESTIONS:\n", 1)[1]


def _qf_prompt(input_text: str, questions: dict) -> str:
    return ("Read the INPUT at the end and answer every question. Reply with JSON only.\n\n"
            f"QUESTIONS:\n{_questions_first(questions)}\n\nINPUT:\n{input_text}")


def gemma_qf(input_text: str, questions: dict) -> dict:
    return gemma(input_text, questions, _qf_prompt(input_text, questions))


# --------------------------------------------------------------------------
# 2b. The same Gemma, read by label probabilities instead of generating text
# --------------------------------------------------------------------------
LETTERS = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"


def _labels(q: dict) -> dict:
    """Single-token label shown to the model -> option it stands for."""
    if q["type"] == "noul":
        return {"yes": True, "no": False}
    if q["type"] == "choice":
        if len(q["criteria"]) > len(LETTERS):
            raise ValueError("more options than letters")
        return dict(zip(LETTERS, q["criteria"], strict=False))
    return {str(i): i for i in range(len(q["criteria"]))}


def _label_prompt(input_text: str, questions: dict, key: str) -> str:
    lines = ["Read the INPUT, then answer one of these questions with its label only.", ""]
    for k, q in questions.items():
        lines.append(f"{k}: {q['instructions']}")
        c = q.get("criteria") or {}
        if q["type"] == "noul":
            desc = {"yes": c.get("true_description"), "no": c.get("false_description")}
        elif q["type"] == "choice":
            desc = {lab: f"{opt}. {c[opt] or ''}".strip() for lab, opt in _labels(q).items()}
        else:
            desc = dict(enumerate(c))
        lines += [f"  {lab} = {d}" if d else f"  {lab}" for lab, d in desc.items()]
    return "\n".join([*lines, "", "INPUT:", input_text, "", f"Answer the question: {key}"])


def _label_probs(top: list, labels: dict) -> dict:
    """Softmax over the allowed labels only. A label outside the returned top-N gets 0."""
    lp = {t["token"]: t["logprob"] for t in reversed(top)}
    raw = {opt: math.exp(lp[lab]) if lab in lp else 0.0 for lab, opt in labels.items()}
    total = sum(raw.values())
    if not total:
        raise RuntimeError("no allowed label among the returned tokens")
    return {opt: p / total for opt, p in raw.items()}


def gemma_probs(input_text: str, questions: dict) -> dict:
    t0 = time.perf_counter()
    answers, n_in, n_eval, mass = {}, 0, 0, {}
    for key, q in questions.items():
        r = _http.post(f"{GEMMA_URL}/apply-template", json={
            "messages": [{"role": "user", "content": _label_prompt(input_text, questions, key)}],
            "chat_template_kwargs": {"enable_thinking": False}})
        r.raise_for_status()
        labels = _labels(q)
        p, body = _read(r.json()["prompt"], labels)
        top = body["completion_probabilities"][0]["top_logprobs"]
        mass[key] = sum(math.exp(t["logprob"]) for t in top if t["token"] in labels)
        n_in += body["tokens_evaluated"]
        n_eval += body["timings"]["prompt_n"]
        answers[key] = _to_answer(q, p)
    return {"answers": answers,
            "usage": {"total_input_tokens": n_in, "total_output_tokens": 0,
                      "evaluated_input_tokens": n_eval, "label_mass": mass},
            "latency_s": time.perf_counter() - t0}


# --------------------------------------------------------------------------
# 2c. Label probabilities read inside the JSON answer Gemma would have written
# --------------------------------------------------------------------------
def _json_slot(key: str, q: dict, first: bool) -> tuple[str, dict, str]:
    """(text up to the value, value text -> option, text after the value)."""
    head = ("{\n  " if first else ",\n  ") + f'"{key}":'
    if q["type"] == "noul":
        return head, {" true": True, " false": False}, ""
    if q["type"] == "choice":
        return head + ' "', {o: o for o in q["criteria"]}, '"'
    return head + " ", {str(i): i for i in range(len(q["criteria"]))}, ""


def _read(prompt: str, labels: dict) -> tuple[dict, dict]:
    r = _http.post(f"{GEMMA_URL}/completion", json={
        "prompt": prompt, "n_predict": 1, "n_probs": 200, "temperature": 0,
        "cache_prompt": True, **_lora()})
    r.raise_for_status()
    body = r.json()
    return _label_probs(body["completion_probabilities"][0]["top_logprobs"], labels), body


def _shared_start(pieces: dict, tail: str) -> str:
    """Opening text every value has in common, in whole tokens."""
    v, seq = next(iter(pieces.items()))
    n = len(v + tail) - len("".join(seq))
    if n < 0 or not (v + tail).endswith("".join(seq)):
        raise RuntimeError(f"tokens of {v!r} start before the value")
    return v[:n]


@lru_cache(maxsize=256)
def _pieces(head: str, values: tuple, tail: str) -> dict:
    """value -> its tokens, as the model sees them after `head`."""
    def tok(text):
        r = _http.post(f"{GEMMA_URL}/tokenize", json={"content": text, "with_pieces": True})
        r.raise_for_status()
        return [t["piece"] for t in r.json()["tokens"]]
    seqs = {v: tok(head + v + tail) for v in values}
    first = next(iter(seqs.values()))
    n = next((i for i in range(len(first)) if len({tuple(x[: i + 1]) for x in seqs.values()}) > 1), 0)
    return {v: tuple(x[n:]) for v, x in seqs.items()}


def _read_values(prompt: str, pieces: dict) -> tuple[dict, int, int]:
    """Probability of each value. Values that share their opening tokens take one more read per shared opening.
    Returns (value -> probability, prompt tokens, tokens evaluated)."""
    out, n_in, n_eval, todo = {}, 0, 0, [("", 1.0, pieces)]
    while todo:
        done, mass, group = todo.pop()
        heads = {}
        for v, seq in group.items():
            heads.setdefault(seq[0] if seq else "", {})[v] = seq[1:]
        if len(heads) == 1 and len(group) > 1:  # no choice at this token
            (h, sub), = heads.items()
            todo.append((done + h, mass, sub))
            continue
        p, body = _read(prompt + done, {h: h for h in heads})
        n_in += body["tokens_evaluated"]
        n_eval += body["timings"]["prompt_n"]
        for h, sub in heads.items():
            if len(sub) == 1:
                out[next(iter(sub))] = mass * p[h]
            elif mass * p[h] < 1e-4:  # too unlikely to be worth splitting
                out |= dict.fromkeys(sub, mass * p[h] / len(sub))
            else:
                todo.append((done + h, mass * p[h], sub))
    return out, n_in, n_eval


def _to_answer(q: dict, p: dict) -> dict:
    a = {"type": q["type"], "confidence": max(p.values())}
    if q["type"] == "noul":
        return a | {"noul": p[True]}
    if q["type"] == "choice":
        return a | {"choice": max(p, key=p.get), "probabilities": p}
    return a | {"score": sum(i * v for i, v in p.items()), "probabilities": p}


def gemma_jp(input_text: str, questions: dict, user: str | None = None) -> dict:
    """Same prompt and same JSON as gemma(), but the fixed text is supplied and only the
    values are read, one forward pass each. Each pick is written in before the next read,
    so the answers are the ones gemma() generates, with probabilities."""
    t0 = time.perf_counter()
    r = _http.post(f"{GEMMA_URL}/apply-template", json={
        "messages": [{"role": "user", "content": user or _prompt(input_text, questions)}],
        "chat_template_kwargs": {"enable_thinking": False}})
    r.raise_for_status()
    prompt = r.json()["prompt"]
    answers, n_in, n_eval = {}, 0, 0
    for i, (key, q) in enumerate(questions.items()):
        head, values, tail = _json_slot(key, q, first=i == 0)
        pieces = _pieces(head, tuple(values), tail)
        shared = _shared_start(pieces, tail)
        prompt += head + shared
        by_value, a_in, a_eval = _read_values(prompt, pieces)
        n_in += a_in
        n_eval += a_eval
        best = max(by_value, key=by_value.get)
        answers[key] = _to_answer(q, {values[v]: x for v, x in by_value.items()})
        prompt += best[len(shared):] + tail
    return {"answers": answers,
            "usage": {"total_input_tokens": n_in, "total_output_tokens": 0, "evaluated_input_tokens": n_eval},
            "latency_s": time.perf_counter() - t0}


def gemma_jp_qf(input_text: str, questions: dict) -> dict:
    return gemma_jp(input_text, questions, _qf_prompt(input_text, questions))


# --------------------------------------------------------------------------
# 3. Generative Gemini models, same prompt and schema as Gemma
# --------------------------------------------------------------------------
def gemini(model: str, input_text: str, questions: dict, thinking: str = "minimal") -> dict:
    t0 = time.perf_counter()
    r = _http.post(
        f"{API}/models/{model}:generateContent",
        headers={"x-goog-api-key": api_key()},
        json={
            "contents": [{"role": "user", "parts": [{"text": _prompt(input_text, questions)}]}],
            "generationConfig": {
                "temperature": 0,
                "responseMimeType": "application/json",
                "responseJsonSchema": _schema(questions),
                "thinkingConfig": {"thinkingLevel": thinking},
            },
        },
    )
    dt = time.perf_counter() - t0
    if r.status_code != 200:
        raise RuntimeError(f"{model} {r.status_code}: {r.text[:400]}")
    body = r.json()
    text = "".join(p.get("text", "") for p in body["candidates"][0]["content"]["parts"])
    u = body.get("usageMetadata", {})
    return {
        "answers": _to_answers(json.loads(text), questions),
        "usage": {
            "total_input_tokens": u.get("promptTokenCount"),
            "total_output_tokens": (u.get("candidatesTokenCount") or 0)
            + (u.get("thoughtsTokenCount") or 0),
        },
        "latency_s": dt,
    }


def flashlite(input_text: str, questions: dict) -> dict:
    return gemini(FLASHLITE_MODEL, input_text, questions)


# 3.8 Flash and 4 Hydrogen reject "minimal"; "low" is the lowest level they accept.
def flash(input_text: str, questions: dict) -> dict:
    return gemini(FLASH_MODEL, input_text, questions, thinking="low")


def hydrogen(input_text: str, questions: dict) -> dict:
    return gemini(HYDROGEN_MODEL, input_text, questions, thinking="low")


def decisions1(input_text: str, questions: dict) -> dict:
    return decisions(input_text, questions, "gemini-decision-1")


def decisions2(input_text: str, questions: dict) -> dict:
    return decisions(input_text, questions, "gemini-decision-2")


# "decisions" follows DECISION_MODEL; decisions1/decisions2 pin a version, so one
# run can interleave both.
BACKENDS = {"decisions": decisions, "decisions1": decisions1, "decisions2": decisions2,
            "gemma": gemma, "gemma_qf": gemma_qf,
            "gemma_probs": gemma_probs, "gemma_jp": gemma_jp, "gemma_jp_qf": gemma_jp_qf,
            "flashlite": flashlite, "flash": flash, "hydrogen": hydrogen}


def pick(answer: dict):
    """The single answer a backend committed to, comparable across backends."""
    t = answer["type"]
    if t == "noul":
        return answer["noul"] >= 0.5
    if t == "choice":
        return answer["choice"]
    # score: Decisions returns a probability-weighted mean; take the most likely level
    if answer.get("probabilities"):
        return int(max(answer["probabilities"], key=answer["probabilities"].get))
    return int(answer["score"])

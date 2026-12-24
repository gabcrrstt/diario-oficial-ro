"""Resumo curto por diário: GitHub Models (gpt-4o-mini) com cache e fallback extrativo."""
import json
import re
import sys
import time
import urllib.error
import urllib.request

ENDPOINT = "https://models.github.ai/inference/chat/completions"
MODEL = "openai/gpt-4o-mini"
PROMPT = (
    "Você resume trechos de diários oficiais municipais de Rondônia para cidadãos. "
    "Em até 2 frases curtas em português, diga o que os trechos anunciam (órgão, objeto, valores "
    "ou prazos se aparecerem). Não invente nada que não esteja nos trechos."
)


class RateLimited(Exception):
    pass


def extractive_summary(excerpts: list[str], max_chars: int = 280) -> str:
    """Primeiras frases informativas dos trechos, sem cabeçalhos em caixa-alta."""
    picked, total = [], 0
    for ex in excerpts:
        for sent in re.split(r"(?<=[.;!?])\s+", ex):
            s = sent.strip()
            letters = [c for c in s if c.isalpha()]
            if len(s) < 40 or not letters:
                continue
            if sum(c.isupper() for c in letters) / len(letters) > 0.6:
                continue  # cabeçalho em maiúsculas
            if total + len(s) > max_chars:
                return " ".join(picked) if picked else s[: max_chars - 1] + "…"
            picked.append(s)
            total += len(s) + 1
    return " ".join(picked)


def ai_summary(excerpts: list[str], token: str, timeout: int = 40) -> str:
    body = json.dumps({
        "model": MODEL, "temperature": 0.2, "max_tokens": 160,
        "messages": [{"role": "system", "content": PROMPT},
                     {"role": "user", "content": "\n\n".join(excerpts)[:3500]}],
    }).encode()
    req = urllib.request.Request(ENDPOINT, data=body, headers={
        "Authorization": f"Bearer {token}", "Content-Type": "application/json",
        "Accept": "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28",
        "User-Agent": "diario-oficial-ro"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            data = json.load(r)
    except urllib.error.HTTPError as e:
        if e.code == 429:
            raise RateLimited from e
        raise
    return data["choices"][0]["message"]["content"].strip()


def summarize_all(records: list[dict], cache: dict, token: str | None,
                  max_new: int = 30, pause: float = 5.0, ai=ai_summary) -> dict:
    """Preenche `cache[id]` = {text, kind: ai|extrativo}. Cada diário recebe resumo de IA uma vez.

    Entradas 'ai' nunca são refeitas. Entradas 'extrativo' são tentadas de novo com IA
    (dentro do limite max_new por execução). Após um 429 a IA é desligada na execução.
    """
    budget, use_ai = max_new, bool(token)
    for rec in records:
        cur = cache.get(rec["id"])
        if (cur and cur["kind"] == "ai") or not rec["excerpts"]:
            continue
        if use_ai and budget > 0:
            budget -= 1
            try:
                cache[rec["id"]] = {"text": ai(rec["excerpts"], token), "kind": "ai",
                                    "model": MODEL}
                time.sleep(pause)
                continue
            except RateLimited:
                use_ai = False
            except Exception as e:  # falha pontual: cai no extrativo
                print(f"IA falhou ({type(e).__name__}: {str(e)[:120]})", file=sys.stderr)
        if not cur:
            text = extractive_summary(rec["excerpts"])
            if text:
                cache[rec["id"]] = {"text": text, "kind": "extrativo"}
    return cache

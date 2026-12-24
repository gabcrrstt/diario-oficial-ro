"""Busca diários recentes, etiqueta, resume e escreve docs/data/*.json e docs/rss/*.xml."""
import json
import os
import sys
import time
from datetime import UTC, datetime
from pathlib import Path

from . import api
from .parse import is_letterhead, merge, parse_gazette
from .rss import SITE, build_feed
from .summarize import summarize_all
from .tags import LABELS, TOPICS, tag_text

DOCS = Path("docs")
KEEP = 600  # diários guardados no índice (os mais recentes)
# "" = diários mais recentes sem filtro; os demais usam o termo como querystring da API
SEARCH_TERMS = {"": "", "licitacao": "licitação", "nomeacao": "nomeação", "saude": "saúde",
                "educacao": "educação", "obras": "obras"}


def load(path: Path, default):
    return json.loads(path.read_text()) if path.exists() else default


def coverage() -> list[dict]:
    """Para cada município de RO: tem diário na API? Falhas ficam como 'error'."""
    rows = []
    for c in api.ro_cities():
        row = {"territory_id": c["territory_id"], "city": c["territory_name"],
               "total": None, "latest": None}
        try:
            g = api.get("/gazettes", {"territory_ids": c["territory_id"], "size": 1,
                                      "sort_by": "descending_date"}, retries=2, timeout=40)
            row["total"] = g["total_gazettes"]
            row["latest"] = g["gazettes"][0]["date"] if g["gazettes"] else None
        except Exception as e:
            row["error"] = type(e).__name__
        rows.append(row)
        time.sleep(api.DELAY)
    return rows


def main() -> int:
    (DOCS / "data").mkdir(parents=True, exist_ok=True)
    (DOCS / "rss").mkdir(parents=True, exist_ok=True)
    index_path = DOCS / "data" / "index.json"
    prev = load(index_path, {"gazettes": []})
    cov_path = DOCS / "data" / "coverage.json"
    cov = load(cov_path, {"cities": []})
    try:
        cov = {"checked_at": datetime.now(UTC).isoformat(timespec="seconds"),
               "cities": coverage()}
        cov_path.write_text(json.dumps(cov, ensure_ascii=False, indent=1))
    except Exception as e:
        print(f"cobertura indisponível: {e}", file=sys.stderr)
    tracked = [c["territory_id"] for c in cov["cities"] if c.get("total")]
    if not tracked:
        tracked = sorted({g["territory_id"] for g in prev["gazettes"]})

    records = {g["id"]: g for g in prev["gazettes"]}
    for g in records.values():
        g["excerpts"] = [e for e in g["excerpts"] if not is_letterhead(e)]
    ok = False
    for tid in tracked:
        for topic, term in SEARCH_TERMS.items():
            try:
                for raw in api.search(tid, term):
                    merge(records, parse_gazette(raw))
                ok = True
            except Exception as e:
                print(f"falha {tid}/{topic or 'recentes'}: {e}", file=sys.stderr)
    if not ok:
        print("API indisponível: mantendo últimos dados bons", file=sys.stderr)

    recs = sorted(records.values(), key=lambda r: (r["date"], r["id"]), reverse=True)[:KEEP]
    cache_path = DOCS / "data" / "summaries.json"
    cache = load(cache_path, {})
    token = os.environ.get("GITHUB_TOKEN") if os.environ.get("USE_AI", "1") == "1" else None
    summarize_all(recs, cache, token)
    cache_path.write_text(json.dumps(cache, ensure_ascii=False, indent=1))
    for r in recs:
        r["tags"] = tag_text(" ".join(r["excerpts"]))
        r["summary"] = cache.get(r["id"])

    now = datetime.now(UTC).isoformat(timespec="seconds")
    fetched = now if ok else prev.get("updated_at", now)
    index_path.write_text(json.dumps({"updated_at": fetched, "gazettes": recs},
                                     ensure_ascii=False, separators=(",", ":")))
    feeds = {"todos": ("Todos os diários", recs)}
    for t in TOPICS:
        feeds[t] = (f"Diários: {LABELS[t]}", [r for r in recs if t in r["tags"]])
    for name, (title, items) in feeds.items():
        (DOCS / "rss" / f"{name}.xml").write_text(build_feed(title, SITE, items[:50]))
    print(f"{len(recs)} diários, {len(tracked)} município(s) com cobertura")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

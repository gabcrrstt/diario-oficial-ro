"""Cliente mínimo da API pública do Querido Diário (https://api.queridodiario.org.br/docs)."""
import json
import time
import urllib.parse
import urllib.request

BASE = "https://api.queridodiario.org.br"
UA = "diario-oficial-ro (+https://github.com/gabcrrstt/diario-oficial-ro)"
DELAY = 2.0


def get(path: str, params: dict, retries: int = 3, timeout: int = 60) -> dict:
    url = f"{BASE}{path}?{urllib.parse.urlencode(params, doseq=True)}"
    for attempt in range(retries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return json.load(r)
        except Exception:
            if attempt == retries - 1:
                raise
            time.sleep(5 * (attempt + 1))
    raise RuntimeError("unreachable")


def ro_cities() -> list[dict]:
    """Municípios de RO (territory_id começando em 11) conhecidos pela API."""
    data = get("/cities", {"city_name": "a"})["cities"]
    seen = {c["territory_id"]: c for c in data if c["territory_id"].startswith("11")}
    return list(seen.values())


def search(territory_id: str, query: str, size: int = 30) -> list[dict]:
    time.sleep(DELAY)
    params = {"territory_ids": territory_id, "size": size, "sort_by": "descending_date",
              "excerpt_size": 500, "number_of_excerpts": 2}
    if query:
        params["querystring"] = query
    return get("/gazettes", params)["gazettes"]

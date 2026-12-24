import json
from pathlib import Path

from diario.parse import clean_excerpt, is_letterhead, merge, parse_gazette
from diario.rss import build_feed
from diario.summarize import RateLimited, extractive_summary, summarize_all
from diario.tags import fold, tag_text

FIX = json.loads((Path(__file__).parent / "fixtures" / "gazettes.json").read_text())


def test_clean_excerpt_removes_layout_markers_and_whitespace():
    raw = "AVISO\n<#E.G.B#31897#4#35422/>\nPREGÃO   ELETRÔNICO\n\nN° 070"
    assert clean_excerpt(raw) == "AVISO PREGÃO ELETRÔNICO N° 070"


def test_clean_excerpt_joins_hyphenated_line_breaks():
    assert clean_excerpt("regis-\ntro de preços") == "registro de preços"


def test_parse_gazette_fields_and_stable_id():
    rec = parse_gazette(FIX["gazettes"][0])
    assert rec["city"] == "Jaru" and rec["territory_id"] == "1100114"
    assert rec["date"] == "2026-06-02" and rec["extra"] is False
    assert "<#" not in " ".join(rec["excerpts"])
    assert rec["id"] == parse_gazette(FIX["gazettes"][0])["id"]
    assert len(rec["id"]) == 12


def test_merge_combines_excerpts_without_duplicates():
    a = parse_gazette(FIX["gazettes"][0])
    b = dict(a, excerpts=[a["excerpts"][0], "outro trecho sobre obras"])
    store = {}
    merge(store, a)
    merge(store, b)
    assert len(store) == 1
    assert store[a["id"]]["excerpts"].count(a["excerpts"][0]) == 1
    assert "outro trecho sobre obras" in store[a["id"]]["excerpts"]


def test_fold_removes_accents():
    assert fold("Licitação NOMEAÇÃO") == "licitacao nomeacao"


def test_tags_from_fixture_and_synthetic_text():
    rec = parse_gazette(FIX["gazettes"][0])
    tags = tag_text(" ".join(rec["excerpts"]))
    assert "licitacao" in tags and "saude" in tags
    assert tag_text("Portaria exonera o servidor do cargo em comissão") == ["nomeacao"]
    assert tag_text("Reforma da escola municipal e pavimentação") == ["educacao", "obras"]
    assert tag_text("Texto sem relação nenhuma") == []


def test_tags_do_not_match_inside_words():
    assert "saude" not in tag_text("Aviso: a consulta é pelo sustento familiar")


def test_extractive_summary_skips_uppercase_headers_and_limits_size():
    ex = ["AVISO DE LICITAÇÃO PREGÃO ELETRÔNICO Nº 070/PMJ/2026. "
          "Objeto: registro de preços para a futura aquisição de medicamentos. "
          "Valor estimado de R$ 120.000,00 para o exercício de 2026."]
    s = extractive_summary(ex, max_chars=120)
    assert s.startswith("Objeto: registro de preços")
    assert "AVISO DE LICITAÇÃO" not in s and len(s) <= 125


def test_extractive_summary_empty():
    assert extractive_summary([]) == ""


def _rec(i):
    return {"id": f"id{i}", "excerpts": [f"Trecho número {i} do diário oficial municipal de Jaru."]}


def test_summarize_uses_ai_once_and_caches():
    calls = []

    def fake(ex, token):
        calls.append(1)
        return "resumo IA"

    cache = {}
    summarize_all([_rec(1)], cache, "tok", pause=0, ai=fake)
    summarize_all([_rec(1)], cache, "tok", pause=0, ai=fake)
    assert cache["id1"]["kind"] == "ai" and len(calls) == 1


def test_summarize_falls_back_when_ai_fails():
    def boom(ex, token):
        raise OSError("sem rede")

    cache = {}
    summarize_all([_rec(1)], cache, "tok", pause=0, ai=boom)
    assert cache["id1"]["kind"] == "extrativo" and "Trecho número 1" in cache["id1"]["text"]


def test_summarize_without_token_is_extractive_and_retried_with_ai_later():
    cache = {}
    summarize_all([_rec(1)], cache, None, pause=0)
    assert cache["id1"]["kind"] == "extrativo"
    summarize_all([_rec(1)], cache, "tok", pause=0, ai=lambda e, t: "agora com IA")
    assert cache["id1"] == {"text": "agora com IA", "kind": "ai", "model": "openai/gpt-4o-mini"}


def test_summarize_stops_calling_ai_after_rate_limit():
    n = []

    def limited(ex, token):
        n.append(1)
        raise RateLimited

    cache = {}
    summarize_all([_rec(1), _rec(2), _rec(3)], cache, "tok", pause=0, ai=limited)
    assert len(n) == 1
    assert all(cache[f"id{i}"]["kind"] == "extrativo" for i in (1, 2, 3))


def test_summarize_respects_max_new():
    n = []
    cache = {}
    summarize_all([_rec(i) for i in range(5)], cache, "tok", max_new=2, pause=0,
                  ai=lambda e, t: n.append(1) or "ok")
    assert len(n) == 2 and sum(v["kind"] == "ai" for v in cache.values()) == 2


def test_rss_feed_marks_summary_and_links_original():
    rec = parse_gazette(FIX["gazettes"][0])
    rec["summary"] = {"text": "Aviso de pregão.", "kind": "ai"}
    xml = build_feed("Licitação", "https://x/", [rec])
    assert "Resumo automático (IA): Aviso de pregão." in xml
    assert rec["url"] in xml and xml.startswith("<?xml")


def test_letterhead_excerpts_are_dropped():
    head = ("Secretário Municipal de Infraestrutura Secretária Municipal de Saúde "
            "Secretária Municipal de Educação")
    assert is_letterhead(head) and not is_letterhead("Aviso de licitação da Secretaria de Saúde")
    raw = dict(FIX["gazettes"][0], excerpts=[head, "Aviso de licitação para obras."])
    assert parse_gazette(raw)["excerpts"] == ["Aviso de licitação para obras."]

"""Feeds RSS 2.0 por tópico."""
from datetime import UTC, datetime
from email.utils import format_datetime
from xml.sax.saxutils import escape

SITE = "https://gabcrrstt.github.io/diario-oficial-ro/"


def build_feed(title: str, link: str, items: list[dict]) -> str:
    out = ['<?xml version="1.0" encoding="UTF-8"?>', '<rss version="2.0"><channel>',
           f"<title>{escape(title)}</title>", f"<link>{escape(link)}</link>",
           "<description>Trechos de diários oficiais de Rondônia (Querido Diário). "
           "Resumos são automáticos.</description>", "<language>pt-BR</language>"]
    for it in items:
        d = datetime.fromisoformat(it["date"]).replace(tzinfo=UTC)
        s = it.get("summary") or {}
        label = "Resumo automático (IA): " if s.get("kind") == "ai" else "Resumo automático: "
        desc = (label + s["text"] + " ") if s.get("text") else ""
        desc += "Original: " + it["url"]
        extra = " (extra)" if it["extra"] else ""
        out.append(
            f"<item><title>{escape(it['city'])} - {it['date']}{extra}</title>"
            f"<link>{escape(it['url'])}</link><guid isPermaLink=\"false\">{it['id']}</guid>"
            f"<pubDate>{format_datetime(d)}</pubDate>"
            f"<description>{escape(desc)}</description></item>")
    out.append("</channel></rss>")
    return "\n".join(out)

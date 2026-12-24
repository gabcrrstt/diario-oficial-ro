"""Normaliza respostas da API Querido Diário em registros do índice."""
import hashlib
import re

_MARKUP = re.compile(r"<#[^>]*>")  # marcadores de diagramação do PDF, ex.: <#E.G.B#31897#4#35422/>


def clean_excerpt(text: str) -> str:
    text = _MARKUP.sub(" ", text)
    text = re.sub(r"-\n(?=[a-zà-ú])", "", text)  # hifenização de fim de linha
    return re.sub(r"\s+", " ", text).strip()


def gazette_id(url: str) -> str:
    return hashlib.sha1(url.encode()).hexdigest()[:12]


def is_letterhead(text: str) -> bool:
    """Timbre do diário (lista de secretários): casa com todos os temas e só gera ruído."""
    return text.lower().count("secretári") >= 3


def parse_gazette(raw: dict) -> dict:
    """Converte um item de /gazettes em registro. Excertos limpos e sem duplicatas."""
    excerpts = []
    for ex in raw.get("excerpts") or []:
        c = clean_excerpt(ex)
        if c and c not in excerpts and not is_letterhead(c):
            excerpts.append(c)
    return {
        "id": gazette_id(raw["url"]),
        "territory_id": raw["territory_id"],
        "city": raw["territory_name"],
        "date": raw["date"],
        "edition": raw.get("edition") or "",
        "extra": bool(raw.get("is_extra_edition")),
        "url": raw["url"],
        "txt_url": raw.get("txt_url") or "",
        "excerpts": excerpts,
    }


def merge(records: dict[str, dict], new: dict) -> None:
    """Junta excertos de buscas diferentes do mesmo diário."""
    cur = records.get(new["id"])
    if cur is None:
        records[new["id"]] = new
        return
    for ex in new["excerpts"]:
        if ex not in cur["excerpts"]:
            cur["excerpts"].append(ex)

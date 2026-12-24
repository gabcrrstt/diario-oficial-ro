"""Classificação por tópico com palavras-chave (sem acentos, minúsculas)."""
import re
import unicodedata

TOPICS: dict[str, tuple[str, ...]] = {
    "licitacao": ("licitacao", "pregao", "tomada de precos", "concorrencia",
                  "dispensa de licitacao", "registro de precos", "edital", "contratacao"),
    "nomeacao": ("nomeacao", "nomear", "exoneracao", "exonerar", "portaria de designacao",
                 "designar", "cargo em comissao", "nomeia", "exonera"),
    "saude": ("saude", "semusa", "hospital", "vacina", "medicamento", "sus", "ubs", "epidemiolog"),
    "educacao": ("educacao", "semed", "escola", "professor", "merenda", "ensino", "creche",
                 "transporte escolar"),
    "obras": ("obra", "obras", "pavimentacao", "construcao", "reforma", "infraestrutura",
              "asfalto", "drenagem", "semosp"),
}

LABELS = {"licitacao": "Licitação", "nomeacao": "Nomeação", "saude": "Saúde",
          "educacao": "Educação", "obras": "Obras"}


def fold(text: str) -> str:
    """Minúsculas e sem acentos."""
    nfkd = unicodedata.normalize("NFKD", text.lower())
    return "".join(c for c in nfkd if not unicodedata.combining(c))


def tag_text(text: str) -> list[str]:
    """Tópicos cujas palavras-chave aparecem como palavra inteira (ou prefixo, p/ radicais)."""
    folded = fold(text)
    found = []
    for topic, words in TOPICS.items():
        for w in words:
            end = r"\b" if len(w) <= 4 else ""  # siglas curtas só como palavra inteira
            if re.search(rf"\b{re.escape(w)}{end}", folded):
                found.append(topic)
                break
    return found

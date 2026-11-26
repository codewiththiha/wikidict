"""FreeDict's TEI-P5 English→Russian dictionary, one <entry> per headword."""

from __future__ import annotations

import re
import tarfile
import xml.etree.ElementTree as ET
from pathlib import Path

NS = {"t": "http://www.tei-c.org/ns/1.0"}
XML_LANG = "{http://www.w3.org/XML/1998/namespace}lang"

# Affixes and symbols are not words anyone translates.
SKIP_POS = {"prefix", "suffix", "symbol"}

POS = {
    "n": "noun", "pn": "name", "adj": "adjective", "v": "verb",
    "adv": "adverb", "interjection": "interjection", "proverb": "proverb",
    "numeral": "number", "preposition": "preposition", "pronoun": "pronoun",
    "conjunction": "conjunction", "determiner": "determiner",
    "particle": "particle", "postposition": "postposition",
    "phraseologicalUnit": "phrase",
}

# Label tokens that only describe grammar; anything else marks a sense unusual.
GRAMMAR = {
    "transitive", "intransitive", "ambitransitive", "ditransitive",
    "reflexive", "ergative", "stative", "imperative", "attributive",
    "attributively", "postpositive", "conjunctive", "copulative",
    "countable", "uncountable", "plural", "singular", "in the plural",
    "in plural", "in the singular", "not comparable", "comparable",
    "collective", "relational", "particle",
    "usually", "sometimes", "often", "chiefly", "rarely", "also",
    "especially", "and", "or", "not", "_",
}

LABEL = re.compile(r"^\(([^)]*)\)")
# WikDict leaves Wiktionary links in some translations.
LINK = re.compile(r"\[\[([^|\]]+)\|([^\]]+)\]\]|\[\[([^\]]+)\]\]")


def _plain(text: str) -> str:
    """`text` with [[target|shown]] wiki-links reduced to shown."""
    out = LINK.sub(lambda m: m.group(2) or m.group(3) or "", text)
    return out.replace("[[", "").replace("]]", "")


def _marked(gloss: str | None) -> bool:
    """Whether a leading label says the sense is not the everyday one."""
    found = LABEL.match(gloss or "")
    if not found:
        return False
    tokens = (t.strip().lower() for t in found.group(1).split(","))
    return any(t and t not in GRAMMAR for t in tokens)


def convert(files: dict[str, Path], packs: list[dict]) -> dict:
    [pack] = packs
    with tarfile.open(files["freedict-eng-rus-2025.11.23.src.tar.xz"]) as tar:
        member = next(m for m in tar.getmembers() if m.name.endswith(".tei"))
        root = ET.fromstring(tar.extractfile(member).read())
    rows = []
    for entry in root.findall(".//t:body/t:entry", NS):
        orth = entry.find("t:form/t:orth", NS)
        word = _plain((orth.text or "").strip()) if orth is not None else ""
        pos_el = entry.find("t:gramGrp/t:pos", NS)
        code = (pos_el.text or "").strip() if pos_el is not None else ""
        if not word or code in SKIP_POS:
            continue
        pos = POS.get(code, "other") if code else None
        for sense in entry.findall("t:sense", NS):
            glosses = [(d.text or "").strip()
                       for d in sense.findall("t:sense/t:def", NS)]
            for cit in sense.findall("t:cit", NS):
                if cit.get("type") != "trans" or cit.get(XML_LANG) != "ru":
                    continue
                for quote in cit.findall("t:quote", NS):
                    target = _plain((quote.text or "").strip())
                    if not target:
                        continue
                    for gloss in glosses or [None]:
                        rows.append({"word": word, "pos": pos,
                                     "definition": target, "sense": gloss,
                                     "rank": _marked(gloss)})
    edition = root.find(".//t:edition", NS)
    version = (f"FreeDict eng-rus {edition.text}"
               if edition is not None else "FreeDict eng-rus")
    return {pack["id"]: (rows, {"version": version})}

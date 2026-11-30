"""Import extra composers from Open Opus (https://openopus.org) into ytm_classical/openopus.json.

Only composers who aren't already in composers.py, and only their orchestral and chamber works
(popular and recommended ones first), which become the composer's search terms. Run it again to
refresh the list:

    .venv/bin/python scripts/import_openopus.py
"""

import json
import re
import sys
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from difflib import SequenceMatcher
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from ytm_classical.composers import CURATED  # noqa: E402
from ytm_classical.works import norm  # noqa: E402

API = "https://api.openopus.org/"
OUT = Path(__file__).resolve().parents[1] / "ytm_classical" / "openopus.json"
EPOCHS = {
    "Medieval": "early", "Renaissance": "early", "Baroque": "baroque", "Classical": "classical",
    "Early Romantic": "romantic", "Romantic": "romantic", "Late Romantic": "romantic",
    "20th Century": "modern", "Post-War": "contemporary", "21st Century": "contemporary",
}
GENRES = ("Orchestral", "Chamber")
WORKS_PER_COMPOSER = 10
# How YouTube Music credits some of them.
ALIASES = {
    "Johann Strauss Jr": ["Johann Strauss II"],
    "Ernst von Dohnányi": ["Ernő Dohnányi", "Erno Dohnanyi"],
    "Ernest Moeran": ["E.J. Moeran", "Ernest John Moeran"],
    "Witold Lutoslawski": ["Witold Lutosławski"],
    "Dmitry Kabalevsky": ["Dmitri Kabalevsky"],
    "Mikhail Ivanovich Glinka": ["Mikhail Glinka"],
    "Carl Stamitz": ["Karl Stamitz"],
    "Eugene Ysaÿe": ["Eugène Ysaÿe"],
    "Joly Braga Santos": ["Joly Braga-Santos"],
}


def get(path: str) -> dict:
    with urllib.request.urlopen(API + path, timeout=30) as r:
        return json.load(r)


def search_term(title: str) -> str:
    """'Berceuse élégiaque, op. 42, KiV 252' -> 'Berceuse élégiaque': catalogue numbers vary by label."""
    return re.sub(r"\s*\([^)]*\)", "", title).split(",")[0].strip()


def main() -> None:
    known = [norm(n) for c in CURATED for n in (c.name, *c.aliases)]
    composers = [c for e in EPOCHS for c in get(f"composer/list/epoch/{urllib.parse.quote(e)}.json")["composers"]]
    # A near-identical name is the same person spelled differently (Dietrich/Dieterich Buxtehude);
    # J.C. and J.S. Bach score 0.81, so they stay apart.
    fresh = [c for c in composers
             if all(SequenceMatcher(None, norm(c["complete_name"]), k).ratio() < 0.85 for k in known)]

    def works(c):
        ws = get(f"work/list/composer/{c['id']}/genre/all.json").get("works") or []
        ws = [w for w in ws if w["genre"] in GENRES]
        ws.sort(key=lambda w: (w["recommended"] != "1", w["popular"] != "1"))
        terms = []
        for w in ws:
            t = search_term(w["title"])
            if t and norm(t) not in map(norm, terms):
                terms.append(t)
        return terms[:WORKS_PER_COMPOSER]

    with ThreadPoolExecutor(8) as ex:
        forms = list(ex.map(works, fresh))
    out = []
    for c, f in zip(fresh, forms):
        if len(f) < 2:
            continue
        name = c["complete_name"]
        words = name.split()
        aliases = ALIASES.get(name, [])
        if len(words) > 2 and not any(w[0].islower() for w in words[1:-1]):  # "Mikhail Ivanovich Glinka"
            aliases = [*aliases, f"{words[0]} {words[-1]}"]
        out.append({"name": name, "era": EPOCHS[c["epoch"]], "forms": f, "aliases": sorted(set(aliases))})
    OUT.write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n")
    print(f"{len(out)} composers written to {OUT}")


if __name__ == "__main__":
    main()

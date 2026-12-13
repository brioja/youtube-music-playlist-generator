"""Import extra composers from MusicBrainz (https://musicbrainz.org) into ytm_classical/musicbrainz.json.

MusicBrainz tags people "classical" and "composer". This takes the ones who aren't in composers.py or
openopus.json yet and who have at least MIN_WORKS works catalogued there (a sign they're recorded), and
keeps up to WORKS_PER_COMPOSER of their instrumental works, by title, as the composer's search terms.
MusicBrainz asks for at most one request a second, so a full run takes about an hour; answers are
cached in ~/.cache/ytm-classical/musicbrainz/, so a second run is quick. Run it again to refresh:

    .venv/bin/python scripts/import_musicbrainz.py
"""

import hashlib
import json
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from difflib import SequenceMatcher
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from ytm_classical.composers import COMPOSERS  # noqa: E402
from ytm_classical.works import norm  # noqa: E402

API = "https://musicbrainz.org/ws/2/"
HEADERS = {"User-Agent": "ytm-classical-playlist/0.1 (personal playlist tool)", "Accept": "application/json"}
OUT = Path(__file__).resolve().parents[1] / "ytm_classical" / "musicbrainz.json"
CACHE = Path.home() / ".cache" / "ytm-classical" / "musicbrainz"
QUERY = "tag:classical AND tag:composer AND type:person"
SEARCH_CAP = 400  # MusicBrainz refuses search offsets much past this, so split a bigger range by birth year
MIN_WORKS = 20
WORKS_PER_COMPOSER = 20
# Work types that are sung or staged (MusicBrainz's own type names).
VOCAL_TYPES = {"Song", "Opera", "Aria", "Mass", "Cantata", "Oratorio", "Motet", "Madrigal", "Operetta",
               "Zarzuela", "Partsong", "Song-cycle", "Chanson", "Anthem", "Hymn", "Requiem", "Lied",
               "Play", "Musical", "Audio drama", "Poem", "Prose", "Libretto", "Beijing opera", "Cantillation"}
# A movement or a number from a bigger work: "Suite, op. 25: III. Moderato", "op. 34, no. 4", "Act 2".
PART = re.compile(r":\s|\bno\.\s*\d+\s*$|\b(?:act|scene|movement)\b", re.I)


def get(path: str, **query) -> dict:
    url = API + path + "?" + urllib.parse.urlencode({**query, "fmt": "json"})
    cached = CACHE / (hashlib.sha1(url.encode()).hexdigest() + ".json")
    if cached.exists():
        return json.loads(cached.read_text())
    for attempt in range(8):
        time.sleep(1.1)
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=HEADERS), timeout=30) as r:
                data = json.load(r)
            break
        except urllib.error.HTTPError as e:
            if e.code != 503 or attempt == 7:  # 503 is MusicBrainz asking us to slow down
                raise
            time.sleep(2 * (attempt + 1))
    CACHE.mkdir(parents=True, exist_ok=True)
    cached.write_text(json.dumps(data))
    return data


def people(lo: int, hi: int) -> list[dict]:
    """Every person matching QUERY born in [lo, hi], splitting the range while it's too big to page."""
    q = f"{QUERY} AND begin:[{lo} TO {hi}]"
    first = get("artist", query=q, limit=100)
    if first["count"] > SEARCH_CAP and hi > lo:
        mid = (lo + hi) // 2
        return people(lo, mid) + people(mid + 1, hi)
    found = first["artists"]
    for offset in range(100, min(first["count"], SEARCH_CAP), 100):
        found += get("artist", query=q, limit=100, offset=offset)["artists"]
    return found


def era(year: int) -> str:
    return ("early" if year < 1600 else "baroque" if year < 1735 else "classical" if year < 1790 else
            "romantic" if year < 1870 else "modern" if year < 1930 else "contemporary")


def search_term(title: str) -> str:
    """'Violin Sonata, op. 55' -> 'Violin Sonata': catalogue numbers vary by label."""
    return re.sub(r"\s*\([^)]*\)", "", title).split(",")[0].strip()


def works(mbid: str) -> tuple[int, list[str]]:
    """How many works MusicBrainz has for this composer, and the instrumental whole works among the first
    few hundred (typed works first: MusicBrainz editors type the better-known ones)."""
    first = get("work", artist=mbid, limit=100)
    found = first["works"]
    for offset in range(100, min(first["work-count"], 300), 100):
        found += get("work", artist=mbid, limit=100, offset=offset)["works"]
    found.sort(key=lambda w: w.get("type") is None)
    terms = []
    for w in found:
        if w.get("type") in VOCAL_TYPES or PART.search(w["title"]):
            continue
        t = search_term(w["title"])
        if len(t) >= 4 and norm(t) not in map(norm, terms):
            terms.append(t)
    return first["work-count"], terms


def main() -> None:
    known = [norm(n) for c in COMPOSERS for n in (c.name, *c.aliases)]
    found = {a["id"]: a for a in people(1000, 1990)}
    print(f"{len(found)} classical composers in MusicBrainz", file=sys.stderr)
    out = []
    for i, a in enumerate(found.values(), 1):
        name = a["name"]
        if not re.fullmatch(r"[\w .'’-]+", name) or not re.search(r"[A-Za-z]", name):
            name = a.get("sort-name", "")  # a name in another script: use the Latin sort name, "Glinka, Mikhail"
            name = " ".join(reversed([p.strip() for p in name.split(",", 1)]))
        if not re.search(r"[A-Za-z]", name) or any(SequenceMatcher(None, norm(name), k).ratio() >= 0.85
                                                   for k in known):
            continue
        year = int(((a.get("life-span") or {}).get("begin") or "0")[:4] or 0)
        if not year:
            continue
        count, terms = works(a["id"])
        if i % 50 == 0:
            print(f"  … {i}/{len(found)} composers, {len(out)} kept", file=sys.stderr, flush=True)
        if count < MIN_WORKS or len(terms) < 2:
            continue
        aliases = sorted({x["name"] for x in a.get("aliases") or []
                          if re.fullmatch(r"[\w .'’-]+", x["name"]) and x["name"] != name})[:3]
        out.append({"name": name, "era": era(year), "forms": terms[:WORKS_PER_COMPOSER], "aliases": aliases,
                    "works_catalogued": count})
        known.append(norm(name))
    out.sort(key=lambda d: -d["works_catalogued"])
    OUT.write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n")
    print(f"{len(out)} composers written to {OUT}")


if __name__ == "__main__":
    main()

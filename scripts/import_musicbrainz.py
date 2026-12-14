"""Import extra composers from MusicBrainz (https://musicbrainz.org) into ytm_classical/musicbrainz.json.

MusicBrainz tags people "classical" and "composer". This takes the ones who aren't in composers.py or
openopus.json yet and who composed at least MIN_WORKS of the works catalogued there (a sign they're recorded), and
keeps up to WORKS_PER_COMPOSER of their instrumental works, by title, as the composer's search terms.
MusicBrainz asks for at most one request a second, so a full run takes one to two hours; answers are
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
from collections import Counter
from difflib import SequenceMatcher
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from ytm_classical.composers import COMPOSERS, Composer  # noqa: E402
from ytm_classical.works import norm  # noqa: E402

API = "https://musicbrainz.org/ws/2/"
HEADERS = {"User-Agent": "ytm-classical-playlist/0.1 (personal playlist tool)", "Accept": "application/json"}
OUT = Path(__file__).resolve().parents[1] / "ytm_classical" / "musicbrainz.json"
CACHE = Path.home() / ".cache" / "ytm-classical" / "musicbrainz"
QUERY = "tag:classical AND tag:composer AND type:person"
SEARCH_CAP = 400  # MusicBrainz refuses search offsets much past this, so split a bigger range by birth year
MIN_WORKS = 20
WORKS_PER_COMPOSER = 20
# Keep the best-catalogued composers only: each one adds up to WORKS_PER_COMPOSER searches to every refill.
MAX_COMPOSERS = 300
# People MusicBrainz also tags as these are film/game composers, conductors or pop and jazz musicians,
# whose catalogued "works" are cues, songs or other composers' pieces they recorded.
NOT_CLASSICAL = re.compile(r"film|soundtrack|score|video game|\bgame|vgm|anime|television|\btv\b|conductor|"
                           r"\bpop\b|j-pop|rock|jazz|musical|production music|electronic", re.I)
# Russian patronymics in MusicBrainz's full names: "Dmitri Dmitrievich Shostakovich".
HONORIFIC = re.compile(r"^(?:Sir|Dame|Padre|Fr\.|Father)\s+")
PATRONYMIC = re.compile(r"\s+\w+(?:ovich|evich|ovitch|evitch|ich|ovna|evna)(?=\s)", re.I)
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
    """How many of the first few hundred works linked to this person they composed, and the instrumental
    whole works among those (typed works first: MusicBrainz editors type the better-known ones). Works are
    linked to performers too, so a pianist's list holds the concertos they recorded."""
    first = get("work", artist=mbid, inc="artist-rels", limit=100)
    found = first["works"]
    for offset in range(100, min(first["work-count"], 300), 100):
        found += get("work", artist=mbid, inc="artist-rels", limit=100, offset=offset)["works"]
    found = [w for w in found if any(r["type"] == "composer" and r.get("artist", {}).get("id") == mbid
                                     for r in w.get("relations") or [])]
    found.sort(key=lambda w: w.get("type") is None)
    terms = []
    for w in found:
        if w.get("type") in VOCAL_TYPES or PART.search(w["title"]):
            continue
        t = search_term(w["title"])
        if len(t) >= 4 and norm(t) not in map(norm, terms):
            terms.append(t)
    return len(found), terms


def latin(name: str) -> bool:
    return all(not c.isalpha() or ord(c) < 0x250 or 0x1E00 <= ord(c) < 0x1F00 for c in name)


def already_known(name: str, known: list[str]) -> bool:
    """Whether a pool composer has this name, or a spelling of it: "Fryderyk Chopin" is Frédéric Chopin."""
    n = norm(name)
    flipped = " ".join(reversed(n.split()))  # MusicBrainz writes Hungarian names surname first
    if any(SequenceMatcher(None, n, k).ratio() >= 0.85 or flipped == k for k in known):
        return True
    words = n.split()
    return len(words) == 2 and any(
        k.split()[-1] == words[-1] and SequenceMatcher(None, k.split()[0], words[0]).ratio() >= 0.6
        for k in known if len(k.split()) >= 2)


def main() -> None:
    ours = {d["name"] for d in json.loads(OUT.read_text())} if OUT.exists() else set()  # last run's output
    known = [norm(n) for c in COMPOSERS if c.name not in ours for n in (c.name, *c.aliases)]
    # A surname only one pool composer has identifies them in track credits ("Haydn: Symphony 94"); a
    # second composer with it (Michael Haydn) would make it ambiguous, so leave those relatives out.
    own_surname = Counter(c.surname.lower() for c in COMPOSERS if c.name not in ours)
    found = {a["id"]: a for a in people(1000, 1990)}
    print(f"{len(found)} classical composers in MusicBrainz", file=sys.stderr)
    out = []
    for i, a in enumerate(found.values(), 1):
        name = a["name"]
        if not re.fullmatch(r"[\w .'’‐-]+", name) or not latin(name):
            name = a.get("sort-name", "")  # a name in another script: use the Latin sort name, "Glinka, Mikhail"
            name = " ".join(reversed([p.strip() for p in name.split(",", 1)]))
        name = HONORIFIC.sub("", PATRONYMIC.sub("", name))
        if (not re.search(r"[A-Za-z]", name) or already_known(name, known)
                or own_surname[Composer(name, "modern", ()).surname.lower()] == 1
                or any(NOT_CLASSICAL.search(t["name"]) for t in a.get("tags") or [])):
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
                    "works_composed": count})
        known.append(norm(name))
    out.sort(key=lambda d: -d["works_composed"])
    out = out[:MAX_COMPOSERS]
    OUT.write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n")
    print(f"{len(out)} composers written to {OUT}")


if __name__ == "__main__":
    main()

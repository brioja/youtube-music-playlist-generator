"""Search YouTube Music for classical works and pick one performance of each."""

from __future__ import annotations

import json
import math
import random
import re
import sys
import time
from collections import deque
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path

import requests
from ytmusicapi.exceptions import YTMusicServerError

from .composers import COMPOSERS, Composer
from .works import WorkId, WorkIndex, composer_credits, norm, same_work, title_stem, work_id

# Crossover, "relaxing classics" and cover filler that crowds out real recordings.
_JUNK = re.compile(
    r"\b(tribute|originally performed|orchestral version|piano version|guitar version|lo-?fi|remix|"
    r"8d|relax\w*|sleep\w*|meditat\w*|study|yoga|spa|chill\w*|karaoke|ringtone|cover|instrumental version|"
    r"backing track|mashup|ballet class|bab(?:y|ies)|infants?|for kids|positive thinking|happy mood|wellbeing)\b"
)
# Talk, not music: these titles sit on real albums ("Symphonies Nos. 1-9 & Interviews").
_SPOKEN = re.compile(r"\b(interviews?|in conversation|remarks|commentary|spoken introduction)\b")
# A choir or singers credited as their own artist (an "Orchestra and Chorus of ..." also plays overtures).
_CHOIR = re.compile(r"\b(\w*(?:knaben|rundfunk|kammer|kinder|jugend|madchen|frauen|manner|dom))?chor\b|"
                    r"\b(choir|chorus|chorale|choeur|coro|kor|koor|singers|vocal\w*|voices|sangerknaben|soprano|"
                    r"mezzo|tenor|baritone|countertenor)\b")
_ORCHESTRA = re.compile(r"orchest|orquest|orkest|philharm|symphon|sinfon")


def choir_artist(name: str) -> bool:
    n = norm(name)
    return bool(_CHOIR.search(n)) and not _ORCHESTRA.search(n)


# Three composers credited on one track: library filler ("COB, Tchaikovsky, Debussy, Vivaldi"). Two is
# often a conductor or performer who also composed (Bernstein conducting Gershwin), so that's allowed.
def filler(artists: list[str]) -> bool:
    return composer_credits(artists) >= 3


# Searched for every composer once their own forms run out (only big playlists get this far).
# Results by other composers are dropped, so a form a composer never wrote just costs one search.
GENERIC_FORMS = (
    "", "symphony", "concerto", "piano concerto", "violin concerto", "cello concerto", "sonata",
    "piano sonata", "violin sonata", "cello sonata", "string quartet", "quartet", "piano trio", "trio",
    "quintet", "sextet", "octet", "serenade", "divertimento", "suite", "overture", "symphonic poem",
    "ballet", "opera", "aria", "mass", "motet", "requiem", "cantata", "oratorio", "madrigal", "songs",
    "lieder", "choral", "nocturne", "prelude", "fugue", "étude", "waltz", "mazurka", "variations",
    "fantasia", "dances", "organ", "piano", "harpsichord", "guitar", "flute", "clarinet", "oboe", "horn",
    "string trio", "wind quintet", "horn concerto", "flute concerto", "clarinet concerto", "oboe concerto",
    "trumpet concerto", "viola", "flute sonata", "clarinet sonata", "sinfonia", "concerto grosso",
    "string orchestra", "chamber music", "symphony no. 1", "symphony no. 2", "symphony no. 3", "symphony no. 4",
    "string quartet no. 1", "string quartet no. 2", "string quartet no. 3", "string quartet no. 4",
    "symphony no. 5", "symphony no. 6", "symphony no. 7", "piano quintet", "piano quartet", "string sextet",
    "serenade for strings", "sinfonia concertante", "march", "harp", "trumpet", "bassoon", "orchestral works",
)

SEARCH_WORKERS = 6

# --instrumental: vocal music, by form name (for searches) and by track/album title.
_VOCAL = re.compile(
    r"\b(mass|masses|missa|messe|motets?|motetten|requiem|cantatas?|kantaten?|oratori\w*|madrigal\w*|lied|lieder|"
    r"songs?|aria|arias|arie|opera|operas|chansons?|melodies|anthems?|hymns?|psalms?|psaume|magnificat|vespers?|"
    r"vespro|stabat|gloria|kyrie|credo|agnus dei|te deum|chorus|choir|chor|ave maria|antiphons?|responsori\w*|"
    r"lamentations?|vocal\w*|soprano|mezzo|tenor|baritone|countertenor|voices?|sung|salve regina|exsultate|"
    r"tenebres|membra jesu|nuits d'ete|knoxville|l'amour de loin|sequence|ruckert|lute song)\b"
)
# Instrumental pieces whose names look vocal.
_NOT_VOCAL = re.compile(r"\b(without words|ohne worte|instrumental|overtures?|transcri\w*|lachrimae)\b")

# --no-solo-piano: solo-piano forms and named piano cycles.
_SOLO_PIANO = re.compile(
    r"\b(piano sonatas?|klaviersonaten?|sonates? pour piano|piano solo|solo piano|for piano|pour piano|fur klavier|"
    r"nocturnes?|etudes?|mazurkas?|impromptus?|ballades?|barcarolles?|bagatelles?|gnossiennes?|gymnopedies?|"
    r"polonaises?|preludes?|waltz|waltzes|valses?|intermezz[oi]|kinderszenen|lyric pieces|consolations?|"
    r"annees de pelerinage|transcendental|keyboard sonata|keyboard suite|iberia|suite espanola|goyescas|"
    r"danzas espanolas|danzas argentinas|estampes|images|miroirs|tombeau de couperin|overgrown path|"
    r"visions fugitives|vingt regards|das jahr|pictures at an exhibition|fantasie|song without words|"
    r"songs without words|the seasons|prelude chorale and fugue|prelude and fugue)\b"
)
# "Piano" with any of these is chamber or concerto music, not solo piano.
_PIANO_PARTNER = re.compile(
    r"\b(violin|viola|cello|violoncello|flute|clarinet|oboe|bassoon|horn|trumpet|trombone|orchestr\w*|"
    r"concert[oi]s?|konzert\w*|trios?|quartets?|quartett|quintets?|quintett|sextets?|septets?|octets?|nonets?|"
    r"four hands|4 hands|two pianos|2 pianos|duo|alto|organ|orgel|orgue|harpsichord|cembalo|clavecin|guitar|lute|"
    r"chorale prelude|choralvorspiel|apres-midi|faune|orchestre)\b"
)


# --instrumental also wants positive evidence: a form, instrument or tempo word in the title or album.
# Search results for a composer's "fantasia" can still be a motet or a song with no vocal word in it.
_INSTRUMENTAL = re.compile(
    r"\b(symphon\w*|sinfoni\w*|concert\w*|konzert\w*|sonat\w*|quartet\w*|quartett\w*|trios?|quintet\w*|"
    r"sextet\w*|septet\w*|octet\w*|suite|overture\w*|ouverture|fantasi\w*|variation\w*|fugue|fuga|toccata|"
    r"partita|passacaglia|chaconne|ciaccona|canzon\w*|ricercar\w*|pavan\w*|galliard|dances?|danzas?|tanz\w*|"
    r"march\w*|rhapsod\w*|serenad\w*|divertiment\w*|cassation|poem|orchestr\w*|string\w*|violin|viola|cello|"
    r"bass|flute|clarinet|oboe|bassoon|horn|trumpet|trombone|tuba|harp|guitar|lute|organ|orgel|harpsichord|"
    r"clavecin|cembalo|recorder|viol|consort|instrumental|ballet|prelude|praeludium|preludio|intermezzo|minuet|"
    r"menuet\w*|gigue|allemande|courante|sarabande|bourree|gavotte|scherzo|adagio|allegro\w*|andante|largo|"
    r"presto|vivace|moderato|lento|rondo|idyll|elegy|elegie|nocturne|notturno|romance|caprice|capriccio|"
    r"impromptu|bagatelle|etude|fanfare|sinfonietta|grosso|wind\w*|brass|ensemble|tombeau|lachrimae|"
    r"voluntary|in nomine|fancy|ground|pieces|stucke|chamber|music for)\b"
)


def instrumental_text(text: str) -> bool:
    return bool(_INSTRUMENTAL.search(norm(text)))


def vocal_text(text: str) -> bool:
    t = norm(text)
    return bool(_VOCAL.search(t)) and not _NOT_VOCAL.search(t)


def solo_piano_text(text: str) -> bool:
    t = norm(text)
    if _PIANO_PARTNER.search(t):
        return False
    return bool(_SOLO_PIANO.search(t)) or bool(re.search(r"\bpiano\b", t))


_BARE_MOVEMENT = re.compile(r"^\s*(?:[ivxl]+|\d+)[.)]\s")


@dataclass
class Track:
    video_id: str
    title: str
    artists: list[str]
    album: str
    duration_s: int
    work: WorkId

    @property
    def performers(self) -> str:
        return ", ".join(a for a in self.artists if norm(a) != norm(self.work.composer)) or "?"


class History:
    """Works suggested in earlier runs, so each new playlist is new music."""

    def __init__(self, path: Path):
        self.path = path
        self.works: list[WorkId] = []
        if path.exists():
            for d in json.loads(path.read_text()):
                d["catalogue"] = frozenset(d["catalogue"])
                d["numbers"] = tuple(d["numbers"])
                self.works.append(WorkId(**d))

    def __contains__(self, w: WorkId) -> bool:
        return any(same_work(w, h) for h in self.works)

    def add(self, w: WorkId) -> None:
        self.works.append(w)

    def save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        data = [
            {**w.__dict__, "catalogue": sorted(w.catalogue), "numbers": list(w.numbers)} for w in self.works
        ]
        self.path.write_text(json.dumps(data, indent=1, ensure_ascii=False))


def to_track(result: dict) -> Track | None:
    vid = result.get("videoId")
    title = result.get("title") or ""
    artists = [a["name"] for a in result.get("artists") or [] if a.get("name")]
    album = (result.get("album") or {}).get("name") or ""
    if not vid or result.get("isAvailable") is False:
        return None
    if _JUNK.search(norm(" ".join([title, album, *artists]))) or _SPOKEN.search(norm(title)):
        return None
    if filler(artists):
        return None
    w = work_id(title, artists, album)
    if w is None:  # no recognisable composer: crossover / folk tune / generic "classical" channel
        return None
    # "II. Allegro" or "Respighi: I. Italiana" doesn't say what the piece is
    surname = re.escape(norm(w.composer.split()[-1]))
    if _BARE_MOVEMENT.match(re.sub(rf"^{surname}\s*:\s*", "", norm(title))):
        return None
    return Track(vid, title, artists, album, int(result.get("duration_seconds") or 0), w)


def movement_rank(t: Track) -> tuple:
    """Prefer the opening movement and complete recordings over excerpts."""
    title = norm(t.title)
    first = bool(re.search(r"[:\-]\s*(?:i|1)[.)]\s", title))
    arranged = bool(re.search(r"\b(arr|arranged|transcr\w*)\b", title))
    return (arranged, not first, "live" in title, -t.duration_s)


class Generator:
    def __init__(self, ytmusic, *, eras=None, composers=None, per_composer=2, blocklist=(),
                 exclude: list[WorkId] = (), history: History | None = None, max_minutes=20, min_minutes=0, rng=None,
                 instrumental=False, solo_piano=True):
        self.yt = ytmusic
        self.rng = rng or random.Random()
        pool = [c for c in COMPOSERS if not eras or c.era in eras]
        if composers:
            wanted = [norm(x) for x in composers]
            pool = [c for c in pool if any(w in norm(c.name) for w in wanted)]
        if not pool:
            raise ValueError("no composers match the --era/--composer filters")
        if instrumental:  # composers known only for vocal music (Palestrina, Victoria, ...)
            pool = [c for c in pool if not c.forms or not all(vocal_text(f) for f in c.forms)] or pool
        self.pool = pool
        self.search_limit = 20
        self._known_works = {c.name: tuple(norm(f) for f in c.forms if len(f) >= 4) for c in pool if not c.generic}
        self.per_composer = per_composer
        self.blocklist = [title_stem(b) for b in blocklist]
        self.exclude = list(exclude)
        self.history = history
        self.max_s = max_minutes * 60
        self.min_s = min_minutes * 60
        self.log: list[str] = []
        self.instrumental = instrumental
        self.solo_piano = solo_piano

    def _blocked(self, t: Track) -> str | None:
        if self.instrumental and any(choir_artist(a) for a in t.artists):
            return "choir or singer credited"
        stem = title_stem(t.title)
        for b in self.blocklist:
            if b and b in stem:
                return f"blocklist '{b}'"
        if any(same_work(t.work, x) for x in self.exclude):
            return "already in your library/history"
        if self.history is not None and t.work in self.history:
            return "suggested in an earlier run"
        if self.max_s and t.duration_s > self.max_s:
            return "too long"
        if t.duration_s < self.min_s:  # a fragment of a bigger work, or a jingle
            return "too short"
        # An imported composer's works are all orchestral or chamber (per Open Opus), so naming one is
        # evidence enough: "Amériques" has no instrument word in it.
        known = norm(t.title)
        evidence = not any(f in known for f in self._known_works.get(t.work.composer, ()))
        return self._unwanted(f"{t.title} {t.album}", evidence)

    def _unwanted(self, text: str, evidence=True) -> str | None:
        if self.instrumental and vocal_text(text):
            return "vocal"
        if self.instrumental and evidence and not instrumental_text(text):
            return "not clearly instrumental"
        if not self.solo_piano and solo_piano_text(text):
            return "solo piano"
        return None

    def _form_ok(self, form: str) -> bool:
        if not form:  # a bare composer search returns anything, songs and piano included
            return self.instrumental is False and self.solo_piano
        return self._unwanted(form, evidence=False) is None

    def search(self, composer: Composer, form: str) -> list[Track]:
        for attempt in range(5):  # a 5,000-track run makes thousands of calls; ride out the odd timeout or 500
            try:
                results = self.yt.search(f"{composer.name} {form}", filter="songs", limit=self.search_limit)
                break
            except (OSError, requests.RequestException, YTMusicServerError):
                if attempt == 4:
                    raise
                time.sleep(2 ** attempt)
        tracks = [t for t in map(to_track, results) if t and t.work.composer == composer.name]
        return tracks

    def _queries(self):
        """Each composer's own forms first; then generic forms, for playlists too big for those."""
        own = [(c, f) for c in self.pool for f in c.forms if self._form_ok(f)]
        self.rng.shuffle(own)
        yield from own
        extra = [(c, f) for c in self.pool if c.generic for f in GENERIC_FORMS
                 if f not in c.forms and self._form_ok(f)]
        self.rng.shuffle(extra)
        yield from extra

    def _results(self, queries, workers):
        """Yield (composer, tracks) in query order, keeping up to `workers` searches in flight."""
        if workers <= 1:
            for c, f in queries:
                yield c, self.search(c, f)
            return
        with ThreadPoolExecutor(workers) as pool:
            window: deque = deque()
            for c, f in queries:
                window.append((c, pool.submit(self.search, c, f)))
                if len(window) >= workers:
                    c0, fut = window.popleft()
                    yield c0, fut.result()
            while window:
                c0, fut = window.popleft()
                yield c0, fut.result()

    def generate(self, size: int) -> list[Track]:
        chosen: list[Track] = []
        seen = WorkIndex()  # catches one piece filed under two composers (Mozart's K. 622 "by Haydn")
        per_comp: dict[str, int] = {}
        # Asking for more works than the per-composer cap allows raises the cap (with headroom for
        # composers whose catalogue runs dry).
        cap = self.per_composer
        if cap * len(self.pool) < size:
            cap = math.ceil(2 * size / len(self.pool))
        big = size > 100
        queries = (q for q in self._queries() if per_comp.get(q[0].name, 0) < cap)
        for n, (composer, candidates) in enumerate(self._results(queries, SEARCH_WORKERS if big else 1), 1):
            if len(chosen) >= size:
                break
            if big and n % 100 == 0:
                print(f"  … {n} searches, {len(chosen)}/{size} works", file=sys.stderr, flush=True)
            if per_comp.get(composer.name, 0) >= cap:
                continue
            # Group the results into works; each group is many performances / movements of one piece.
            groups: list[list[Track]] = []
            for t in candidates:
                for g in groups:
                    if same_work(t.work, g[0].work):
                        g.append(t)
                        break
                else:
                    groups.append([t])
            self.rng.shuffle(groups)
            for g in groups:
                if per_comp.get(composer.name, 0) >= cap or len(chosen) >= size:
                    break
                if any(same_work(g[0].work, c.work) for c in chosen) or seen.find(g[0].work):
                    continue
                g.sort(key=movement_rank)
                pick = next((t for t in g if not self._blocked(t)), None)
                if pick is None:
                    self.log.append(f"skip {g[0].work.label}: {self._blocked(g[0])}")
                    continue
                if len(g) > 1:
                    self.log.append(f"{pick.work.label}: kept 1 of {len(g)} performances/movements")
                chosen.append(pick)
                seen.add(pick.work)
                per_comp[composer.name] = per_comp.get(composer.name, 0) + 1
        self.rng.shuffle(chosen)
        return chosen

    def all_candidates(self) -> tuple[list[Track], dict[str, Track]]:
        """Run every allowed search, uncapped: (one pick per distinct work, every acceptable track by video id).

        The video ids say whether a track turns up for an allowed search at all, which is how an
        untitled song ("Wie Ulfru fischt, D.525") is told apart from instrumental music.
        """
        self.search_limit = 40  # the whole pool is wanted, so look deeper than the first page
        picks: list[Track] = []
        by_composer: dict[str, list[Track]] = {}
        ids: dict[str, Track] = {}
        queries = list(self._queries())
        for n, (composer, tracks) in enumerate(self._results(iter(queries), SEARCH_WORKERS), 1):
            if n % 250 == 0:
                print(f"  … {n}/{len(queries)} searches, {len(picks)} works", file=sys.stderr, flush=True)
            for t in sorted(tracks, key=movement_rank):
                if self._blocked(t):
                    continue
                ids.setdefault(t.video_id, t)
                same = by_composer.setdefault(t.work.composer, [])
                if not any(same_work(t.work, p.work) for p in same):
                    same.append(t)
                    picks.append(t)
        self.rng.shuffle(picks)
        return picks, ids

    def refill_plan(self, current: list[tuple[str, str, WorkId | None, list[str]]], size: int
                    ) -> tuple[list[str], list[Track]]:
        """Plan a playlist clean-up: (video ids to remove, tracks to add to get back to `size`).

        `current` is the playlist as (video id, "title album", work, artists). A track an allowed
        search turns up stays when it passes the filters the way a new pick does, with the search as
        evidence that it's instrumental ("Don Juan" turns up for "symphonic poem"). A track this run's
        searches miss stays unless its title, album or artists say it's unwanted: search results
        change from run to run, and every track was found by an allowed search when it was added.
        New works are added that aren't the same work as a kept one, capped per composer.
        """
        picks, by_id = self.all_candidates()
        remove, works_kept = [], []
        for vid, text, work, artists in current:
            if self._unwanted(text, evidence=False) is not None:  # vocal or solo piano, as listed now
                remove.append(vid)
            elif vid in by_id:
                works_kept.append(by_id[vid].work)
            elif self.instrumental and any(choir_artist(a) for a in artists):
                remove.append(vid)
            elif work is not None:
                works_kept.append(work)
        need = size - (len(current) - len(remove))
        cap = max(self.per_composer, math.ceil(2 * size / len(self.pool)))
        by_composer: dict[str, list[WorkId]] = {}
        seen = WorkIndex(works_kept)
        for w in works_kept:
            by_composer.setdefault(w.composer, []).append(w)
        add: list[Track] = []
        # When the cap leaves the playlist short, raise it one work at a time for every composer, so the
        # gap fills evenly rather than from whoever has the most works (a short playlist repeats sooner).
        while len(add) < need:
            held_back = None  # the fewest works any composer with a work held back already has
            for t in picks:
                if len(add) >= need:
                    break
                works = by_composer.setdefault(t.work.composer, [])
                if any(same_work(t.work, w) for w in works) or seen.find(t.work):
                    continue
                if len(works) >= cap:
                    held_back = len(works) if held_back is None else min(held_back, len(works))
                    continue
                works.append(t.work)
                seen.add(t.work)
                add.append(t)
            if held_back is None:
                break  # every new work is in; only the cap could have kept more out
            cap = held_back + 1
        return remove, add

"""Search YouTube Music for classical works and pick one performance of each."""

from __future__ import annotations

import json
import math
import random
import re
import sys
from collections import deque
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path

from .composers import COMPOSERS, Composer
from .works import WorkId, norm, same_work, title_stem, work_id

# Crossover, "relaxing classics" and cover filler that crowds out real recordings.
_JUNK = re.compile(
    r"\b(tribute|originally performed|orchestral version|piano version|guitar version|lo-?fi|remix|"
    r"8d|relax\w*|sleep\w*|meditat\w*|study|yoga|spa|chill\w*|karaoke|ringtone|cover|instrumental version|"
    r"backing track|mashup)\b"
)


# Searched for every composer once their own forms run out (only big playlists get this far).
# Results by other composers are dropped, so a form a composer never wrote just costs one search.
GENERIC_FORMS = (
    "", "symphony", "concerto", "piano concerto", "violin concerto", "cello concerto", "sonata",
    "piano sonata", "violin sonata", "cello sonata", "string quartet", "quartet", "piano trio", "trio",
    "quintet", "sextet", "octet", "serenade", "divertimento", "suite", "overture", "symphonic poem",
    "ballet", "opera", "aria", "mass", "motet", "requiem", "cantata", "oratorio", "madrigal", "songs",
    "lieder", "choral", "nocturne", "prelude", "fugue", "étude", "waltz", "mazurka", "variations",
    "fantasia", "dances", "organ", "piano", "harpsichord", "guitar", "flute", "clarinet", "oboe", "horn",
)

SEARCH_WORKERS = 6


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
    if _JUNK.search(norm(" ".join([title, album, *artists]))):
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
                 exclude: list[WorkId] = (), history: History | None = None, max_minutes=20, rng=None):
        self.yt = ytmusic
        self.rng = rng or random.Random()
        pool = [c for c in COMPOSERS if not eras or c.era in eras]
        if composers:
            wanted = [norm(x) for x in composers]
            pool = [c for c in pool if any(w in norm(c.name) for w in wanted)]
        if not pool:
            raise ValueError("no composers match the --era/--composer filters")
        self.pool = pool
        self.per_composer = per_composer
        self.blocklist = [title_stem(b) for b in blocklist]
        self.exclude = list(exclude)
        self.history = history
        self.max_s = max_minutes * 60
        self.log: list[str] = []

    def _blocked(self, t: Track) -> str | None:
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
        return None

    def search(self, composer: Composer, form: str) -> list[Track]:
        results = self.yt.search(f"{composer.name} {form}", filter="songs", limit=20)
        tracks = [t for t in map(to_track, results) if t and t.work.composer == composer.name]
        return tracks

    def _queries(self):
        """Each composer's own forms first; then generic forms, for playlists too big for those."""
        own = [(c, f) for c in self.pool for f in c.forms]
        self.rng.shuffle(own)
        yield from own
        extra = [(c, f) for c in self.pool for f in GENERIC_FORMS if f not in c.forms]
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
                if any(same_work(g[0].work, c.work) for c in chosen):
                    continue
                g.sort(key=movement_rank)
                pick = next((t for t in g if not self._blocked(t)), None)
                if pick is None:
                    self.log.append(f"skip {g[0].work.label}: {self._blocked(g[0])}")
                    continue
                if len(g) > 1:
                    self.log.append(f"{pick.work.label}: kept 1 of {len(g)} performances/movements")
                chosen.append(pick)
                per_comp[composer.name] = per_comp.get(composer.name, 0) + 1
        self.rng.shuffle(chosen)
        return chosen

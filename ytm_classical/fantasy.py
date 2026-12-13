"""Fantasy reading music: instrumental tracks from fantasy soundtracks, no battles, no repeats.

YouTube Music has no "instrumental" or "combat" metadata, so tracks are judged by their titles,
and the sources are picked for being calm by nature. Anything that slips through goes in
fantasy-blocklist.txt.
"""

from __future__ import annotations

import json
import random
import re
import sys
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Callable

from .works import norm

# (search query, text the album title or artist must contain). Forgotten Realms first.
SEEDS: tuple[tuple[str, str | tuple[str, ...]], ...] = (
    # Forgotten Realms / Dungeons & Dragons
    ("Baldur's Gate 3 soundtrack", "baldur's gate 3"),
    # The original Baldur's Gate, Icewind Dale and Neverwinter Nights soundtracks aren't on YouTube
    # Music; these are orchestral re-creations (see also SONG_SEEDS).
    ("Music from the Ten Towns Collosia", "ten towns"),
    ("Forgotten Realms Soundtrack NoMana", "forgotten realms"),
    ("Idle Champions of the Forgotten Realms soundtrack", "idle champions"),
    ("Sword Coast Legends soundtrack", "sword coast"),
    ("Dungeons & Dragons Online soundtrack", "dungeons & dragons"),
    ("Dungeons & Dragons Honor Among Thieves soundtrack", "honor among thieves"),
    ("Solasta Crown of the Magister soundtrack", "solasta"),
    ("Michael Ghelfi", "michael ghelfi"),
    # Other RPGs
    ("Divinity Original Sin soundtrack", "divinity"),
    ("Pillars of Eternity soundtrack", "pillars of eternity"),
    ("Pathfinder Kingmaker soundtrack", "pathfinder"),
    ("Pathfinder Wrath of the Righteous soundtrack", "pathfinder"),
    ("Dragon Age soundtrack", "dragon age"),
    ("Elder Scrolls Skyrim soundtrack", "skyrim"),
    ("Elder Scrolls Oblivion soundtrack", "elder scrolls"),
    ("Elder Scrolls Morrowind soundtrack", "elder scrolls"),
    ("Elder Scrolls Online soundtrack", "elder scrolls online"),
    ("Kingdoms of Amalur soundtrack", "amalur"),
    ("Fable soundtrack Russell Shaw", "russell shaw"),
    ("Lord of the Rings Online soundtrack", "lord of the rings online"),
    ("Ori and the Blind Forest soundtrack", "ori and the"),
    ("Ori and the Will of the Wisps soundtrack", "ori and the"),
    ("Zelda Breath of the Wild soundtrack", "breath of the wild"),
    ("Trine soundtrack Ari Pulkkinen", "trine"),
    ("Octopath Traveler soundtrack", "octopath"),
    ("Valheim soundtrack", "valheim"),
    ("Kingdom Come Deliverance soundtrack", "kingdom come"),
    ("World of Warcraft Taverns of Azeroth", "taverns of azeroth"),
    ("Beyond Skyrim soundtrack", "beyond skyrim"),
    ("Dungeons & Dragons Dark Alliance soundtrack", "dark alliance"),
    # Game music arranged for harp (an exception to "no covers": these were kept when played)
    ("Samantha Ballard harp collection", "samantha ballard"),
    # Cozy and wondrous rather than martial
    ("Secret of Mana soundtrack", "secret of mana"),
    ("Studio Ghibli Joe Hisaishi soundtrack", "hisaishi"),
    # Film and TV
    ("Lord of the Rings Howard Shore soundtrack", "howard shore"),
    ("The Hobbit soundtrack Howard Shore", "hobbit"),
    ("Chronicles of Narnia soundtrack", "narnia"),
    ("Willow soundtrack James Horner", "james horner"),
    ("The Dark Crystal soundtrack", "dark crystal"),
    ("Stardust soundtrack Ilan Eshkeri", "stardust"),
    # Composers of instrumental fantasy music
    ("Derek Fiechter", "fiechter"),
    ("Adrian von Ziegler", "adrian von ziegler"),
    ("Peter Gundry", "peter gundry"),
    ("Jesse Gallagher fantasy", "jesse gallagher"),
    ("Medwyn Goodall", "medwyn goodall"),
    ("David Arkenstone", "arkenstone"),
    # Tabletop-RPG background music, like Michael Ghelfi's
    ("Alexander Nakarada", "alexander nakarada"),
    ("Travis Savoie", "travis savoie"),
    ("Lyre RPG Music", "lyre rpg"),
    # Ambient fantasy channels: cozy tavern, village, forest and reading music. Much of it is AI
    # generated, which is fine here. Matched on the channel name so lookalike albums don't get in.
    ("Vellichor Score medieval tavern", ("vellichor score", "medieval")),
    ("Sylvarune Fantasy", ("sylvarune", "fantasy")),
    ("Celestial Aeon Project medieval fantasy ambient", "celestial aeon project"),
    ("Fantasy Tunes D&D fantasy music", ("fantasy tunes", "fantasy")),
    ("Tavern on Silent medieval tavern", ("tavern on silent", "medieval")),
    ("Tavern's Muse Shire Nights", "tavern's muse"),
    ("Elarion Sounds Celtic fantasy", ("elarion sounds", "fantasy")),
    ("Sereon Vale magical fantasy reading", ("sereon", "fantasy")),
    ("Calm in 15 medieval fantasy ambient", ("calm in 15", "fantasy")),
    ("Sonoria medieval fantasy ambient", ("sonoria", "fantasy")),
    ("FANTASY VILLAGE dwarf mountain journey", "fantasy village"),
    ("Miissoo elf fantasy Celtic", ("miissoo", "elf")),
    ("Etrusco Music fantasy music for reading", ("etrusco", "fantasy")),
    ("Wizard Dream fantasy music for reading", ("wizard dream", "fantasy")),
    ("Cozy Reading Music fantasy", ("cozy reading", "fantasy")),
    ("Velvet Pages relaxing fantasy music for reading", ("velvet pages", "fantasy")),
    ("AmbientWorlds Middle-Earth Collection", ("ambientworlds", "middle")),
    ("Beyond Adventure RPG background medieval fantasy", ("beyond adventure", "fantasy")),
    ("Martia's Muses peaceful fantasy", ("martia's muses", "fantasy")),
)

# Song searches, for music that only exists as singles: (query, text the title or album must contain).
SONG_SEEDS: tuple[tuple[str, str], ...] = (
    ("Celestial Aeon Project Baldur's Gate", "baldur's gate"),
    ("Celestial Aeon Project Icewind Dale", "icewind dale"),
    ("Celestial Aeon Project Neverwinter Nights", "neverwinter"),
    ("Celestial Aeon Project Planescape", "planescape"),
)

# Track titles that sound like a fight. Word-boundary matched against the normalized title.
_COMBAT = re.compile(
    r"\b(battles?|boss\w*|fight\w*|combat|duel|wars?|warfare|siege|attack\w*|assault|ambush|skirmish|clash\w*|"
    r"chase|showdown|confrontation|onslaught|vs|versus|invasion|raid|slaughter|enem(?:y|ies)|danger\w*|strikes?|"
    r"kill\w*|slay\w*|berserk\w*|rage|fury|carnage|massacre|horde|rampage|annihilation|destruction|"
    r"last stand|final stand|action|victory|fanfare|"
    r"blood\w*|wrath|vengeance|revenge|doom|warriors?|glory|march|armys?|armies|swords?|blades?|"
    r"iron price|hunters?|hunt|undead|demons?|hell|legions?|conquer\w*|triumph\w*|heroes|monsters?|"
    r"terror|dread|nightmares?|marauders?|crusade\w*|assassins?|death|dies|demise|fallen|"
    r"overture|finale|epic|rise of)\b"
)
# Track titles that suggest singing. "(Instrumental)" overrides these.
_VOCAL = re.compile(
    r"\b(vocals?|vocal version|songs?|sung|sings?|singing|lyrics?|feat|ft|featuring|choir|choral|chant\w*|aria|"
    r"ballad|hymn|anthem|requiem)\b"
)
# Albums that aren't the real soundtrack, or that repackage it.
_JUNK_ALBUM = re.compile(
    r"\b(cover\w*|tribute|lo-?fi|remix\w*|8-?bit|chiptune|metal|rock|epic version|inspired|reimagined|"
    r"interpretations?|asmr|karaoke|bard songs|songs?|piano|guitar|"
    r"loop|hours?|fan|edm|trance|orchestrated|cinema|film music|best of|classics|greatest|highlights|plays|"
    r"feat|ft|opl3|sound canvas|reggae|latin|bolero|dub|bossa|lounge|hip hop|funk|disco|salsa|flamenco|jazz|blues|country|"
    # Novelty themes and cute game music that kept getting removed by hand
    r"christmas|santa|north pole|cinco de mayo|spa|deep sea realms|stardew|spiritfarer|"
    # Removed 2026-12-08..13 at 4-100% against a 0.8% baseline: modern-world novelty albums, sci-fi and
    # modern ambiences, new-age chillout, and Michael Ghelfi's martial Kingdoms & Conquerors
    r"oktoberfest|coffee shop|restaurants?|carnival|world of wonders|"
    r"sci-?fi|modern ambiences( and atmospheres)?|starbreaker|omega horizon|"
    r"chill\w*|meditation|visuali[sz]ation|astral|tropical|caribbean|barcelona|kilimanjaro|"
    r"american journey|smoky mountains|crystal healing|kingdoms & conquerors)\b"
)
# Performers who re-record other people's soundtracks (or make piano/loop versions of them).
_COVER_ARTIST = re.compile(
    r"prague philharmonic|orchestra cinematique|blue notes|game of thrones orchestra|good knight productions|"
    r"marcus hedges|the versions|philharmonic wind|tim de man|tim burnelis|daigoro789|nakaro|grim cat|"
    r"dorian westfall|jonas lefvert|fantasy village|elden tales|moomietroll|malukah|sonic wraith|mab music|"
    r"dan redfeld|homm fan|london music works|vitamin string|global stage orchestra|sirriffsalot|xeen music|"
    # Action-score composers: their fantasy work is mostly battle and chase cues with calm titles
    r"ramin djawadi|bear mccreary|lorne balfe|john powell|joseph trapanese|hans zimmer|"
    r"harry gregson-williams|brian d'oliveira|adam skorupa|marcin przybylowicz|mikolai stroinski|"
    # Fan "extended" re-uploads of House of the Dragon; Lineage MMO soundtracks
    r"jeremy brauns|ncsound"
)
# Solo-piano versions of other tracks.
_PIANO_TRACK = re.compile(r"\b(piano|on the keys)\b")
# "(Extended)", "- Remastered", "[From ...]" and the like don't make a different track.
_DECOR = re.compile(r"\s*[\(\[][^)\]]*[\)\]]|\s+-\s+.*$")

MIN_S, MAX_S = 120, 30 * 60  # under 2 minutes is usually a sting, jingle or cutscene cue
WORKERS = 6


@dataclass
class Track:
    video_id: str
    title: str
    artist: str
    album: str
    duration_s: int

    @property
    def key(self) -> tuple[str, str]:
        """Same title by the same artist counts as the same track, whatever album it's on."""
        return self.tune, norm(self.artist)

    @property
    def tune(self) -> str:
        return norm(_DECOR.sub("", self.title))


def rejected(title: str, blocklist=()) -> str | None:
    t = norm(title)
    if any(b and b in t for b in blocklist):
        return "blocklist"
    if _PIANO_TRACK.search(t):
        return "piano"
    if _COMBAT.search(t):
        return "combat"
    if _VOCAL.search(t) and "instrumental" not in t:
        return "vocal"
    return None


@dataclass(frozen=True)
class Mode:
    """What a playlist mode searches for and what it leaves out."""
    seeds: tuple[tuple[str, str], ...]
    song_seeds: tuple[tuple[str, str], ...]
    rejected: Callable[..., str | None]  # (title, blocklist) -> why a track title is out, or None
    junk_album: re.Pattern  # album title + artists that aren't wanted
    bad_artist: re.Pattern  # performers that aren't wanted (cover acts, drummers, singers, ...)
    bad_album_title: re.Pattern | None = None
    min_s: int = MIN_S
    max_s: int = MAX_S
    max_per_title: int | None = None  # versions of one tune by different artists (None = any number)
    max_per_artist: int | None = None  # tracks by one artist (None = any number)

    def unwanted(self, t: Track, blocklist=()) -> str | None:
        """Why a track (already in a playlist or kept as a leftover) no longer passes the filters."""
        if not self.min_s <= t.duration_s <= self.max_s:
            return "length"
        if self.junk_album.search(norm(t.album)) or self.bad_artist.search(norm(t.artist)):
            return "album"
        return self.rejected(t.title, blocklist)


FANTASY = Mode(SEEDS, SONG_SEEDS, rejected, _JUNK_ALBUM, _COVER_ARTIST, bad_album_title=_COMBAT)


def unwanted(t: Track, blocklist=()) -> str | None:
    return FANTASY.unwanted(t, blocklist)


class AlbumGenerator:
    """Crawls the albums (and songs) each seed search finds and keeps the tracks the mode allows."""

    def __init__(self, ytmusic, mode: Mode, *, blocklist=(), rng=None, seeds=None, song_seeds=None):
        self.yt = ytmusic
        self.mode = mode
        self.rng = rng or random.Random()
        self.blocklist = [norm(b) for b in blocklist]
        self.seeds = mode.seeds if seeds is None else seeds
        self.song_seeds = mode.song_seeds if song_seeds is None else song_seeds
        self.log: list[str] = []

    @staticmethod
    def _matches(match: str | tuple[str, ...], text: str) -> bool:
        """A seed's match is one substring, or several that must all appear."""
        return all(m in text for m in ((match,) if isinstance(match, str) else match))

    def _albums(self, seed):
        query, match = seed
        try:
            results = self.yt.search(query, filter="albums", limit=100)
        except Exception as e:  # one bad query shouldn't sink a 5,000-track run
            self.log.append(f"search '{query}' failed: {e}")
            return []
        out = []
        for a in results:
            artists = " ".join(x.get("name", "") for x in a.get("artists") or [])
            text = norm(f"{a.get('title', '')} {artists}")
            m = self.mode
            if (a.get("type") == "Single" or not self._matches(match, text) or m.junk_album.search(text)
                    or m.bad_artist.search(text)
                    or (m.bad_album_title and m.bad_album_title.search(norm(a.get("title", ""))))):
                continue
            out.append(a["browseId"])
        return out

    def _songs(self, seed) -> list[Track]:
        query, match = seed
        try:
            results = self.yt.search(query, filter="songs", limit=40)
        except Exception as e:
            self.log.append(f"search '{query}' failed: {e}")
            return []
        out = []
        for r in results:
            album = (r.get("album") or {}).get("name") or ""
            artist = ((r.get("artists") or [{}])[0]).get("name") or ""
            artists = " ".join(x.get("name") or "" for x in r.get("artists") or [])
            secs = int(r.get("duration_seconds") or 0)
            text = norm(f"{r.get('title', '')} {album}")
            m = self.mode
            if (not r.get("videoId") or not self._matches(match, text) or not m.min_s <= secs <= m.max_s
                    or m.junk_album.search(norm(album)) or m.bad_artist.search(norm(artists))):
                continue
            out.append(Track(r["videoId"], r.get("title") or "", artist, album, secs))
        return out

    def _tracks(self, browse_id) -> list[Track]:
        try:
            album = self.yt.get_album(browse_id)
        except Exception as e:
            self.log.append(f"album {browse_id} failed: {e}")
            return []
        name = album.get("title") or ""
        album_artists = {norm(x.get("name") or "") for x in album.get("artists") or []}
        album_artist = ((album.get("artists") or [{}])[0]).get("name") or ""
        various = not album_artists or "various artists" in album_artists
        out = []
        for t in album.get("tracks") or []:
            vid, title = t.get("videoId"), t.get("title") or ""
            secs = int(t.get("duration_seconds") or 0)
            if not vid or t.get("isAvailable") is False or not self.mode.min_s <= secs <= self.mode.max_s:
                continue
            artist = ((t.get("artists") or [{}])[0]).get("name") or album_artist
            # A soundtrack track credited to someone else is a guest, almost always a singer
            # ("I See Fire" by Ed Sheeran on Howard Shore's Hobbit album).
            if not various and norm(artist) not in album_artists:
                self.log.append(f"skip (guest artist {artist}): {title} — {name}")
                continue
            artists = " ".join(x.get("name") or "" for x in t.get("artists") or [])
            if self.mode.bad_artist.search(norm(artists or artist)):
                self.log.append(f"skip (artist {artists}): {title} — {name}")
                continue
            out.append(Track(vid, title, artist, name, secs))
        return out

    def candidates(self, exclude: list[Track] = ()) -> list[Track]:
        """Every track that passes the filters, shuffled, minus `exclude` (by video and by title+artist)."""
        with ThreadPoolExecutor(WORKERS) as pool:
            album_ids = list(dict.fromkeys(b for bs in pool.map(self._albums, self.seeds) for b in bs))
            print(f"  … {len(album_ids)} albums from {len(self.seeds)} sources", file=sys.stderr, flush=True)
            albums = list(pool.map(self._tracks, album_ids)) + list(pool.map(self._songs, self.song_seeds))
        seen_ids = {t.video_id for t in exclude}
        seen_keys = {t.key for t in exclude}
        kept: list[Track] = []
        reasons: dict[str, int] = {}
        for tracks in albums:
            for t in tracks:
                why = self.mode.rejected(t.title, self.blocklist)
                if why is None and (t.video_id in seen_ids or t.key in seen_keys):
                    why = "duplicate or excluded"
                if why:
                    reasons[why] = reasons.get(why, 0) + 1
                    self.log.append(f"skip ({why}): {t.title} — {t.album}")
                    continue
                seen_ids.add(t.video_id)
                seen_keys.add(t.key)
                kept.append(t)
        self.rng.shuffle(kept)
        if self.mode.max_per_title:  # after shuffling, so which versions stay is random
            per_title = Counter(t.tune for t in exclude)
            capped = []
            for t in kept:
                per_title[t.tune] += 1
                if per_title[t.tune] <= self.mode.max_per_title:
                    capped.append(t)
            reasons["same tune too often"] = len(kept) - len(capped)
            kept = capped
        if self.mode.max_per_artist:
            # Tracks over the cap go last rather than out, so they're used only when the playlist would
            # otherwise come up short (a short playlist repeats sooner). They come by how far over the
            # cap they are, so the cap rises evenly for every artist: each one's 61st, then each 62nd, ...
            per_artist = Counter(norm(t.artist) for t in exclude)
            capped, over = [], []
            for t in kept:
                per_artist[norm(t.artist)] += 1
                n = per_artist[norm(t.artist)]
                (capped.append(t) if n <= self.mode.max_per_artist else over.append((n, t)))
            over.sort(key=lambda x: x[0])  # stable, so the shuffle holds within each step
            reasons["same artist too often (kept last)"] = len(over)
            kept = capped + [t for _, t in over]
        print(f"  … {len(kept)} tracks kept; skipped "
              + ", ".join(f"{n} {why}" for why, n in sorted(reasons.items())), file=sys.stderr, flush=True)
        return kept

    def generate(self, size: int, exclude: list[Track] = ()) -> list[Track]:
        return self.candidates(exclude)[:size]


class FantasyGenerator(AlbumGenerator):
    def __init__(self, ytmusic, **kw):
        super().__init__(ytmusic, FANTASY, **kw)


def load_tracks(path: Path) -> list[Track]:
    return [Track(**d) for d in json.loads(path.read_text())] if path.exists() else []


def save_tracks(path: Path, tracks: list[Track]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps([asdict(t) for t in tracks], indent=1, ensure_ascii=False))


def playlist_tracks(yt, playlist_id: str) -> list[Track]:
    """What's in the playlist now, as Tracks (for the title+artist duplicate check)."""
    return from_playlist(yt.get_playlist(playlist_id, limit=None).get("tracks") or [])


def from_playlist(entries: list[dict]) -> list[Track]:
    out = []
    for t in entries:
        if t.get("videoId"):
            artist = ((t.get("artists") or [{}])[0]).get("name") or ""
            album = (t.get("album") or {}).get("name") or ""
            out.append(Track(t["videoId"], t.get("title") or "", artist, album, int(t.get("duration_seconds") or 0)))
    return out


_BRACKETS = re.compile(r"[\(\[【「『][^\)\]】」』]*[\)\]】」』]")
_GENERIC = {"soundtrack", "ost", "audio", "official", "extended", "music", "theme", "version", "remake"}


def _words(text: str) -> str:
    """Title words only: "Aurora’s Eve" and "Auroras Eve" both become " auroras eve "."""
    return " " + " ".join(re.sub(r"[^\w\s]", " ", re.sub(r"['’`]", "", norm(text))).split()) + " "


def _pieces(title: str) -> list[str]:
    """The parts of a title between " - " and "|", minus brackets, as words; generic parts dropped."""
    out = []
    for part in re.split(r"\s+-\s+|\|", _BRACKETS.sub(" ", title)):
        w = _words(part)
        if w.strip() and not set(w.split()) <= _GENERIC:
            out.append(w)
    return out


def _names(artist: str) -> set[str]:
    """Name words of an artist credit ("Derek Fiechter & Brandon Fiechter" -> derek, fiechter, brandon)."""
    return {w for w in _words(artist).split() if len(w) >= 4 and w not in _GENERIC}


def _same_tune(a: Track, b: Track) -> bool:
    """Same tune under another title: a part of one title equals a part of the other, or a part of
    two or more words is in the other ("Nepali Folk Music - Kathmandu" and "Kathmandu"; "Dark Magic
    Music - Salems Heir" and "Salem's Heir"). One shared word ("Wonder", "Dreams") isn't enough."""
    pa, pb = _pieces(a.title), _pieces(b.title)
    if set(pa) & set(pb):
        return True
    wa, wb = _words(a.title), _words(b.title)
    return (any(len(p.split()) >= 2 and p in wb for p in pa)
            or any(len(p.split()) >= 2 and p in wa for p in pb))


def relisted(missing: list[Track], current: list[Track]) -> list[Track]:
    """The missing tracks that are still in the playlist under another video id and title.

    YouTube swaps a video upload for its song version ("Brandon Fiechter: Nepali Folk Music -
    Kathmandu" becomes "Derek Fiechter: Kathmandu"), so a track can vanish from the saved list
    without being removed. A track counts as still there when one by a shared artist name has the
    same tune.
    """
    by_name: dict[str, list[Track]] = {}
    for c in current:
        for n in _names(c.artist):
            by_name.setdefault(n, []).append(c)
    return [t for t in missing
            if any(_same_tune(t, c) for n in _names(t.artist) for c in by_name.get(n, ()))]


def refill_plan(current: list[Track], saved: list[Track], leftovers: list[Track], removed: list[Track],
                size: int, blocklist=(), mode: Mode = FANTASY) -> tuple[list[Track], list[Track], list[Track]]:
    """Work out a refill: (newly removed tracks, tracks to add, leftovers still unused).

    Tracks that were in the playlist last time but aren't now were removed by hand, so they're
    remembered and never offered again.
    """
    now, now_keys = {t.video_id for t in current}, {t.key for t in current}
    # Matched on title+artist too: YouTube may list an added track under another video id.
    missing = [t for t in saved if t.video_id not in now and t.key not in now_keys]
    swapped = {id(t) for t in relisted(missing, current)}
    newly_removed = [t for t in missing if id(t) not in swapped]
    gone = [*removed, *newly_removed, *current]
    gone_ids, gone_keys = {t.video_id for t in gone}, {t.key for t in gone}
    usable = [t for t in leftovers
              if t.video_id not in gone_ids and t.key not in gone_keys and not mode.unwanted(t, blocklist)]
    need = max(0, size - len(current))
    return newly_removed, usable[:need], usable[need:]

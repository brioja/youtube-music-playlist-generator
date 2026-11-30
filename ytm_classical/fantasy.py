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
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict, dataclass
from pathlib import Path

from .works import norm

# (search query, text the album title or artist must contain). Forgotten Realms first.
SEEDS: tuple[tuple[str, str], ...] = (
    # Forgotten Realms / Dungeons & Dragons
    ("Baldur's Gate 3 soundtrack", "baldur's gate 3"),
    # The original Baldur's Gate, Icewind Dale and Neverwinter Nights soundtracks aren't on YouTube
    # Music; these are orchestral re-creations (see also SONG_SEEDS).
    ("Music from the Ten Towns Collosia", "ten towns"),
    ("Forgotten Realms Soundtrack NoMana", "forgotten realms"),
    ("Idle Champions of the Forgotten Realms soundtrack", "idle champions"),
    ("Sword Coast Legends soundtrack", "sword coast"),
    ("Dungeons & Dragons Dark Alliance soundtrack", "dark alliance"),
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
    ("The Witcher soundtrack", "witcher"),
    ("Guild Wars soundtrack", "guild wars"),
    ("World of Warcraft soundtrack", "world of warcraft"),
    ("Warcraft III soundtrack", "warcraft"),
    ("Lineage II soundtrack", "ncsound"),
    ("Kingdoms of Amalur soundtrack", "amalur"),
    ("Fable soundtrack Russell Shaw", "russell shaw"),
    ("Gothic soundtrack Kai Rosenkranz", "gothic"),
    ("Kingdom Come Deliverance soundtrack", "kingdom come"),
    ("Lord of the Rings Online soundtrack", "lord of the rings online"),
    ("Ori and the Blind Forest soundtrack", "ori and the"),
    ("Ori and the Will of the Wisps soundtrack", "ori and the"),
    ("Zelda Breath of the Wild soundtrack", "breath of the wild"),
    ("Age of Wonders soundtrack", "age of wonders"),
    ("Trine soundtrack Ari Pulkkinen", "trine"),
    ("Octopath Traveler soundtrack", "octopath"),
    ("Valheim soundtrack", "valheim"),
    ("Studio Ghibli Joe Hisaishi soundtrack", "hisaishi"),
    # Film and TV
    ("Lord of the Rings Howard Shore soundtrack", "howard shore"),
    ("The Hobbit soundtrack Howard Shore", "hobbit"),
    ("The Rings of Power soundtrack", "rings of power"),
    ("Game of Thrones soundtrack Ramin Djawadi", "game of thrones"),
    ("House of the Dragon soundtrack", "house of the dragon"),
    ("The Wheel of Time soundtrack", "wheel of time"),
    ("How to Train Your Dragon soundtrack", "how to train your dragon"),
    ("Chronicles of Narnia soundtrack", "narnia"),
    ("Willow soundtrack James Horner", "james horner"),
    ("The Dark Crystal soundtrack", "dark crystal"),
    ("Stardust soundtrack Ilan Eshkeri", "stardust"),
    # Composers of instrumental fantasy music
    ("Derek Fiechter", "fiechter"),
    ("Brandon Fiechter", "fiechter"),
    ("Adrian von Ziegler", "adrian von ziegler"),
    ("Peter Gundry", "peter gundry"),
    ("BrunuhVille", "brunuhville"),
    ("Jesse Gallagher fantasy", "jesse gallagher"),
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
    r"last stand|final stand|action|victory|fanfare)\b"
)
# Track titles that suggest singing. "(Instrumental)" overrides these.
_VOCAL = re.compile(
    r"\b(vocals?|vocal version|songs?|sung|sings?|singing|lyrics?|feat|ft|featuring|choir|choral|chant\w*|aria|"
    r"ballad|hymn|anthem|requiem)\b"
)
# Albums that aren't the real soundtrack, or that repackage it.
_JUNK_ALBUM = re.compile(
    r"\b(cover\w*|tribute|lo-?fi|remix\w*|8-?bit|chiptune|metal|rock|epic version|inspired|reimagined|"
    r"interpretations?|asmr|sleep\w*|meditat\w*|karaoke|relax\w*|study|bard songs|songs?|lullab\w*|piano|guitar|"
    r"loop|hours?|fan|edm|trance|chill|orchestrated|cinema|film music|best of|classics|greatest|highlights|plays|"
    r"feat|ft|ambienc\w*|atmospheres|opl3|sound canvas)\b"
)
# Performers who re-record other people's soundtracks (or make piano/loop versions of them).
_COVER_ARTIST = re.compile(
    r"prague philharmonic|orchestra cinematique|blue notes|game of thrones orchestra|good knight productions|"
    r"marcus hedges|the versions|philharmonic wind|tim de man|tim burnelis|daigoro789|nakaro|grim cat|"
    r"dorian westfall|jonas lefvert|fantasy village|elden tales|moomietroll|malukah|sonic wraith|mab music|"
    r"dan redfeld|homm fan|london music works|vitamin string|global stage orchestra|sirriffsalot|xeen music"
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
        return norm(_DECOR.sub("", self.title)), norm(self.artist)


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


def unwanted(t: Track, blocklist=()) -> str | None:
    """Why a track (already in a playlist or kept as a leftover) no longer passes the filters."""
    if not MIN_S <= t.duration_s <= MAX_S:
        return "length"
    if _JUNK_ALBUM.search(norm(t.album)) or _COVER_ARTIST.search(norm(t.artist)):
        return "album"
    return rejected(t.title, blocklist)


class FantasyGenerator:
    def __init__(self, ytmusic, *, blocklist=(), rng=None, seeds=SEEDS, song_seeds=SONG_SEEDS):
        self.yt = ytmusic
        self.rng = rng or random.Random()
        self.blocklist = [norm(b) for b in blocklist]
        self.seeds = seeds
        self.song_seeds = song_seeds
        self.log: list[str] = []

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
            if (a.get("type") == "Single" or match not in text or _JUNK_ALBUM.search(text)
                    or _COVER_ARTIST.search(text) or _COMBAT.search(norm(a.get("title", "")))):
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
            secs = int(r.get("duration_seconds") or 0)
            text = norm(f"{r.get('title', '')} {album}")
            if (not r.get("videoId") or match not in text or not MIN_S <= secs <= MAX_S
                    or _JUNK_ALBUM.search(norm(album)) or _COVER_ARTIST.search(norm(artist))):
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
            if not vid or t.get("isAvailable") is False or not MIN_S <= secs <= MAX_S:
                continue
            artist = ((t.get("artists") or [{}])[0]).get("name") or album_artist
            # A soundtrack track credited to someone else is a guest, almost always a singer
            # ("I See Fire" by Ed Sheeran on Howard Shore's Hobbit album).
            if not various and norm(artist) not in album_artists:
                self.log.append(f"skip (guest artist {artist}): {title} — {name}")
                continue
            if _COVER_ARTIST.search(norm(artist)):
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
                why = rejected(t.title, self.blocklist)
                if why is None and (t.video_id in seen_ids or t.key in seen_keys):
                    why = "duplicate or excluded"
                if why:
                    reasons[why] = reasons.get(why, 0) + 1
                    self.log.append(f"skip ({why}): {t.title} — {t.album}")
                    continue
                seen_ids.add(t.video_id)
                seen_keys.add(t.key)
                kept.append(t)
        print(f"  … {len(kept)} tracks kept; skipped "
              + ", ".join(f"{n} {why}" for why, n in sorted(reasons.items())), file=sys.stderr, flush=True)
        self.rng.shuffle(kept)
        return kept

    def generate(self, size: int, exclude: list[Track] = ()) -> list[Track]:
        return self.candidates(exclude)[:size]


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


def refill_plan(current: list[Track], saved: list[Track], leftovers: list[Track], removed: list[Track],
                size: int, blocklist=()) -> tuple[list[Track], list[Track], list[Track]]:
    """Work out a refill: (newly removed tracks, tracks to add, leftovers still unused).

    Tracks that were in the playlist last time but aren't now were removed by hand, so they're
    remembered and never offered again.
    """
    now, now_keys = {t.video_id for t in current}, {t.key for t in current}
    # Matched on title+artist too: YouTube may list an added track under another video id.
    newly_removed = [t for t in saved if t.video_id not in now and t.key not in now_keys]
    gone = [*removed, *newly_removed, *current]
    gone_ids, gone_keys = {t.video_id for t in gone}, {t.key for t in gone}
    usable = [t for t in leftovers
              if t.video_id not in gone_ids and t.key not in gone_keys and not unwanted(t, blocklist)]
    need = max(0, size - len(current))
    return newly_removed, usable[:need], usable[need:]

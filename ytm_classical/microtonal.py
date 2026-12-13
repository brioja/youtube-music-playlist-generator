"""Instrumental microtonal music with no drums or percussion.

Two kinds of source:

- Albums by microtonal classical composers and performers (Haas, Hába, Wyschnegradsky, Ben Johnston,
  Scelsi, Blackwood, Tenney, Grisey, the 31-tone Fokker organ, ...), crawled like the jazz mode.
- The xenharmonic scene, which lives in YouTube videos rather than albums (Lumatone Artist Series,
  Mike Battaglia, Tapeworm Saga, norokusi, Luke Palmer, Claudi Meneghin, ...). These come from video
  and song searches for tuning terms ("31edo", "19-TET", "just intonation", "Bohlen-Pierce"), and a
  result only counts when its title or album names a tuning.

Left out: drums and beat-driven genres (rock, dub, techno, chiptune, ...), vocals, talks and tutorials,
healing-frequency drones, and Arabic, Turkish, Persian and Indian music, which microtonal searches
otherwise fill up with. Anything that slips through goes in microtonal-blocklist.txt.
"""

from __future__ import annotations

import re

from .fantasy import AlbumGenerator, Mode, Track, from_playlist
from .works import norm

# (search query, text the album title or its artists must contain)
SEEDS: tuple[tuple[str, str | tuple[str, ...]], ...] = (
    ("Georg Friedrich Haas", "haas"),
    ("Georg Friedrich Haas In Vain", "in vain"),
    ("Georg Friedrich Haas string quartets", "haas"),
    ("Georg Friedrich Haas Hommages", "haas"),
    ("Alois Hába quarter-tone", "haba"),
    ("Alois Hába string quartets", "haba"),
    ("Ivan Wyschnegradsky", "wyschnegradsky"),
    ("Ben Johnston string quartets Kepler Quartet", "johnston"),
    ("Ben Johnston just intonation", "ben johnston"),
    ("Giacinto Scelsi", "scelsi"),
    ("Giacinto Scelsi string quartets", "scelsi"),
    ("Easley Blackwood Microtonal Compositions", "blackwood"),
    ("Acoustic Microtonal Budapest Scoring Orchestra", "microtonal"),
    ("James Tenney", ("tenney", "james tenney:")),
    ("James Tenney Harmonic Spaces", "harmonic spaces"),
    ("Ezra Sims microtonal", "sims"),
    ("Gérard Grisey", "grisey"),
    ("Tristan Murail", "murail"),
    ("Horatiu Radulescu", "radulescu"),
    ("Catherine Lamb", "catherine lamb"),
    ("Wolfgang von Schweinitz", "schweinitz"),
    ("Michael Harrison Revelation just intonation", ("revelation", "michael harrison")),
    ("Michael Harrison just intonation piano", "michael harrison"),
    ("Terry Riley The Harp of New Albion", "harp of new albion"),
    ("Charles Ives quarter-tone pieces", "quarter"),
    ("Johnny Reinhard American Festival of Microtonal Music", ("reinhard", "microtonal")),
    ("Kraig Grady", "kraig grady"),
    ("Klaus Lang", "klaus lang"),
    ("Enno Poppe", "poppe"),
    ("Aron Kallay Beyond 12", "kallay"),
    ("Elisa Järvi quarter-tone piano", "quarter-tone"),
    ("Sanae Yoshida My Microtonal Piano", "microtonal"),
    ("Matt Choboter microtonal prepared piano", "choboter"),
    ("Monroe Golden", "monroe golden"),
    ("Mak Grgic Makrotonal Guitar", "makrotonal"),
    ("Diamanda La Berge Dramm Violin Spaces", "violin spaces"),
    ("Miroslav Beinhauer sixth-tone harmonium", "harmonium"),
    ("Pulse Emitter Xenharmonic Passages", "xenharmonic"),
    ("Stacy Fahrion Alien Dreamscapes in Just Intonation", "just intonation"),
    ("Henk Badings 31-tone organ", ("badings", "31")),
    ("Huygens-Fokker 31-tone organ", "fokker"),
    ("Manfred Stahnke", "stahnke"),
    ("Kyle Gann", "kyle gann"),
    ("Microtonal Freedom compilation", "microtonal freedom"),
    ("Microtonal piano", "microtonal"),
    ("Microtonal guitar", "microtonal"),
    ("Microtonal string quartet", "microtonal"),
    ("Just intonation", "just intonation"),
    ("Quarter-tone music", "quarter"),
    ("Xenharmonic", "xenharmonic"),
)

# Video and song searches. A result is kept when its title or album names a tuning (TUNING), or when
# it comes from a channel that only posts microtonal music (TRUSTED).
QUERIES: tuple[str, ...] = (
    *(f"{n}edo" for n in range(5, 73) if n != 12),
    *(f"{n}-TET microtonal" for n in (7, 9, 10, 11, 13, 14, 15, 16, 17, 19, 22, 23, 24, 26, 29, 31, 34, 36,
                                      41, 43, 46, 53, 72)),
    *(f"microtonal {w}" for w in (
        "", "piano", "guitar", "string quartet", "orchestra", "music", "improvisation", "cover", "jazz",
        "classical", "etude", "prelude", "fugue", "sonata", "nocturne", "waltz", "ragtime", "lullaby",
        "violin", "cello", "viola", "flute", "clarinet", "saxophone", "harp", "harpsichord", "organ",
        "accordion", "synth", "ambient", "video game music", "film score", "chamber music", "symphony",
        "Bach", "Chopin", "Debussy", "Satie")),
    "but it's microtonal", "xenharmonic", "xenharmonic music", "Lumatone", "Lumatone Artist Series",
    "Lumatone improvisation", "just intonation", "just intonation piano", "just intonation improvisation",
    "just intonation guitar", "just intonation string quartet", "adaptive just intonation",
    "quarter tone piano", "quarter-tone", "quarter tone guitar", "sixth-tone", "Bohlen-Pierce",
    "meantone temperament", "porcupine temperament", "mavila temperament", "harmonic series music", "hexany",
    "Erv Wilson scale", "19 tone equal temperament", "31 tone equal temperament", "Huygens Fokker organ",
    "31-tone organ", "Fokker organ", "retuned piano", "Wyschnegradsky", "norokusi",
    "Hiroki Naito microtonal", "Tapeworm Saga", "YoVariable microtonal", "Mike Battaglia 31-EDO",
    "Mike Battaglia Lumatone", "Luke Palmer 31edo", "Stephen Weigel 19-TET", "Seasons Of microtonal",
    "euwbah 31edo", "Cam Taylor Lumatone", "Trebor Huang EDO", "Claudi Meneghin edo",
    "Hexana xenharmonic", "Nick Vuci microtonal", "Matthew Sheeran microtonal",
    "Easley Blackwood microtonal etude",
    *(f"{n}-EDO" for n in (7, 10, 11, 13, 14, 15, 16, 17, 19, 22, 24, 26, 31, 34, 41, 53)),
    *(f"{n}-TET" for n in (5, 8, 18, 20, 21, 25, 27, 28, 30, 32, 33, 35, 37, 38, 39, 40, 42, 44, 45)),
    *(f"xenharmonic {w}" for w in ("piano", "guitar", "orchestra", "ambient", "classical", "improvisation")),
    *(f"{w} microtonal" for w in ("fretless guitar", "Seaboard", "Tonal Plexus", "harmonium", "theremin",
                                  "keyboard", "minimalism", "string trio", "wind quintet", "brass",
                                  "trumpet", "horn", "bassoon", "oboe", "recorder", "double bass", "lute")),
    *(f"{n}-EDO guitar" for n in (19, 22, 24, 31)),
    "just intonation organ", "just intonation harp", "just intonation guitar improvisation",
    "spectral music", "harmonic piano", "neji tuning", "temperament study",
    "microtonal composition", "microtonal orchestral music", "microtonal string orchestra",
    *(f"microtonal {w}" for w in ("suite", "canon", "chorale", "toccata", "fantasia", "variations", "miniature",
                                  "minuet", "passacaglia", "chamber")),
    *(f"EDO {w}" for w in ("music", "piano", "guitar", "organ", "harpsichord", "strings")),
    # Composers and channels posted in the Xenharmonic Alliance Discord's #found-xen-music (2026).
    "Neil Thornock microtonal", "Pseud Sapien edo", "Chris Kline edo", "豊穣ミノリ 平均律", "Thorn Demon EDO",
    "StarNote Riste microtonal", "NotationX EDO", "Woyten EDO", "Prent Rodgers microtonal",
    "Mats Öljare Bohlen-Pierce", "Streetlights Behind the Trees TET", "Lowell Hohstadt microtonal",
    "Socratic Swansongs", "Gary Garrett septimal", "Rod Poole just intonation guitar",
    "Hans-André Stamm enharmonic", "Harai Tamanegiro temperament", "HEHEHE I AM A SUPAHSTAR SAGA TET",
    "MegaloDapper just intonation", "Publio Delgado microtonal",
    # Artists MusicBrainz tags microtonal or xenharmonic (2026-12-13), on trial. The rest it lists aren't on
    # YouTube Music, or are drone (Tony Conrad, Kali Malone) or drum-led (Jute Gyte, Horse Lords).
    "Carlo Serafini microtonal", "Neil Haverstick", "Syzygys", "Cryptic Ruse",
)

# Hand-curated playlists, also from #found-xen-music. Their tracks skip the tuning-name check (titles like
# "Two Chord Revery" don't say "31edo") but still go through every other filter.
PLAYLISTS: tuple[str, ...] = (
    "PLLo_KrfM9ZY-smB8RNnl4kvQtv-sBtyJG",  # Neil Thornock microtonal
    "PLXWhHHYawsGQ",  # Pseud Sapien: 1 to 100 or more (the "gremlins")
    "PLhJ7Xori8zTQKBp9J1CAmXQdXFxaibgjf",  # Streetlights Behind the Trees: Protostellar | Alpha OST
    "PLizlLtQWZP4gYqv7WyRzxh1dix8KmF-8s",  # Lowell Hohstadt: Integrated Frequency
)

# A tuning named in the title or album. 12edo/12-TET is ordinary tuning, so it doesn't count.
_TWELVE = re.compile(r"\b12[ -]?(?:edo|tet|et|equal)\b")
TUNING = re.compile(
    r"microton\w*|macroton\w*|xenharm\w*|\b\d+[ -]?(?:edo|ed2|ed3|edt|ed\d/\d)\b|\b\d\d+-?tet\b|"
    r"\b(?:1\d|2[0-2]|3[1-9]|4\d|5[0-3]|72) tet\b|\bin (?:porcupine|mavila|pajara|orwell)\b|\bedo[ -]?\d+\b|\b\d+[ -]equal\b|"
    r"\b\d+[ -](?:tone|note|step)s?[ -](?:equal|temperament|scale|tuning|octave)|"
    r"equal divisions?|just[ -]intonation|\bji\b|\blumatone\b|quarter[ -]?tones?|third[ -]tones?|"
    r"sixth[ -]tones?|bohlen[ -]?pierce|meantone|"
    r"\bhexany\b|\beikosany\b|\bseptimal\b|\barchytas\b|enharmonic (?:tetrachord|genus)|\bwyschnegradsky|\bretuned\b|\b\d+[ -]limit\b|"
    r"well[ -]tuned piano|\bekmelic|sonido 13|微分音"
)
# Words that name a tuning only in context: temperaments that are also animals, surnames and places
# ("Never Pet A Porcupine", the Sri Lankan song "Mavila"), "N tet" (jazz quintets, and Vietnamese Tết songs,
# which is why the spaced "NN tet" in TUNING skips the Tết dates 23 to 30),
# "harmonic series" and "equal temperament" (mostly ordinary 12-tone music). They count only next to one
# of _CONTEXT, as in "porcupine temperament", "5-TET microtonal" or "Fokker organ".
_LOOSE = re.compile(r"\b(?:porcupine|mavila|pajara|orwell|xen|fokker|harmonic series|equal temperament|\d+[ -]?tet)\b")
_CONTEXT = re.compile(r"temperament|tuning|\btuned\b|\bedo\b|\borgan\b|\bhuygens")
TRUSTED = re.compile(
    r"\b(norokusi|seasons of - microtonal music|lumatone keyboard|tapeworm saga|luke palmer|hexana|"
    r"claudi meneghin|socratic swansongs|pseud sapien|neil thornock|"
    r"neil haverstick|syzygys|cryptic ruse)\b"  # MusicBrainz-tagged microtonal, on trial (2026-12-13)
)

# Drums, percussion, and genres that almost always have a beat.
_PERCUSSION = (
    r"drums?|drummer|percussion\w*|conga\w*|bongos?|timbales?|vibes|vibraphone|marimba|xylophone|cajon|"
    r"tabla|gamelan|steel ?pan|handpan|glockenspiel|timpani|metronome\w*|big band|"
    r"rock|metal|math ?rock|prog|punk|grunge|dub|dubstep|techno|deep house|trance|edm|idm|drum ?(?:and|n|&) ?bass|"
    r"dnb|breakbeat|breakcore|jungle|trap|hip ?hop|rap|beats?|lo-?fi|funk\w*|fusion|groove|dance music|disco|"
    r"chiptune|8-?bit|synthwave|vaporwave|footwork|garage|electro|bossa|samba|reggae|ska|polka|marching band"
)
# Arabic, Turkish, Persian, Indian and Indonesian traditions, which microtonal searches pull in a lot of.
_REGIONAL = (
    r"maqam\w*|makam\w*|taqsim|taksim|taqasim|oud|qanun|kanun|ney|nay|saz|baglama|tanbur|tanbour|setar|"
    r"santur|santoor|tar|kamancheh|kamanche|dastgah|avaz|radif|arab\w*|turk\w*|persian|iran\w*|egypt\w*|"
    r"iraq\w*|syria\w*|leban\w*|middle eastern|oriental|sufi|dervish|mevlevi|hijaz|hicaz|bayati|rast|saba|"
    r"nahawand|sikah|segah|kurdi|ajam|andalus\w*|belly ?dance|raga\w*|raag\w*|hindustani|carnatic|sitar|sarod|"
    r"slendro|pelog|bollywood|flamenco|urfa\w*|klezmer|tanpura|tambura|tanpuri|shruti\w*|shehnai|bansuri|sarangi|"
    r"veena|indian classical\w*|holistic\w*|psytrance"
)
_REGIONAL_SCRIPT = re.compile(r"[؀-ۿݐ-ݿऀ-ॿ]")  # Arabic/Persian, Devanagari
_VOCAL = re.compile(
    r"\b(vocals?|vocaloid|utau|sung|sings?|singing|singers?|lyrics?|choir|choral|chorus|a ?cappella|voices?|"
    r"soprano|mezzo|alto solo|tenor|baritone|chant\w*|miku|galaco|teto|rap)\b"
)
_TALK = re.compile(
    r"\b(tutorial|lessons?|explained|explain\w*|explanation|how to|what is|what are|theory|demo|demonstration|"
    r"comparison|compared|versus|vs|review|unboxing|reaction|reacts?|podcast|lecture|interview|masterclass|"
    r"workshop|talk|introduction to|guide|tips|learn\w*|shorts|ear training|sound check|soundcheck)\b|#shorts"
)
_JUNK = (
    r"\d+ ?hz|solfeggio|binaural|singing bowls?|healing|chakra|reiki|asmr|slowed|reverb|sped up|nightcore|"
    r"8d audio|ringtone|karaoke|backing tracks?|play-?along|drones? for practice|for practice|sleep\w*|"
    r"\d+ hours?|1 hour|loop(?:ed)?|remix\w*|live coding|king gizzard|biptunia|"
    r"improve your intonation|intonation practice|tuning drone|tuning note|ambient pads?|"
    r"(?:major|minor) chord \d+|tet festival\w*"
)
# Drone music: one sustained sound for the whole piece (Tenney's Harmonium and Swell Pieces, Niblock,
# Radigue, Fullman, "microtonal dark ambient"). A melody played over a drone is fine.
_DRONE = re.compile(r"\b(\w*drones?|droning|swell piece|harmonium #?\d+|dark (?:\w+ )?ambient)\b")
_OVER_DRONE = re.compile(r"\b(?:over|around) a drone\b|\bwith (?:[\w-]+ ){0,3}drones?\b")
_DRONE_ALBUM = r"drones?|dark ambient|james tenney: harmonium|postal pieces"
_TITLE_OUT = re.compile(rf"\b({_PERCUSSION}|{_REGIONAL}|{_JUNK})\b")
_JUNK_ALBUM = re.compile(rf"\b({_PERCUSSION}|{_REGIONAL}|{_JUNK}|{_DRONE_ALBUM}|vocal\w*|songs? of|lieder|mass|opera|cantata)\b")
# Performers who are mostly drums, vocals, maqam or drones, and channels that are mostly talk.
_BAD_ARTIST = re.compile(
    r"\b(phill niblock|eliane radigue|ellen fullman|la monte young|marian zazeela|king gizzard|sevish|biptunia|mercury tree|elaine walker|zia|angine de poitrine|jacob collier|"
    r"zhea erose|zheanna erose|alireza arefmehr|saman samadi|tolgahan|ozan yarman|harry partch|partch|"
    r"gate 5 ensemble|david bennett|adam neely|8-bit music theory|music theory|tera mangala|"
    r"radio tidaltail|reverbwrld|the quarter tone improvisor|kiss lorinc|tachy bunker|"
    r"mononeon|leo masliah|ugras durmus|electronic and deep origin|webber/morris|the wise musician|el poder del barrio|john cage|anouar brahem|rabih abou-khalil|dhafer youssef|kayhan kalhor|hossein alizadeh|munir bashir|"
    # Removed by hand far above the usual rate (2026-12-13; about 0.4% for everyone else):
    # Xotla 6 of 70, Krystallos 2 of 13, Togenom 2 of 17, and since 12-01 Bryan Deister 76 of 88,
    # Smalin 41 of 42, Musanim 10 of 11, Claire Rose Jackson 10 of 14
    r"xotla|krystallos|togenom|bryan deister|smalin|musanim|claire rose jackson)\b"
)

MIN_S, MAX_S = 120, 30 * 60


def names_tuning(text: str) -> bool:
    t = _TWELVE.sub("", norm(text))
    return bool(TUNING.search(t) or _LOOSE.search(t) and _CONTEXT.search(_LOOSE.sub("", t)))


def rejected(title: str, blocklist=()) -> str | None:
    t = norm(title)
    if any(b and b in t for b in blocklist):
        return "blocklist"
    if _REGIONAL_SCRIPT.search(title):
        return "regional"
    if _VOCAL.search(t) and "instrumental" not in t:
        return "vocal"
    if _TALK.search(t):
        return "talk"
    if _LOOSE.search(t) and not names_tuning(title):
        return "no tuning"
    m = _TITLE_OUT.search(t)
    if m:
        word = m.group(1)
        if re.fullmatch(_REGIONAL, word):
            return "regional"
        if re.fullmatch(_JUNK, word):
            return "junk"
        return "percussion"
    if _DRONE.search(t) and not _OVER_DRONE.search(t):
        return "drone"
    return None


MICROTONAL = Mode(SEEDS, (), rejected, _JUNK_ALBUM, _BAD_ARTIST, min_s=MIN_S, max_s=MAX_S, max_per_title=3,
                  max_per_artist=60)  # exceeded only to reach the playlist size


class MicrotonalGenerator(AlbumGenerator):
    def __init__(self, ytmusic, *, queries=None, playlists=None, **kw):
        super().__init__(ytmusic, MICROTONAL, **kw)
        self.queries = QUERIES if queries is None else queries
        self.playlists = PLAYLISTS if playlists is None else playlists
        # AlbumGenerator fetches song_seeds through _songs: a search query, or ("playlist", id).
        self.song_seeds = tuple((q, None) for q in self.queries) + tuple(("playlist", p) for p in self.playlists)

    def _playlist(self, playlist_id: str) -> list[Track]:
        try:
            tracks = from_playlist(self.yt.get_playlist(playlist_id, limit=None).get("tracks") or [])
        except Exception as e:
            self.log.append(f"playlist {playlist_id} failed: {e}")
            return []
        m = self.mode
        return [t for t in tracks if m.min_s <= t.duration_s <= m.max_s
                and not m.junk_album.search(norm(t.album)) and not m.bad_artist.search(norm(t.artist))]

    def _songs(self, seed) -> list[Track]:
        query, playlist_id = seed
        if query == "playlist":
            return self._playlist(playlist_id)
        results = []
        for flt in ("videos", "songs"):  # the xenharmonic scene is mostly videos
            try:
                results += self.yt.search(query, filter=flt, limit=100)
            except Exception as e:  # one bad query shouldn't sink a 5,000-track run
                self.log.append(f"search '{query}' ({flt}) failed: {e}")
        out = []
        m = self.mode
        for r in results:
            title = r.get("title") or ""
            album = (r.get("album") or {}).get("name") or ""
            artist = ((r.get("artists") or [{}])[0]).get("name") or ""
            artists = norm(" ".join(x.get("name") or "" for x in r.get("artists") or []))
            secs = int(r.get("duration_seconds") or 0)
            if not r.get("videoId") or not m.min_s <= secs <= m.max_s:
                continue
            if not (names_tuning(f"{title} {album}") or TRUSTED.search(artists)):
                continue
            if m.junk_album.search(norm(album)) or m.bad_artist.search(artists):
                self.log.append(f"skip (album or artist {artist}): {title} — {album}")
                continue
            out.append(Track(r["videoId"], title, artist, album, secs))
        return out

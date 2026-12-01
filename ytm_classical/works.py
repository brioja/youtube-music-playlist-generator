"""Work identity: decide whether two tracks are the same piece of music.

A classical "track" is one performance of one movement of one work. Users want each *work* once,
whatever the performer, the movement, or the way the label spelled the title. So each track is
reduced to a WorkId (composer + catalogue numbers + a cleaned work title), and two WorkIds are
compared with a few rules that favour "same" only when the evidence agrees.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from difflib import SequenceMatcher

from .composers import COMPOSERS, Composer


def norm(text: str) -> str:
    """Lowercase, strip accents, collapse whitespace."""
    text = unicodedata.normalize("NFKD", text)
    text = "".join(ch for ch in text if not unicodedata.combining(ch))
    return re.sub(r"\s+", " ", text.lower()).strip()


# ---------------------------------------------------------------- composer detection

_NAME_INDEX: list[tuple[str, Composer]] = sorted(
    ((norm(n), c) for c in COMPOSERS for n in (c.name, *c.aliases)),
    key=lambda pair: -len(pair[0]),  # longest first: "carl philipp emanuel bach" before "bach"
)


def find_composer(title: str, artists: list[str], album: str = "") -> Composer | None:
    """Composer credited in the artist list (how labels tag classical), else a 'Surname:' title prefix."""
    # Exact credits first: ensembles named after a composer ("Alban Berg Quartett", "Borodin
    # Quartet") play other composers' music.
    names = [norm(a) for a in artists]
    credited = [_NAMES[n] for n in names if n in _NAMES]
    if credited:
        # A conductor or pianist who also composed ("Leonard Bernstein, New York Philharmonic, Arthur
        # Honegger"): the composer is the one the title or album names, else the last credited.
        text = norm(f"{title} {album}")
        named = [c for c in credited if re.search(rf"\b{re.escape(norm(c.surname))}\b", text)]
        return (named or credited)[-1]
    for a in names:
        for name, composer in _NAME_INDEX:
            if len(name) > 8 and name in a:
                return composer
    t = norm(title)
    for name, composer in _NAME_INDEX:
        if t.startswith(name + ":") or t.startswith(name + " -"):
            return composer
    head = t.split(":", 1)[0].strip() if ":" in t else ""
    for composer in COMPOSERS:
        if not composer.ambiguous_surname and head == norm(composer.surname):
            return composer
    return None


_NAMES = dict(_NAME_INDEX)


def composer_credits(artists: list[str]) -> int:
    """How many different composers the artist list credits."""
    return len({_NAMES[n].name for n in map(norm, artists) if n in _NAMES})


# ---------------------------------------------------------------- catalogue numbers

_OPUS = re.compile(r"\bop(?:us)?\.?\s*(\d+)[a-z]?(?:\s*(?:/|[,:]?\s*(?:no|nr|n°)\.?)\s*(\d+))?")
# Not after "43:" / "VIIf: ": that's the number inside another catalogue (TWV 43:D1), not Schubert's D.
_CATALOGUE = re.compile(
    r"(?<![:/])(?<![:/] )\b(bwv|buxwv|hwv|rv|twv|wab|mwv|zwv|trv|fwv|woo|wq|sv|kv|k|d|s|l|b|m|z|h|c|p|fp|sz|bb|jw|jb|hob)\.?\s*"
    r"(?:([ivxl]+[a-z]?)\s*[:./]\s*)?(\d+)(?:[a-z]\b)?(?:\s*(?:/|[,:]?\s*(?:no|nr|n°)\.?)\s*(\d+))?"
)
# For cleaning titles: the catalogue number and a "/N" suffix, but not a "No. N" (that stays as the work number)
_CATALOGUE_PREFIX = re.compile(_CATALOGUE.pattern.split("(?:[a-z]\\b)?")[0] + r"(?:[a-z]\b)?(?:\s*/\s*\d+)?")


def catalogue_ids(title: str) -> set[str]:
    t = norm(title)
    ids = {f"op{m[1]}" + (f"/{m[2]}" if m[2] else "") for m in _OPUS.finditer(t)}
    for m in _CATALOGUE.finditer(t):
        kind = "k" if m[1] == "kv" else m[1]
        if m[2]:  # group in Roman numerals: Hob. XVI:52, JW VIII/17
            ids.add(f"{kind}{_roman(m[2])}-{m[3]}")
        elif kind in _GROUPED and m[4]:  # same, written in Arabic: JW 8/17
            ids.add(f"{kind}{m[3]}-{m[4]}")
        else:
            ids.add(f"{kind}{m[3]}" + (f"/{m[4]}" if m[4] else ""))
    return ids


_GROUPED = {"hob", "jw"}  # catalogues numbered group:number


def _roman(text: str) -> int:
    vals = {"i": 1, "v": 5, "x": 10, "l": 50}
    text = re.sub(r"[^ivxl]", "", text)
    total = 0
    for i, ch in enumerate(text):
        v = vals[ch]
        total += -v if i + 1 < len(text) and vals[text[i + 1]] > v else v
    return total


def _base(cat_id: str) -> str:
    """The opus or set a piece belongs to: op9/2 -> op9."""
    return cat_id.split("/")[0]


def _kind(cat_id: str) -> str:
    return re.match(r"[a-z]+", cat_id)[0]


# ---------------------------------------------------------------- work title

_TEMPO = (
    "allegr", "andant", "adagi", "prest", "larg", "lent", "moderat", "vivac", "grave", "scherz",
    "finale", "menuet", "minuet", "rondo", "allemande", "courante", "sarabande", "gigue", "gavotte",
    "bourree", "prelude", "praeludium", "aria", "intermezzo", "tempo", "molto", "poco", "assai", "quasi",
)
_MOVEMENT = re.compile(r"^(?:[ivxl]+|\d+|[a-h])[.)]\s")
_NOISE = re.compile(
    r"\((?:[^)]*\b(?:live|remaster\w*|version|arr\w*|transcr\w*|recorded|excerpt|edit|mono|stereo)\b[^)]*)\)"
    r"|\[[^\]]*\]"
)
_KEY = re.compile(r"\bin ([a-h])(?:[- ]?(flat|sharp))?(?:\s*(major|minor|dur|moll)\b|(?=\s*[,:)]|$))")
_STOP = {"in", "the", "for", "and", "of", "a", "major", "minor", "no", "op", "flat", "sharp", "&", "-"}
# Genre words never make two titles "the same piece" on their own.
_GENERIC = {
    "sonata", "symphony", "concerto", "quartet", "quintet", "trio", "suite", "prelude", "fugue",
    "nocturne", "etude", "mass", "motet", "piano", "violin", "cello", "string", "strings",
    "orchestra", "dance", "dances", "variations", "fantasia", "song", "songs", "partita",
    "cantata", "overture", "serenade", "impromptu", "ballade", "mazurka", "waltz", "op", "no",
}


def work_title(title: str, composer: Composer | None) -> str:
    """Title with composer prefix, movement, tempo marking, performer notes and noise removed."""
    t = _NOISE.sub(" ", norm(title))
    parts = [p.strip() for p in re.split(r":\s|\s[-–—]\s", t) if p.strip()]
    if composer and parts and parts[0] in {norm(composer.surname), norm(composer.name)}:
        parts = parts[1:]
    kept = []
    for i, p in enumerate(parts):
        if i > 0 and (_MOVEMENT.match(p + " ") or p.startswith(_TEMPO)):
            break  # everything from the movement onwards describes the movement, not the work
        # "No. 3, Lento placido": a tempo marking after a comma also starts the movement part
        sub = p.split(", ")
        cut = next((j for j in range(1, len(sub)) if sub[j].startswith(_TEMPO)), None)
        kept.append(", ".join(sub[:cut]))
        if cut is not None:
            break
    t = " ".join(kept) or t
    t = _KEY.sub(" ", t)  # the key is compared separately (WorkId.key)
    t = re.sub(r"\b(?:op(?:us)?\.?\s*\d+\w*(?:\s*/\s*\d+)?)", " ", t)
    t = _CATALOGUE_PREFIX.sub(" ", t)
    t = re.sub(r"[\"'“”‘’.,;:!?()/]", " ", t)
    return re.sub(r"\s+", " ", t).strip()


@dataclass(frozen=True)
class WorkId:
    composer: str
    catalogue: frozenset[str]
    title: str
    numbers: tuple[str, ...]
    key: str | None

    @property
    def label(self) -> str:
        cat = ", ".join(sorted(self.catalogue))
        return f"{self.composer}: {self.title}" + (f" [{cat}]" if cat else "")


def work_id(title: str, artists: list[str], album: str = "") -> WorkId | None:
    composer = find_composer(title, artists, album)
    if composer is None:
        return None
    wt = work_title(title, composer)
    key_m = _KEY.search(norm(title))
    key = None
    if key_m:
        key = key_m[1] + (key_m[2] or "") + ("m" if key_m[3] in ("minor", "moll") else "")
    cats = catalogue_ids(title)
    if not cats:
        # A movement titled on its own ("Come, Let Us Worship") on a single-work album ("Vespers, Op. 37")
        album_cats = catalogue_ids(album)
        if len(album_cats) == 1:
            cats = album_cats
    return WorkId(
        composer=composer.name,
        catalogue=frozenset(cats),
        title=wt,
        # Only "No. N" is a work number; years ("Vespers of 1610") and counts ("12 Etudes") aren't.
        numbers=tuple(sorted(set(re.findall(r"\b(?:no|nr|n)\s*(\d+)", wt)))),
        key=key,
    )


# Common foreign-language and spelling variants of title words.
_SYNONYMS = {
    "tanze": "dance", "danse": "dance", "danze": "dance", "danza": "dance", "dans": "dance",
    "rumanian": "romanian", "sonate": "sonata", "sonaten": "sonata", "quatuor": "quartet",
    "quartett": "quartet", "streichquartett": "quartet", "sinfonie": "symphony", "symphonie": "symphony",
    "konzert": "concerto", "concert": "concerto", "klavier": "piano", "violon": "violin", "violine": "violin",
    "etude": "etude", "studie": "etude", "aus": "of", "de": "of", "di": "of", "von": "of",
}
# Distinctive-looking words that are too common to identify a work on their own.
_INSTRUMENTS = {"keyboard", "harpsichord", "organ", "guitar", "flute", "oboe", "clarinet", "bassoon", "horn",
                "trumpet", "viola", "harp", "lute", "voice", "voices", "choir", "orchestra", "chamber", "wind", "winds"}
_COMMON = {"little", "night", "prayer", "music", "world", "heart", "spring", "summer", "winter", "autumn",
           "morning", "evening", "christmas", "ancient", "great", "holy", "sacred", "early", "orchestra"}


def _stem(word: str) -> str:
    word = _SYNONYMS.get(word, word)
    return word[:-1] if len(word) > 4 and word.endswith("s") and not word.endswith("ss") else word


def _tokens(title: str) -> list[str]:
    return [t for t in (_stem(w) for w in title.split() if w not in _STOP) if t not in _STOP]


def _names(tokens: list[str]) -> set[str]:
    """Words that name a piece, not its form, scoring, or number."""
    return {w for w in tokens if not w.isdigit() and w not in _GENERIC and w not in _INSTRUMENTS
            and w not in _COMMON and len(w) > 2}


def same_work(a: WorkId, b: WorkId, threshold: float = 0.82) -> bool:
    """Rules in order; the first that applies decides. Ambiguous cases lean towards "same",
    because a missed variety pick costs less than hearing the same piece twice."""
    if a.composer != b.composer:
        return False
    # 1. One track per opus / catalogue set: Nocturnes Op. 9 No. 1 and No. 2, or two movements of the
    #    Vespers Op. 37, count once. Labels also number movements "No. 2", so the set is the robust unit.
    if {_base(x) for x in a.catalogue} & {_base(x) for x in b.catalogue}:
        return True
    ta, tb = _tokens(a.title), _tokens(b.title)
    if not ta or not tb:
        return False
    names_a, names_b = _names(ta), _names(tb)
    one_uncatalogued = not a.catalogue or not b.catalogue

    # 2. Pieces of one set where a "No." is the piece within the set, not a different work:
    #    "Consolation No. 1" / "Consolations, S. 172: No. 3"; "Overgrown Path No. 3" / "... No. 5".
    if one_uncatalogued:
        if ta[0] == tb[0] and any("/" in x for x in a.catalogue | b.catalogue):
            return True
        if any(len(w) >= 5 for w in names_a & names_b):  # "Iberia", "Galanta", "Overgrown"
            return True

    # 3. Different work number or key: different works.
    if a.numbers and b.numbers and a.numbers != b.numbers:
        return False
    if a.key and b.key and a.key != b.key:
        return False

    # 4. Both catalogued with the same kind of number (two opus numbers) that differ: different works,
    #    unless both are *named* the same (labels mis-number: Liszt Consolation 3 as S.142 / S.172;
    #    arrangements get their own number: Romanian Folk Dances Sz. 56 / Sz. 68).
    if {_kind(x) for x in a.catalogue} & {_kind(x) for x in b.catalogue}:
        small, big = sorted((names_a, names_b), key=len)
        return bool(small) and small <= big

    # 5. Same form, one side uncatalogued ("Sextet for Piano and Winds" / "Sextet, FP 100").
    if one_uncatalogued and ta[0] == tb[0]:
        return True

    # 6. Same words in another order ("Flute Sonata" / "Sonata for Flute and Piano").
    sa, sb = {w for w in ta if not w.isdigit()}, {w for w in tb if not w.isdigit()}
    small, big = sorted((sa, sb), key=len)
    if len(small) >= 2 and small <= big and any(w not in _GENERIC for w in small):
        return True

    # 7. One title inside the other ("Scarborough Fair" / "Scarborough Fair / Canticle"), when the
    #    shorter one has a distinctive word, not just "Prelude".
    short, long_ = sorted((ta, tb), key=len)
    if any(w not in _GENERIC and not w.isdigit() for w in short) and " ".join(short) in " ".join(long_):
        return True

    # 8. Near-identical spelling.
    return SequenceMatcher(None, " ".join(ta), " ".join(tb)).ratio() >= threshold


def title_stem(title: str) -> str:
    """Composer-independent stem for the blocklist and for tracks with no known composer."""
    return " ".join(_tokens(work_title(title, None)))


# ---------------------------------------------------------------- strict duplicates

# Catalogues of one composer's works, so a shared number is the same piece even when a label credits
# someone else (Mozart's K. 622 filed under Haydn). Opus numbers aren't; K is also Scarlatti's
# Kirkpatrick numbering, so the form words have to agree too.
_PERSONAL = {"bwv", "buxwv", "hwv", "rv", "twv", "wab", "mwv", "zwv", "trv", "fwv", "wq", "k", "hob", "sz",
             "jw", "d", "woo", "z"}


def _forms(w: WorkId) -> set[str]:
    return {t for t in _tokens(w.title) if t in _GENERIC}


def duplicate(a: WorkId, b: WorkId) -> bool:
    """The same piece twice, strictly enough to remove one without asking.

    `same_work` leans towards "same" (one pick per opus); this needs the same catalogue number, or the
    same title when neither has one, so two Nocturnes of Op. 9 are not duplicates here.
    """
    if a.numbers and b.numbers and a.numbers != b.numbers:
        return False
    if a.key and b.key and a.key != b.key:
        return False
    shared = a.catalogue & b.catalogue
    if a.composer != b.composer:
        # Two composers' numbers on one track is a transcription ("BWV 972 (After RV 230)"): its own work.
        if any(len({_kind(x) for x in w.catalogue} & _PERSONAL) > 1 for w in (a, b)):
            return False
        return any(_kind(x) in _PERSONAL for x in shared) and bool(_forms(a) & _forms(b))
    if shared:
        return True
    if a.catalogue and b.catalogue:
        return False
    ta, tb = _tokens(a.title), _tokens(b.title)
    return bool(ta) and ta == tb and bool(_names(ta) or a.numbers)


class WorkIndex:
    """Works seen so far, looked up by catalogue number and title, for fast `duplicate` checks."""

    def __init__(self, works=()):
        self._by_key: dict[tuple, list[WorkId]] = {}
        for w in works:
            self.add(w)

    @staticmethod
    def _keys(w: WorkId):
        for c in w.catalogue:
            yield w.composer, c
            if _kind(c) in _PERSONAL:
                yield "*", c
        yield w.composer, tuple(_tokens(w.title))

    def add(self, w: WorkId) -> None:
        for k in set(self._keys(w)):
            self._by_key.setdefault(k, []).append(w)

    def find(self, w: WorkId) -> WorkId | None:
        """A work already added that `w` duplicates, if any."""
        for k in self._keys(w):
            for other in self._by_key.get(k, ()):
                if duplicate(w, other):
                    return other
        return None

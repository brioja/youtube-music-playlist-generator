"""Curated composer catalogue used to seed searches and to recognise who wrote a track.

Each entry: canonical name, era, extra name spellings, and forms worth searching for.
Famous names sit next to less-played ones on purpose: the point is discovery.
"""

import json
from dataclasses import dataclass, field
from pathlib import Path


@dataclass(frozen=True)
class Composer:
    name: str
    era: str
    forms: tuple[str, ...]
    aliases: tuple[str, ...] = field(default_factory=tuple)
    # Surname alone is ambiguous (Bach, Strauss, Schumann, Scarlatti...), so don't match "X:" title prefixes on it.
    ambiguous_surname: bool = False
    # Curated composers are also searched with the generic forms (symphony, quartet, ...); imported ones
    # only by their own works, which keeps a 5,000-track search to a few thousand queries.
    generic: bool = True

    @property
    def surname(self) -> str:
        return self.name.split()[-1]


def _c(name, era, forms, aliases=(), ambiguous=False):
    return Composer(name, era, tuple(forms), tuple(aliases), ambiguous)


CURATED: tuple[Composer, ...] = (
    # Medieval / Renaissance
    _c("Hildegard von Bingen", "early", ["antiphon", "sequence"], ["Hildegard of Bingen"]),
    _c("Josquin des Prez", "early", ["mass", "motet"], ["Josquin Desprez"]),
    _c("Giovanni Pierluigi da Palestrina", "early", ["mass", "motet"], ["Palestrina"]),
    _c("Thomas Tallis", "early", ["motet", "lamentations"]),
    _c("William Byrd", "early", ["mass", "keyboard pavan"]),
    _c("John Dowland", "early", ["lute song", "lachrimae"]),
    _c("Tomás Luis de Victoria", "early", ["requiem", "motet"]),
    _c("Carlo Gesualdo", "early", ["madrigal", "responsoria"]),
    # Baroque
    _c("Claudio Monteverdi", "baroque", ["madrigal", "vespers"]),
    _c("Henry Purcell", "baroque", ["suite", "anthem", "fantazia"]),
    _c("Arcangelo Corelli", "baroque", ["concerto grosso", "trio sonata"]),
    _c("Antonio Vivaldi", "baroque", ["concerto", "cello concerto", "gloria"]),
    _c("Johann Sebastian Bach", "baroque", ["cantata", "partita", "cello suite", "organ prelude", "concerto"],
       ["J.S. Bach", "J. S. Bach"], ambiguous=True),
    _c("George Frideric Handel", "baroque", ["concerto grosso", "organ concerto", "keyboard suite"],
       ["Georg Friedrich Händel", "Georg Friedrich Handel"]),
    _c("Georg Philipp Telemann", "baroque", ["fantasia", "concerto", "overture"]),
    _c("Jean-Philippe Rameau", "baroque", ["pièces de clavecin", "suite"]),
    _c("François Couperin", "baroque", ["pièces de clavecin", "leçons de ténèbres"], ambiguous=True),
    _c("Domenico Scarlatti", "baroque", ["keyboard sonata"], ambiguous=True),
    _c("Heinrich Ignaz Franz Biber", "baroque", ["rosary sonata", "violin sonata"], ["Heinrich Biber"]),
    _c("Jan Dismas Zelenka", "baroque", ["trio sonata", "missa"]),
    _c("Dieterich Buxtehude", "baroque", ["organ praeludium", "membra jesu"]),
    _c("Giovanni Battista Pergolesi", "baroque", ["stabat mater"]),
    _c("Marin Marais", "baroque", ["pièces de viole"]),
    _c("Carl Philipp Emanuel Bach", "baroque", ["symphony", "keyboard sonata"], ["C.P.E. Bach"], ambiguous=True),
    # Classical
    _c("Joseph Haydn", "classical", ["string quartet", "symphony", "piano trio"], ["Franz Joseph Haydn"]),
    _c("Wolfgang Amadeus Mozart", "classical", ["piano concerto", "string quintet", "divertimento", "serenade"]),
    _c("Luigi Boccherini", "classical", ["cello concerto", "string quintet"]),
    _c("Muzio Clementi", "classical", ["piano sonata"]),
    _c("Joseph Bologne, Chevalier de Saint-Georges", "classical", ["violin concerto", "string quartet"],
       ["Chevalier de Saint-Georges", "Joseph Bologne"]),
    _c("Ludwig van Beethoven", "classical", ["string quartet", "piano sonata", "violin sonata", "piano trio"]),
    _c("Johann Nepomuk Hummel", "classical", ["piano concerto", "trumpet concerto", "septet"]),
    # Romantic
    _c("Franz Schubert", "romantic", ["impromptu", "lied", "string quintet", "piano sonata"]),
    _c("Felix Mendelssohn", "romantic", ["octet", "song without words", "piano trio"],
       ["Felix Mendelssohn Bartholdy"]),
    _c("Fanny Mendelssohn", "romantic", ["das jahr", "piano trio"], ["Fanny Hensel"]),
    _c("Frédéric Chopin", "romantic", ["nocturne", "ballade", "mazurka", "barcarolle"]),
    _c("Robert Schumann", "romantic", ["kinderszenen", "piano quintet", "fantasie"], ambiguous=True),
    _c("Clara Schumann", "romantic", ["piano trio", "romance"], ambiguous=True),
    _c("Franz Liszt", "romantic", ["années de pèlerinage", "consolation", "transcendental étude"]),
    _c("Hector Berlioz", "romantic", ["les nuits d'été", "overture"]),
    _c("Johannes Brahms", "romantic", ["intermezzo", "clarinet quintet", "piano quintet", "sextet"]),
    _c("Antonín Dvořák", "romantic", ["string quartet", "slavonic dance", "piano quintet"]),
    _c("Pyotr Ilyich Tchaikovsky", "romantic", ["the seasons", "serenade for strings", "piano trio"],
       ["Peter Ilyich Tchaikovsky", "Pyotr Tchaikovsky"]),
    _c("Edvard Grieg", "romantic", ["lyric pieces", "holberg suite"]),
    _c("César Franck", "romantic", ["violin sonata", "prelude chorale and fugue"]),
    _c("Gabriel Fauré", "romantic", ["nocturne", "barcarolle", "élégie", "piano quartet"]),
    _c("Camille Saint-Saëns", "romantic", ["piano concerto", "cello sonata"]),
    _c("Bedřich Smetana", "romantic", ["string quartet", "czech dances"]),
    _c("Anton Bruckner", "romantic", ["symphony", "motet"]),
    _c("Modest Mussorgsky", "romantic", ["songs and dances of death", "pictures at an exhibition"]),
    _c("Alexander Borodin", "romantic", ["string quartet"]),
    _c("Nikolai Rimsky-Korsakov", "romantic", ["scheherazade", "capriccio espagnol"]),
    _c("Gustav Mahler", "romantic", ["symphony", "rückert-lieder", "das lied von der erde"]),
    _c("Amy Beach", "romantic", ["piano quintet", "gaelic symphony"]),
    _c("Louise Farrenc", "romantic", ["nonet", "symphony"]),
    _c("Isaac Albéniz", "romantic", ["iberia", "suite española"]),
    _c("Enrique Granados", "romantic", ["goyescas", "danzas españolas"]),
    # Late romantic / impressionist / 20th century
    _c("Claude Debussy", "modern", ["prélude", "estampes", "string quartet", "images"]),
    _c("Maurice Ravel", "modern", ["piano trio", "miroirs", "le tombeau de couperin"]),
    _c("Erik Satie", "modern", ["gnossienne", "nocturne"]),
    _c("Lili Boulanger", "modern", ["psaume", "nocturne"]),
    _c("Jean Sibelius", "modern", ["symphony", "violin concerto"]),
    _c("Carl Nielsen", "modern", ["symphony", "wind quintet"]),
    _c("Leoš Janáček", "modern", ["string quartet", "on an overgrown path", "sinfonietta"]),
    _c("Alexander Scriabin", "modern", ["piano sonata", "étude", "prelude"], ["Alexander Skryabin"]),
    _c("Sergei Rachmaninoff", "modern", ["prelude", "cello sonata", "vespers"], ["Sergei Rachmaninov"]),
    _c("Ralph Vaughan Williams", "modern", ["symphony", "the lark ascending", "fantasia"]),
    _c("Gustav Holst", "modern", ["st paul's suite", "egdon heath"]),
    _c("Edward Elgar", "modern", ["cello concerto", "serenade for strings"]),
    _c("Frederick Delius", "modern", ["on hearing the first cuckoo", "violin sonata"]),
    _c("Béla Bartók", "modern", ["string quartet", "romanian folk dances", "concerto for orchestra"]),
    _c("Zoltán Kodály", "modern", ["sonata for solo cello", "dances of galánta"]),
    _c("Igor Stravinsky", "modern", ["symphony of psalms", "pulcinella", "octet"]),
    _c("Sergei Prokofiev", "modern", ["piano sonata", "violin sonata", "visions fugitives"]),
    _c("Dmitri Shostakovich", "modern", ["string quartet", "piano trio", "prelude and fugue"]),
    _c("Francis Poulenc", "modern", ["sextet", "flute sonata", "gloria"]),
    _c("Darius Milhaud", "modern", ["scaramouche", "le boeuf sur le toit"]),
    _c("Heitor Villa-Lobos", "modern", ["bachianas brasileiras", "choros"]),
    _c("Manuel de Falla", "modern", ["nights in the gardens of spain", "el amor brujo"]),
    _c("Karol Szymanowski", "modern", ["mythes", "violin concerto"]),
    _c("Ottorino Respighi", "modern", ["ancient airs and dances", "pines of rome"]),
    _c("Samuel Barber", "modern", ["knoxville summer of 1915", "violin concerto"]),
    _c("Aaron Copland", "modern", ["appalachian spring", "quiet city"]),
    _c("Florence Price", "modern", ["symphony", "piano concerto"]),
    _c("Benjamin Britten", "modern", ["simple symphony", "serenade for tenor horn and strings"]),
    _c("Olivier Messiaen", "modern", ["quatuor pour la fin du temps", "vingt regards"]),
    _c("Alberto Ginastera", "modern", ["danzas argentinas", "piano sonata"]),
    _c("Arvo Pärt", "contemporary", ["spiegel im spiegel", "fratres", "tabula rasa"]),
    _c("Henryk Górecki", "contemporary", ["symphony no. 3", "string quartet"], ["Henryk Mikołaj Górecki"]),
    _c("Kaija Saariaho", "contemporary", ["l'amour de loin", "notes on light"]),
    _c("Peteris Vasks", "contemporary", ["distant light", "string quartet"], ["Pēteris Vasks"]),
    _c("Valentin Silvestrov", "contemporary", ["bagatelle", "symphony"]),
    _c("Caroline Shaw", "contemporary", ["partita for 8 voices", "entr'acte"]),
)



def _imported() -> tuple[Composer, ...]:
    """Extra composers from Open Opus and MusicBrainz (scripts/import_openopus.py, import_musicbrainz.py),
    searched by their own works."""
    out = []
    for name in ("openopus.json", "musicbrainz.json"):
        path = Path(__file__).with_name(name)
        if path.exists():
            out += [Composer(d["name"], d["era"], tuple(d["forms"]), tuple(d["aliases"]), generic=False)
                    for d in json.loads(path.read_text(encoding="utf-8"))]
    return tuple(out)


def _mark_shared_surnames(composers: tuple[Composer, ...]) -> tuple[Composer, ...]:
    """A surname two composers share (Bach, Scarlatti, Strauss, Marcello) can't identify either."""
    from collections import Counter
    count = Counter(c.surname.lower() for c in composers)
    return tuple(c if c.ambiguous_surname or count[c.surname.lower()] < 2 else
                 Composer(c.name, c.era, c.forms, c.aliases, True, c.generic) for c in composers)


COMPOSERS: tuple[Composer, ...] = _mark_shared_surnames(CURATED + _imported())

ERAS = ("early", "baroque", "classical", "romantic", "modern", "contemporary")

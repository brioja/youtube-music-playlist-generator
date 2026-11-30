"""Instrumental jazz with no drums or percussion and no solo piano.

YouTube Music doesn't say who plays on a track, so the sources do most of the work: lineups that have
no drummer by design (duos, drummerless trios, solo horn/guitar/bass, Hot Club string bands). Titles,
albums and credits then catch the rest: drummers, singers, vibraphone, solo-piano albums, big bands.
Anything that slips through goes in jazz-blocklist.txt.
"""

from __future__ import annotations

import re

from .fantasy import AlbumGenerator, Mode
from .works import norm

# (search query, text the album title or its artists must contain). Where an artist also made albums
# with a drummer, the text is the album's own title.
SEEDS: tuple[tuple[str, str | tuple[str, ...]], ...] = (
    # Saxophone or trumpet with piano
    ("Stan Getz Kenny Barron People Time", "people time"),
    ("Dave Brubeck Paul Desmond 1975 The Duets", ("duets", "desmond")),
    ("Archie Shepp Horace Parlan Trouble in Mind", ("trouble in mind", "parlan")),
    ("Archie Shepp Horace Parlan Goin' Home", ("goin' home", "parlan")),
    ("Archie Shepp Abdullah Ibrahim", ("shepp", "ibrahim")),
    ("Archie Shepp Jason Moran Let My People Go", ("let my people go", "moran")),
    ("Branford Marsalis Joey Calderazzo Songs of Mirth and Melancholy", "mirth and melancholy"),
    ("Lee Konitz Dan Tepfer Duos with Lee", "duos with lee"),
    ("Lee Konitz Michel Petrucciani", ("konitz", "petrucciani")),
    ("Lee Konitz Brad Mehldau Charlie Haden Another Shade of Blue", "another shade of blue"),
    ("Mal Waldron Steve Lacy", ("steve lacy", "waldron", "bimhuis")),
    ("Mal Waldron Steve Lacy", ("steve lacy", "waldron", "yoshi")),
    ("Mal Waldron Steve Lacy", ("steve lacy", "waldron", "esteem")),
    ("Mal Waldron Steve Lacy", ("steve lacy", "waldron", "sempre amore")),
    ("Mal Waldron Steve Lacy", ("steve lacy", "waldron", "hot house")),
    ("Jan Garbarek Keith Jarrett Luminessence", "luminessence"),
    ("Charles Lloyd Jason Moran Hagar's Song", ("hagar's song", "moran")),
    ("Enrico Rava Stefano Bollani Montreal Diary", "montreal diary"),
    ("Paolo Fresu Uri Caine", ("fresu", "uri caine")),
    ("Kenny Wheeler John Taylor Where Do We Go from Here", ("where do we go", "wheeler")),
    ("Chet Baker Paul Bley Diane", ("diane", "bley")),
    ("Joe Lovano Hank Jones Kids", ("kids", "lovano", "hank jones")),
    ("Mark Turner Ethan Iverson Temporary Kings", "temporary kings"),
    ("Ken Peplowski Dick Hyman", ("peplowski", "hyman")),
    ("Toots Thielemans Kenny Werner", ("thielemans", "kenny werner")),
    # Piano with bass, guitar or violin (never alone)
    ("Charlie Haden Hank Jones Steal Away", ("steal away", "haden")),
    ("Charlie Haden Hank Jones Come Sunday", ("come sunday", "haden")),
    ("Charlie Haden Keith Jarrett Jasmine", ("jasmine", "jarrett")),
    ("Charlie Haden Keith Jarrett Last Dance", ("last dance", "jarrett")),
    ("Charlie Haden Kenny Barron Night and the City", ("night and the city", "barron")),
    ("Charlie Haden Brad Mehldau Long Ago and Far Away", ("long ago and far away", "mehldau")),
    ("Charlie Haden Gonzalo Rubalcaba Tokyo Adagio", "tokyo adagio"),
    ("Charlie Haden Hampton Hawes", ("haden", "hawes")),
    ("Charlie Haden Chris Anderson", ("haden", "chris anderson")),
    ("Charlie Haden The Golden Number", ("golden number", "haden")),
    ("Kenny Barron Dave Holland The Art of Conversation", ("art of conversation", "holland")),
    ("Bill Evans Jim Hall Undercurrent", ("undercurrent", "jim hall")),
    ("Bill Evans Jim Hall Intermodulation", ("intermodulation", "jim hall")),
    ("Bill Evans Eddie Gomez Intuition", ("intuition", "bill evans")),
    ("Bill Evans Eddie Gomez Montreux III", ("montreux iii", "bill evans")),
    ("Niels-Henning Orsted Pedersen Kenny Drew Duo", ("kenny drew", "pedersen", "duo")),
    ("Michel Petrucciani Jim Hall Wayne Shorter Power of Three", "power of three"),
    ("Michel Petrucciani Eddy Louiss Conference de Presse", "conference de presse"),
    ("Fred Hersch Julian Lage Free Flying", ("free flying", "hersch")),
    ("Ron Carter Golden Striker Trio", "golden striker"),
    ("Oscar Peterson Trio Stratford Shakespearean Festival", ("stratford", "peterson")),
    ("Oscar Peterson Trio at the Concertgebouw", ("concertgebouw", "peterson")),
    ("On the Town with the Oscar Peterson Trio", ("on the town", "peterson")),
    ("Oscar Peterson Joe Pass Niels Pedersen The Trio", ("the trio", "peterson")),
    ("Oscar Peterson Joe Pass A Salle Pleyel", ("salle pleyel", "peterson")),
    ("Oscar Peterson Joe Pass Porgy and Bess", ("porgy", "joe pass")),
    ("Oscar Peterson Stephane Grappelli Skol", ("skol", "grappel")),
    ("Art Tatum Tiny Grimes", ("tatum", "grimes")),
    # Clarinet, violin, harmonica, accordion and bass-led drummerless groups
    ("Jimmy Giuffre 3", "giuffre"),
    ("Jimmy Giuffre Free Fall", ("free fall", "giuffre")),
    ("Jimmy Giuffre Western Suite", "western suite"),
    ("Jimmy Giuffre Travlin Light", ("trav", "giuffre")),
    ("Stephane Grappelli Diz Disley", ("grappel", "disley")),
    ("Stephane Grappelli Martin Taylor", ("taylor", "grappel")),
    ("Didier Lockwood Bireli Lagrene", ("lockwood", "lagrene")),
    ("Richard Galliano Michel Portal Blow Up", ("blow up", "galliano")),
    ("Dave Holland Emerald Tears", "emerald tears"),
    ("Charlie Haden Pat Metheny Beyond the Missouri Sky", "missouri sky"),
    ("Charlie Haden Christian Escoude Gitane", "gitane"),
    ("Charlie Haden Egberto Gismonti In Montreal", "gismonti"),
    ("Gary Peacock Ralph Towner Oracle", ("oracle", "towner")),
    ("Gary Peacock Ralph Towner A Closer View", ("a closer view", "towner")),
    ("Red Mitchell Lee Konitz I Concentrate on You", "i concentrate on you"),
    ("Dave Holland Sam Rivers", ("sam rivers", "holland")),
    # Guitar: solo, duos and drummerless trios
    ("Jim Hall Ron Carter Alone Together", "alone together"),
    ("Jim Hall Ron Carter", ("jim hall", "ron carter")),
    ("Jim Hall Pat Metheny", ("jim hall", "pat metheny")),
    ("Jim Hall Charlie Haden", ("jim hall", "charlie haden")),
    ("Jim Hall Red Mitchell", ("jim hall", "red mitchell")),
    ("Joe Pass Virtuoso", ("virtuoso", "joe pass")),
    ("Joe Pass Unforgettable", ("unforgettable", "joe pass")),
    ("Joe Pass Songs for Ellen", ("songs for ellen", "joe pass")),
    ("Joe Pass Blues for Fred", ("blues for fred", "joe pass")),
    ("Joe Pass I Remember Charlie Parker", ("charlie parker", "joe pass")),
    ("Joe Pass Montreux 75 solo", ("montreux", "joe pass")),
    ("Joe Pass Herb Ellis Two for the Road", ("two for the road", "ellis")),
    ("Joe Pass Jimmy Rowles Checkmate", ("checkmate", "rowles")),
    ("Joe Pass Niels-Henning Orsted Pedersen Chops", ("chops", "joe pass")),
    ("Joe Pass Niels-Henning Orsted Pedersen Northsea Nights", ("northsea nights", "joe pass")),
    ("Joe Pass John Pisano", ("pisano", "joe pass")),
    ("Tal Farlow The Swinging Guitar of Tal Farlow", ("swinging guitar", "farlow")),
    ("Ted Greene Solo Guitar", "ted greene"),
    ("Lenny Breau Five O'Clock Bells Mo' Breau", ("breau", "bells")),
    ("Lenny Breau Mo' Breau", "mo' breau"),
    ("Lenny Breau Live at Bourbon Street", ("breau", "bourbon street")),
    ("Martin Taylor Solo", ("solo", "martin taylor")),
    ("Martin Taylor Artistry", ("artistry", "martin taylor")),
    ("Tommy Emmanuel Martin Taylor The Colonel and the Governor", ("colonel", "taylor")),
    ("Gene Bertoncini", "bertoncini"),
    ("Howard Alden George Van Eps", "van eps"),
    ("Pat Metheny One Quiet Night", ("one quiet night", "metheny")),
    ("Pat Metheny What's It All About", ("what's it all about", "metheny")),
    ("Ralph Towner solo guitar", "ralph towner"),
    ("Ralph Towner John Abercrombie Sargasso Sea", ("sargasso sea", "towner")),
    ("John Abercrombie Ralph Towner Five Years Later", ("five years later", "towner")),
    ("Julian Lage World's Fair", ("world's fair", "lage")),
    ("Julian Lage Nels Cline Room", ("room", "nels cline")),
    ("Tuck Andress Reckless Precision", ("reckless precision", "andress")),
    ("Earl Klugh Solo Guitar", ("solo guitar", "klugh")),
    ("Bill Frisell Ghost Town", ("ghost town", "frisell")),
    ("Biréli Lagrène Solo Suites", ("solo suites", "lagrene")),
    ("Philip Catherine Niels-Henning Orsted Pedersen", ("philip catherine", "pedersen")),
    # Second wave: more duos and drummerless groups, any lead instrument
    ("Oscar Peterson Dizzy Gillespie", ("peterson", "gillespie")),
    ("Oscar Peterson Harry Edison", ("peterson", "edison")),
    ("Oscar Peterson Clark Terry", ("peterson", "clark terry")),
    ("Oscar Peterson Roy Eldridge", ("peterson", "eldridge")),
    ("Oscar Peterson Jon Faddis", ("peterson", "faddis")),
    ("Duke Ellington Ray Brown This One's for Blanton", ("blanton", "ellington")),
    ("Ray Brown Jimmy Rowles As Good as It Gets", ("as good as it gets", "rowles")),
    ("Zoot Sims Joe Pass Blues for Two", ("blues for two", "zoot")),
    ("Herb Ellis Remo Palmier Windflower", ("windflower", "ellis")),
    ("Jim Hall George Shearing", ("jim hall", "shearing")),
    ("Herbie Hancock Wayne Shorter 1+1", ("1+1", "shorter")),
    ("Brad Mehldau Joshua Redman Nearness", ("nearness", "redman")),
    ("Bill Frisell Thomas Morgan Small Town", ("small town", "frisell")),
    ("Bill Frisell Thomas Morgan Epistrophy", ("epistrophy", "frisell")),
    ("Gary Peacock Bill Frisell Just So Happens", ("just so happens", "peacock")),
    ("Fred Hersch Bill Frisell Songs We Know", ("songs we know", "hersch")),
    ("Fred Hersch Anat Cohen Live in Healdsburg", ("healdsburg", "hersch")),
    ("Anat Cohen Marcello Goncalves Outra Coisa", ("outra coisa", "anat cohen")),
    ("Regina Carter Kenny Barron Freefall", ("freefall", "regina carter")),
    ("Stephane Grappelli Marc Fosset", ("grappel", "fosset")),
    ("Stephane Grappelli Martial Solal", ("grappel", "solal")),
    ("Stephane Grappelli McCoy Tyner", ("tyner", "grappel")),
    ("Stephane Grappelli David Grisman", ("grisman", "grappel")),
    ("Larry Coryell Emily Remler Together", ("together", "remler")),
    ("Larry Coryell Philip Catherine", ("coryell", "catherine")),
    ("Paco de Lucia John McLaughlin Al Di Meola", ("de lucia", "mclaughlin")),
    ("Ralph Towner Paolo Fresu Chiaroscuro", ("chiaroscuro", "towner")),
    ("Ralph Towner Glen Moore Trios Solos", ("trios", "towner")),
    ("Charlie Haden Jan Garbarek Egberto Gismonti Magico", ("magico", "garbarek")),
    ("Charlie Haden Jan Garbarek Egberto Gismonti Folk Songs", ("folk songs", "garbarek")),
    ("Kenny Wheeler Lee Konitz Bill Frisell Dave Holland Angel Song", ("angel song", "wheeler")),
    ("Anouar Brahem Dave Holland John Surman Thimar", ("thimar", "brahem")),
    ("Anouar Brahem Le Pas du Chat Noir", ("chat noir", "brahem")),
    ("Carla Bley Steve Swallow Andy Sheppard Trios", ("trios", "carla bley")),
    ("Carla Bley Andando el Tiempo", ("andando el tiempo", "carla bley")),
    ("Carla Bley Life Goes On", ("life goes on", "carla bley")),
    ("Carla Bley Steve Swallow Duets", ("duets", "carla bley")),
    ("Carla Bley Steve Swallow Go Together", ("go together", "carla bley")),
    ("Carla Bley Steve Swallow Are We There Yet", ("are we there yet", "carla bley")),
    ("Gianluigi Trovesi Gianni Coscia In cerca di cibo", ("trovesi", "coscia")),
    ("Richard Galliano Eddy Louiss Face to Face", ("face to face", "galliano")),
    ("Houston Person Ron Carter", ("ron carter", "houston person")),
    ("Red Mitchell Warne Marsh Big Two", ("big two", "warne marsh")),
    ("Christian McBride Conversations with Christian", "conversations with christian"),
    ("Mulgrew Miller Niels Pedersen", ("mulgrew", "pedersen")),
    ("Benny Green Russell Malone Jazz at the Bistro", ("bistro", "malone")),
    ("Larry Grenadier The Gleaners", ("gleaners", "grenadier")),
    ("Dave Holland Ones All solo bass", ("ones all", "holland")),
    ("Steve Swallow Paul Bley Jimmy Giuffre Life of a Trio", ("life of a trio", "giuffre")),
    ("Jimmy Giuffre Fly Away Little Bird", ("fly away little bird", "giuffre")),
    ("Pat Metheny Dream Box", ("dream box", "metheny")),
    ("Pat Metheny MoonDial", ("moondial", "metheny")),
    ("Chick Corea Bela Fleck Two", ("corea", "fleck")),
    ("Howard Alden Ken Peplowski Pow-Wow", ("alden", "peplowski")),
    ("Frank Vignola Vinny Raniolo", ("vignola", "raniolo")),
    ("Charlie Byrd Laurindo Almeida", ("byrd", "almeida")),
    ("Dino Saluzzi Anja Lechner Ojos Negros", ("saluzzi", "lechner")),
    ("Ruby Braff Ellis Larkins", ("braff", "larkins")),
    ("Ruby Braff Dick Hyman", ("braff", "hyman")),
    ("Lee Konitz Gil Evans Heroes", ("konitz", "gil evans")),
    ("Lee Konitz Hal Galper", ("konitz", "galper")),
    ("Lee Konitz Kenny Werner", ("konitz", "kenny werner")),
    ("Paul Bley Gary Peacock", ("paul bley", "peacock")),
    ("Avishai Cohen Yonathan Avishai Playing the Room", ("playing the room", "avishai")),
    ("Stefano Bollani Hamilton de Holanda", ("bollani", "holanda")),
    ("Enrico Pieranunzi Federico Casagrande", ("pieranunzi", "casagrande")),
    ("Enrico Pieranunzi Marc Johnson", ("pieranunzi", "marc johnson")),
    ("Wolfgang Muthspiel Ralph Towner Slava Grigoryan Travel Guide", ("travel guide", "towner")),
    ("Lenny Breau Brad Terry Living Room Tapes", ("breau", "living room")),
    ("Bucky Pizzarelli George Barnes", ("pizzarelli", "barnes")),
    ("Joe Pass solo guitar", ("joe pass", "solo")),
    ("Concord Duo Series", "duo series"),
    ("Jim Hall Ron Carter", ("jim hall", "ron carter")),
    ("Jim Hall Red Mitchell", ("jim hall", "red mitchell")),
    ("Tommy Flanagan Red Mitchell", ("flanagan", "red mitchell")),
    ("Hampton Hawes Charlie Haden As Long As There's Music", ("hawes", "haden")),
    ("Chick Corea Bela Fleck The Enchantment", ("enchantment", "corea")),
    ("Bela Fleck Edgar Meyer Music for Two", ("music for two", "fleck")),
    ("Ornette Coleman Charlie Haden Soapsuds", ("soapsuds", "haden")),
    ("Stephane Grappelli Martial Solal", ("solal", "grappel")),
    ("George Shearing Jim Hall", ("shearing", "jim hall")),
    ("George Shearing Brian Torff", ("shearing", "torff")),
    # Gypsy jazz and Hot Club string bands (two guitars, bass, violin or clarinet; no drummer)
    ("Quintette du Hot Club de France", "hot club"),
    ("Django Reinhardt Stéphane Grappelli Quintette", "grappel"),
    ("The Rosenberg Trio", "rosenberg"),
    ("Stochelo Rosenberg", "rosenberg"),
    ("Jimmy Rosenberg", "rosenberg"),
    ("Biréli Lagrène Gipsy Project", "gipsy project"),
    ("Angelo Debarre", "debarre"),
    ("Joscho Stephan", "joscho stephan"),
    ("Tchavolo Schmitt", "schmitt"),
    ("Dorado Schmitt", "schmitt"),
    ("Samson Schmitt", "schmitt"),
    ("Romane gypsy jazz guitar", "romane"),
    ("Fapy Lafertin", "lafertin"),
    ("Paulus Schäfer", "paulus schafer"),
    ("Gonzalo Bergara", "bergara"),
    ("Hot Club of San Francisco", "hot club"),
    ("Robin Nolan Trio", "robin nolan"),
    ("Lollo Meier", "lollo meier"),
    ("Wawau Adler", "wawau adler"),
    ("Häns'che Weiss", "hans'che weiss"),
    ("Schnuckenack Reinhardt", "schnuckenack"),
    ("Boulou Elios Ferré", "ferre"),
    ("Adrien Moignard", "moignard"),
    ("Sébastien Giniaux", "giniaux"),
    ("Mozes Rosenberg", "rosenberg"),
    ("Les Doigts de l'Homme", "doigts de l'homme"),
    ("Florin Niculescu violin", "niculescu"),
    ("Hot Club de Norvège", "hot club"),
    ("Pearl Django", "pearl django"),
    ("Hot Club of Detroit", "hot club"),
    ("Rhythm Future Quartet", "rhythm future"),
    ("Gismo Graf Trio", "gismo graf"),
    ("Sandro Roy", "sandro roy"),
    ("Tim Kliphuis Trio", "kliphuis"),
    ("Christiaan van Hemert", "van hemert"),
    ("Fanou Torracinta", "torracinta"),
    ("Rocky Gresset", "gresset"),
    ("Noé Reinhardt", "noe reinhardt"),
    ("Simba Baumgartner", "baumgartner"),
    ("Yorgui Loeffler", "loeffler"),
    ("Ninine Garcia", "ninine"),
    ("Moreno Winterstein", "moreno"),
    ("Patrick Saussois", "saussois"),
    ("Coco Briaval", "briaval"),
    ("Swing Gitan", "swing gitan"),
    ("Django Reinhardt Stéphane Grappelli 1934 1939", ("grappel", "193")),
    ("Django Reinhardt Stephane Grappelli", ("grappel", "django")),
    ("Stephane Grappelli Django Reinhardt Hot Club", ("grappel", "hot club")),
    ("Jazz manouche", "manouche"),
    ("Swing manouche guitare", "manouche"),
    ("Gypsy jazz guitar", "gypsy jazz"),
    ("Gipsy swing", "gipsy swing"),
    ("Hot Club gypsy jazz", "hot club"),
    ("Hono Winterstein", "winterstein"),
    ("Olli Soikkeli", "soikkeli"),
    ("Steeve Laffont", "laffont"),
    ("Mondine Garcia", "mondine"),
    ("Nous'che Rosenberg", "nous'che"),
    ("Sani van Mullem", "mullem"),
    ("Denis Chang", "denis chang"),
    ("Mathieu Chatelain", "chatelain"),
    ("Dario Napoli", "dario napoli"),
    ("William Brunard", "brunard"),
    ("Ludovic Beier accordion", "beier"),
    ("Marcel Loeffler accordion", "loeffler"),
    ("Costel Nitescu violin", "nitescu"),
    ("Martin Weiss violin", "martin weiss"),
    ("Sarane Ferret Swing Quintette de Paris", "ferret"),
    ("Matelo Ferret", "ferret"),
    ("Baro Ferret", "ferret"),
    ("Joseph Reinhardt", "joseph reinhardt"),
    ("Tchan Tchou Vidal", "tchan tchou"),
    ("Raphaël Faÿs", "fays"),
    ("Antoine Boyer", "antoine boyer"),
    ("Gwen Cahue", "cahue"),
    ("Diknu Schneeberger", "schneeberger"),
    ("Holzmanno Winterstein", "winterstein"),
    ("Sinti swing", "sinti"),
    ("Ritary Gaguenetti", "gaguenetti"),
    ("Daniel John Martin violin", "daniel john martin"),
    ("Bireli Lagrene acoustic gypsy", ("lagrene", "gipsy")),
)

SONG_SEEDS: tuple[tuple[str, str | tuple[str, ...]], ...] = ()

# Titles that name a percussion instrument (vibraphone and marimba count) or a drum feature.
_PERCUSSION = re.compile(
    r"\b(drums?|drummer|drum solo|percussion\w*|conga\w*|bongos?|timbales?|vibes|vibraphone|marimba|"
    r"xylophone|cajon|tabla|batucada)\b"
)
_SOLO_PIANO = re.compile(r"\b(solo piano|piano solo|piano alone|unaccompanied piano)\b")
# Many jazz tunes are called "...Song" or "Ballad...", so only explicit vocal credits count. "feat." in
# jazz usually credits a player (feat. Ray Brown), so it only counts when it names a singer.
_VOCAL = re.compile(r"\b(vocals?|vocal version|vocalese|sung|sings?|singing|lyrics?|choir)\b")
_FEAT = re.compile(r"\b(?:feat|ft|featuring|with)\b\.?\s*([^)\]]*)")
_SPOKEN = re.compile(r"\b(interview|announcement|spoken|speech|band introduction|introduces|talks?)\b")
_JUNK_ALBUM = re.compile(
    r"\b(big band|orchestr\w*|(?<!future )quartet|quintet|sextet|septet|octet|nonet|tentet|all[- ]?stars|jam session|"
    r"latin|bossa|samba|salsa|mambo|afro\w*|cuban|funk\w*|fusion|electric|remix\w*|lo-?fi|chill\w*|lounge|"
    r"karaoke|sleep\w*|relax\w*|study|meditat\w*|christmas|xmas|holiday|vocal\w*|sings?|singers?|chante|canta|singt|"
    r"drums?|drummers?|percussion|vibes|solo piano|piano solo|alone(?! together)|"
    r"cover\w*|lessons?|backing tracks?|play-?along|minus one|greatest hits|best of|essential|"
    r"collection|anthology|100|\d+ hits|chansons|"
    # stock background music ("Jazz Manouche - Ambiance for Boulangeries")
    r"ambian\w*|ambience|background|bgm|backdrop|bakery|bakeries|boulangeries|patisseries|pastry|cafes|"
    r"coffee ?shops?|restaurants?|restaurantes|bistros|cooking|baking|quarantine|soundscape|vibes?|playlist|"
    r"yule|hammond|modern manouche|guitar romance|kammarmusik|menschenbilder|short cuts|listen now|"
    # duos and trios from drummerless sources that do have a drummer, solo piano or narration
    r"paragon|the quest|virtuosi|japan suite|in the evenings out there|adventure playground|"
    r"music for people, birds|rome 1949|trio plus one|skol|the more i see you|the alternate blues|jazz maturity|"
    r"as good as it gets|re-discovered louis and bix|a la salle pleyel|swingstreet|with gary peacock|"
    r"stuff smith/ dizzy gillespie|bimhuis|yoshi's 1994)\b|^the trio$"
)
# Drummers and percussionists who turn up as album or track credits, and singers.
_BAD_ARTIST = re.compile(
    # stock-music "artists" named after the genre or a cafe
    r"\b(?:\w+ )?(?:gypsy )?jazz manouche\b|\bmanouche jazz\b|\bgypsy jazz\b|\bcafe (?:manouche|caravan|jazz)\b|"
    r"\bmusic (?:masters|paradise|dea)\b|\bplaylist\b|\bchannel\b|midnight fretboard|lana ross|"
    r"cherry blossom touch|classical jazz guitar club|macaron shop|alt-life|l caminero|paris jazz cafe|"
    r"\b(mourad benhammou|nicolas charlier|wim de vries|pierre christophe|clotilde rullaud|cornelius claudio kreusch|"
    r"barry altschul|tony oxley|charly antolini|randy kaye|isabelle fontaine|sara lazarus|lisa wahlandt|"
    r"viviane de farias|jane hastay|louise perret|ralph simon|otto pankok|alaide costa|jermaine landsberger|"
    r"maree docia|claudia piza|paul motian|philly joe jones|elvin jones|art blakey|max roach|tony williams|jack dejohnette|"
    r"roy haynes|jimmy cobb|billy higgins|shelly manne|buddy rich|louie bellson|jake hanna|mickey roker|"
    r"ed thigpen|connie kay|kenny clarke|joe morello|brian blade|bill stewart|jeff ballard|jeff hamilton|"
    r"peter erskine|paulinho da costa|airto|nana vasconcelos|trilok gurtu|al foster|lewis nash|ben riley|"
    r"billy hart|joey baron|jorge rossy|eric harland|antonio sanchez|jon christensen|alex riel|"
    r"bobby durham|louis hayes|kenny washington|victor lewis|jimmy smith|lionel hampton|milt jackson|"
    r"gary burton|bobby hutcherson|red norvo|cal tjader|terry gibbs|stefon harris|mino cinelu|"
    r"ella fitzgerald|sarah vaughan|billie holiday|chet baker sings|tony bennett|frank sinatra|"
    r"jean sablon|freddy taylor|john pizzarelli|diana krall|stacey kent|madeleine peyroux|norah jones|"
    r"jon hendricks|anita o'day|carmen mcrae|helen merrill|blossom dearie|cassandra wilson|"
    r"gregory porter|kurt elling|dee dee bridgewater|cyrille aimee|melody gardot|jane monheit|"
    r"jerry garcia|lady gaga|amelie-les-crayons|janne schra|randy greer|herman van veen|seyir trio|"
    r"sting|angelique kidjo|dee alexander|gretchen parlato|esperanza spalding|jay clayton|tierney sutton|hot club of cowtown|nat king cole & his|charlie haden quartet west)\b"
)

MIN_S, MAX_S = 120, 20 * 60


def rejected(title: str, blocklist=()) -> str | None:
    t = norm(title)
    if any(b and b in t for b in blocklist):
        return "blocklist"
    if _PERCUSSION.search(t):
        return "percussion"
    if _SOLO_PIANO.search(t):
        return "solo piano"
    if _VOCAL.search(t) and "instrumental" not in t:
        return "vocal"
    if any(_BAD_ARTIST.search(m.group(1)) for m in _FEAT.finditer(t)):
        return "vocal"
    if _SPOKEN.search(t):
        return "spoken"
    return None


JAZZ = Mode(SEEDS, SONG_SEEDS, rejected, _JUNK_ALBUM, _BAD_ARTIST, min_s=MIN_S, max_s=MAX_S, max_per_title=3)


class JazzGenerator(AlbumGenerator):
    def __init__(self, ytmusic, **kw):
        super().__init__(ytmusic, JAZZ, **kw)

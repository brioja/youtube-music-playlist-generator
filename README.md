# ytm-classical

Builds classical-music discovery playlists for YouTube Music, with **each work appearing once**.
It searches across about 225 composers from Hildegard to Caroline Shaw. For each piece it finds, it keeps
one performance of one movement. It also skips anything it suggested in an earlier run, so every
playlist is new music.

```
$ ytm-classical -n 5 --era romantic
1. Fanny Mendelssohn — Piano Trio in D Minor, Op. 11: I. Allegro molto vivace  (Dartington Piano Trio, 11:01)
2. Bedřich Smetana — String Quartet No. 1 in E Minor "From My Life": I. Allegro vivo appassionato  (Dante Quartet, 7:40)
3. Hector Berlioz — Les nuits d'été, Op. 7: 1. Villanelle  (Yvonne Kenny, Australian Chamber Orchestra, 2:23)
4. Johannes Brahms — String Sextet No. 1, Op. 18: I. Allegro ma non troppo  (Belcea Quartet, ..., 14:45)
5. Gabriel Fauré — Piano Quartet No. 2 in G Minor, Op. 45: I. Allegro molto moderato  (..., 9:58)

Listen now: https://www.youtube.com/watch_videos?video_ids=...
```

## Install

```bash
python3 -m venv .venv
.venv/bin/pip install -e .
```

## Use

Without logging in, it prints the list and a "Listen now" link (an anonymous YouTube playlist, up to 50 tracks):

```bash
.venv/bin/ytm-classical                          # 30 works, any era, saved to your library
.venv/bin/ytm-classical -n 40 --era baroque --era early
.venv/bin/ytm-classical --composer janacek --composer bartok --per-composer 5
.venv/bin/ytm-classical --exclude "canon in d" --exclude "fur elise"
```

Playlists are saved to your YouTube Music library by default, so log in once. Use `--no-create` to skip saving
and get an anonymous listen link instead.

Log in by copying your session from Chrome or Chromium, where you are already logged in to
[music.youtube.com](https://music.youtube.com):

```bash
.venv/bin/ytm-classical login --browser            # most recently used profile that's logged in to YouTube
.venv/bin/ytm-classical login --browser --profile "Profile 2"
```

It reads the YouTube cookies straight from the browser's cookie store (snap Chromium, Chromium or Google Chrome),
prints the account it found, and saves them to `~/.local/share/ytm-classical/browser.json` (mode 600). Run it
again if saving stops working, for example after you log out of YouTube in that browser.

### OAuth (currently rejected by Google)

`ytm-classical login` with no `--browser` runs Google's OAuth device flow with your own Google Cloud OAuth client
("TVs and Limited Input devices", YouTube Data API v3 enabled, your account added as a test user; pass the client's
downloaded JSON or leave it as the newest `~/Downloads/client_secret_*.json`). It saves `client.json` and `oauth.json`
in `~/.local/share/ytm-classical/`. As of 2026-11-30 YouTube Music answers every OAuth-authenticated call with
`HTTP 400: Request contains an invalid argument` ([ytmusicapi#813](https://github.com/sigma67/ytmusicapi/issues/813)),
so it is kept only for when that is fixed. `browser.json` takes precedence when both exist.

Once logged in, `--skip-listened` also leaves out works that are already in your liked songs, library,
or recent history.

| Option | Default | |
|---|---|---|
| `-n`, `--size` | 30 | number of works, up to 5,000 (YouTube's playlist limit) |
| `--era` | all | `early`, `baroque`, `classical`, `romantic`, `modern`, `contemporary` (repeatable) |
| `--composer` | all | name fragment, accents optional (repeatable) |
| `--per-composer` | 2 | maximum number of works by one composer (raised automatically when `-n` needs more) |
| `--max-minutes` | 20 | skip longer tracks (0 = no limit) |
| `--min-minutes` | 2 | skip shorter tracks, usually one dance or song from a bigger work (0 = none) |
| `--instrumental`, `--no-solo-piano` | | leave out vocal works, or solo-piano works (see below) |
| `--refill PLAYLIST_ID` | | clean up an existing playlist and top it back up to `-n` |
| `--exclude`, `--blocklist` | `blocklist.txt` | titles never to include, whoever performs them |
| `--no-history`, `--reset-history` | | ignore or forget earlier suggestions (`~/.local/share/ytm-classical/history.json`) |
| `--seed` | random | repeatable output |
| `-v` | | show how many performances/movements were collapsed into each pick |

### Big playlists

`-n 5000` fills a playlist to YouTube's limit, which takes about 4 minutes. Once the composers' own
forms run out, the tool also searches each composer with generic forms (symphony, mass, nocturne, ...).
It runs 6 searches in parallel and adds the tracks in batches of 100. Pass `--no-history` if your normal
runs should still be able to pick these works.

### Composers

About 90 composers are hand-picked in `ytm_classical/composers.py`, each with a few forms to search
for. Another 130 come from [Open Opus](https://openopus.org), a free classical-music database, and are
stored in `ytm_classical/openopus.json`. They're searched by up to 10 of their orchestral and chamber
works, with popular ones first. Refresh the list with `.venv/bin/python scripts/import_openopus.py`.

### Instrumental only, little solo piano

```sh
.venv/bin/ytm-classical -n 5000 --instrumental --no-solo-piano --no-history
.venv/bin/ytm-classical -n 5000 --instrumental --no-solo-piano --refill PLAYLIST_ID
```

`--instrumental` leaves out vocal works such as songs, masses, opera, cantatas and choral music.
`--no-solo-piano` leaves out solo-piano works such as sonatas, nocturnes, études and preludes. Piano
chamber music and concertos stay. Both flags skip the vocal or piano forms when searching, and they also
check each track's title and album.

A bare composer search can return anything, so with either flag on a track has to turn up in an allowed
search to count. That catches songs whose titles don't say they're songs, such as "Wie Ulfru fischt".
`--instrumental` also needs an instrumental word in the title or album, such as a form, an instrument or
a tempo marking. It leaves out composers known only for vocal music, such as Palestrina and Victoria.

`--refill PLAYLIST_ID` cleans up an existing playlist:

1. It removes the tracks you gave a thumbs-down, which marks them as vocal. Those works never come back;
   the list is kept in `~/.local/share/ytm-classical/classical-vocal.json`.
2. It moves the tracks you've played to a private "Classical Archive" playlist (made the first time).
3. It removes repeat recordings of the same piece, keeping the longest one.
4. It removes every track that fails the filters.
5. It adds new works until the playlist has `-n` tracks.

"Played" means in your YouTube history, which only goes back about 200 plays, so refill at least that
often to archive everything. A played work never comes back, in any recording; the list is kept in
`~/.local/share/ytm-classical/classical-played.json`. Pass `--no-archive` to leave played tracks in.

A new work is never the same work as a track that's already in the playlist.

Two recordings count as the same piece when they share a catalogue number (Op. 9 No. 2, BWV 1046, K. 622,
D. 759), or, when neither has one, the same title. Numbers that belong to one composer (BWV, K., HWV, RV
and so on) also match a copy credited to the wrong composer. A transcription that names both catalogues,
such as BWV 972 after RV 230, is its own piece.

Every mode also leaves out:

- tracks crediting three or more composers, which is how compilation filler shows up;
- interviews and "in conversation" tracks;
- baby, ballet-class and wellbeing compilations;
- with `--instrumental`, tracks with a choir or singer in the artist field. This also catches some
  instrumental pieces recorded on a choral album, such as Pärt's *Trivium*.

## Fantasy reading mode

```sh
.venv/bin/ytm-classical fantasy            # 5,000 tracks, saved as "Fantasy reading <date>"
.venv/bin/ytm-classical fantasy -n 300 --no-create -v
```

Instrumental tracks from fantasy game, film and TV soundtracks (Forgotten Realms first: Baldur's Gate 3,
Sword Coast Legends, Honor Among Thieves, plus Elder Scrolls, Witcher, Lord of the Rings, and composers
such as Derek Fiechter, Adrian von Ziegler and Michael Ghelfi). The sources are listed in
`ytm_classical/fantasy.py`.

YouTube Music has no "instrumental" or "combat" tag, so the filters are heuristics:

- **No battle or boss tracks:** titles with words like battle, boss, fight, siege or attack, and albums
  named that way, are left out.
- **Instrumental only:** titles with words like song, vocal, choir or lyrics are left out, unless they say
  "instrumental". So are tracks credited to a guest artist on a single-composer soundtrack, which is how
  sung songs show up ("I See Fire" on the Hobbit album).
- **No covers:** no solo-piano or guitar versions, cover orchestras, loops, lo-fi or fan remixes. The
  original Baldur's Gate, Icewind Dale and Neverwinter Nights soundtracks aren't on YouTube Music, so
  orchestral re-creations of them are included.
- **No repeats:** the same title by the same artist counts once, whichever album it is on.
- **No short cues:** tracks under 2 minutes, which are usually stings, jingles or cutscene cues, are left
  out.
- **No novelty themes:** Christmas, Cinco de Mayo, spa and *Deep Sea Realms* albums, Stardew Valley and
  Spiritfarer, fan re-uploads of House of the Dragon, and the Lineage soundtracks are left out, because
  they were the tracks most often removed by hand.

When a sung or combat track gets through anyway, add its title to `fantasy-blocklist.txt`.

### Removing tracks you don't like

Each playlist's tracks and the leftovers that didn't fit are kept locally in
`~/.local/share/ytm-classical/fantasy/`, not in git. Delete tracks from the playlist in YouTube Music,
then run:

```sh
.venv/bin/ytm-classical fantasy --refill               # the last playlist made, or pass its id
```

This tops the playlist back up to 5,000 from the leftovers, or searches again if they run out. Tracks
you removed are saved in `~/.local/share/ytm-classical/fantasy-removed.json` and never come back.
YouTube sometimes swaps a track for another version under a new video id and title ("Nepali Folk
Music - Kathmandu" becomes "Kathmandu"). A missing track whose title matches one still in the
playlist, by an artist with a shared name, counts as swapped, not removed.
Give a sung track a thumbs-down instead of removing it: the next refill takes it out, never brings it
back, and also lists it in `~/.local/share/ytm-classical/fantasy-vocal.json`, so vocal removals stay
apart from tracks you removed for other reasons.
It also removes tracks that no longer pass the filters, so tightening a filter and refilling cleans up
an existing playlist.
Tracks you've played (your YouTube history: about the last 200 plays) move to a private archive
playlist, "Forgotten Realms Archive" for fantasy, made the first time, and are listed in
`~/.local/share/ytm-classical/fantasy-played.json` so they never come back. They don't count as
removed. `--no-archive` leaves them in.

## Duplicates between playlists

```sh
.venv/bin/ytm-classical dedupe            # list duplicates, remove nothing
.venv/bin/ytm-classical dedupe --apply    # remove them from the older playlist
```

Looks at every playlist you own. A track is a duplicate when a newer playlist has the same video, or the
same title by the same artist under another video id. YouTube Music doesn't expose creation dates, so
"older" means lower in the library list, which YouTube orders by recent activity (a refill moves a
playlist up). `--skip PLAYLIST_ID` leaves one out. Removed tracks are saved to
`~/.local/share/ytm-classical/dedupe-removed-<time>.json`. Tracks removed from a fantasy, jazz or
microtonal playlist count as removed by hand in the next `--refill`, so they never come back.

## Drummerless jazz mode

```sh
.venv/bin/ytm-classical jazz               # 5,000 tracks, saved as "Drummerless jazz <date>"
.venv/bin/ytm-classical jazz --refill      # works the same way as fantasy --refill
```

Instrumental jazz with no drums or percussion and no solo piano. Any lead instrument is fine, and piano
is fine with other instruments. YouTube Music doesn't say who plays on a track, so most of the work is
done by the sources in `ytm_classical/jazz.py`: lineups that have no drummer by design. These include
horn and piano duos (Oscar Peterson's Pablo duets, Ruby Braff with Dick Hyman), piano or guitar with
bass (Bill Evans and Jim Hall, Charlie Haden's duets), Jimmy Giuffre's and Paul Bley's trios, solo guitar
(Joe Pass, Lenny Breau, Ralph Towner), and gypsy jazz and Hot Club string bands. On top of that:

- **No drums or percussion:** albums credited to a drummer or vibraphonist are left out, and so are
  tracks whose titles mention drums, congas, vibes and the like. Some duo and trio albums do have a
  drummer; those are listed by title in the album filter.
- **No solo piano:** titles and albums that say "solo piano" or "alone" are left out.
- **Instrumental only:** tracks credited to a singer, including "feat." credits that name one, are left
  out, along with interviews and band introductions.
- **No stock background music:** "Jazz Manouche Café" style channels and "for bakeries" albums are left
  out.
- **No big bands, quartets and up, or Latin and fusion,** since those almost always have a drummer.
- **At most 3 versions of a tune** (Minor Swing, Nuages), picked at random.

When something gets through anyway, add its title to `jazz-blocklist.txt`. Leftovers and removed tracks
are kept in `~/.local/share/ytm-classical/jazz/` and `jazz-removed.json`.

## Microtonal mode

```sh
.venv/bin/ytm-classical microtonal             # 5,000 tracks, saved as "Microtonal <date>"
.venv/bin/ytm-classical microtonal --refill    # works the same way as fantasy --refill
```

Instrumental microtonal music with no drums, percussion or vocals. Most of the xenharmonic scene (Mike
Battaglia's Lumatone videos, norokusi, Tapeworm Saga, Claudi Meneghin) is posted as YouTube videos rather
than albums, so this mode searches videos and songs for tunings (19-EDO, 31-TET, just intonation,
quarter-tone, Bohlen-Pierce and so on) as well as crawling albums of microtonal classical music (Haas,
Hába, Wyschnegradsky, Ben Johnston, Scelsi, Tenney, Radulescu, Catherine Lamb and others), plus composers
and hand-curated playlists shared in the Xenharmonic Alliance Discord's #found-xen-music. The sources
are in `ytm_classical/microtonal.py`. On top of that:

- **A tuning must be named:** a search result is kept only when its title or album names a tuning other
  than 12-EDO, unless it comes from a channel that posts only microtonal music. Temperament names that
  are also ordinary words (porcupine, mavila, orwell) and "N tet" (jazz quintets, Vietnamese Tết songs)
  count only next to a word like temperament, tuning, EDO or organ.
- **No drums or percussion:** titles that mention drums, beats or beat-driven genres are left out, along
  with artists whose music is beat-driven (Sevish, King Gizzard).
- **Instrumental only:** titles and albums that mention singing, choirs, Vocaloid, masses or operas are
  left out, along with singers (Jacob Collier, Zhea Erose).
- **No maqam, raga or gamelan:** titles that mention maqam, oud, ney, raga and the like, titles in Arabic
  or Devanagari script, and players of those traditions are left out.
- **No drone music:** pieces that hold one sustained sound throughout are left out: titles with
  "drone" or "dark ambient", Tenney's Harmonium and Swell Pieces, and drone composers (Phill Niblock,
  Éliane Radigue, Ellen Fullman, La Monte Young). A melody played "over a drone" stays.
- **No lessons or junk:** tutorials, comparisons, healing frequencies, practice drones and loops are left
  out.
- **60 tracks per artist** and at most 3 versions of a title. When that would leave the playlist short of
  its size, the artist limit rises evenly for everyone just far enough to fill it, because a short
  playlist repeats tracks sooner.

When something gets through anyway, add its title to `microtonal-blocklist.txt`. Leftovers and removed
tracks are kept in `~/.local/share/ytm-classical/microtonal/`.

## How the uniqueness check works

Each search result is turned into a *work identity* (`ytm_classical/works.py`):

1. **Composer** comes from the artist credits. Labels list the composer as an artist on real classical
   releases. A result with no recognisable composer is dropped. That removes most crossover filler,
   such as the many "Scarborough Fair" orchestral/guitar/tribute versions. Titles containing words like
   *tribute*, *relaxing*, *lo-fi* or *orchestral version* are dropped too.
2. **Catalogue numbers** (Op., BWV, K./KV, RV, Hob., D., S., HWV, Sz./BB, FP, JW, …) are normalised so that
   `KV 525` = `K. 525` and `JW VIII/17` = `JW 8/17`. Works in the same opus or set count as one, so you
   get one Op. 9 Nocturne, not three.
3. **Work title**: the composer prefix, movement ("I. Allegro…"), tempo markings, "(Live at…)",
   "(arr. …)" and the key are removed. Plurals, word order, and common German/French/Spanish forms are
   handled: "Tänze aus Galánta" = "Galanta Dances", "Sonata for Flute and Piano" = "Flute Sonata".
4. Two tracks are the same work when they share a catalogue set, or when their cleaned titles agree
   and no work number ("No. 5" vs "No. 6") or key conflicts. When it's ambiguous, the generator assumes
   "same", because missing out on a different piece costs less than hearing one twice.

From each group of performances it prefers an original over an arrangement, and the first movement
over later ones. Tracks titled only with a movement ("II. Allegro") are skipped, because they don't say
what the piece is.

`blocklist.txt` is for tunes you never want, whoever is credited. It starts with *Scarborough Fair*.

## Develop

```bash
.venv/bin/pip install -e '.[dev]'
.venv/bin/pytest
```

The tests in `tests/test_works.py` use real titles from YouTube Music, including every duplicate
found while tuning the matcher.

# ytm-classical

Builds classical-music discovery playlists for YouTube Music, with **each work appearing once**.
It searches across 92 composers from Hildegard to Caroline Shaw. For each piece it finds, it keeps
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
.venv/bin/ytm-classical                          # 25 works, any era
.venv/bin/ytm-classical -n 40 --era baroque --era early
.venv/bin/ytm-classical --composer janacek --composer bartok --per-composer 5
.venv/bin/ytm-classical --exclude "canon in d" --exclude "fur elise"
```

To save the playlist to your YouTube Music library, set up auth once. Then pass `--auth` and `--create`:

```bash
# Option A: browser headers (simplest). Follow the prompt: open music.youtube.com logged in,
# copy a POST request's headers from DevTools > Network, and paste them in.
.venv/bin/ytmusicapi browser --file browser.json
.venv/bin/ytm-classical --auth browser.json --create

# Option B: OAuth with your own Google Cloud "TVs and Limited Input devices" client
export YTM_CLIENT_ID=... YTM_CLIENT_SECRET=...
.venv/bin/ytmusicapi oauth --file oauth.json --client-id "$YTM_CLIENT_ID" --client-secret "$YTM_CLIENT_SECRET"
.venv/bin/ytm-classical --auth oauth.json --create
```

Once logged in, `--skip-listened` also leaves out works that are already in your liked songs, library,
or recent history.

| Option | Default | |
|---|---|---|
| `-n`, `--size` | 25 | number of works |
| `--era` | all | `early`, `baroque`, `classical`, `romantic`, `modern`, `contemporary` (repeatable) |
| `--composer` | all | name fragment, accents optional (repeatable) |
| `--per-composer` | 2 | maximum number of works by one composer |
| `--max-minutes` | 20 | skip longer tracks (0 = no limit) |
| `--exclude`, `--blocklist` | `blocklist.txt` | titles never to include, whoever performs them |
| `--no-history`, `--reset-history` | | ignore or forget earlier suggestions (`~/.local/share/ytm-classical/history.json`) |
| `--seed` | random | repeatable output |
| `-v` | | show how many performances/movements were collapsed into each pick |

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

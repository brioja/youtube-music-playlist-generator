"""Command line: generate a classical playlist and save it to your YouTube Music library."""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import random
import sys
from pathlib import Path

from ytmusicapi import YTMusic

from .composers import ERAS
from . import fantasy as fz
from .fantasy import FantasyGenerator
from .generator import Generator, History, to_track

DATA_DIR = Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local/share")) / "ytm-classical"
PROJECT_DIR = Path(__file__).resolve().parent.parent
DEFAULT_BLOCKLIST = PROJECT_DIR / "blocklist.txt"
FANTASY_BLOCKLIST = PROJECT_DIR / "fantasy-blocklist.txt"
FANTASY_DIR = DATA_DIR / "fantasy"  # <playlist id>.json (its tracks) and .leftovers.json, per playlist
FANTASY_REMOVED = DATA_DIR / "fantasy-removed.json"  # tracks you took out of a playlist: never again
AUTH_CANDIDATES = [DATA_DIR / "browser.json", DATA_DIR / "oauth.json",
                   PROJECT_DIR / "browser.json", PROJECT_DIR / "oauth.json"]


MAX_PLAYLIST = 5000  # YouTube's per-playlist cap
ADD_BATCH = 100
CLIENT_FILE = DATA_DIR / "client.json"  # OAuth client id/secret saved by `ytm-classical login`


def _default_auth() -> Path | None:
    return next((c for c in AUTH_CANDIDATES if c.exists()), None)


def _client_credentials() -> tuple[str, str] | None:
    """OAuth client id/secret from the environment, else from `ytm-classical login`'s saved file."""
    cid, secret = os.environ.get("YTM_CLIENT_ID"), os.environ.get("YTM_CLIENT_SECRET")
    if cid and secret:
        return cid, secret
    if CLIENT_FILE.exists():
        d = json.loads(CLIENT_FILE.read_text())
        return d["client_id"], d["client_secret"]
    return None


def _read_client_secrets(path: Path) -> tuple[str, str]:
    """client_id/secret from a Google Cloud 'Download JSON' file ({"installed": {...}} or similar)."""
    d = json.loads(path.read_text())
    inner = next((v for v in d.values() if isinstance(v, dict) and "client_id" in v), d)
    return inner["client_id"], inner["client_secret"]


def _write_private(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.touch(mode=0o600, exist_ok=True)
    path.chmod(0o600)
    path.write_text(text)


# (user data dir, browser_cookie3 loader): the loader picks the right keyring entry for decryption.
CHROME_DIRS = [(Path.home() / "snap/chromium/common/chromium", "chromium"),
               (Path.home() / ".config/chromium", "chromium"),
               (Path.home() / ".config/google-chrome", "chrome")]


def _chrome_cookie_files(profile: str | None):
    """(cookie file, loader) for each profile, most recently used first."""
    found = []
    for base, loader in CHROME_DIRS:
        dirs = [base / profile] if profile else [base / "Default", *base.glob("Profile *")]
        for d in dirs:
            for f in (d / "Network/Cookies", d / "Cookies"):  # Chrome 96+ moved it under Network/
                if f.exists():
                    found.append((f, loader))
                    break
    return sorted(found, key=lambda fl: fl[0].stat().st_mtime, reverse=True)


def _account_name(auth: Path) -> str | None:
    try:
        return YTMusic(str(auth)).get_account_info().get("accountName")
    except Exception:
        return None


def browser_login(profile: str | None) -> int:
    """Write browser.json from the YouTube cookies of a logged-in Chrome/Chromium profile (no DevTools)."""
    import browser_cookie3
    from ytmusicapi.helpers import initialize_headers
    for cookie_file, loader in _chrome_cookie_files(profile):
        try:
            jar = getattr(browser_cookie3, loader)(cookie_file=str(cookie_file), domain_name="youtube.com")
        except Exception as e:
            print(f"warning: couldn't read {cookie_file}: {e}", file=sys.stderr)
            continue
        cookies = {c.name: c.value for c in jar if c.domain.endswith("youtube.com")}
        if "__Secure-3PAPISID" not in cookies:
            continue  # this profile isn't logged in to YouTube
        headers = dict(initialize_headers())
        headers.update({
            "cookie": "; ".join(f"{k}={v}" for k, v in cookies.items()),
            "x-goog-authuser": "0",  # first Google account signed in to that profile
            "authorization": "SAPISIDHASH 0",  # placeholder: ytmusicapi recomputes it per request
        })
        _write_private(AUTH_CANDIDATES[0], json.dumps(headers, indent=2))
        name = _account_name(AUTH_CANDIDATES[0])
        if name is None:
            AUTH_CANDIDATES[0].unlink()
            print(f"warning: {cookie_file.parent} has YouTube cookies but YouTube doesn't accept them "
                  "(logged out or expired); skipping it", file=sys.stderr)
            continue
        print(f"Logged in as {name!r}, copied from {cookie_file.parent}. Saved to {AUTH_CANDIDATES[0]}")
        print("If that's the wrong account, pass --profile. If saving stops working later "
              "(e.g. you logged out of YouTube), run this again.")
        return 0
    print("No Chrome/Chromium profile is logged in to YouTube. Log in at https://music.youtube.com, "
          "then run `ytm-classical login --browser` again.", file=sys.stderr)
    return 1


def login(argv) -> int:
    p = argparse.ArgumentParser(prog="ytm-classical login", description="Log in to YouTube Music.")
    p.add_argument("--browser", action="store_true",
                   help="copy your login from Chrome/Chromium, where you're logged in to music.youtube.com "
                        "(works today; Google currently rejects OAuth tokens, see README)")
    p.add_argument("--profile", help="Chrome profile directory name, e.g. 'Profile 3' (default: first logged in)")
    p.add_argument("client_secrets", nargs="?", type=Path,
                   help="OAuth: the JSON file from Google Cloud > Clients > Download JSON "
                        "(default: newest ~/Downloads/client_secret_*.json, else the saved client)")
    a = p.parse_args(argv)
    if not 1 <= a.size <= MAX_PLAYLIST:
        p.error(f"-n must be between 1 and {MAX_PLAYLIST} (YouTube's playlist limit)")
    if a.browser:
        return browser_login(a.profile)

    path = a.client_secrets
    if path is None:
        found = sorted((Path.home() / "Downloads").glob("client_secret_*.json"), key=lambda f: f.stat().st_mtime)
        path = found[-1] if found else None
    if path is not None:
        cid, secret = _read_client_secrets(path)
        _write_private(CLIENT_FILE, json.dumps({"client_id": cid, "client_secret": secret}, indent=2))
        print(f"Saved OAuth client from {path} to {CLIENT_FILE}")
    creds = _client_credentials()
    if creds is None:
        p.error("no OAuth client found. Download its JSON from Google Cloud (Google Auth Platform > Clients) "
                "and pass the file, e.g. `ytm-classical login ~/Downloads/client_secret_....json`")

    from ytmusicapi import setup_oauth
    token = AUTH_CANDIDATES[1]  # DATA_DIR/oauth.json
    token.parent.mkdir(parents=True, exist_ok=True)
    print("Opening Google's device sign-in page. Approve access there, then come back and press Enter.")
    old = os.umask(0o077)  # token file readable only by you
    try:
        setup_oauth(*creds, filepath=str(token), open_browser=True)
    finally:
        os.umask(old)
    print(f"Logged in. Token saved to {token}; `ytm-classical` will now save playlists to your library.")
    return 0


def _read_blocklist(path: Path) -> list[str]:
    if not path.exists():
        return []
    return [ln.strip() for ln in path.read_text().splitlines() if ln.strip() and not ln.startswith("#")]


def _listened_works(yt: YTMusic):
    """Works in the user's liked songs, library and recent history (needs auth)."""
    results = []
    for fetch in (lambda: yt.get_history(), lambda: yt.get_liked_songs(limit=1000)["tracks"],
                  lambda: yt.get_library_songs(limit=1000)):
        try:
            results.extend(fetch())
        except Exception as e:  # one source failing shouldn't stop the run
            print(f"warning: couldn't read part of your library: {e}", file=sys.stderr)
    return [t.work for t in (to_track(r) for r in results) if t]


def _client(auth: Path | None) -> YTMusic:
    if auth is None:
        return YTMusic()  # anonymous: search only
    if "refresh_token" in auth.read_text():  # oauth.json from `ytm-classical login`
        creds = _client_credentials()
        if creds is None:
            sys.exit(f"error: {auth} is an OAuth token but no OAuth client is saved; run `ytm-classical login`")
        from ytmusicapi import OAuthCredentials
        return YTMusic(str(auth), oauth_credentials=OAuthCredentials(client_id=creds[0], client_secret=creds[1]))
    return YTMusic(str(auth))  # browser.json from `ytmusicapi browser`


def _add_tracks(yt: YTMusic, pid: str, ids: list[str]) -> bool:
    for i in range(0, len(ids), ADD_BATCH):
        r = yt.add_playlist_items(pid, ids[i:i + ADD_BATCH], duplicates=True)
        if not (isinstance(r, dict) and r.get("status") == "STATUS_SUCCEEDED"):
            print(f"Adding tracks {i + 1}-{i + ADD_BATCH} failed: {r}", file=sys.stderr)
            return False
    return True


def _save_playlist(yt: YTMusic, title: str, desc: str, ids: list[str], public: bool) -> str | None:
    """Create the playlist with the first batch of tracks, then add the rest in batches."""
    privacy = "PUBLIC" if public else "PRIVATE"
    pid = yt.create_playlist(title, desc, privacy_status=privacy, video_ids=ids[:ADD_BATCH])
    if not isinstance(pid, str):
        print(f"Playlist creation failed: {pid}", file=sys.stderr)
        return None
    if not _add_tracks(yt, pid, ids[ADD_BATCH:]):
        return None
    print(f"\nCreated: https://music.youtube.com/playlist?list={pid}")
    return pid


def _playlist_entries(yt: YTMusic, pid: str) -> tuple[list[dict], list[dict]]:
    """The playlist's entries, split into (first copies, later copies of the same video).

    Read once, before changing anything: YouTube can serve a stale playlist for a while after an
    edit. Later copies appear when YouTube files a newly added track under a video id that's
    already in the playlist (one song, several ids), which no check before adding can see.
    """
    seen, keep, extra = set(), [], []
    for t in yt.get_playlist(pid, limit=None)["tracks"]:
        if not t.get("videoId"):
            continue
        (extra if t["videoId"] in seen else keep).append(t)
        seen.add(t["videoId"])
    return keep, extra


def _remove_entries(yt: YTMusic, pid: str, entries: list[dict], why: str) -> bool:
    """Remove these playlist entries, in batches; say how many went and why."""
    entries = [t for t in entries if t.get("setVideoId")]
    for i in range(0, len(entries), ADD_BATCH):
        r = yt.remove_playlist_items(pid, entries[i:i + ADD_BATCH])
        if "SUCCEEDED" not in str(r):
            print(f"Removing tracks failed: {r}", file=sys.stderr)
            return False
    if entries:
        print(f"Removed {len(entries)} {why}.", file=sys.stderr)
    return True


def _fantasy_files(pid: str) -> tuple[Path, Path]:
    return FANTASY_DIR / f"{pid}.json", FANTASY_DIR / f"{pid}.leftovers.json"


def _latest_fantasy_playlist() -> str | None:
    files = sorted((p for p in FANTASY_DIR.glob("*.json") if not p.name.endswith(".leftovers.json")),
                   key=lambda p: p.stat().st_mtime, reverse=True) if FANTASY_DIR.exists() else []
    return files[0].stem if files else None


def fantasy_refill(yt: YTMusic, gen: FantasyGenerator, pid: str, size: int, blocklist) -> int:
    tracks_file, leftovers_file = _fantasy_files(pid)
    entries, extra = _playlist_entries(yt, pid)
    if not _remove_entries(yt, pid, extra, "duplicate(s)"):
        return 1
    current = fz.from_playlist(entries)
    saved = fz.load_tracks(tracks_file)
    removed = fz.load_tracks(FANTASY_REMOVED)
    leftovers = fz.load_tracks(leftovers_file)
    if not saved:  # first refill of a playlist made before leftovers were kept
        saved = current
    pruned = {t.video_id for t in current if fz.unwanted(t, blocklist)}
    if not _remove_entries(yt, pid, [t for t in entries if t["videoId"] in pruned],
                           "track(s) that no longer pass the filters"):
        return 1
    current = [t for t in current if t.video_id not in pruned]
    saved = [t for t in saved if t.video_id not in pruned]  # filtered out, not removed by hand
    newly_removed, add, rest = fz.refill_plan(current, saved, leftovers, removed, size, blocklist)
    if newly_removed:
        removed += newly_removed
        fz.save_tracks(FANTASY_REMOVED, removed)
        print(f"Remembered {len(newly_removed)} track(s) you removed; they won't come back.", file=sys.stderr)
    need = size - len(current) - len(add)
    if need > 0 or not leftovers_file.exists():  # leftovers ran dry (or were never saved): search again
        fresh = gen.candidates(exclude=[*removed, *current, *add])
        add += fresh[:max(need, 0)]
        rest = fresh[max(need, 0):]
    if add and not _add_tracks(yt, pid, [t.video_id for t in add]):
        return 1
    fz.save_tracks(tracks_file, current + add)
    fz.save_tracks(leftovers_file, rest)
    print(f"Added {len(add)} track(s): {len(current) + len(add)} in the playlist, {len(rest)} leftovers kept "
          f"in {leftovers_file}")
    print(f"https://music.youtube.com/playlist?list={pid}")
    return 0


def classical_refill(yt: YTMusic, gen: Generator, pid: str, size: int) -> int:
    entries, extra = _playlist_entries(yt, pid)
    if not _remove_entries(yt, pid, extra, "duplicate(s)"):
        return 1
    current = [(t["videoId"], f"{t.get('title') or ''} {(t.get('album') or {}).get('name') or ''}")
               for t in entries]
    print(f"{len(current)} tracks in the playlist; searching for what passes the filters…", file=sys.stderr)
    remove, add = gen.refill_plan(current, size)
    gone = set(remove)
    if not _remove_entries(yt, pid, [t for t in entries if t["videoId"] in gone], "track(s) that fail the filters"):
        return 1
    if add and not _add_tracks(yt, pid, [t.video_id for t in add]):
        return 1
    print(f"Removed {len(remove)}, added {len(add)}: {len(current) - len(remove) + len(add)} tracks.")
    print(f"https://music.youtube.com/playlist?list={pid}")
    return 0


def fantasy(argv) -> int:
    p = argparse.ArgumentParser(
        prog="ytm-classical fantasy",
        description="Instrumental fantasy soundtrack music for reading: no battle or boss tracks, no repeats.")
    p.add_argument("-n", "--size", type=int, default=MAX_PLAYLIST,
                   help=f"number of tracks (default and max {MAX_PLAYLIST})")
    p.add_argument("--blocklist", type=Path, default=FANTASY_BLOCKLIST,
                   help=f"track titles to leave out, one per line (default: {FANTASY_BLOCKLIST})")
    p.add_argument("--auth", type=Path, help="ytmusicapi auth file (default: same as the classical mode)")
    p.add_argument("--no-create", dest="create", action="store_false",
                   help="don't save; just print the tracks and a 50-track listen link")
    p.add_argument("--title", help="playlist title (default: 'Fantasy reading <date>')")
    p.add_argument("--public", action="store_true", help="make the playlist public (default private)")
    p.add_argument("--seed", type=int, help="random seed, for repeatable output")
    p.add_argument("--refill", nargs="?", const="latest", metavar="PLAYLIST_ID",
                   help="top a fantasy playlist back up to -n tracks from its leftovers, after you removed "
                        "tracks you didn't like (default: the last one made); removed tracks never come back")
    p.add_argument("-v", "--verbose", action="store_true", help="show every skipped track and why")
    a = p.parse_args(argv)
    if not 1 <= a.size <= MAX_PLAYLIST:
        p.error(f"-n must be between 1 and {MAX_PLAYLIST} (YouTube's playlist limit)")
    if a.refill:
        a.create = True
    auth = a.auth or _default_auth()
    if a.create and not auth:
        p.error("saving needs a login: run `ytm-classical login --browser` once, or pass --no-create.")
    yt = _client(auth)

    blocklist = _read_blocklist(a.blocklist)
    gen = FantasyGenerator(yt, blocklist=blocklist, rng=random.Random(a.seed))
    if a.refill:
        pid = _latest_fantasy_playlist() if a.refill == "latest" else a.refill
        if not pid:
            p.error("no fantasy playlist made yet: pass its id, e.g. --refill PLJe7DsTjMz_c")
        return fantasy_refill(yt, gen, pid, a.size, blocklist)
    candidates = gen.candidates(exclude=fz.load_tracks(FANTASY_REMOVED))
    tracks, leftovers = candidates[:a.size], candidates[a.size:]
    if a.verbose:
        for line in gen.log:
            print(f"  · {line}", file=sys.stderr)
    if not tracks:
        print("No tracks found.", file=sys.stderr)
        return 1
    if len(tracks) < a.size:
        print(f"Only {len(tracks)} tracks passed the filters (asked for {a.size}).", file=sys.stderr)
    width = len(str(len(tracks)))
    for i, t in enumerate(tracks, 1):
        mins, secs = divmod(t.duration_s, 60)
        print(f"{i:>{width}}. {t.title} — {t.artist} ({t.album}, {mins}:{secs:02d})")

    ids = [t.video_id for t in tracks]
    if a.create:
        title = a.title or f"Fantasy reading {dt.date.today():%Y-%m-%d}"
        desc = "Generated by ytm-classical fantasy: instrumental, no battle or boss tracks, no repeats."
        pid = _save_playlist(yt, title, desc, ids, a.public)
        if not pid:
            return 1
        tracks_file, leftovers_file = _fantasy_files(pid)
        fz.save_tracks(tracks_file, tracks)
        fz.save_tracks(leftovers_file, leftovers)
        print(f"{len(leftovers)} leftovers kept for `ytm-classical fantasy --refill`")
        return 0
    print(f"\nListen now: https://www.youtube.com/watch_videos?video_ids={','.join(ids[:50])}")
    return 0


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if argv[:1] == ["login"]:
        return login(argv[1:])
    if argv[:1] == ["fantasy"]:
        return fantasy(argv[1:])
    p = argparse.ArgumentParser(prog="ytm-classical", description=__doc__)
    p.add_argument("-n", "--size", type=int, default=30, help=f"number of works (default 30, max {MAX_PLAYLIST})")
    p.add_argument("--era", action="append", choices=ERAS, help="limit to an era (repeatable)")
    p.add_argument("--composer", action="append", help="limit to composers matching this name (repeatable)")
    p.add_argument("--per-composer", type=int, default=2, help="max works per composer (default 2)")
    p.add_argument("--max-minutes", type=int, default=20, help="skip tracks longer than this (0 = no limit)")
    p.add_argument("--min-minutes", type=float, default=2,
                   help="skip tracks shorter than this, usually fragments of a bigger work (default 2, 0 = none)")
    p.add_argument("--exclude", action="append", default=[], help="title words to never include (repeatable)")
    p.add_argument("--blocklist", type=Path, default=DEFAULT_BLOCKLIST, help="file of titles to never include")
    p.add_argument("--auth", type=Path,
                   help=f"ytmusicapi auth file (browser.json or oauth.json); default: first found of "
                        f"{', '.join(str(c) for c in AUTH_CANDIDATES)}")
    p.add_argument("--create", action="store_true", default=True,
                   help="save the playlist to your YouTube Music library (the default)")
    p.add_argument("--no-create", dest="create", action="store_false",
                   help="don't save; just print an anonymous listen link (no login needed)")
    p.add_argument("--title", help="playlist title (default: 'Classical discoveries <date>')")
    p.add_argument("--public", action="store_true", help="make the created playlist public (default private)")
    p.add_argument("--skip-listened", action="store_true",
                   help="leave out works already in your library, likes or history (needs --auth)")
    p.add_argument("--no-history", action="store_true", help="don't skip or record previously suggested works")
    p.add_argument("--reset-history", action="store_true", help="forget previously suggested works")
    p.add_argument("--seed", type=int, help="random seed, for repeatable output")
    p.add_argument("--instrumental", action="store_true", help="leave out vocal works (songs, masses, opera, …)")
    p.add_argument("--no-solo-piano", dest="solo_piano", action="store_false",
                   help="leave out solo-piano works (piano chamber music and concertos stay)")
    p.add_argument("--refill", metavar="PLAYLIST_ID",
                   help="clean up an existing playlist instead of making one: remove tracks that don't pass "
                        "the filters, then add new works until it has -n tracks")
    p.add_argument("-v", "--verbose", action="store_true", help="show dedup decisions")
    a = p.parse_args(argv)

    if a.auth is None and (a.create or a.skip_listened):
        a.auth = _default_auth()
    if (a.create or a.skip_listened) and not a.auth:
        p.error("saving to your library needs a login: run `ytm-classical login --browser` once "
                "(see README), or pass --no-create for an anonymous listen link.")
    yt = _client(a.auth)

    hist_path = DATA_DIR / "history.json"
    if a.reset_history and hist_path.exists():
        hist_path.unlink()
    history = None if a.no_history else History(hist_path)

    gen = Generator(
        yt, eras=a.era, composers=a.composer, per_composer=a.per_composer,
        blocklist=[*_read_blocklist(a.blocklist), *a.exclude],
        exclude=_listened_works(yt) if a.skip_listened else [],
        history=history, max_minutes=a.max_minutes, min_minutes=a.min_minutes, rng=random.Random(a.seed),
        instrumental=a.instrumental, solo_piano=a.solo_piano,
    )
    if a.refill:
        return classical_refill(yt, gen, a.refill, a.size)
    tracks = gen.generate(a.size)
    if a.verbose:
        for line in gen.log:
            print(f"  · {line}", file=sys.stderr)
    if not tracks:
        print("No new works found. Try other eras/composers, or --reset-history.", file=sys.stderr)
        return 1

    width = len(str(len(tracks)))
    for i, t in enumerate(tracks, 1):
        mins, secs = divmod(t.duration_s, 60)
        print(f"{i:>{width}}. {t.work.composer} — {t.title}  ({t.performers}, {mins}:{secs:02d})")

    ids = [t.video_id for t in tracks]
    if a.create:
        title = a.title or f"Classical discoveries {dt.date.today():%Y-%m-%d}"
        desc = "Generated by ytm-classical: one performance per work, no repeats."
        if not _save_playlist(yt, title, desc, ids, a.public):
            return 1
    else:
        # Anonymous playlist, no login needed (YouTube caps these at 50 videos).
        print(f"\nListen now: https://www.youtube.com/watch_videos?video_ids={','.join(ids[:50])}")

    if history is not None:
        for t in tracks:
            history.add(t.work)
        history.save()
    return 0


if __name__ == "__main__":
    sys.exit(main())

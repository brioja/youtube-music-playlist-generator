import json

from ytm_classical import cli


def test_read_client_secrets_from_download(tmp_path):
    f = tmp_path / "client_secret_x.json"
    f.write_text(json.dumps({"installed": {"client_id": "id.apps", "client_secret": "s3", "token_uri": "t"}}))
    assert cli._read_client_secrets(f) == ("id.apps", "s3")


def test_client_credentials_prefers_env_then_saved_file(tmp_path, monkeypatch):
    monkeypatch.setattr(cli, "CLIENT_FILE", tmp_path / "client.json")
    monkeypatch.delenv("YTM_CLIENT_ID", raising=False)
    monkeypatch.delenv("YTM_CLIENT_SECRET", raising=False)
    assert cli._client_credentials() is None
    cli._write_private(cli.CLIENT_FILE, json.dumps({"client_id": "a", "client_secret": "b"}))
    assert cli._client_credentials() == ("a", "b")
    assert cli.CLIENT_FILE.stat().st_mode & 0o777 == 0o600
    monkeypatch.setenv("YTM_CLIENT_ID", "e")
    monkeypatch.setenv("YTM_CLIENT_SECRET", "f")
    assert cli._client_credentials() == ("e", "f")


def test_chrome_cookie_files_newest_first_and_network_dir(tmp_path, monkeypatch):
    import os
    chromium, chrome = tmp_path / "chromium", tmp_path / "google-chrome"
    old = chrome / "Default" / "Cookies"
    new = chromium / "Default" / "Network" / "Cookies"
    stale = chromium / "Default" / "Cookies"  # pre-Chrome-96 leftover next to Network/Cookies
    for f in (old, new, stale):
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text("")
    os.utime(old, (1, 1))
    monkeypatch.setattr(cli, "CHROME_DIRS", [(chrome, "chrome"), (chromium, "chromium")])
    assert cli._chrome_cookie_files(None) == [(new, "chromium"), (old, "chrome")]


def test_unlisted_playlist_entries_count_toward_the_cap():
    from ytm_classical.cli import _playlist_entries

    class YT:
        def get_playlist(self, pid, limit):
            return {"trackCount": 5, "tracks": [{"videoId": "a"}, {"videoId": "b"}, {"videoId": "a"}]}

    keep, extra, hidden = _playlist_entries(YT(), "p")
    assert [t["videoId"] for t in keep] == ["a", "b"] and len(extra) == 1 and hidden == 2


def test_repeated_works_keep_the_longest_recording():
    from ytm_classical.cli import _repeated_works

    def entry(vid, title, secs, *artists):
        return {"videoId": vid, "title": title, "duration_seconds": secs,
                "artists": [{"name": a} for a in artists], "album": None}

    entries = [entry("a", "Symphony No. 7 in E Major, WAB 107: III. Scherzo", 600, "Anton Bruckner"),
               entry("b", "Symphony No. 7 in E Major, WAB 107: I. Allegro moderato", 1300, "Anton Bruckner"),
               entry("c", "Symphony No. 8 in C Minor, WAB 108: I. Allegro moderato", 900, "Anton Bruckner")]
    assert [t["videoId"] for t in _repeated_works(entries)] == ["a"]


def test_refill_takes_out_thumbs_down_tracks_as_vocal(tmp_path, monkeypatch):
    from ytm_classical import cli
    from ytm_classical import fantasy as fz

    monkeypatch.setattr(cli, "DATA_DIR", tmp_path)
    mode = cli.ALBUM_MODES["fantasy"]
    entry = lambda vid, title, like="INDIFFERENT": {
        "videoId": vid, "setVideoId": "s" + vid, "title": title, "artists": [{"name": "Derek Fiechter"}],
        "album": {"name": "Elf Lands"}, "duration_seconds": 200, "likeStatus": like}
    tracks = [entry("a", "Elven Glade"), entry("b", "Elven Lament", "DISLIKE")]
    spare = fz.Track("c", "Moonlit Grove", "Derek Fiechter", "Elf Lands", 200)
    mode.dir.mkdir(parents=True)
    tracks_file, leftovers_file = cli._mode_files(mode, "p")
    fz.save_tracks(tracks_file, fz.from_playlist(tracks))
    fz.save_tracks(leftovers_file, [spare])

    class YT:
        removed, added = [], []
        def get_playlist(self, pid, limit):
            return {"trackCount": 2, "tracks": tracks}
        def remove_playlist_items(self, pid, items):
            self.removed += [t["videoId"] for t in items]
            return "STATUS_SUCCEEDED"
        def add_playlist_items(self, pid, ids, duplicates):
            self.added += ids
            return {"status": "STATUS_SUCCEEDED"}

    yt = YT()
    assert cli.album_refill(yt, mode, fz.FantasyGenerator(yt), "p", 2, []) == 0
    assert yt.removed == ["b"] and yt.added == ["c"]
    assert [t.video_id for t in fz.load_tracks(mode.vocal)] == ["b"]
    assert [t.video_id for t in fz.load_tracks(mode.removed)] == ["b"]
    assert [t.video_id for t in fz.load_tracks(tracks_file)] == ["a", "c"]


def _archive_yt(tracks, history, archive=None):
    class YT:
        removed, added, made = [], {}, []
        def get_history(self):
            return [{"videoId": v} for v in history]
        def get_library_playlists(self, limit):
            return [{"playlistId": "arch", "title": archive, "owned": True}] if archive else []
        def get_playlist(self, pid, limit):
            return {"trackCount": len(tracks), "tracks": tracks} if pid == "p" else {"tracks": [{"videoId": "old"}]}
        def create_playlist(self, title, desc, privacy_status, video_ids):
            self.made.append((title, privacy_status))
            self.added.setdefault("new", []).extend(video_ids)
            return "new"
        def remove_playlist_items(self, pid, items):
            self.removed += [t["videoId"] for t in items]
            return "STATUS_SUCCEEDED"
        def add_playlist_items(self, pid, ids, duplicates):
            self.added.setdefault(pid, []).extend(ids)
            return {"status": "STATUS_SUCCEEDED"}
    return YT()


def test_refill_moves_played_tracks_to_the_archive_and_never_brings_them_back(tmp_path, monkeypatch):
    from ytm_classical import cli
    from ytm_classical import fantasy as fz

    monkeypatch.setattr(cli, "DATA_DIR", tmp_path)
    mode = cli.ALBUM_MODES["fantasy"]
    entry = lambda vid, title: {
        "videoId": vid, "setVideoId": "s" + vid, "title": title, "artists": [{"name": "Derek Fiechter"}],
        "album": {"name": "Elf Lands"}, "duration_seconds": 200, "likeStatus": "INDIFFERENT"}
    tracks = [entry("a", "Elven Glade"), entry("b", "Elven Lament")]
    mode.dir.mkdir(parents=True)
    tracks_file, leftovers_file = cli._mode_files(mode, "p")
    fz.save_tracks(tracks_file, fz.from_playlist(tracks))
    # The played track is also a leftover (it was offered once before): it must not come straight back.
    fz.save_tracks(leftovers_file, [fz.Track("b", "Elven Lament", "Derek Fiechter", "Elf Lands", 200),
                                    fz.Track("c", "Moonlit Grove", "Derek Fiechter", "Elf Lands", 200)])

    yt = _archive_yt(tracks, history=["b", "zz"], archive="Forgotten Realms Archive")
    assert cli.album_refill(yt, mode, fz.FantasyGenerator(yt), "p", 2, []) == 0
    assert yt.removed == ["b"]
    assert yt.added == {"arch": ["b"], "p": ["c"]}
    assert [t.video_id for t in fz.load_tracks(mode.played)] == ["b"]
    assert fz.load_tracks(mode.removed) == []  # played, not disliked
    assert [t.video_id for t in fz.load_tracks(tracks_file)] == ["a", "c"]


def test_classical_refill_archives_played_works_in_a_new_private_playlist(tmp_path, monkeypatch):
    from ytm_classical import cli

    monkeypatch.setattr(cli, "DATA_DIR", tmp_path)
    monkeypatch.setattr(cli, "CLASSICAL_PLAYED", tmp_path / "classical-played.json")
    monkeypatch.setattr(cli, "CLASSICAL_VOCAL", tmp_path / "classical-vocal.json")
    tracks = [{"videoId": "a", "setVideoId": "sa", "title": "Symphony No. 5 in C Minor, Op. 67",
               "artists": [{"name": "Ludwig van Beethoven"}], "album": {"name": "Symphonies"}}]
    yt = _archive_yt(tracks, history=["a"])

    class Gen:
        exclude = []
        def refill_plan(self, current, size):
            assert current == []
            return [], []

    gen = Gen()
    assert cli.classical_refill(yt, gen, "p", 1) == 0
    assert yt.made == [("Classical Archive", "PRIVATE")] and yt.added == {"new": ["a"]}
    assert yt.removed == ["a"]
    assert [w.composer for w in gen.exclude] == ["Ludwig van Beethoven"]


def test_classical_refill_takes_out_thumbs_down_works_for_good(tmp_path, monkeypatch):
    from ytm_classical import cli

    monkeypatch.setattr(cli, "CLASSICAL_PLAYED", tmp_path / "classical-played.json")
    monkeypatch.setattr(cli, "CLASSICAL_VOCAL", tmp_path / "classical-vocal.json")
    tracks = [{"videoId": "a", "setVideoId": "sa", "title": "Symphony No. 9 in D Minor, Op. 125: IV. Finale",
               "artists": [{"name": "Ludwig van Beethoven"}], "album": None, "likeStatus": "DISLIKE"}]
    yt = _archive_yt(tracks, history=["a"])  # played too, but a thumbs-down isn't archived

    class Gen:
        def __init__(self):
            self.exclude = []
        def refill_plan(self, current, size):
            assert current == []
            return [], []

    gen = Gen()
    assert cli.classical_refill(yt, gen, "p", 1) == 0
    assert yt.removed == ["a"] and yt.made == [] and yt.added == {}
    assert [t["videoId"] for t in json.loads(cli.CLASSICAL_VOCAL.read_text())] == ["a"]
    assert not cli.CLASSICAL_PLAYED.exists()
    later = Gen()  # a later refill, with the track gone, still keeps the work out
    assert cli.classical_refill(_archive_yt([], history=[]), later, "p", 1) == 0
    assert [w.composer for w in later.exclude] == ["Ludwig van Beethoven"]


def test_a_short_listing_is_read_again():
    from ytm_classical import cli

    class YT:
        calls = 0
        def get_playlist(self, pid, limit):
            self.calls += 1
            n = 40 if self.calls == 1 else 98
            return {"trackCount": 100, "tracks": [{"videoId": str(i)} for i in range(n)]}

    yt = YT()
    keep, extra, hidden = cli._playlist_entries(yt, "p")
    assert yt.calls == 2 and len(keep) == 98 and hidden == 2

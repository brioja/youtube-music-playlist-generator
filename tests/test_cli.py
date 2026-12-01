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

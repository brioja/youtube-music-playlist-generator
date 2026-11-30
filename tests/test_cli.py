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

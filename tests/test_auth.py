from pathlib import Path

from goodreads_tools.auth.session import (
    SessionData,
    find_firefox_cookie_file,
    load_session,
    parse_cookie_string,
    save_session,
)


def test_parse_cookie_string() -> None:
    cookies = parse_cookie_string("_session_id2=abc; ccsid=123; locale=en")
    assert cookies["_session_id2"] == "abc"
    assert cookies["ccsid"] == "123"
    assert cookies["locale"] == "en"


def test_save_and_load_session(tmp_path: Path) -> None:
    path = tmp_path / "session.json"
    session = SessionData(cookies={"a": "b"}, source="test", created_at=1.0)
    save_session(session, path)
    loaded = load_session(path)
    assert loaded.cookies == {"a": "b"}
    assert loaded.source == "test"


def test_find_firefox_cookie_file_msix(tmp_path: Path, monkeypatch) -> None:
    package = "Mozilla.Firefox_abcd1234efghj"
    profile = (
        tmp_path
        / "Packages"
        / package
        / "LocalCache"
        / "Roaming"
        / "Mozilla"
        / "Firefox"
        / "Profiles"
        / "abc12345.default-release"
    )
    profile.mkdir(parents=True)
    cookie_file = profile / "cookies.sqlite"
    cookie_file.write_bytes(b"")

    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    monkeypatch.delenv("APPDATA", raising=False)

    assert find_firefox_cookie_file() == str(cookie_file)


def test_find_firefox_cookie_file_missing(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    monkeypatch.delenv("APPDATA", raising=False)
    assert find_firefox_cookie_file() is None

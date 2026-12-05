from __future__ import annotations

import csv
from pathlib import Path

import pytest

from conftest import make_track
from crate.naming import SearchMode
from crate.settings import Settings
from crate.soulseek import (
    build_command,
    credentials_file,
    explain,
    failure_reasons,
    parse_line,
    search_name,
    write_search_csv,
)


def test_parse_line() -> None:
    e = parse_line("[003] SongJob: searching: The Martinez Brothers - Rizzla")
    assert e is not None and (e.event, e.name) == ("searching", "The Martinez Brothers - Rizzla")
    e = parse_line(r"[003] SongJob: succeeded: A - B: local\userB\Releases\A - B.aiff")
    assert e is not None and (e.event, e.name) == ("succeeded", "A - B")
    e = parse_line("[003] SongJob: failed [No search results]: SOSA - The Sax")
    assert e is not None and (e.event, e.reason, e.name) == (
        "failed",
        "No search results",
        "SOSA - The Sax",
    )
    assert parse_line("[cli] Starting CLI session") is None


def test_search_csv_by_length(tmp_path: Path) -> None:
    t = make_track("Song - Radio Edit", "Marian (BR)", duration=200)
    path = tmp_path / "s.csv"
    write_search_csv(path, [t], SearchMode.BY_LENGTH, Settings())
    rows = list(csv.reader(path.open(encoding="utf-8")))
    assert rows[0] == ["Artist", "Title", "Album", "Length"]
    assert rows[1][:2] == ["Marian", "Song"]
    assert rows[1][3] == str(200 + 20 + 150)
    assert search_name(t, SearchMode.BY_NAME) == "Marian - Song (Extended Mix)"


def test_command(tmp_path: Path) -> None:
    exe = tmp_path / "sockseek.exe"
    mp3 = build_command(
        exe,
        tmp_path / "s.csv",
        tmp_path,
        SearchMode.MP3,
        Settings(),
        tmp_path / "l.log",
        config=tmp_path / "c.conf",
    )
    assert "--min-bitrate" in mp3 and "320" in mp3
    assert mp3[mp3.index("--config") + 1] == str(tmp_path / "c.conf")
    mock = build_command(
        exe,
        tmp_path / "s.csv",
        tmp_path,
        SearchMode.BY_LENGTH,
        Settings(),
        tmp_path / "l.log",
        config=None,
        mock_dir=tmp_path,
    )
    assert "--mock-files-dir" in mock and "--config" not in mock
    assert mock[mock.index("--length-tol") + 1] == "150"


def test_credentials_file_is_removed() -> None:
    with credentials_file("user", "pass") as config:
        assert config.read_text(encoding="utf-8") == "username = user\npassword = pass\n"
        folder = config.parent
    assert not folder.exists()
    with pytest.raises(ValueError), credentials_file("user", "pa\nss"):
        pass


def test_failure_reasons() -> None:
    log = "x\n[001] SongJob: failed [All downloads failed]: A - B\n"
    reasons = failure_reasons(log)
    assert reasons == {"a - b": "All downloads failed"}
    assert "nadie lo sirvió" in explain("All downloads failed", SearchMode.ORIGINAL)
    assert "MP3" in explain("No search results", SearchMode.MP3)

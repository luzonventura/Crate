from __future__ import annotations

from pathlib import Path

import pytest

from conftest import write_exportify
from crate.playlist import PlaylistError, clean_title, file_artists, read_exportify, spotify_version


@pytest.mark.parametrize(
    ("name", "title", "remix"),
    [
        ("Where You Are - Original Mix", "Where You Are", ""),
        ("Losing It - Radio Edit", "Losing It", ""),
        ("Rizzla (feat. Gordo)", "Rizzla", ""),
        ("Touched - Mahony Remix", "Touched", "Mahony Remix"),
        ("Touched (Mahony Extended Remix)", "Touched", "Mahony Remix"),
        ("Song ft. Someone", "Song", ""),
        ("Track - 2012 Remaster", "Track", ""),
    ],
)
def test_clean_title(name: str, title: str, remix: str) -> None:
    assert clean_title(name) == (title, remix)


@pytest.mark.parametrize(
    ("name", "version"),
    [
        ("Losing It - Radio Edit", "Radio Edit"),
        ("No Le Bajes - Club Mix", "Club Mix"),
        ("Burnin' - Art Edit", "Art Edit"),
        ("Where You Are - Original Mix", ""),
        ("Touched - Mahony Remix", ""),
        ("Song - Extended Mix", ""),
    ],
)
def test_spotify_version(name: str, version: str) -> None:
    assert spotify_version(name) == version


def test_file_artists_drops_remixers_and_editors() -> None:
    assert file_artists(["Louis Millne", "Mahony"], "Mahony Remix") == "Louis Millne"
    assert file_artists(["Tim James (UK)", "Souler (ES)"], "Souler (ES) Remix") == "Tim James (UK)"
    assert file_artists(["A", "CASSIMM"], "CASSIMM Radio Edit") == "A"
    # Si solo queda el remixer, se queda (mejor un artista que ninguno).
    assert file_artists(["Mahony"], "Mahony Remix") == "Mahony"


def test_file_artists_limits_length() -> None:
    many = [f"Artist Number {i}" for i in range(20)]
    assert len(file_artists(many, "")) <= 110


def test_read_exportify(tmp_path: Path) -> None:
    csv_path = write_exportify(
        tmp_path / "list.csv",
        [
            {
                "Track URI": "spotify:track:1",
                "Track Name": "Where You Are - Original Mix",
                "Artist Name(s)": "John Summit;Hayla",
                "Duration (ms)": "150000",
                "Record Label": "Defected",
                "Tempo": "126.0",
            },
            {"Track URI": "spotify:track:1", "Track Name": "Duplicado", "Artist Name(s)": "X"},
            {"Track Name": "", "Artist Name(s)": "Sin título"},
        ],
    )
    tracks = read_exportify(csv_path)
    assert len(tracks) == 1
    t = tracks[0]
    assert t.key == "spotify:track:1"
    assert t.artist == "John Summit"
    assert t.artists == "John Summit, Hayla"
    assert t.title == "Where You Are"
    assert t.duration == 150
    assert t.bpm == 126.0
    assert t.display == "John Summit, Hayla - Where You Are - Original Mix"


def test_read_exportify_new_format_in_spanish(tmp_path: Path) -> None:
    # El formato nuevo de Exportify con la página en español: artistas separados por comas.
    csv_path = tmp_path / "eden.csv"
    csv_path.write_text(
        '"URI de la canción","Nombre de la canción","URI(s) del artista","Nombre(s) del artista",'
        '"Nombre del álbum","Fecha de lanzamiento del álbum","Duración de la canción (ms)",'
        '"Añadido en"\n'
        '"spotify:track:1","Rizzla","spotify:artist:a, spotify:artist:b, spotify:artist:c",'
        '"The Martinez Brothers, Gordo, Rema","Rizzla","2022-05-13","217749",'
        '"2022-08-10T10:00:00Z"\n'
        '"spotify:track:2","Tyler Song","spotify:artist:t","Tyler, The Creator","A","2020","1000",'
        '""\n',
        encoding="utf-8",
    )
    first, second = read_exportify(csv_path)
    assert first.key == "spotify:track:1"
    assert first.artists == "The Martinez Brothers, Gordo, Rema"
    assert first.artist == "The Martinez Brothers"
    assert first.duration == 218
    assert first.year == "2022"
    assert first.added == "2022-08-10"
    # Un solo URI: la coma es parte del nombre, no separa artistas.
    assert second.artist == "Tyler, The Creator"


def test_read_exportify_new_format_in_english(tmp_path: Path) -> None:
    csv_path = tmp_path / "list.csv"
    csv_path.write_text(
        "Track URI,Track Name,Artist URI(s),Artist Name(s),Album Release Date,Track Duration (ms)\n"
        'spotify:track:1,One,"spotify:artist:a, spotify:artist:b","A, B",2021-01-01,60000\n',
        encoding="utf-8",
    )
    (track,) = read_exportify(csv_path)
    assert track.artists == "A, B"
    assert track.duration == 60
    assert track.year == "2021"


def test_read_exportify_rejects_other_csv(tmp_path: Path) -> None:
    other = tmp_path / "other.csv"
    other.write_text("a,b\n1,2\n", encoding="utf-8")
    with pytest.raises(PlaylistError, match="Exportify"):
        read_exportify(other)
    empty = tmp_path / "empty.csv"
    empty.write_text("", encoding="utf-8")
    with pytest.raises(PlaylistError):
        read_exportify(empty)

"""builder/catalogs.py: every Game's libraries in one asset library (ADR 0026), with KK's catalog UUIDs as
they were before it."""

import uuid

from kkbp_animations.builder import catalogs


def test_a_library_is_a_catalog_of_its_game():
    assert catalogs.root("KKS", "pose") == "KKS Poses" and catalogs.root("KK", "animation") == "KK Animations"


def test_kk_keeps_its_uuids():
    old = str(uuid.uuid5(catalogs.NAMESPACE, "KKBP Poses/SFW/Standing"))
    assert catalogs.catalog_uuid("KK Poses/SFW/Standing") == old
    assert catalogs.catalog_uuid("KK Animations") == str(uuid.uuid5(catalogs.NAMESPACE, "KKBP Animations"))


def test_other_games_have_their_own():
    kks = catalogs.catalog_uuid("KKS Poses/SFW/Standing")
    assert kks == str(uuid.uuid5(catalogs.NAMESPACE, "KKS Poses/SFW/Standing"))
    assert kks != catalogs.catalog_uuid("KK Poses/SFW/Standing")


def test_the_shared_file_holds_every_list(tmp_path):
    for game in ("KK", "KKS"):
        (tmp_path / f"{game} Poses").mkdir()
        catalogs.write_list(tmp_path / f"{game} Poses", [f"{game} Poses/SFW/Standing"])
    paths = catalogs.write_shared(tmp_path)
    assert paths == ["KK Poses", "KK Poses/SFW", "KK Poses/SFW/Standing",
                     "KKS Poses", "KKS Poses/SFW", "KKS Poses/SFW/Standing"]
    text = (tmp_path / catalogs.FILE_NAME).read_text()
    assert (f"{catalogs.catalog_uuid('KK Poses/SFW/Standing')}:KKBP Animations/KK Poses/SFW/Standing:"
            "KK Poses-SFW-Standing") in text


def test_every_catalog_is_under_one_root(tmp_path):
    """Blender's tree of all asset libraries shows one catalog for every Game's libraries."""
    (tmp_path / "KKS Animations").mkdir()
    catalogs.write_list(tmp_path / "KKS Animations", ["KKS Animations/NSFW/Insertion"])
    catalogs.write_shared(tmp_path)
    rows = [line.split(":") for line in (tmp_path / catalogs.FILE_NAME).read_text().splitlines()
            if line and not line.startswith(("#", "VERSION"))]
    assert {path.split("/")[0] for _, path, _ in rows} == {"KKBP Animations"}
    assert [u for u, path, _ in rows if path == "KKBP Animations"] == [catalogs.TOP_UUID]
    assert len({u for u, _, _ in rows}) == len(rows)
    assert catalogs.TOP_UUID != catalogs.catalog_uuid("KK Animations")

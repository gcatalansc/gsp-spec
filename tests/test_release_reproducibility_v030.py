from __future__ import annotations

import hashlib
import importlib.util
import json
import zipfile
from pathlib import Path
from types import ModuleType


ROOT = Path(__file__).resolve().parents[1]
OLD_ASSET = ROOT / "gsp-exact-2026.04.12.zip"
OLD_ASSET_SHA256 = "59395d1ecd0c573451f2fcdaa6cf04ce70fb1f4fe129ba1a3d2ec2b754ab074b"


def _load_release_module() -> ModuleType:
    path = ROOT / "tools" / "release.py"
    spec = importlib.util.spec_from_file_location("gsp_spec_release", path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def test_release_metadata_names_integral_v030_publication() -> None:
    metadata = json.loads((ROOT / "RELEASE.json").read_text(encoding="utf-8"))
    assert metadata == {
        "version": "0.3.0",
        "tag": "gsp-exact-2026.08.23",
        "asset": "gsp-exact-2026.08.23.zip",
        "release_date": "2026-08-23",
        "previous_tag": "gsp-exact-2026.04.12",
    }


def test_previous_release_asset_is_byte_identical() -> None:
    frozen = json.loads(
        (ROOT / "FROZEN_RELEASES.json").read_text(encoding="utf-8")
    )["gsp-exact-2026.04.12"]
    assert frozen == {
        "asset": "gsp-exact-2026.04.12.zip",
        "asset_size": 346329,
        "asset_sha256": OLD_ASSET_SHA256,
        "commit": "004b14d7b64837025671970eac2469f092c49475",
    }
    if OLD_ASSET.exists():
        assert OLD_ASSET.stat().st_size == frozen["asset_size"]
        assert _sha256(OLD_ASSET) == frozen["asset_sha256"]


def test_manifest_is_complete_and_current() -> None:
    release = _load_release_module()
    assert release.verify_manifest(ROOT) == []
    manifest_paths = [row["path"] for row in release.read_manifest(ROOT)]
    assert manifest_paths == release.release_paths(ROOT)
    assert len(manifest_paths) == len(set(manifest_paths))
    assert "VERSION" in manifest_paths
    assert "RELEASE.json" in manifest_paths
    assert "core/gsp/spec/24-AGENTIC-DECISION-GOVERNANCE.md" in manifest_paths


def test_release_asset_build_is_byte_reproducible(tmp_path: Path) -> None:
    release = _load_release_module()
    first = tmp_path / "first.zip"
    second = tmp_path / "second.zip"

    release.build_asset(ROOT, first)
    release.build_asset(ROOT, second)

    assert _sha256(first) == _sha256(second)
    with zipfile.ZipFile(first) as archive:
        names = archive.namelist()
        assert names == sorted(names)
        assert names
        assert all(name.startswith("upstream_gsp_exact/") for name in names)
        assert "upstream_gsp_exact/HASH_MANIFEST.csv" in names
        assert "upstream_gsp_exact/VERSION" in names
        assert {item.date_time for item in archive.infolist()} == {
            (2026, 8, 23, 0, 0, 0)
        }


def test_all_active_markdown_local_links_resolve() -> None:
    release = _load_release_module()
    assert release.markdown_link_errors(ROOT) == []


def test_integral_tree_contains_no_patch_document() -> None:
    release = _load_release_module()
    assert not [
        path
        for path in release.release_paths(ROOT)
        if "patch" in Path(path).name.casefold()
    ]

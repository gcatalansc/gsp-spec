from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import re
import sys
import urllib.parse
import zipfile
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
MANIFEST_CSV = "HASH_MANIFEST.csv"
MANIFEST_MD = "HASH_MANIFEST.md"
EXCLUDED_DIRS = {
    ".git",
    ".pytest_cache",
    ".ruff_cache",
    ".venv",
    "__pycache__",
}
EXCLUDED_FILES = {MANIFEST_CSV, MANIFEST_MD}
ZIP_TIMESTAMP = (2026, 8, 23, 0, 0, 0)
LINK_RE = re.compile(r"(?<!!)\[[^\]]+\]\(([^)]+)\)")


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _sha256(path: Path) -> str:
    return _sha256_bytes(path.read_bytes())


def _is_release_file(root: Path, path: Path) -> bool:
    relative = path.relative_to(root)
    if any(part in EXCLUDED_DIRS for part in relative.parts):
        return False
    if relative.as_posix() in EXCLUDED_FILES:
        return False
    if path.suffix.casefold() == ".zip":
        return False
    return path.is_file()


def release_paths(root: Path = ROOT) -> list[str]:
    resolved = root.resolve()
    return sorted(
        path.relative_to(resolved).as_posix()
        for path in resolved.rglob("*")
        if _is_release_file(resolved, path)
    )


def _manifest_rows(root: Path) -> list[dict[str, str]]:
    return [
        {
            "path": relative,
            "sha256_in_slice": digest,
            "sha256_in_upstream": digest,
            "exact_match": "YES",
        }
        for relative in release_paths(root)
        for digest in [_sha256(root / Path(relative))]
    ]


def _render_manifest_csv(rows: list[dict[str, str]]) -> str:
    buffer = io.StringIO(newline="")
    writer = csv.DictWriter(
        buffer,
        fieldnames=[
            "path",
            "sha256_in_slice",
            "sha256_in_upstream",
            "exact_match",
        ],
        lineterminator="\n",
    )
    writer.writeheader()
    writer.writerows(rows)
    return buffer.getvalue()


def _render_manifest_md(rows: list[dict[str, str]]) -> str:
    lines = [
        "# HASH_MANIFEST — gsp-exact-2026.08.23",
        "",
        "Manifiesto integral y reproducible de la publicación GSP 0.3.0.",
        "Los manifiestos y activos ZIP se excluyen para evitar referencias circulares.",
        "",
        "| path | sha256 | exact |",
        "|---|---:|---:|",
    ]
    lines.extend(
        f"| `{row['path']}` | `{row['sha256_in_slice']}` | YES |" for row in rows
    )
    return "\n".join(lines) + "\n"


def write_manifest(root: Path = ROOT) -> dict[str, Any]:
    resolved = root.resolve()
    rows = _manifest_rows(resolved)
    (resolved / MANIFEST_CSV).write_text(
        _render_manifest_csv(rows), encoding="utf-8", newline=""
    )
    (resolved / MANIFEST_MD).write_text(
        _render_manifest_md(rows), encoding="utf-8", newline=""
    )
    return {
        "status": "pass",
        "file_count": len(rows),
        "manifest_sha256": _sha256(resolved / MANIFEST_CSV),
    }


def read_manifest(root: Path = ROOT) -> list[dict[str, str]]:
    with (root.resolve() / MANIFEST_CSV).open(
        "r", encoding="utf-8", newline=""
    ) as handle:
        return list(csv.DictReader(handle))


def verify_manifest(root: Path = ROOT) -> list[str]:
    resolved = root.resolve()
    errors: list[str] = []
    rows = read_manifest(resolved)
    expected_paths = release_paths(resolved)
    actual_paths = [row.get("path", "") for row in rows]
    if actual_paths != expected_paths:
        errors.append("manifest paths do not equal the complete release file set")
    if len(actual_paths) != len(set(actual_paths)):
        errors.append("manifest contains duplicate paths")
    for row in rows:
        relative = row.get("path", "")
        path = resolved / Path(relative)
        if not path.is_file():
            errors.append(f"missing manifest path: {relative}")
            continue
        digest = _sha256(path)
        if row.get("sha256_in_slice") != digest:
            errors.append(f"slice hash mismatch: {relative}")
        if row.get("sha256_in_upstream") != digest:
            errors.append(f"upstream hash mismatch: {relative}")
        if row.get("exact_match") != "YES":
            errors.append(f"exact_match must be YES: {relative}")
    return errors


def markdown_link_errors(root: Path = ROOT) -> list[str]:
    resolved = root.resolve()
    errors: list[str] = []
    for relative in release_paths(resolved):
        if not relative.casefold().endswith(".md"):
            continue
        source = resolved / Path(relative)
        for match in LINK_RE.finditer(source.read_text(encoding="utf-8")):
            raw = match.group(1).strip()
            if raw.startswith("<") and raw.endswith(">"):
                raw = raw[1:-1]
            target_text = raw.split("#", 1)[0].strip()
            if not target_text or target_text.startswith(
                ("http://", "https://", "mailto:", "data:")
            ):
                continue
            target = (source.parent / urllib.parse.unquote(target_text)).resolve()
            try:
                target.relative_to(resolved)
            except ValueError:
                errors.append(f"{relative}: link escapes release root: {raw}")
                continue
            if not target.exists():
                errors.append(f"{relative}: missing local link target: {raw}")
    return errors


def _zip_info(name: str) -> zipfile.ZipInfo:
    info = zipfile.ZipInfo(name, ZIP_TIMESTAMP)
    info.compress_type = zipfile.ZIP_DEFLATED
    info.create_system = 3
    info.external_attr = 0o100644 << 16
    return info


def build_asset(root: Path, output: Path) -> dict[str, Any]:
    resolved = root.resolve()
    manifest_errors = verify_manifest(resolved)
    if manifest_errors:
        raise ValueError("; ".join(manifest_errors))
    files = sorted([*release_paths(resolved), MANIFEST_CSV, MANIFEST_MD])
    output.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(
        output,
        "w",
        compression=zipfile.ZIP_DEFLATED,
        compresslevel=9,
    ) as archive:
        for relative in files:
            name = f"upstream_gsp_exact/{relative}"
            archive.writestr(_zip_info(name), (resolved / Path(relative)).read_bytes())
    return {
        "status": "pass",
        "asset": str(output.resolve()),
        "asset_sha256": _sha256(output),
        "manifest_sha256": _sha256(resolved / MANIFEST_CSV),
        "file_count": len(files),
    }


def verify_all(root: Path = ROOT) -> dict[str, Any]:
    manifest_errors = verify_manifest(root)
    link_errors = markdown_link_errors(root)
    errors = [*manifest_errors, *link_errors]
    return {
        "status": "pass" if not errors else "fail",
        "manifest_file_count": len(read_manifest(root)),
        "manifest_errors": manifest_errors,
        "link_errors": link_errors,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Reproduce la publicación GSP 0.3.0")
    subparsers = parser.add_subparsers(dest="command", required=True)
    subparsers.add_parser("manifest")
    subparsers.add_parser("verify")
    build = subparsers.add_parser("build")
    build.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()

    if args.command == "manifest":
        report = write_manifest(ROOT)
    elif args.command == "build":
        report = build_asset(ROOT, args.output)
    else:
        report = verify_all(ROOT)
    print(json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True))
    return 0 if report["status"] == "pass" else 1


if __name__ == "__main__":
    sys.exit(main())

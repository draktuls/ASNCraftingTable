"""Allowlisted local RRC example discovery for the live workbench."""
from __future__ import annotations

import hashlib
from functools import lru_cache
import re
from pathlib import Path, PurePosixPath
import sys
from typing import Iterator, Optional
from zipfile import ZipFile, BadZipFile

from live_schemas import SCHEMA_LABELS, SCHEMA_PATHS

RELEASES = tuple(SCHEMA_PATHS)
_SCHEMA_FOLDERS = {release: PurePosixPath(folder) for release, folder in SCHEMA_PATHS.items()}
_FOLDERS_BY_LENGTH = sorted(_SCHEMA_FOLDERS.items(), key=lambda item: len(item[1].parts), reverse=True)
PROFILES = {"minimal", "normal", "extreme"}
DEFAULT_LIMIT = 100
MAX_LIMIT = 200
MAX_QUERY_LENGTH = 200
_ASSIGNMENT = re.compile(
    r"(?m)^\s*(?:[A-Za-z][A-Za-z0-9-]*\s+)?"
    r"(?:(?P<module>[A-Za-z][A-Za-z0-9-]*)\.)?"
    r"(?P<type>[A-Za-z][A-Za-z0-9-]*)\s*::="
)


def _roots() -> Iterator[tuple[str, Path]]:
    """Return supported example roots in precedence order."""
    if getattr(sys, "frozen", False):
        executable_dir = Path(sys.executable).resolve().parent
        bundle_dir = Path(getattr(sys, "_MEIPASS", executable_dir)).resolve()
        candidates = [
            ("dir", executable_dir / "examples"),
            ("dir", executable_dir / "generator" / "examples"),
            ("dir", bundle_dir / "generator" / "examples"),
            ("dir", bundle_dir / "examples"),
            ("zip", bundle_dir / "resources" / "rrc-examples.zip"),
        ]
    else:
        project = Path(__file__).resolve().parents[1]
        candidates = [("dir", project / "generator" / "examples")]
    seen = set()
    for kind, path in candidates:
        try:
            canonical = path.resolve()
        except OSError:
            continue
        key = (kind, str(canonical))
        if key not in seen and (canonical.is_dir() if kind == "dir" else canonical.is_file()):
            seen.add(key)
            yield kind, canonical


def _metadata(relative: PurePosixPath, content: str) -> dict:
    parts = relative.parts
    release, folder = _schema_for(relative)
    assignment = _ASSIGNMENT.search(content[:65536])
    module = assignment.group("module") if assignment else ""
    type_name = assignment.group("type") if assignment else ""
    if not type_name:
        directories = [part for part in parts[len(folder.parts):-1] if part.lower() not in PROFILES]
        type_name = directories[-1] if directories else Path(parts[-1]).stem
    profile = next((part for part in parts[len(folder.parts):-1] if part.lower() in PROFILES), None)
    category_parts = [part for part in parts[len(folder.parts):-1] if part.lower() not in PROFILES]
    category = " / ".join(category_parts)
    identifier = hashlib.sha256(relative.as_posix().encode("utf-8")).hexdigest()[:24]
    return {
        "id": identifier,
        "name": Path(parts[-1]).stem,
        "release": release,
        "module": module or None,
        "type": type_name,
        "category": category,
        "profile": profile,
    }


def _schema_for(relative: PurePosixPath):
    for release, folder in _FOLDERS_BY_LENGTH:
        if relative.parts[:len(folder.parts)] == folder.parts and len(relative.parts) > len(folder.parts):
            return release, folder
    raise ValueError("unsupported example path")


def _valid_member(name: str) -> Optional[PurePosixPath]:
    relative = PurePosixPath(name)
    if relative.is_absolute() or ".." in relative.parts or relative.suffix.lower() != ".asn1":
        return None
    try:
        _schema_for(relative)
    except ValueError:
        return None
    return relative


@lru_cache(maxsize=8)
def _index(kind: str, root_text: str):
    root = Path(root_text)
    records = []
    locations = {}
    if kind == "dir":
        for release, folder in _SCHEMA_FOLDERS.items():
            release_dir = root.joinpath(*folder.parts)
            if not release_dir.is_dir():
                continue
            for path in sorted(release_dir.rglob("*.asn1")):
                try:
                    resolved = path.resolve()
                    relative_to_root = resolved.relative_to(root)
                except (OSError, ValueError):
                    continue
                if not resolved.is_file():
                    continue
                relative = PurePosixPath(relative_to_root.as_posix())
                if _valid_member(relative.as_posix()) is None:
                    continue
                try:
                    with resolved.open("r", encoding="utf-8-sig") as handle:
                        prefix = handle.read(65536)
                except (OSError, UnicodeError):
                    continue
                record = _metadata(relative, prefix)
                if record["id"] in locations:
                    continue
                locations[record["id"]] = ("dir", resolved)
                records.append({key: value for key, value in record.items() if not key.startswith("_")})
    elif kind == "zip":
        try:
            with ZipFile(root, "r") as archive:
                for member in sorted(archive.namelist()):
                    relative = _valid_member(member)
                    if relative is None:
                        continue
                    try:
                        prefix = archive.read(member)[:65536].decode("utf-8-sig")
                    except (KeyError, UnicodeError, OSError):
                        continue
                    record = _metadata(relative, prefix)
                    if record["id"] in locations:
                        continue
                    locations[record["id"]] = ("zip", (root, member))
                    records.append({key: value for key, value in record.items() if not key.startswith("_")})
        except (BadZipFile, OSError):
            return (), {}
    return tuple(records), locations


def _load_index():
    for kind, root in _roots():
        records, locations = _index(kind, str(root))
        if records:
            return records, locations
    return (), {}


def search_examples(*, query: str = "", schema_release: Optional[str] = None,
                    offset: int = 0, limit: int = DEFAULT_LIMIT) -> dict:
    """Search the local supported RRC corpus and return one bounded page."""
    if not isinstance(query, str) or len(query) > MAX_QUERY_LENGTH:
        raise ValueError(f"query must be text no longer than {MAX_QUERY_LENGTH} characters")
    if schema_release is not None and schema_release not in RELEASES:
        raise ValueError("schema_release must be one of " + ", ".join(RELEASES))
    if isinstance(offset, bool) or not isinstance(offset, int) or offset < 0:
        raise ValueError("offset must be a non-negative integer")
    if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= MAX_LIMIT:
        raise ValueError(f"limit must be between 1 and {MAX_LIMIT}")
    records, _ = _load_index()
    terms = query.strip().casefold()
    filtered = [item for item in records
                if (schema_release is None or item["release"] == schema_release)
                and (not terms or terms in " ".join([str(item.get(key) or "") for key in
                    ("name", "module", "type", "category", "profile", "release")] +
                    [SCHEMA_LABELS.get(item["release"], "")]).casefold())]
    return {"examples": filtered[offset:offset + limit], "total": len(filtered),
            "offset": offset, "limit": limit}


def load_example(identifier: str) -> dict:
    """Load a corpus item by opaque index ID, never by caller-supplied path."""
    if not isinstance(identifier, str) or not re.fullmatch(r"[0-9a-f]{24}", identifier):
        raise KeyError(identifier)
    records, locations = _load_index()
    location = locations.get(identifier)
    if location is None:
        raise KeyError(identifier)
    kind, source = location
    try:
        if kind == "dir":
            text = source.read_text(encoding="utf-8-sig")
        else:
            archive_path, member = source
            with ZipFile(archive_path, "r") as archive:
                text = archive.read(member).decode("utf-8-sig")
    except (OSError, UnicodeError, BadZipFile, KeyError) as exc:
        raise KeyError(identifier) from exc
    metadata = next((dict(item) for item in records if item["id"] == identifier), None)
    if metadata is None:
        raise KeyError(identifier)
    metadata["text"] = text
    return metadata

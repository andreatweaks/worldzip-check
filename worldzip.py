#!/usr/bin/env python3
"""Read-only inventory of Minecraft Java world and launcher ZIP backups."""
import argparse
from dataclasses import asdict, dataclass
import json
from pathlib import PurePosixPath
import re
import stat
import sys
from zipfile import BadZipFile, ZipFile
from zlib import error as DecompressionError

REGION = re.compile(r"r\.-?\d+\.-?\d+\.mca\Z")
MAX_VERIFY_BYTES = 4 * 1024**3

@dataclass(frozen=True)
class World:
    path: str
    name: str
    level_dat: str
    region_files: int

def inspect(path, expected=(), verify=False):
    with ZipFile(path) as archive:
        files, all_paths = {}, set()
        issues = set()
        for entry in archive.infolist():
            name = entry.orig_filename
            parts = name.rstrip("/").split("/")
            if ("\0" in name or "\\" in name or name.startswith("/")
                or re.match(r"^[A-Za-z]:", name)
                or any(x in ("", ".", "..") for x in parts)):
                issues.add(f"Unsafe or noncanonical archive path: {name!r}")
                continue
            key = "/".join(parts)
            if key in all_paths:
                issues.add(f"Duplicate archive path: {key!r}")
            all_paths.add(key)
            if stat.S_ISLNK(entry.external_attr >> 16):
                issues.add(f"Symlink entry: {key!r}")
                continue
            if not entry.is_dir():
                files[key] = entry

        markers = {PurePosixPath(p).name for p in files}
        formats = []
        if "modrinth.index.json" in markers:
            formats.append("Modrinth pack")
        if "manifest.json" in markers and any("overrides" in p.split("/") for p in all_paths):
            formats.append("Possible CurseForge pack")
        if {"instance.cfg", "mmc-pack.json"} <= markers:
            formats.append("Possible Prism/MultiMC instance")

        candidates = {}
        region_counts = {}
        for p, entry in files.items():
            parts = p.split("/")
            root = "/".join(parts[:-1])
            if parts[-1] in ("level.dat", "level.dat_old"):
                candidates.setdefault(root, {})[parts[-1]] = entry.file_size
            if len(parts) > 1 and parts[-2] == "region" and REGION.fullmatch(parts[-1]):
                parent = "/".join(parts[:-2])
                region_counts[parent] = region_counts.get(parent, 0) + 1
        worlds = []
        for root, dat in sorted(candidates.items()):
            state = "present" if dat.get("level.dat", 0) else "empty" if "level.dat" in dat else "missing"
            label = root or "."
            if state != "present":
                issues.add(f"{label!r}: level.dat is {state}; level.dat_old alone is not a complete save.")
            worlds.append(World(label, root.rsplit("/", 1)[-1] or ".", state, region_counts.get(root, 0)))
        matched = {value for w in worlds if w.level_dat == "present" for value in (w.name, w.path)}
        missing = sorted(set(expected) - matched)
        if not worlds:
            issues.add("No Minecraft Java world markers found. A modpack export may omit saves.")
        if missing:
            issues.add("One or more expected worlds were not found with a nonempty level.dat.")

        crc = "not checked"
        if verify:
            total = sum(x.file_size for x in archive.infolist())
            if total > MAX_VERIFY_BYTES:
                issues.add("CRC check refused: declared uncompressed size exceeds 4 GiB.")
                crc = "skipped"
            elif any(x.flag_bits & 1 for x in archive.infolist()):
                issues.add("CRC check refused: archive contains encrypted entries.")
                crc = "skipped"
            else:
                try:
                    bad = archive.testzip()
                except (BadZipFile, OSError, RuntimeError, NotImplementedError, DecompressionError, EOFError) as exc:
                    issues.add(f"Could not verify ZIP payloads: {exc}")
                    crc = "failed"
                else:
                    crc = "failed" if bad else "passed"
                    if bad:
                        issues.add(f"ZIP verification failed at {bad!r}.")
        return {"formats": formats, "worlds": [asdict(w) for w in worlds],
                "missing_expected": missing, "crc": crc, "issues": sorted(issues)}

def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("zip", help="backup ZIP to inspect")
    parser.add_argument("--expect", action="append", default=[], metavar="WORLD", help="require this folder name or ZIP-relative path; repeat as needed")
    parser.add_argument("--verify", action="store_true", help="stream ZIP members and check CRCs (up to 4 GiB declared uncompressed)")
    parser.add_argument("--json", action="store_true", help="emit JSON")
    args = parser.parse_args(argv)
    try:
        result = inspect(args.zip, args.expect, args.verify)
    except (OSError, BadZipFile, UnicodeError) as exc:
        print(f"Cannot read archive: {exc}", file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps(result, indent=2, ensure_ascii=True))
    else:
        if result["formats"]:
            print("Archive hints:", ", ".join(result["formats"]))
        for w in result["worlds"]:
            print(f"{w['path']!r}: level.dat {w['level_dat']}, direct region files: {w['region_files']}")
        print("ZIP CRC:", result["crc"])
        for w in result["missing_expected"]:
            print(f"Expected world missing: {w!r}")
        for issue in result["issues"]:
            print(f"Warning: {issue}")
    return 1 if result["issues"] else 0

if __name__ == "__main__":
    sys.exit(main())

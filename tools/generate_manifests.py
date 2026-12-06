"""Regenerate the release and September evidence manifests from current files."""
from __future__ import annotations

import hashlib
import json
import pathlib
import subprocess
from datetime import datetime, timezone


ROOT = pathlib.Path(__file__).resolve().parents[1]
RELEASE_MANIFEST = ROOT / "RELEASE_MANIFEST.json"
EVIDENCE_ROOT = ROOT / "docs" / "september_2026" / "evidence"
EVIDENCE_MANIFEST = EVIDENCE_ROOT / "MANIFEST.json"


def tracked_and_new_files() -> list[pathlib.Path]:
    result = subprocess.run(
        [
            "git",
            "-C",
            str(ROOT),
            "ls-files",
            "-z",
            "--cached",
            "--others",
            "--exclude-standard",
        ],
        check=True,
        capture_output=True,
    )
    paths = {
        pathlib.Path(name.decode("utf-8"))
        for name in result.stdout.split(b"\0")
        if name
    }
    return sorted(ROOT / path for path in paths if (ROOT / path).is_file())


def file_record(path: pathlib.Path, base: pathlib.Path) -> dict[str, object]:
    data = path.read_bytes()
    return {
        "path": path.relative_to(base).as_posix(),
        "bytes": len(data),
        "sha256": hashlib.sha256(data).hexdigest(),
    }


def write_json(path: pathlib.Path, document: dict[str, object]) -> None:
    content = json.dumps(document, ensure_ascii=False, indent=2) + "\n"
    path.write_bytes(content.encode("utf-8"))


def main() -> None:
    created_utc = datetime.now(timezone.utc).isoformat(timespec="seconds")

    evidence = json.loads(EVIDENCE_MANIFEST.read_text(encoding="utf-8"))
    evidence_files = sorted(
        path
        for path in EVIDENCE_ROOT.rglob("*")
        if path.is_file() and path != EVIDENCE_MANIFEST
    )
    evidence["created_utc"] = created_utc
    evidence["files"] = [
        file_record(path, EVIDENCE_ROOT) for path in evidence_files
    ]
    write_json(EVIDENCE_MANIFEST, evidence)

    release = json.loads(RELEASE_MANIFEST.read_text(encoding="utf-8"))
    files = tracked_and_new_files()
    release_rows = [
        file_record(path, ROOT)
        for path in files
        if path != RELEASE_MANIFEST
    ]
    tree_text = "".join(
        f"{row['path']}\0{row['sha256']}\n"
        for row in sorted(release_rows, key=lambda row: str(row["path"]))
    )
    release["created_utc"] = created_utc
    release["file_count"] = len(release_rows)
    release["files"] = release_rows
    release["tree_sha256"] = hashlib.sha256(tree_text.encode("utf-8")).hexdigest()
    write_json(RELEASE_MANIFEST, release)

    print(f"Updated {RELEASE_MANIFEST.relative_to(ROOT)}: {len(release_rows)} files")
    print(f"Updated {EVIDENCE_MANIFEST.relative_to(ROOT)}: {len(evidence_files)} files")


if __name__ == "__main__":
    main()

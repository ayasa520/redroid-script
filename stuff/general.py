"""Helpers for staging verified Android packages into an empty build context."""

import shutil
from dataclasses import dataclass
from pathlib import Path
from zipfile import ZipFile


@dataclass(frozen=True)
class Source:
    label: str
    url: str
    sha256: str


ABIS = {"x86_64": ("x86_64", "x86"), "arm64": ("arm64-v8a", "armeabi-v7a")}


def extract_file(archive: ZipFile, name: str, target: Path, mode=0o644):
    target.parent.mkdir(parents=True, exist_ok=True)
    try:
        with archive.open(name) as source, target.open("wb") as output:
            shutil.copyfileobj(source, output)
    except KeyError as error:
        raise ValueError(f"Missing {name} in {archive.filename}") from error
    target.chmod(mode)


def extract_tree(archive: ZipFile, prefix: str, target: Path):
    """Only copy files below the requested prefix, never archive links or owners."""
    copied = False
    for entry in archive.infolist():
        if entry.is_dir() or not entry.filename.startswith(prefix):
            continue
        path = Path(entry.filename[len(prefix) :])
        if not path.parts or path.is_absolute() or ".." in path.parts:
            raise ValueError(f"Invalid archive member {entry.filename}")
        executable = path.parts[0] == "bin" or path.suffix == ".sh"
        extract_file(archive, entry.filename, target / path, 0o755 if executable else 0o644)
        copied = True
    if not copied:
        raise ValueError(f"Missing {prefix} in {archive.filename}")

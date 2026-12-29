"""Host detection and verified downloads. Importing this module has no side effects."""

import hashlib
import os
import platform
import sys
import time
from http.client import HTTPException
from pathlib import Path
from tempfile import NamedTemporaryFile
from urllib.error import HTTPError
from urllib.parse import unquote, urlsplit
from urllib.request import Request, urlopen


def host():
    machine = platform.machine().lower()
    if machine in ("x86_64", "amd64"):
        return "x86_64"
    if machine in ("aarch64", "arm64"):
        return "arm64"
    raise ValueError(f"ReDroid requires an amd64 or arm64 host, found {machine}")


def get_download_dir():
    cache = os.getenv("XDG_CACHE_HOME") or Path.home() / ".cache"
    return Path(cache) / "redroid" / "downloads"


def sha256(path):
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _fetch(url, output):
    request = Request(url, headers={"User-Agent": "redroid-script/1"})
    digest = hashlib.sha256()
    with urlopen(request, timeout=45) as response:
        if response.headers.get_content_type() == "text/html":
            raise ValueError("Expected an archive, received an HTML page")
        total = int(response.headers.get("Content-Length", "0"))
        last = 0
        interactive = sys.stderr.isatty()
        for block in iter(lambda: response.read(256 * 1024), b""):
            output.write(block)
            digest.update(block)
            if interactive and time.monotonic() - last > 0.15:
                last = time.monotonic()
                progress = f"{output.tell() / total:4.0%}" if total else ""
                print(
                    f"\r    {output.tell() / 2**20:6.1f} MiB  {progress}",
                    end="",
                    file=sys.stderr,
                    flush=True,
                )
        if last:
            print(file=sys.stderr)
        if total and output.tell() != total:
            raise OSError(f"Incomplete download ({output.tell()} of {total} bytes)")
    return digest.hexdigest()


def download(source, cache=None):
    """Keep a valid cache entry intact even on interruption or a failed update."""
    if cache is None:
        cache = get_download_dir()
    cache.mkdir(parents=True, exist_ok=True)
    name = Path(unquote(urlsplit(source.url).path)).name
    target = cache / name
    if target.is_file() and sha256(target) == source.sha256:
        return target

    # Keep the temporary file on the same filesystem for an atomic rename.
    for attempt in range(3):
        output = NamedTemporaryFile(dir=cache, suffix=".part", delete=False)
        partial = Path(output.name)
        try:
            with output:
                actual = _fetch(source.url, output)
            if actual != source.sha256:
                raise ValueError(
                    f"SHA-256 mismatch for {source.url}\nExpected {source.sha256}\nReceived {actual}"
                )
            partial.replace(target)
            return target
        except (OSError, HTTPException) as error:
            permanent = (
                isinstance(error, HTTPError) and error.code < 500 and error.code not in (408, 429)
            )
            if permanent or attempt == 2:
                raise OSError(f"Cannot download {name} from {source.url} ({error})") from error
            print(f"    {error}. Retrying {name}…", file=sys.stderr)
            time.sleep(2**attempt)
        finally:
            partial.unlink(missing_ok=True)

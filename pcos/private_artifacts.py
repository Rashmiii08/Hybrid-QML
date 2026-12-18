"""Fetch and unpack a checksum-pinned archive of trusted experiment files."""

from hashlib import sha256
from http.client import HTTPException
from pathlib import Path
import re
import shutil
import stat
import time
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener
from zipfile import BadZipFile, LargeZipFile, ZipFile

from pcos.runtime import RELIABILITY_BUNDLE, RUNS

RUN_NAMES = {config[1] for config in RUNS.values()} | {RELIABILITY_BUNDLE[1]}
REQUIRED_FILES = {("runs", config[1], "report.json") for config in RUNS.values()} | {
    ("runs", RELIABILITY_BUNDLE[1], "manifest.json"),
    ("runs", RELIABILITY_BUNDLE[1], "model.joblib"),
}
MAX_DOWNLOAD = 32 * 1024 * 1024
MAX_EXPANDED = 64 * 1024 * 1024
MAX_ENTRIES = 256
CHUNK_SIZE = 128 * 1024


class ArtifactError(RuntimeError):
    pass


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        # A presigned URL or bearer header stays with its original HTTPS host.
        return None


def download(url: str, destination: Path, expected: str, token: str | None) -> None:
    try:
        parsed = urlsplit(url)
        if parsed.scheme != "https" or not parsed.hostname or parsed.username is not None or parsed.fragment:
            raise ArtifactError("QUREVA_ARTIFACT_URL must be a direct HTTPS download URL.")
        headers = {"Accept-Encoding": "identity"}
        if token:
            headers["Authorization"] = f"Bearer {token}"
        request = Request(url, headers=headers)
        digest = sha256()
        size = 0
        deadline = time.monotonic() + 90
        with build_opener(NoRedirect()).open(request, timeout=15) as response, destination.open("xb") as out:
            while chunk := response.read(CHUNK_SIZE):
                size += len(chunk)
                if size > MAX_DOWNLOAD or time.monotonic() > deadline:
                    raise ArtifactError("The private archive exceeds the download size or time limit.")
                digest.update(chunk)
                out.write(chunk)
    except (OSError, ValueError, HTTPException):
        # urllib diagnostics can contain signed query parameters.
        raise ArtifactError("Could not download the private archive. Check HTTPS access and the secret settings.") from None
    if digest.hexdigest() != expected:
        raise ArtifactError("The private archive SHA-256 does not match QUREVA_ARTIFACT_SHA256.")


def archive_members(archive: ZipFile):
    members = archive.infolist()
    if len(members) > MAX_ENTRIES or sum(item.file_size for item in members) > MAX_EXPANDED:
        raise ArtifactError("The private archive exceeds the file count or extracted size limit.")
    seen = set()
    files = []
    for item in members:
        parts = tuple(item.filename.rstrip("/").split("/"))
        directory = item.is_dir()
        mode = stat.S_IFMT(item.external_attr >> 16)
        allowed = (
            parts[0] == "runs"
            and (len(parts) == 1 or parts[1] in RUN_NAMES)
            and all(re.fullmatch(r"[a-zA-Z0-9_.-]+", part) and part not in {".", ".."} for part in parts)
            and item.orig_filename == item.filename
            and mode in {0, stat.S_IFDIR if directory else stat.S_IFREG}
            and parts not in seen
        )
        if not allowed or (directory and len(parts) > 2) or (
            not directory and (len(parts) != 3 or Path(parts[-1]).suffix not in {".json", ".joblib", ".png"})
        ):
            raise ArtifactError("The private archive contains an unexpected entry.")
        seen.add(parts)
        if not directory:
            files.append((parts, item))
    if not REQUIRED_FILES.issubset(parts for parts, _ in files):
        raise ArtifactError("The private archive is missing required reports or the verified reliability export.")
    return files


def load_private_runs(workspace: Path, url: str, expected: str, token: str | None = None) -> Path:
    """Populate a fresh private workspace. The caller owns its lifetime."""
    checksum = expected.strip().lower()
    if not re.fullmatch(r"[a-f0-9]{64}", checksum):
        raise ArtifactError("Set QUREVA_ARTIFACT_SHA256 to the ZIP's 64-character SHA-256.")
    archive_path = workspace / "artifacts.zip"
    download(url, archive_path, checksum, token)
    try:
        with ZipFile(archive_path) as archive:
            for parts, item in archive_members(archive):
                path = workspace.joinpath(*parts)
                path.parent.mkdir(parents=True, exist_ok=True)
                with archive.open(item) as source, path.open("xb") as target:
                    shutil.copyfileobj(source, target, CHUNK_SIZE)
    except ArtifactError:
        raise
    except (OSError, ValueError, RuntimeError, BadZipFile, LargeZipFile, NotImplementedError):
        raise ArtifactError("Could not extract the verified private ZIP archive.") from None
    archive_path.unlink()
    return workspace / "runs"

"""Download Transformers models from Hugging Face, with progress, resume and cancel."""
from __future__ import annotations

import re
import threading
import time
from collections.abc import Iterator
from pathlib import Path, PurePosixPath

import requests

from . import models

CHUNK = 1024 * 1024
TIMEOUT = (15, 120)
ALLOWED = (".safetensors", ".json", ".txt", ".model", ".jinja")
SHARD = re.compile(r"-of-\d+\.safetensors$")
USER_AGENT = "Kindora/1.1"


class DownloadError(Exception):
    """Something the person can fix, such as no internet or a full disk."""


class DownloadCancelled(Exception):
    """The person pressed Cancel."""


def _friendly(exc: requests.RequestException) -> str:
    if isinstance(exc, requests.Timeout):
        return "The download took too long. Check the internet and try again."
    return "Could not reach Hugging Face. Check the internet and try again."


def _api_headers(token: str) -> dict[str, str]:
    headers = {"User-Agent": USER_AGENT}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    return headers


def _remote_files(item: dict, token: str) -> list[tuple[str, int]]:
    """Every model file that has to be on this computer, with its size.

    Uses the public Hugging Face HTTP API, so a download needs nothing more
    than `requests`; it does not depend on the Transformers stack being
    installed yet.
    """
    url = f"https://huggingface.co/api/models/{item['repo']}?blobs=true"
    try:
        response = requests.get(url, headers=_api_headers(token), timeout=TIMEOUT)
    except requests.RequestException as exc:
        raise DownloadError(_friendly(exc)) from exc
    if response.status_code in (401, 403):
        raise DownloadError("Hugging Face refused this model. Clear the token in Settings, or accept the model's licence on its page first.")
    if response.status_code == 404:
        raise DownloadError("Hugging Face did not find this model. Pick another model.")
    if response.status_code != 200:
        raise DownloadError(f"Hugging Face returned an error {response.status_code}. Try again later.")
    try:
        payload = response.json()
    except ValueError as exc:
        raise DownloadError("Hugging Face sent an unexpected answer. Try again in a moment.") from exc
    if payload.get("gated") and not token:
        raise DownloadError("This model is gated. Add your Hugging Face token in Settings, or pick another model.")

    files: list[tuple[str, int]] = []
    for sibling in payload.get("siblings") or []:
        name = str(sibling.get("rfilename") or "")
        if not name.endswith(ALLOWED) or name.startswith(".") or "/." in name:
            continue
        if name.endswith(".gguf"):
            continue
        files.append((name, int(sibling.get("size") or 0)))
    if not files:
        raise DownloadError("Hugging Face did not list any files for this model. Pick another model.")
    # Several repos ship the same weights twice: sharded files plus one big copy.
    # Keep the sharded layout that transformers reads from the index.
    weights = [name for name, _ in files if name.endswith(".safetensors")]
    if any(SHARD.search(name) for name in weights):
        skip = {"consolidated.safetensors", "model.safetensors", "pytorch_model.bin"}
        files = [(name, size) for name, size in files if PurePosixPath(name).name not in skip]
    return files


def _file_url(item: dict, name: str) -> str:
    return f"https://huggingface.co/{item['repo']}/resolve/main/{name}"


def _already_there(target: Path, size: int) -> bool:
    try:
        return size > 0 and target.stat().st_size == size
    except OSError:
        return False


def iter_download(item: dict, token: str = "", cancel: threading.Event | None = None) -> Iterator[dict]:
    """Download one model folder. Yield {received, total, speed, done} while it runs.

    A partial file continues where it stopped the next time.
    """
    target = models.path_for(item)
    files = _remote_files(item, token)
    # Only make the folder once Hugging Face has answered, so a failed start
    # does not leave an empty model folder behind.
    target.mkdir(parents=True, exist_ok=True)
    total = sum(size for _, size in files) or item["size_mb"] * 1048576
    received = 0
    headers = _api_headers(token)
    started = time.time()

    for name, size in files:
        if cancel is not None and cancel.is_set():
            raise DownloadCancelled()
        safe = PurePosixPath(name)
        if safe.is_absolute() or ".." in safe.parts:
            continue
        path = target.joinpath(*safe.parts)
        path.parent.mkdir(parents=True, exist_ok=True)
        if _already_there(path, size):
            received += size
            continue
        part = path.with_name(path.name + ".part")
        resume_at = part.stat().st_size if part.exists() else 0
        if resume_at >= size > 0:
            part.replace(path)
            received += size
            continue
        request_headers = dict(headers)
        if resume_at:
            request_headers["Range"] = f"bytes={resume_at}-"
        try:
            response = requests.get(_file_url(item, name), stream=True, headers=request_headers, timeout=TIMEOUT)
        except requests.RequestException as exc:
            raise DownloadError(_friendly(exc)) from exc
        with response:
            if response.status_code == 416:
                part.replace(path)
                received += size
                continue
            if response.status_code in (401, 403):
                raise DownloadError("Hugging Face refused this model or token. Try again without a token.")
            if response.status_code == 404:
                raise DownloadError("A model file was not found on Hugging Face. Pick another model.")
            if response.status_code not in (200, 206):
                raise DownloadError(f"Hugging Face returned an error {response.status_code}. Try again later.")
            if response.status_code == 200:
                resume_at = 0
            mode = "ab" if resume_at else "wb"
            if resume_at:
                # Bytes already on disk count toward progress, so a resumed
                # download does not look like it restarted from zero.
                received += resume_at
            try:
                with part.open(mode) as handle:
                    for chunk in response.iter_content(CHUNK):
                        if cancel is not None and cancel.is_set():
                            raise DownloadCancelled()
                        if not chunk:
                            continue
                        handle.write(chunk)
                        received += len(chunk)
                        elapsed = max(0.001, time.time() - started)
                        yield {"received": received, "total": total, "speed": received / elapsed, "done": False}
            except OSError as exc:
                raise DownloadError(f"Could not save the file: {exc}") from exc
        if size and part.stat().st_size != size:
            raise DownloadError("The download stopped early. Try again; it continues where it stopped.")
        part.replace(path)

    models.mark_installed(target)
    if not models.is_installed(item):
        models.unmark_installed(target)
        raise DownloadError("The model files are incomplete. Try the download again.")
    yield {"received": total, "total": total, "speed": 0, "done": True, "path": str(target)}


def download(item: dict, token: str = "", on_progress=None, cancel: threading.Event | None = None) -> Path:
    """Blocking download. Returns the model folder."""
    last = None
    for progress in iter_download(item, token, cancel):
        last = progress
        if on_progress:
            on_progress(progress)
    return Path(last["path"]) if last else models.path_for(item)


class DownloadJob:
    """A download on a background thread that any GUI can poll."""

    def __init__(self, item: dict, token: str = "") -> None:
        self.item = item
        self.token = token
        self.cancel_event = threading.Event()
        self.thread: threading.Thread | None = None
        self.received = 0
        self.total = item["size_mb"] * 1048576
        self.speed = 0.0
        self.done = False
        self.cancelled = False
        self.error: str | None = None
        self.path: str | None = None

    def start(self) -> "DownloadJob":
        self.thread = threading.Thread(target=self._run, daemon=True)
        self.thread.start()
        return self

    def _run(self) -> None:
        try:
            for progress in iter_download(self.item, self.token, self.cancel_event):
                self.received = progress["received"]
                self.total = progress["total"] or self.total
                self.speed = progress.get("speed", 0.0)
                if progress.get("done"):
                    self.path = progress.get("path")
        except DownloadCancelled:
            self.cancelled = True
        except DownloadError as exc:
            self.error = str(exc)
        except Exception as exc:  # pragma: no cover - defensive
            self.error = f"Download failed: {exc}"
        finally:
            self.done = True

    def cancel(self) -> None:
        self.cancel_event.set()

    @property
    def percent(self) -> float:
        return 0.0 if not self.total else min(1.0, self.received / self.total)

    def status_text(self) -> str:
        if self.error:
            return self.error
        if self.cancelled:
            return "Download stopped. Press Download again to continue."
        if self.done:
            return f"{self.item['name']} is ready."
        if not self.received:
            return "Starting download…"
        mb_done = self.received / 1048576
        mb_total = self.total / 1048576
        speed = f" · {self.speed / 1048576:.1f} MB/s" if self.speed else ""
        return f"Downloading {self.item['name']}: {mb_done:.0f} of {mb_total:.0f} MB{speed}"

"""Resolve catalog paths to explicitly mounted files and read audio metadata."""

import hashlib
import json
import os
import re
import stat
import subprocess
import time
import unicodedata
from dataclasses import dataclass
from contextlib import nullcontext
from pathlib import Path
from threading import Event
from urllib.parse import unquote

from app.services.audio_nfs import NfsError, RemoteFile, lan_path, locate, under


class ProbeError(Exception):
    def __init__(self, code: str):
        self.code = code


@dataclass(frozen=True)
class Source:
    id: str
    title: str
    prefix: str
    directory: Path | None
    origin: str = "mounted"

    @property
    def available(self):
        try:
            return self.directory is None or self.directory.is_dir()
        except OSError:
            return False


def source_id(prefix: str) -> str:
    return hashlib.sha256(prefix.encode()).hexdigest()[:20]


def sources() -> list[Source]:
    try:
        config = json.loads(os.getenv("KLM_AUDIO_SOURCES", "[]"))
        base = Path(os.getenv("KLM_AUDIO_MOUNT", "/media/klm")).resolve()
        if not isinstance(config, list) or len(config) > 100:
            raise ValueError
        items = []
        for item in config:
            title = item["name"].strip()
            prefix = clean_path(item["kodi"]).rstrip("/") + "/"
            directory = (base / item["folder"]).resolve()
            if not title or prefix == "/" or not directory.is_relative_to(base):
                raise ValueError
            key = source_id(prefix)
            items.append(Source(key, title, prefix, directory))
        if len({item.id for item in items}) != len(items):
            raise ValueError
        return sorted(items, key=lambda source: -len(source.prefix))
    except (AttributeError, KeyError, TypeError, ValueError, OSError, RuntimeError) as error:
        raise ProbeError("config_error") from error


def clean_path(value: str) -> str:
    bluray = value.startswith("bluray://")
    value = value.removeprefix("bluray://")
    for _ in range(2):
        decoded = unquote(value)
        if decoded == value:
            break
        value = decoded
    if bluray:
        value = value.removeprefix("udf://").rstrip("/")
    return value.replace("\\", "/")


def source_for(raw_path: str, configured: list[Source]) -> Source | None:
    value = clean_path(raw_path)
    return next((source for source in configured
                 if value == source.prefix.rstrip("/") or value.startswith(source.prefix)), None)


def display_path(raw_path: str) -> str:
    return re.sub(r"(://)[^/]*@", r"\1", clean_path(raw_path))


def name_key(name: str) -> str:
    return " ".join(unicodedata.normalize("NFKC", name).split()).casefold()


@dataclass(frozen=True)
class Input:
    path: Path
    fingerprint: str
    disc: Path | None = None
    remote: RemoteFile | None = None

    @property
    def cache_key(self):
        return f"nfs://{self.remote.host}{self.remote.path}" if self.remote else str(self.path)


MEDIA_EXTENSIONS = {".mkv", ".mp4", ".m4v", ".mov", ".avi", ".m2ts", ".mts", ".ts",
                    ".mpg", ".mpeg", ".webm", ".wmv", ".vob"}
FORMAT_WHITELIST = "matroska,webm,mov,mp4,m4a,3gp,3g2,mj2,avi,mpegts,mpeg,asf"


def file_stamp(path: Path) -> list:
    info = path.stat()
    if not stat.S_ISREG(info.st_mode):
        raise ProbeError("unsupported")
    return [str(path), info.st_size, info.st_mtime_ns, info.st_ctime_ns, info.st_ino, info.st_dev]


def input_for(raw_path: str, source: Source) -> Input:
    relative = clean_path(raw_path).removeprefix(source.prefix)
    if raw_path.startswith("bluray://") and ".iso/" in relative.casefold():
        raise ProbeError("playlist_required")
    if not relative or any(part in {"", ".", ".."} for part in relative.split("/")):
        raise ProbeError("unsupported")
    if source.directory is None:
        raw = lan_path(clean_path(raw_path))
        folder = lan_path(source.prefix)
        if not raw or not folder or raw[0] != folder[0] or not under(raw[1], folder[1]):
            raise ProbeError("unsupported")
        path = Path(raw[1])
        if path.suffix.casefold() in {".mpls", ".bdmv", ".iso"} or raw_path.startswith("bluray://"):
            raise ProbeError("nfs_disc")
        if path.suffix.lower() not in MEDIA_EXTENSIONS:
            raise ProbeError("unsupported")
        try:
            remote = locate(*raw, folder[1])
        except NfsError as error:
            raise ProbeError(error.code) from error
        return Input(path, signature([*raw, *remote.stamp]), remote=remote)
    try:
        path = (source.directory / relative).resolve(strict=True)
        if not path.is_relative_to(source.directory):
            raise ProbeError("unsupported")
        if path.suffix.casefold() == ".mpls":
            disc_dir = path.parents[2]
            if (not re.fullmatch(r"[0-9]{5}", path.stem) or path.parent.name != "PLAYLIST"
                    or path.parent.parent.name != "BDMV" or not disc_dir.is_relative_to(source.directory)):
                raise ProbeError("playlist_required")
            # The Blu-ray reader resolves clip paths inside the disc directory.
            entries = []
            for directory in (path.parent.parent, disc_dir / "CERTIFICATE"):
                if directory.is_symlink():
                    raise ProbeError("unsupported")
                for entry in directory.rglob("*"):
                    if entry.is_symlink() or not entry.resolve().is_relative_to(disc_dir):
                        raise ProbeError("unsupported")
                    if entry.suffix.lower() in {".mpls", ".m2ts", ".clpi", ".bdmv"}:
                        entries.append(file_stamp(entry))
            stamp = [file_stamp(path), sorted(entries)]
            return Input(path, signature(stamp), disc_dir)
        if path.is_dir() or path.suffix.lower() in {".bdmv", ".iso"} or raw_path.startswith("bluray://"):
            raise ProbeError("playlist_required")
        if path.suffix.lower() not in MEDIA_EXTENSIONS:
            raise ProbeError("unsupported")
        return Input(path, signature(file_stamp(path)))
    except FileNotFoundError as error:
        raise ProbeError("missing") from error
    except (OSError, ValueError, RuntimeError) as error:
        raise ProbeError("unreadable") from error


def signature(value) -> str:
    return hashlib.sha256(json.dumps(value, ensure_ascii=False).encode()).hexdigest()


def track_name(value) -> str | None:
    if not isinstance(value, str):
        return None
    label = " ".join(value.split())
    generic = (r"(?:audio|soundhandler|stereo|mono|und|unknown|русский|russian|english|английский|"
               r"ru|rus|en|eng|[0-9. ]+|(?:audio|track|дорожка)\s*#?\s*\d+|"
               r"(?:aac|ac-?3|e-?ac-?3|truehd|dts(?:-hd)?(?: ma)?|flac|pcm)(?: [0-9.]+)?)")
    if not label or len(label) > 200 or re.fullmatch(generic, name_key(label)):
        return None
    return label


def probe(media: Input, stop: Event) -> list[dict]:
    protocols = "http,tcp" if media.remote else "file,bluray" if media.disc else "file"
    command = ["ffprobe", "-v", "error", "-protocol_whitelist", protocols,
               "-format_whitelist", FORMAT_WHITELIST, "-select_streams", "a", "-show_entries",
               "stream=index,codec_name,channels:stream_tags=title,language,handler_name", "-of", "json"]
    if media.disc:
        command.extend(["-playlist", str(int(media.path.stem))])
    target = media.remote.probe_url(stop) if media.remote else nullcontext(f"bluray:{media.disc}" if media.disc else str(media.path))
    try:
        with target as url:
            return read_tracks([*command, "-i", url], stop, bool(media.disc))
    except NfsError as error:
        raise ProbeError(error.code) from error


def read_tracks(command, stop, disc):
    try:
        env = {key: value for key, value in os.environ.items() if not key.lower().endswith("_proxy")}
        process = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.PIPE, stdin=subprocess.DEVNULL, env=env)
    except FileNotFoundError as error:
        raise ProbeError("probe_unavailable") from error
    except OSError as error:
        raise ProbeError("unreadable") from error
    deadline = time.monotonic() + 30
    try:
        while True:
            if stop.is_set():
                raise ProbeError("stopped")
            if time.monotonic() >= deadline:
                raise ProbeError("timeout")
            try:
                output, errors = process.communicate(timeout=0.25)
                break
            except subprocess.TimeoutExpired:
                continue
        if process.returncode or errors:
            raise ProbeError("playlist_unreadable" if disc else "unreadable")
        return [
            {"index": row["index"], "name": track_name(row.get("tags", {}).get("title"))
             or track_name(row.get("tags", {}).get("handler_name")),
             "language": row.get("tags", {}).get("language"), "codec": row.get("codec_name"),
             "channels": row.get("channels")}
            for row in json.loads(output)["streams"]
        ]
    except (UnicodeError, ValueError, KeyError, TypeError) as error:
        raise ProbeError("unreadable") from error
    finally:
        if process.poll() is None:
            process.kill()
            process.communicate()

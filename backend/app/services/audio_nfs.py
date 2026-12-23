"""Read audio probe inputs from Kodi's known LAN NFS hosts."""

import ctypes as c
import errno
import os
import re
import stat
from contextlib import contextmanager
from dataclasses import dataclass
from functools import lru_cache
from http.server import BaseHTTPRequestHandler, HTTPServer
from ipaddress import IPv4Address, IPv4Network
from secrets import token_urlsafe
from threading import Lock, Thread, local
from time import monotonic


LAN = tuple(IPv4Network(value) for value in ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16"))
RPC_TIMEOUT = 3000
READ_LIMIT = 48 * 1024 * 1024


class NfsError(Exception):
    def __init__(self, code: str):
        super().__init__(code)
        self.code = code


def nfs_failure(result, message=b""):
    # libnfs sometimes returns a generic -1 for a mount failure. Classify
    # its diagnostic locally, never pass raw server messages to the browser.
    detail = (message or b"").lower()
    if result == -errno.EACCES or any(word in detail for word in (b"_acces", b"denied", b"_perm", b"not permitted")):
        return NfsError("nfs_denied")
    if result == -errno.ENOENT or b"noent" in detail or b"no such file" in detail:
        return NfsError("missing")
    if result in (-errno.ETIMEDOUT, -errno.ECONNREFUSED, -errno.EHOSTUNREACH, -errno.ENETUNREACH) or any(
        word in detail for word in (b"timed out", b"timeout", b"refused", b"unreachable", b"failed to connect")
    ):
        return NfsError("nfs_network")
    return NfsError("nfs_access")


def lan_path(value: str) -> tuple[str, str] | None:
    match = re.fullmatch(r"nfs://([\d.]+)(/[^\x00-\x1f]*)", value)
    if not match:
        return None
    try:
        ip = IPv4Address(match[1])
    except ValueError:
        return None
    path = match[2].rstrip("/")
    if not any(ip in block for block in LAN) or not path.startswith("/"):
        return None
    if any(part in {"", ".", ".."} for part in path[1:].split("/")) or any(ord(char) < 32 for char in path):
        return None
    return str(ip), path


class FileStat(c.Structure):
    _fields_ = [(name, c.c_uint64) for name in (
        "dev", "ino", "mode", "nlink", "uid", "gid", "rdev", "size", "blksize",
        "blocks", "atime", "mtime", "ctime", "atime_nsec", "mtime_nsec", "ctime_nsec", "used")]

    def stamp(self):
        return self.dev, self.ino, self.size, self.mtime, self.mtime_nsec, self.ctime, self.ctime_nsec


class Export(c.Structure):
    pass


Export._fields_ = [("path", c.c_char_p), ("groups", c.c_void_p), ("next", c.POINTER(Export))]


@lru_cache(maxsize=1)
def library():
    try:
        lib = c.CDLL("/usr/local/lib/klm-libnfs.so")
        ctx, string, integer = c.c_void_p, c.c_char_p, c.c_int
        for name, result, arguments in (
            ("nfs_init_context", ctx, ()), ("nfs_destroy_context", None, (ctx,)),
            ("nfs_set_timeout", None, (ctx, integer)), ("nfs_set_version", integer, (ctx, integer)),
            ("nfs_set_autoreconnect", None, (ctx, integer)), ("nfs_set_readonly", None, (ctx, integer)),
            ("nfs_get_error", string, (ctx,)),
            ("nfs_mount", integer, (ctx, string, string)),
            ("nfs_open", integer, (ctx, string, integer, c.POINTER(ctx))),
            ("nfs_lstat64", integer, (ctx, string, c.POINTER(FileStat))),
            ("nfs_fstat64", integer, (ctx, ctx, c.POINTER(FileStat))),
            ("nfs_pread", integer, (ctx, ctx, ctx, c.c_size_t, c.c_uint64)),
            ("nfs_close", integer, (ctx, ctx)),
            ("mount_getexports_timeout", c.POINTER(Export), (string, integer)),
            ("mount_free_export_list", None, (c.POINTER(Export),)),
        ):
            function = getattr(lib, name)
            function.restype, function.argtypes = result, arguments
        return lib
    except (OSError, AttributeError) as error:
        raise NfsError("nfs_unavailable") from error


export_lock = Lock()
export_cache = {}
sessions = local()


def exports(host: str) -> list[str]:
    with export_lock:
        expires, known = export_cache.get(host, (0, []))
        if expires > monotonic():
            return known
    lib = library()
    head = lib.mount_getexports_timeout(host.encode(), RPC_TIMEOUT)
    paths = []
    try:
        node = head
        while node and len(paths) < 1000:
            path = node.contents.path
            if path:
                paths.append(path.decode(errors="replace").rstrip("/") or "/")
            node = node.contents.next
    finally:
        if head:
            lib.mount_free_export_list(head)
    paths.sort(key=len, reverse=True)
    with export_lock:
        if len(export_cache) >= 64:
            export_cache.clear()
        export_cache[host] = (monotonic() + 60, paths)
    return paths


def under(path: str, prefix: str) -> bool:
    return path == prefix or path.startswith(prefix.rstrip("/") + "/")


class Client:
    def __init__(self, host: str, share: str, version: int):
        self.ctx = None
        self.lib = library()
        self.ctx = self.lib.nfs_init_context()
        if not self.ctx:
            raise NfsError("nfs_unavailable")
        self.lib.nfs_set_timeout(self.ctx, RPC_TIMEOUT)
        self.lib.nfs_set_autoreconnect(self.ctx, 1)
        self.lib.nfs_set_readonly(self.ctx, 1)
        if self.lib.nfs_set_version(self.ctx, version) < 0:
            self.close()
            raise NfsError("nfs_access")
        result = self.lib.nfs_mount(self.ctx, host.encode(), share.encode())
        if result < 0:
            error = nfs_failure(result, self.lib.nfs_get_error(self.ctx))
            self.close()
            raise error

    def close(self):
        if self.ctx:
            self.lib.nfs_destroy_context(self.ctx)
            self.ctx = None

    def __del__(self):
        self.close()

    def info(self, path: str) -> FileStat:
        info = FileStat()
        result = self.lib.nfs_lstat64(self.ctx, path.encode(), c.byref(info))
        if result < 0:
            raise nfs_failure(result, self.lib.nfs_get_error(self.ctx))
        return info

    @contextmanager
    def opened(self, path: str, expected):
        handle = c.c_void_p()
        result = self.lib.nfs_open(self.ctx, path.encode(), os.O_RDONLY | os.O_NOFOLLOW, c.byref(handle))
        if result < 0:
            raise nfs_failure(result, self.lib.nfs_get_error(self.ctx))
        try:
            info = FileStat()
            result = self.lib.nfs_fstat64(self.ctx, handle, c.byref(info))
            if result < 0:
                raise nfs_failure(result, self.lib.nfs_get_error(self.ctx))
            if not stat.S_ISREG(info.mode) or info.stamp() != expected:
                raise NfsError("changed")

            def read(offset, size):
                buff = c.create_string_buffer(size)
                result = self.lib.nfs_pread(self.ctx, handle, buff, size, offset)
                if result < 0:
                    raise nfs_failure(result, self.lib.nfs_get_error(self.ctx))
                return buff.raw[:result]

            yield read
        finally:
            self.lib.nfs_close(self.ctx, handle)


def client_for(host: str, share: str, version: int) -> Client:
    pool = getattr(sessions, "pool", None)
    if pool is None:
        pool = sessions.pool = {}
    key = host, share, version
    if key not in pool:
        failures = getattr(sessions, "failures", None)
        if failures is None:
            failures = sessions.failures = {}
        expires, code = failures.get(key, (0, None))
        if expires > monotonic():
            raise NfsError(code)
        if len(pool) == 4:
            pool.pop(next(iter(pool))).close()
        try:
            pool[key] = Client(host, share, version)
        except NfsError as error:
            if error.code != "nfs_unavailable":
                failures[key] = monotonic() + 15, error.code
            raise
    return pool[key]


@dataclass(frozen=True)
class RemoteFile:
    host: str
    path: str
    share: str
    version: int
    stamp: tuple
    size: int

    @contextmanager
    def probe_url(self, stop):
        client = client_for(self.host, self.share, self.version)
        file_path = "/" + self.path.removeprefix(self.share).lstrip("/")
        with client.opened(file_path, self.stamp) as read:
            with range_url(read, self.size, stop) as url:
                yield url


def locate(host: str, path: str, folder: str) -> RemoteFile:
    if not under(path, folder):
        raise NfsError("unsupported")
    known = next((share for share in exports(host) if under(path, share)), None)
    # Kodi often points at /volume1/Video/Movies, while only /volume1/Video
    # is exported. Some NAS hide the export list or advertise v3 but require v4.
    choices = [(known or folder, 3)]
    if not known:
        parent = folder.rpartition("/")[0]
        if parent and not re.fullmatch(r"/volume\d+", parent, re.I):
            choices.append((parent, 3))
    # libnfs encodes v4.0, v4.1 and v4.2 as 4, 41 and 42 respectively.
    choices.extend(("/", version) for version in (4, 41, 42))
    mount_errors, file_errors = [], []
    for share, version in choices:
        client = None
        try:
            client = client_for(host, share, version)
            info = client.info("/" + path.removeprefix(share).lstrip("/"))
        except NfsError as error:
            if error.code == "nfs_unavailable":
                raise
            (file_errors if client is not None else mount_errors).append(error.code)
            # All v4 dialects use the same NAS port and namespace.
            if version != 3 and error.code in {"nfs_denied", "nfs_network", "missing"}:
                break
            continue
        if not stat.S_ISREG(info.mode):
            raise NfsError("unsupported")
        return RemoteFile(host, path, share, version, info.stamp(), info.size)
    # A lookup on a mounted share is more informative than a different
    # protocol refusing the mount (for example a v3-only NAS).
    for errors in (file_errors, mount_errors):
        for code in ("nfs_denied", "missing", "nfs_network"):
            if code in errors:
                raise NfsError(code)
    raise NfsError("nfs_access")


@contextmanager
def range_url(read, size, stop):
    """Expose exactly one already-open file to ffprobe via loopback."""
    route = "/" + token_urlsafe(24)
    remaining = READ_LIMIT
    errors = []

    class Handler(BaseHTTPRequestHandler):
        def setup(self):
            super().setup()
            self.connection.settimeout(4)

        def log_message(self, *args):
            pass

        def do_HEAD(self):
            self.serve(head=True)

        def do_GET(self):
            self.serve(head=False)

        def serve(self, head):
            nonlocal remaining
            if self.path != route:
                self.send_error(404)
                return
            raw_range = self.headers.get("Range")
            match = re.fullmatch(r"bytes=(\d{1,20})-(\d{0,20})", raw_range or "")
            start = int(match[1]) if match else 0
            end = min(int(match[2]) if match and match[2] else size - 1, size - 1)
            if (raw_range and not match) or end < start:
                self.send_response(416)
                self.send_header("Content-Range", f"bytes */{size}")
                self.end_headers()
                return
            self.send_response(206 if match else 200)
            self.send_header("Accept-Ranges", "bytes")
            self.send_header("Content-Length", str(end - start + 1))
            if match:
                self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
            self.end_headers()
            try:
                while not head and start <= end and remaining > 0 and not stop.is_set():
                    payload = read(start, min(end - start + 1, 128 * 1024, remaining))
                    if not payload:
                        errors.append(NfsError("nfs_access"))
                        return
                    remaining -= len(payload)
                    start += len(payload)
                    self.wfile.write(payload)
                if not head and start <= end and remaining == 0:
                    errors.append(NfsError("nfs_read_limit"))
            except NfsError as error:
                errors.append(error)
            except OSError:
                return

    with HTTPServer(("127.0.0.1", 0), Handler) as server:
        server.timeout = 1
        worker = Thread(target=server.serve_forever, kwargs={"poll_interval": .05}, daemon=True)
        worker.start()
        try:
            yield f"http://127.0.0.1:{server.server_port}{route}"
        finally:
            server.shutdown()
            worker.join()
            if errors and not stop.is_set():
                raise errors[0]

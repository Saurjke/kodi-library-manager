import errno
import stat
from threading import Event
from urllib.error import HTTPError
from urllib.request import ProxyHandler, Request, build_opener

import pytest

from app.services import audio_nfs
from app.services.audio_nfs import lan_path, range_url


@pytest.mark.parametrize("version", [4, 41, 42])
def test_export_list_does_not_prevent_v4_fallback(monkeypatch, version):
    monkeypatch.setattr(audio_nfs, "exports", lambda host: ["/volume1/Video"])
    calls = []

    class Client:
        def __init__(self, host, share, protocol):
            calls.append((share, protocol))
            if protocol != version:
                raise audio_nfs.NfsError("nfs_access")

        def info(self, path):
            assert path == "/volume1/Video/Movies/Test.mkv"
            return audio_nfs.FileStat(mode=stat.S_IFREG, size=34)

    monkeypatch.setattr(audio_nfs, "client_for", Client)
    remote = audio_nfs.locate("192.168.1.5", "/volume1/Video/Movies/Test.mkv", "/volume1/Video/Movies")
    assert remote.version == version and remote.size == 34
    assert calls[0] == ("/volume1/Video", 3)
    assert calls[-1] == ("/", version)


def test_hidden_export_and_subfolder_on_nas(monkeypatch):
    monkeypatch.setattr(audio_nfs, "exports", lambda host: [])

    class Client:
        def __init__(self, host, share, version):
            if share != "/volume1/Video":
                raise audio_nfs.NfsError("nfs_denied")

        def info(self, path):
            assert path == "/Movies/Test.mkv"
            return audio_nfs.FileStat(mode=stat.S_IFREG, size=12)

    monkeypatch.setattr(audio_nfs, "client_for", Client)
    remote = audio_nfs.locate("192.168.1.5", "/volume1/Video/Movies/Test.mkv", "/volume1/Video/Movies")
    assert remote.share == "/volume1/Video"
    with pytest.raises(audio_nfs.NfsError, match="unsupported"):
        audio_nfs.locate("192.168.1.5", "/volume1/Video/Movies2/Test.mkv", "/volume1/Video/Movies")


def test_file_lookup_error_takes_priority_over_unavailable_protocol(monkeypatch):
    monkeypatch.setattr(audio_nfs, "exports", lambda host: ["/volume1/Video"])

    class Client:
        def __init__(self, host, share, protocol):
            if protocol != 3:
                raise audio_nfs.NfsError("nfs_denied")

        def info(self, path):
            raise audio_nfs.NfsError("missing")

    monkeypatch.setattr(audio_nfs, "client_for", Client)
    with pytest.raises(audio_nfs.NfsError, match="missing"):
        audio_nfs.locate("192.168.1.5", "/volume1/Video/Test.mkv", "/volume1/Video")


def test_nfs_error_messages_do_not_leak_server_details():
    assert audio_nfs.nfs_failure(-1, b"MNT3ERR_ACCES: private path").code == "nfs_denied"
    assert audio_nfs.nfs_failure(-errno.EACCES).code == "nfs_denied"
    assert audio_nfs.nfs_failure(-errno.ENOENT).code == "missing"
    assert audio_nfs.nfs_failure(-errno.ETIMEDOUT).code == "nfs_network"


@pytest.mark.parametrize("value", [
    "https://192.168.0.1/video", "nfs://example.com/video", "nfs://169.254.169.254/video",
    "nfs://127.0.0.1/video", "nfs://192.168.1.5:999/video", "nfs://root@192.168.1.5/video",
    "nfs://192.168.1.5/folder/../file",
])
def test_nfs_source_requires_a_private_canonical_ip_and_path(value):
    assert lan_path(value) is None


def test_probe_bridge_serves_only_requested_range_for_single_file():
    size = 512 * 1024 * 1024
    calls = []

    def read(offset, amount):
        calls.append((offset, amount))
        return b"x" * amount

    fetch = build_opener(ProxyHandler({})).open
    with range_url(read, size, Event()) as url:
        with fetch(Request(url, method="HEAD"), timeout=2) as response:
            assert response.headers["Content-Length"] == str(size)
        with fetch(Request(url, headers={"Range": f"bytes={size - 12}-{size - 1}"}), timeout=2) as response:
            assert response.status == 206
            assert response.headers["Content-Range"] == f"bytes {size - 12}-{size - 1}/{size}"
            assert response.read() == b"x" * 12
        with pytest.raises(HTTPError, match="404"):
            fetch(url + "/invalid", timeout=2)
    assert calls == [(size - 12, 12)]

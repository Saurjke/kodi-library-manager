from threading import Event
from urllib.error import HTTPError
from urllib.request import ProxyHandler, Request, build_opener

import pytest

from app.services.audio_nfs import lan_path, range_url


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

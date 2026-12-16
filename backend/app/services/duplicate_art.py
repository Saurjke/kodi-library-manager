"""Bounded poster reads and a perceptual hash for duplicate detection."""
from http.client import HTTPConnection, HTTPSConnection, HTTPException
from io import BytesIO
from ipaddress import ip_address
from math import cos, pi
import socket
from time import monotonic
from urllib.parse import unquote, urljoin, urlsplit

from PIL import Image


def poster_reference(value):
    value = (value or '').strip()
    if value.startswith('image://'):
        value = unquote(value.removeprefix('image://').removesuffix('/'))
    return value


def download_art(url, redirects=2):
    target = urlsplit(url)
    if target.scheme not in ('https', 'http') or not target.hostname or target.username or target.password:
        return None
    port = 443 if target.scheme == 'https' else 80
    if target.port not in (None, port):
        return None
    # Pin the connection to the validated public address, including after redirects.
    addresses = socket.getaddrinfo(target.hostname, port, type=socket.SOCK_STREAM)
    public = list(dict.fromkeys(item[4][0] for item in addresses
                                if ip_address(item[4][0]).is_global and not ip_address(item[4][0]).is_multicast))
    # One unreachable CDN address should not disable the entire host on a NAS.
    # Keep both attempts pinned and do not retry an HTTP response or a partial read.
    if not public:
        return None
    connection_type = HTTPSConnection if target.scheme == 'https' else HTTPConnection
    for index, address in enumerate(public[:2]):
        connection = connection_type(target.hostname, port, timeout=3)
        connection._create_connection = lambda _address, *args, ip=address: socket.create_connection((ip, port), *args)
        try:
            connection.connect()
            break
        except (OSError, HTTPException):
            connection.close()
            if index or len(public) == 1:
                raise
    try:
        path = target.path or '/'
        if target.query:
            path += '?' + target.query
        connection.request('GET', path, headers={'Accept': 'image/*'})
        with connection.getresponse() as response:
            if response.status in (301, 302, 303, 307, 308) and redirects and response.getheader('Location'):
                return download_art(urljoin(url, response.getheader('Location')), redirects-1)
            if response.status != 200 or not response.getheader('Content-Type', '').lower().startswith('image/'):
                return None
            limit = 4 * 1024 * 1024
            deadline = monotonic() + 5
            payload = bytearray()
            while len(payload) <= limit and monotonic() < deadline:
                chunk = response.read1(min(65536, limit + 1 - len(payload)))
                if not chunk:
                    return bytes(payload)
                payload.extend(chunk)
            return None
    finally:
        connection.close()


def read_poster_hash(url):
    try:
        contents = download_art(url)
        return perceptual_hash(contents) if contents else None
    except (OSError, ValueError, HTTPException, Image.DecompressionBombError):
        return None


_DCT = [[cos(pi * (2 * x + 1) * u / 64) for x in range(32)] for u in range(8)]


def perceptual_hash(payload):
    with Image.open(BytesIO(payload), formats=('JPEG', 'PNG', 'WEBP')) as art:
        if art.width * art.height > 16_000_000:
            return None
        pixels = list(art.convert('L').resize((32, 32), Image.Resampling.LANCZOS).tobytes())
    if max(pixels) - min(pixels) < 12:
        return None
    rows = [[sum(value * weight for value, weight in zip(pixels[i:i+32], basis))
             for basis in _DCT] for i in range(0, 1024, 32)]
    coefficients = [sum(row[u] * weight for row, weight in zip(rows, basis))
                    for basis in _DCT for u in range(8)][1:]
    median = sorted(coefficients)[len(coefficients)//2]
    result = 0
    for value in coefficients:
        result = (result << 1) | (value > median)
    return result

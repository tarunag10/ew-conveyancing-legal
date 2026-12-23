"""Private image validation worker; no OCR or ImageMath execution."""
import ctypes as ct
from ctypes.util import find_library
import sys
import zlib
from pathlib import Path

from ._document_worker_security import deny_image_math, limit_worker_memory

MEMORY_BYTES = 768 * 1024 * 1024
MAX_PIXELS = 40_000_000
# Deliberately stable exit codes: the parent reports controlled errors only.
UNAVAILABLE = 2
MULTIFRAME = 3
OVERSIZE = 4
UNREADABLE = 5


def _container(data, suffix):
    if suffix == '.png' and data.startswith(b'\x89PNG\r\n\x1a\n'):
        i = 8
        while i + 12 <= len(data):
            size = int.from_bytes(data[i:i+4], 'big')
            end = i + 8 + size
            if end + 4 > len(data) or zlib.crc32(data[i+4:end]) != int.from_bytes(data[end:end+4], 'big'):
                return UNREADABLE
            kind = data[i+4:i+8]
            if kind == b'acTL':
                return MULTIFRAME
            if kind == b'IEND':
                return 0 if end + 4 == len(data) and not size else UNREADABLE
            i = end + 4
    if suffix in ('.tif', '.tiff') and data[:4] in (b'II*\0', b'MM\0*'):
        order = 'little' if data[:2] == b'II' else 'big'
        offset = int.from_bytes(data[4:8], order)
        count = int.from_bytes(data[offset:offset+2], order)
        link = offset + 2 + count * 12
        if offset < 8 or not count or link + 4 > len(data):
            return UNREADABLE
        return MULTIFRAME if any(data[link:link+4]) else 0
    if suffix in ('.jpg', '.jpeg') and data.startswith(b'\xff\xd8\xff') and data.endswith(b'\xff\xd9'):
        return MULTIFRAME if b'MPF\0' in data else 0
    return UNREADABLE


def main():
    deny_image_math()
    limit_worker_memory(MEMORY_BYTES)
    try:
        name = find_library('leptonica') or find_library('lept')
        if not name:
            return UNAVAILABLE
        lib = ct.CDLL(name)
        number = ct.c_int32
        lib.pixReadHeaderMem.argtypes = [ct.c_char_p, ct.c_size_t] + [ct.POINTER(number)] * 6
        lib.pixReadHeaderMem.restype = ct.c_int
        lib.pixReadMem.argtypes = [ct.c_char_p, ct.c_size_t]
        lib.pixReadMem.restype = ct.c_void_p
        lib.pixDestroy.argtypes = [ct.POINTER(ct.c_void_p)]
        lib.pixDestroy.restype = None
    except (OSError, AttributeError):
        return UNAVAILABLE
    try:
        path = Path(sys.argv[1])
        with path.open('rb') as source:
            data = source.read(40_000_001)
        if len(data) > 40_000_000:
            return OVERSIZE
        error = _container(data, path.suffix.lower())
        if error:
            return error
        width, height = number(), number()
        if lib.pixReadHeaderMem(data, len(data), None, ct.byref(width), ct.byref(height), None, None, None):
            return UNREADABLE
        if min(width.value, height.value) <= 0 or width.value * height.value > MAX_PIXELS:
            return OVERSIZE
        image = ct.c_void_p(lib.pixReadMem(data, len(data)))
        if not image:
            return UNREADABLE
        lib.pixDestroy(ct.byref(image))
    except (OSError, ValueError, IndexError):
        return UNREADABLE
    return 0


if __name__ == "__main__":
    sys.exit(main())

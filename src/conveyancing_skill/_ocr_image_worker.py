"""Private image validation worker; no OCR or ImageMath execution."""
import sys
from pathlib import Path

from ._document_worker_security import deny_image_math, limit_worker_memory

MEMORY_BYTES = 768 * 1024 * 1024
MAX_PIXELS = 40_000_000
# Deliberately stable exit codes: the parent reports controlled errors only.
UNAVAILABLE = 2
MULTIFRAME = 3
OVERSIZE = 4
UNREADABLE = 5


def main():
    deny_image_math()
    limit_worker_memory(MEMORY_BYTES)
    try:
        from PIL import Image
    except ImportError:
        return UNAVAILABLE
    try:
        with Image.open(Path(sys.argv[1])) as image:
            if getattr(image, "n_frames", 1) > 1:
                return MULTIFRAME
            if image.width <= 0 or image.height <= 0 or image.width * image.height > MAX_PIXELS:
                return OVERSIZE
            image.verify()
    except Image.DecompressionBombError:
        return OVERSIZE
    except Exception:
        return UNREADABLE
    return 0


if __name__ == "__main__":
    sys.exit(main())

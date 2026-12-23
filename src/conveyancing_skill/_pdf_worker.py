"""Private, one-shot structured parser worker; stdin is the immutable PDF snapshot."""
import json
import sys

from .engine import LegalReviewRequired
from ._document_worker_security import deny_image_math, limit_worker_memory
from .pdfplumber_adapter import MAX_FILE_BYTES, WORKER_MEMORY_BYTES, _extract_snapshot


def main():
    deny_image_math()
    limit_worker_memory(WORKER_MEMORY_BYTES)
    try:
        data = sys.stdin.buffer.read(MAX_FILE_BYTES + 1)
        if len(data) > MAX_FILE_BYTES:
            raise LegalReviewRequired('Large files require controlled manual processing (40 MB limit)')
        doc = _extract_snapshot(data, '', int(sys.argv[1]), bool(int(sys.argv[2])))
        print(json.dumps(doc.to_dict(), allow_nan=False))
    except LegalReviewRequired as exc:
        print(json.dumps({'error': str(exc)}))
    except Exception:
        # Do not leak private document text from third-party exception messages.
        print(json.dumps({'error': 'PDF structured extraction failed; inspect original'}))


if __name__ == '__main__':
    main()

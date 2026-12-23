"""Opt-in local OCR for document review, with bounded input and no network."""
from __future__ import annotations
import hashlib
import os
import sys
import subprocess
import tempfile
from pathlib import Path
from .engine import LegalReviewRequired
from ._ocr_image_worker import UNAVAILABLE, MULTIFRAME, OVERSIZE


IMAGE_VALIDATION_TIMEOUT = 30


def _validate_image(image: Path, page: int) -> None:
    """Contain Leptonica decoding in a fresh process; never send provider errors to clients."""
    env = os.environ.copy()
    package_root = str(Path(__file__).resolve().parent.parent)
    env["PYTHONPATH"] = os.pathsep.join(filter(None, (package_root, env.get("PYTHONPATH"))))
    try:
        result = subprocess.run(
            [sys.executable, "-m", "conveyancing_skill._ocr_image_worker", str(image)],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            timeout=IMAGE_VALIDATION_TIMEOUT, check=False, env=env,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise LegalReviewRequired(f"OCR image validation unavailable or timed out at page {page}") from exc
    if result.returncode == UNAVAILABLE:
        raise LegalReviewRequired("OCR requires the local Leptonica library")
    if result.returncode == MULTIFRAME:
        raise LegalReviewRequired("Multi-frame images must be split into separate files")
    if result.returncode == OVERSIZE:
        raise LegalReviewRequired("OCR image exceeds 40 megapixels")
    if result.returncode:
        raise LegalReviewRequired(f"Unreadable OCR image or validation worker failed at page {page}")


def ocr_document(path: str) -> dict:
    original=Path(path)
    source=original
    if not source.is_file() or source.stat().st_size > 40_000_000:
        raise LegalReviewRequired('OCR source missing or exceeds 40 MB')
    if source.suffix.lower() not in ('.pdf','.png','.jpg','.jpeg','.tif','.tiff'):
        raise LegalReviewRequired('OCR supports PDF, PNG, JPEG and TIFF')
    def run(args):
        try:
            result=subprocess.run(args,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=60,check=False)
        except (FileNotFoundError,subprocess.TimeoutExpired) as exc:
            raise LegalReviewRequired(f'OCR tool unavailable or timed out: {args[0]}') from exc
        if result.returncode:
            raise LegalReviewRequired(f'OCR tool failed: {args[0]}')
        if len(result.stdout)>2_000_000:
            raise LegalReviewRequired('OCR output exceeds size limit')
        return result.stdout.decode('utf8',errors='replace').strip()
    with tempfile.TemporaryDirectory(prefix='conveyancing-ocr-') as tmp:
        root=Path(tmp)
        with original.open('rb') as stream:
            data = stream.read(40_000_001)
        if not data or len(data) > 40_000_000:
            raise LegalReviewRequired('Empty or oversized OCR source')
        source = root / ('input' + original.suffix.lower())
        source.write_bytes(data)
        if source.suffix.lower()=='.pdf':
            try:
                from pypdf import PdfReader
                reader=PdfReader(str(source))
                if reader.is_encrypted: raise LegalReviewRequired('Encrypted PDF requires an authorised decrypted copy')
                pages=len(reader.pages)
                for page in reader.pages:
                    box=page.mediabox
                    width=float(box.width)*150/72; height=float(box.height)*150/72
                    if width<=0 or height<=0 or width>10000 or height>10000 or width*height>40_000_000:
                        raise LegalReviewRequired('PDF page dimensions exceed OCR limits')
            except LegalReviewRequired: raise
            except Exception as exc: raise LegalReviewRequired('Cannot inspect PDF for OCR') from exc
            if pages>20: raise LegalReviewRequired('OCR supports at most 20 pages per file; split for review')
            images=[]
            for n in range(1,pages+1):
                prefix=root/f'page-{n}'
                run(['pdftoppm','-f',str(n),'-l',str(n),'-r','150','-singlefile','-png',str(source),str(prefix)])
                images.append((n,prefix.with_suffix('.png')))
        else:
            images=[(1,source)]
        elements=[]
        for n,image in images:
            _validate_image(image, n)
            text=run(['tesseract',str(image),'stdout'])
            elements.append({'location':f'page {n}','text':text,'status':'unverified_ocr'})
    return {'file_name':original.name,'document_id':hashlib.sha256(data).hexdigest()[:16],
            'elements':elements,'warnings':['OCR can omit or alter text; compare every citation with the original.',
            'Plans, boundaries, colour markings, signatures and execution are not verified.'],
            'legal_status':'UNVERIFIED OCR; human inspection required'}

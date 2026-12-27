"""Read-only local source inventory for supervised conveyancing pack reviews.

Hashes bytes and counts PDF pages when pypdf is installed. Does not read evidence,
certify titles, detect actual legal duplicates by semantics, or mark any page reviewed.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import sys

from .pack_assurance import file_digest
from . import __version__

SUPPORTED={'.pdf','.doc','.docx','.txt','.png','.jpg','.jpeg','.tif','.tiff','.xlsx','.xls','.odt'}


def inventory_directory(folder: Path) -> dict:
    folder=folder.resolve()
    if not folder.is_dir():
        raise ValueError('Approved input directory does not exist')
    docs=[]
    known={}
    for item in sorted(folder.rglob('*'),key=lambda p:str(p).casefold()):
        if item.is_symlink() or not item.is_file() or item.suffix.lower() not in SUPPORTED:
            continue
        rel=item.relative_to(folder).as_posix()
        sha=file_digest(item)
        did=f'D-{len(docs)+1:03}'
        doc={'id':did,'name':item.name,'source_path':rel,'source_locator':rel,'sha256':sha,
             'size_bytes':item.stat().st_size,'status':'unassessed','reviewed_pages':[],
             'visual_pages_required':[],'visual_pages_reviewed':[]}
        if 'energy performance certificate' in item.name.casefold() or 'epc' in item.name.casefold():
            doc['document_type']='epc'  # candidate from filename; verify against source
        ext=item.suffix.lower()
        if ext=='.pdf':
            try:
                from pypdf import PdfReader
                doc['total_pages']=len(PdfReader(str(item)))
                doc['page_count_source']='pypdf (metadata/page tree only, not proof of page review)'
            except ImportError:
                doc['page_count_note']='pypdf unavailable; page count not determined'
            except Exception as exc:
                doc['page_count_note']='PDF page count unavailable: '+type(exc).__name__
        elif ext in {'.png','.jpg','.jpeg','.tif','.tiff'}:
            # Multi-frame TIFFs can contain multiple pages; do not assert 1.
            if ext!='.tif' and ext!='.tiff':
                doc['total_pages']=1
                doc['page_count_source']='single-image file'
        else:
            doc['page_count_note']='Page count must be independently established from rendered original'
        if sha in known:
            doc['status']='duplicate'
            doc['duplicate_of']=known[sha]
        else:
            known[sha]=did
        docs.append(doc)
    return {'inventory_version':'0.5.4','source_root':'local approved directory (not included in output)',
            'generated_at_utc':datetime.now(timezone.utc).isoformat(),
            'documents':docs,'notes':'Hash-identical byte duplicates only. All original pages remain unreviewed; resolve superseded versions manually.'}


def main(argv: list[str] | None=None) -> int:
    parser=argparse.ArgumentParser(description='Read-only SHA-256 and optional PDF page inventory; does not review original legal documents.')
    parser.add_argument('--version',action='version',version=f'%(prog)s {__version__}')
    parser.add_argument('source_dir',help='Approved private local directory containing source documents')
    parser.add_argument('--output',required=True,help='JSON inventory path outside the source directory')
    args=parser.parse_args(argv)
    source=Path(args.source_dir).resolve()
    output=Path(args.output).resolve()
    if output.is_relative_to(source):
        parser.error('Output must be outside source directory to avoid self-ingestion')
    try:
        data=inventory_directory(source)
        output.parent.mkdir(parents=True,exist_ok=True)
        output.write_text(json.dumps(data,indent=2,ensure_ascii=False)+'\n',encoding='utf-8')
        print(json.dumps({'documents':len(data['documents']),'duplicates':sum(d['status']=='duplicate' for d in data['documents']),'output':str(output)}))
        return 0
    except (OSError,ValueError) as exc:
        print(str(exc),file=sys.stderr)
        return 2

if __name__=='__main__':
    raise SystemExit(main())

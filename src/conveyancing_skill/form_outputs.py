"""Restrictive, staged publication for supervised Land Registry review outputs."""
import json
import os
from pathlib import Path
import shutil
import stat
from tempfile import mkdtemp


def safe_output(path):
    """Require a private output parent and refuse Git worktrees irrespective of input flags."""
    if os.name != "posix":
        raise ValueError("Automatic matter output requires a POSIX private directory; use an approved manual workflow")
    raw = Path(path).absolute()
    # Refuse aliases, including symlinked ancestors that could hide the checkout context.
    if any(part.is_symlink() for part in (raw, *raw.parents)):
        raise ValueError("Use a non-symlink output path in approved private storage")
    if ".." in raw.parts:
        raise ValueError("Use a normalised output path in approved private storage")
    for parent in raw.parents:
        marker = parent / ".git"
        if marker.is_file() or (marker.is_dir() and (marker / "HEAD").is_file()) or (
            (parent / "HEAD").is_file() and (parent / "objects").is_dir() and (parent / "refs").is_dir()
        ):
            raise ValueError("Use approved private matter storage outside the Git checkout")
        info = parent.stat()
        if not stat.S_ISDIR(info.st_mode):
            raise ValueError("The output path must have an existing directory parent")
        # Sticky shared directories such as /tmp are allowed as ancestors:
        # other accounts cannot replace an entry owned by this user.
        if info.st_mode & 0o022 and not info.st_mode & stat.S_ISVTX:
            raise ValueError("Use an output path protected from writes by other accounts")
    nearest = raw.parent.stat()
    if nearest.st_uid != os.geteuid() or nearest.st_mode & 0o077:
        raise ValueError("Use an owner-only output directory (chmod 700)")
    if raw.exists():
        raise ValueError("Choose a new output path")
    return raw


def _write(path, data):
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "wb") as handle:
        handle.write(data)
        handle.flush()
        os.fsync(handle.fileno())


def publish(output, report, document=None):
    """Commit a complete JSON file, or a complete paired directory, in one filesystem step."""
    if 'render_manifest' in report:
        verify_render(report, document)
    output = safe_output(output)
    stage = Path(mkdtemp(prefix=".hmlr-pending-", dir=output.parent))
    try:
        log = stage / "evidence-log.json"
        _write(log, (json.dumps(report, indent=2, ensure_ascii=False) + "\n").encode("utf-8"))
        if document is None:
            os.link(log, output)  # Atomic, exclusively creates the final name.
        else:
            _write(stage / "review.docx", document)
            safe_output(output)
            # Both artifacts become visible together. The existing parent is private,
            # and a concurrent successful publication would be a non-empty directory.
            stage.rename(output)
    finally:
        if stage.exists():
            shutil.rmtree(stage)


def _digest(value):
    from hashlib import sha256
    return sha256(value).hexdigest()


def _json_bytes(record):
    return json.dumps(record, ensure_ascii=False, sort_keys=True, allow_nan=False,
                      separators=(',', ':')).encode('utf-8')


def _parts(data):
    """Read only internally generated DOCX packages, never user-provided archives."""
    from io import BytesIO
    from zipfile import ZipFile
    with ZipFile(BytesIO(data)) as archive:
        names = archive.namelist()
        if len(names) != len(set(names)) or 'word/document.xml' not in names:
            raise ValueError('Ambiguous or incomplete Word package')
        return {name: _digest(archive.read(name)) for name in names}


def render_manifest(blank, document, report, pages):
    """Seal the actual bytes and evidence used in a private unsigned review copy."""
    before, after = _parts(blank), _parts(document)
    differences = {name: {'before': before.get(name), 'after': after.get(name)}
                   for name in sorted(before.keys() | after.keys()) if before.get(name) != after.get(name)}
    if any(name.startswith(('word/header', 'word/footer', 'word/media/', 'word/embeddings/'))
           or name.endswith('vbaProject.bin') for name in differences):
        raise ValueError('Protected Word part changed')
    fields = {}
    for name, row in report['fields'].items():
        if row['status'] != 'populated':
            continue
        refs = row.get('evidence')
        if not refs or any(k not in report['evidence'] for k in refs):
            raise ValueError('Missing populated field provenance')
        fields[name] = dict(value_sha256=_digest(_json_bytes(row['value'])), evidence=list(refs))
    record = dict(version=1, form=report.get('form', 'AP1'),
                  edition=report.get('reference_revision') or report.get('form_revision'),
                  source_sha256=report.get('word_source_sha256') or report['word_review']['source_sha256'],
                  blank_sha256=_digest(blank), document_sha256=_digest(document), pages=pages,
                  diff=differences, fields=fields, report_sha256=_digest(_json_bytes(report)),
                  approved=False)
    return dict(record, manifest_sha256=_digest(_json_bytes(record)))


def verify_render(report, document):
    unsigned = dict(report)
    manifest = dict(unsigned.pop('render_manifest'))
    seal = manifest.pop('manifest_sha256')
    if (seal != _digest(_json_bytes(manifest)) or manifest['document_sha256'] != _digest(document)
            or manifest['report_sha256'] != _digest(_json_bytes(unsigned))):
        raise ValueError('Review document or evidence log changed')
    return seal

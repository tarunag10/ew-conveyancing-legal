"""Single-operator, local-only development workspace for synthetic matters."""
import argparse
from datetime import date
from hashlib import sha256
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import re
import secrets
import webbrowser
from threading import Lock

from .engine import ROOT, workflow
from . import __version__
from .matter_intelligence import ingest_into
from .matter_store import new_matter, digest, read_matter, write_matter, safe_id, verify_audit, publish_text
from .precedents import prepare, library
from .revisions import supersede
from .transaction import transaction, record, offline
from .workbench import obs_add, lender_data


class Refusal(Exception):
    def __init__(self, status, code):
        self.status, self.code = status, code


def require(ok, status=422, reason='invalid_input'):
    if not ok:
        raise Refusal(status, reason)


def strict(pairs):
    require(len(pairs) == len(dict(pairs)))
    return dict(pairs)


def text(value):
    require(isinstance(value, str) and value.strip() and len(value) <= 400 and value.isprintable())
    return value


def summary(m):
    return dict(reference=m['matter_id'], jurisdiction=m['jurisdiction'], profile=m['transaction_type'],
                role=m['roles'][0], revision=digest(m), documents=len(m['documents']))


class Workspace:
    def __init__(self, root):
        root = Path(root).expanduser()
        require(not root.is_symlink(), 403, 'private_directory_required')
        self.root = root.resolve()
        require(not any((p / '.git').exists() for p in (self.root, *self.root.parents)), 403, 'outside_git_required')
        self.root.mkdir(mode=0o700, parents=True, exist_ok=True)
        require(os.name == 'posix' and self.root.stat().st_uid == os.getuid() and not self.root.stat().st_mode & 0o077,
                403, 'private_directory_required')
        self.token = secrets.token_urlsafe(32)
        self.directory = lender_data()
        self.lock = Lock()

    def dispatch(self, method, path, headers, data=b''):
        try:
            require(secrets.compare_digest(headers.get('Authorization', ''), 'Bearer ' + self.token), 401, 'unauthorised')
            require(method in ('GET', 'POST'), 405, 'method_not_allowed')
            require(len(data) <= 2_000_000, 413, 'too_large')
            if method == 'POST':
                require(headers.get('Content-Type', '').split(';')[0] == 'application/json', 415, 'json_required')
                body = json.loads(data.decode('utf8'), object_pairs_hook=strict)
                require(isinstance(body, dict))
                digest(body)
            else:
                require(not data)
                body = {}
            with self.lock:
                return self.route(method, path, headers, body)
        except Refusal as e:
            return e.status, {'code': e.code, 'retryable': False}
        except (KeyError, TypeError, ValueError, RecursionError, OverflowError):
            return 422, {'code': 'invalid_input'}
        except OSError:
            return 503, {'code': 'storage_unavailable'}

    def route(self, method, path, headers, body):
        if method == 'GET' and path == '/v1/precedents':
            return 200, library()
        if method == 'GET' and path == '/v1/matters':
            return 200, [summary(read_matter(p)) for p in sorted(self.root.glob('*/matter.json'))
                         if not p.parent.is_symlink() and not p.is_symlink()]
        create = path == '/v1/matters' and method == 'POST'
        match = re.fullmatch(r'/v1/matters/([A-Za-z0-9_-]{3,60})(?:/([a-z]+))?', path)
        require(create or match, 404, 'unknown_route')
        if create:
            require(set(body) == {'reference', 'jurisdiction', 'profile', 'role'})
            ref = body['reference']
            require(isinstance(ref, str) and re.fullmatch('[A-Z0-9_-]{3,60}', ref))
            action = 'create'
        else:
            ref, action = match.groups()
        folder = self.root / ref
        file = folder / 'matter.json'
        require(not folder.is_symlink() and not file.is_symlink(), 403, 'unsafe_storage')
        require(create or file.is_file(), 404, 'unknown_matter')
        m = read_matter(file) if file.is_file() else None
        revision = digest(m) if m else None
        if method == 'GET':
            if action == 'audit':
                return 200, verify_audit(file)
            require(action is None, 404, 'unknown_route')
            return 200, dict(summary(m), sources=[{k: v for k, v in d.items() if k != 'local_path'}
                                                   for d in m['documents']], observations=m['fact_observations'],
                             events=m.get('transaction', {}).get('records', []))
        if not create:
            require(headers.get('If-Match'), 428, 'revision_required')
        key = safe_id(headers.get('Idempotency-Key'))
        fingerprint = digest([path, body, headers.get('If-Match')])
        old = m and m.get('workspace_commands', {}).get(key)
        if old:
            require(fingerprint == old['fingerprint'], 409, 'key_conflict')
            return (201 if create else 200), {'reference': ref, 'event': key}
        require(not (create and m), 409, 'duplicate_reference')
        if not create:
            require(headers['If-Match'] == '"' + revision + '"', 409, 'revision_conflict')
        if create:
            profile = body['profile']
            workflow(profile)
            require(body['role'] in ('buyer', 'seller', 'lender'))
            if profile.endswith(('-purchase', '-sale')):
                require(body['role'] == ('buyer' if profile.endswith('-purchase') else 'seller'))
            m = new_matter(ref, body['jurisdiction'], profile)
            m['roles'] = [body['role']]
        elif action in ('review', 'export'):
            require(set(body) == {'as_of'})
            date.fromisoformat(body['as_of'])
            report = transaction(m, m['transaction_type'], body['as_of'], self.directory)
            return 200, report if action == 'review' else {'html': offline(report)}
        elif action == 'render':
            require(set(body) == {'code', 'answers'})
            return 200, prepare(m, body['code'], body['answers'])
        elif action == 'documents':
            require(set(body) == {'id', 'kind', 'text', 'supersedes'})
            ident, kind = safe_id(body['id']), text(body['kind'])
            content = body['text']
            require(isinstance(content, str) and content.strip() and '\x00' not in content and len(content) <= 500000)
            blob = folder / (sha256(content.encode()).hexdigest() + '.txt')
            require(not blob.is_symlink())
            if not blob.exists():
                publish_text(blob, content)
            require(blob.read_bytes() == content.encode())
            ingest_into(m, blob, ident, kind)
            if body['supersedes'] is not None:
                supersede(m, safe_id(body['supersedes']), ident)
        elif action == 'observations':
            require(set(body) == {'field', 'value', 'document_id', 'locator'})
            obs_add(m, **{k: text(v) for k, v in body.items()})
        elif action == 'deeds':
            require(set(body) == {'document_id', 'locator', 'required_id', 'date'})
            record(m, m['transaction_type'], [dict(id=key, stage='title', kind='deed', reviewer='local operator',
                   note='Operative deed requested', date=text(body['date']), required_id=safe_id(body['required_id']),
                   references=[dict(document_id=safe_id(body['document_id']), locator=text(body['locator']))])])
        else:
            raise Refusal(404, 'unknown_route')
        m.setdefault('workspace_commands', {})[key] = {'fingerprint': fingerprint}
        try:
            write_matter(file, m, action, {'event': key}, expected_revision=revision)
        except ValueError:
            if file.is_file() and digest(read_matter(file)) != revision:
                raise Refusal(409, 'revision_conflict')
            raise
        return (201 if create else 200), {'reference': ref, 'event': key}


class Handler(BaseHTTPRequestHandler):
    timeout = 10

    def log_message(self, *args):
        pass

    def do_GET(self):
        result = None
        host = '127.0.0.1:' + str(self.server.server_port)
        if self.headers.get('Host') != host or self.headers.get('Origin', 'http://' + host) != 'http://' + host:
            self.send_error(403)
            return
        assets = {'/': ('index.html', 'text/html'), '/app.js': ('app.js', 'text/javascript'),
                  '/style.css': ('style.css', 'text/css')}
        if self.path in assets and self.command == 'GET':
            file, mime = assets[self.path]
            payload = (ROOT / 'templates/workspace' / file).read_bytes()
            status = 200
        else:
            mime = 'application/json'
            length = self.headers.get('Content-Length', '0')
            if not re.fullmatch('[0-9]{1,7}', length) or int(length) > 2000000:
                self.send_error(413)
                return
            status, result = self.server.workspace.dispatch(self.command, self.path, self.headers, self.rfile.read(int(length)))
            payload = json.dumps(result, allow_nan=False).encode()
        self.send_response(status)
        self.send_header('Content-Type', mime + '; charset=utf-8')
        self.send_header('Content-Length', str(len(payload)))
        self.send_header('Cache-Control', 'no-store')
        self.send_header('Content-Security-Policy', "default-src 'self'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'; form-action 'none'")
        self.send_header('X-Content-Type-Options', 'nosniff')
        self.send_header('Referrer-Policy', 'no-referrer')
        if mime == 'application/json' and isinstance(result, dict) and 'revision' in result:
            self.send_header('ETag', '"' + result['revision'] + '"')
        self.end_headers()
        self.wfile.write(payload)

    do_POST = do_GET


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--version', action='version', version=f'%(prog)s {__version__}')
    parser.add_argument('--home', required=True)
    args = parser.parse_args()
    workspace = Workspace(args.home)
    with ThreadingHTTPServer(('127.0.0.1', 0), Handler) as server:
        server.workspace = workspace
        url = f'http://127.0.0.1:{server.server_port}/#{workspace.token}'
        print('Private session. Keep this URL local.', url)
        webbrowser.open(url)
        server.serve_forever()


if __name__ == '__main__':
    main()

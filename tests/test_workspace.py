from http.server import ThreadingHTTPServer
import json
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
from threading import Thread
import unittest

from conveyancing_skill.workspace import Workspace, Handler
from conveyancing_skill.matter_store import read_matter
from conveyancing_skill.transaction import transaction
from conveyancing_skill.workbench import lender_data

CREATE = dict(reference='DEMO-001', jurisdiction='England', role='buyer', profile='registered-freehold-purchase')
PATH = '/v1/matters/DEMO-001'


class WorkspaceTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.home = Path(temp.name).resolve()
        self.app = Workspace(self.home)
        self.headers = {'Authorization': 'Bearer '+self.app.token, 'Content-Type': 'application/json'}
        self.n = 0

    def request(self, path, body=None, status=200, version=None, key=None):
        headers = dict(self.headers)
        if version:
            headers['If-Match'] = '"' + version + '"'
        self.n += 1
        headers['Idempotency-Key'] = key or f'request-{self.n}'
        rc, data = self.app.dispatch('GET' if body is None else 'POST', path, headers,
                                     b'' if body is None else json.dumps(body).encode())
        self.assertEqual(rc, status, data)
        return data

    def test_auth_scope_collision_and_retry(self):
        self.assertEqual(self.app.dispatch('GET', PATH, {})[0], 401)
        self.assertEqual(self.app.dispatch('DELETE', PATH, self.headers)[0], 405)
        self.assertEqual(self.app.dispatch('POST', PATH, self.headers, b'{"x":1,"x":2}')[0], 422)
        self.assertEqual(self.app.dispatch('POST', PATH, self.headers, b'x'*2000001)[0], 413)
        self.request(PATH, status=404)
        first = self.request('/v1/matters', CREATE, 201, key='retry')
        self.assertEqual(first, self.request('/v1/matters', CREATE, 201, key='retry'))
        self.request('/v1/matters', dict(CREATE, jurisdiction='Wales'), 409, key='retry')
        self.request('/v1/matters', CREATE, 409)
        self.request('/v1/matters', dict(CREATE, reference='../bad'), 422)
        self.assertEqual(len(self.request('/v1/matters')), 1)
        self.request(PATH+'/documents', {}, 428)
        self.assertEqual(self.request(PATH+'/audit')['events'], 1)

    def test_rp01_two_windows_and_export_parity(self):
        self.request('/v1/matters', CREATE, 201)
        old = self.request(PATH)['revision']
        doc = dict(id='REG', kind='official_register', text='Fictional entry 2 refers to transfer D3.', supersedes=None)
        self.request(PATH+'/documents', doc, version=old)
        self.request(PATH+'/documents', dict(doc, id='ALT'), 409, old)
        def send(action, body):
            return self.request(PATH+'/'+action, body, version=self.request(PATH)['revision'])
        send('deeds', dict(document_id='REG', locator='Entry 2', required_id='D03', date='2026-12-23'))
        day = dict(as_of='2026-12-23')
        report = send('review', day)
        self.assertIn('TITLE-DEED-D03', [x['id'] for x in report['issues']])
        self.assertIn('Unresolved extent', send('export', day)['html'])
        send('documents', dict(id='D03', kind='deed', text='Fictional deed and plan.', supersedes=None))
        self.assertIn('extent review outstanding', send('export', day)['html'])
        send('observations', dict(field='operative_land', value='Plot B', document_id='D03', locator='Clause 1'))
        m = read_matter(self.home/'DEMO-001'/'matter.json')
        self.assertEqual(send('review', day), transaction(m, CREATE['profile'], day['as_of'], lender_data()))
        self.assertNotIn(str(self.home), json.dumps(self.request(PATH)))
        source = self.request(PATH)['sources'][1]
        spec = self.request('/v1/precedents')['BUY012']
        answers = {k: dict(document_id='D03', revision=1, sha256=source['sha256'], locator='p1',
                           quality='primary', recorded_by='Demo', verification='reviewed', type='text',
                           value='Fictional') for k in spec['inputs']}
        data = dict(code='BUY012', answers=answers)
        self.assertTrue(send('render', data)['body'])
        send('documents', dict(id='D04', kind='deed', text='Revised fictional deed.', supersedes='D03'))
        self.assertIsNone(send('render', data)['body'])
        self.assertTrue(self.request(PATH+'/audit')['valid'])

    @unittest.skipUnless(sys.platform.startswith('linux') and shutil.which('google-chrome'), 'Linux Chrome required')
    def test_browser_workspace(self):
        with ThreadingHTTPServer(('127.0.0.1', 0), Handler) as server:
            server.workspace = self.app
            server.timeout = 1
            thread = Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:
                run = subprocess.run(['google-chrome','--headless','--disable-gpu','--no-first-run',
                                      '--disable-background-networking','--user-data-dir='+str(self.home/'chrome'),
                                      '--virtual-time-budget=5000','--dump-dom',
                                      f'http://127.0.0.1:{server.server_port}/#{self.app.token}'],
                                     capture_output=True, timeout=45, text=True)
                self.assertEqual(run.returncode, 0, run.stderr[-800:])
                self.assertIn('No matters yet', run.stdout)
                self.assertIn('Create matter', run.stdout)
            finally:
                server.shutdown()
                thread.join(5)

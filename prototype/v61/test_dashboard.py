import base64, http.client, secrets, tempfile, threading, unittest
from pathlib import Path
from urllib.parse import urlencode
from api import make_server
from dashboard import make_dashboard, snapshot

class DashboardTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.path=Path(self.tmp.name)/'synthetic.db'
        self.token=secrets.token_urlsafe(32); self.password=secrets.token_urlsafe(32); self.csrf=secrets.token_urlsafe(32)
        self.api=make_server(self.path,self.token,secrets.token_urlsafe(32))
        self.dash=make_dashboard(self.path,self.api.server_address,self.token,self.password,self.csrf)
        self.threads=[threading.Thread(target=s.serve_forever,daemon=True) for s in (self.api,self.dash)]
        for t in self.threads:t.start()
    def tearDown(self):
        for s in (self.dash,self.api):s.shutdown();s.server_close()
        for t in self.threads:t.join()
        self.tmp.cleanup()
    def call(self,action=None,auth=True,csrf=None,origin=None):
        h={}; body=None
        if auth:h['Authorization']='Basic '+base64.b64encode(('admin:'+self.password).encode()).decode()
        if origin:h['Origin']=origin
        if action is not None:body=urlencode({'action':action,'csrf':self.csrf if csrf is None else csrf});h['Content-Type']='application/x-www-form-urlencoded'
        c=http.client.HTTPConnection(*self.dash.server_address,timeout=6)
        try:
            c.request('POST' if body else 'GET','/',body,h);r=c.getresponse();return r.status,r.read().decode()
        finally:c.close()
    def ok(self,action): self.assertEqual(self.call(action)[0],200)
    def test_auth_csrf(self):
        self.assertEqual(self.call(auth=False)[0],401)
        self.assertEqual(self.call('partner',csrf='wrong')[0],403)
        self.assertEqual(self.call('partner',origin='http://example.invalid')[0],403)
        self.assertEqual(snapshot(self.path)['partner'],[])
    def test_initial_dashboard(self):
        status,body=self.call();self.assertEqual(status,200);self.assertIn('EUR 0.00',body);self.assertNotIn(self.token,body);self.assertIn('Partner Onboarding',body)
    def test_full_workflow(self):
        self.ok('partner')
        for i in (2,3,4):
            for action in ('lead','reserve','accept'):self.ok(action+str(i))
        self.ok('lead5');self.assertEqual(self.call('reserve5')[0],409)
        self.ok('paid');self.ok('reserve5');self.ok('accept5');self.assertEqual(snapshot(self.path)['totals'],(0,0))
        self.ok('invoice');self.assertEqual(snapshot(self.path)['totals'],(5000,0));self.ok('settle')
        self.assertEqual(snapshot(self.path)['totals'],(5000,5000));self.assertIn('Ontvangen: EUR 50.00',self.call()[1]);self.assertEqual(self.call('settle')[0],409)
    def test_blocked_and_revocation(self):
        self.ok('partner');self.ok('lead6');self.assertEqual(self.call('reserve6')[0],409)
        self.ok('lead2');self.ok('reserve2');self.ok('revoke2');self.assertEqual(self.call('accept2')[0],409)
    def test_duplicate_and_unknown(self):
        self.ok('lead2');self.ok('lead2');self.assertEqual(len(snapshot(self.path)['lead']),1);self.assertEqual(self.call('unexpected')[0],400)

if __name__=='__main__':unittest.main()

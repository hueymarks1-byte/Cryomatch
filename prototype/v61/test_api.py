import http.client
import json
import secrets
import tempfile
import threading
import unittest
from pathlib import Path
from api import make_server

class ApiTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.admin=secrets.token_urlsafe(32); self.viewer=secrets.token_urlsafe(32)
        self.server=make_server(Path(self.tmp.name)/'synthetic.db',self.admin,self.viewer)
        self.thread=threading.Thread(target=self.server.serve_forever,daemon=True); self.thread.start()
    def tearDown(self):
        self.server.shutdown(); self.server.server_close(); self.thread.join(); self.tmp.cleanup()
    def call(self,path,data=None,token='admin',raw=None,headers=None,method=None):
        hdr=dict(headers or {})
        if token is not None: hdr['Authorization']='Bearer '+(self.admin if token=='admin' else self.viewer if token=='viewer' else token)
        body=raw if raw is not None else json.dumps(data) if data is not None else None
        if body is not None: hdr.setdefault('Content-Type','application/json')
        c=http.client.HTTPConnection(*self.server.server_address,timeout=5)
        try:
            c.request(method or ('POST' if body is not None else 'GET'),path,body,hdr)
            r=c.getresponse(); return r.status,json.loads(r.read()),r.getheader('Cache-Control')
        finally: c.close()
    def partner(self):
        self.assertEqual(self.call('/v1/partners',dict(id='SIM-1',service='industry',region='Limburg',capacity=5,fee_cents=5000))[0],200)
    def lead(self,i,permission=True):
        return self.call('/v1/leads',dict(id=f'SIM-{i}',service='industry',region='Limburg',qualified=True,permission=permission))
    def reserve(self,i):
        return self.call('/v1/reserve',dict(id=f'SIM-{i}',lead_id=f'SIM-{i}',partner_id='SIM-1',period='2027-01'))
    def decide(self,i):
        return self.call('/v1/decide',dict(allocation_id=f'SIM-{i}',accept=True))
    def test_auth(self):
        self.assertEqual(self.call('/v1/totals',token=None)[0],401)
        self.assertEqual(self.call('/v1/totals',token='wrong')[0],401)
    def test_viewer_read_only(self):
        self.assertEqual(self.call('/v1/totals',token='viewer')[0],200)
        self.assertEqual(self.call('/v1/leads',{},token='viewer')[0],403)
    def test_headers_origin(self):
        self.assertEqual(self.call('/v1/totals')[2],'no-store')
        self.assertEqual(self.call('/v1/totals',headers={'Origin':'https://example.invalid'})[0],403)
    def test_routes(self):
        self.assertEqual(self.call('/unknown')[0],404)
        self.assertEqual(self.call('/v1/leads',method='DELETE')[0],405)
    def test_bad_json(self):
        for raw in ('{','{"id":1,"id":2}','[]'):
            self.assertEqual(self.call('/v1/leads',raw=raw)[0],400)
    def test_size_and_type(self):
        self.assertEqual(self.call('/v1/leads',raw='x'*4097)[0],413)
        self.assertEqual(self.call('/v1/leads',raw='{}',headers={'Content-Type':'text/plain'})[0],415)
    def test_schema(self):
        base=dict(id='SIM-2',service='industry',region='Limburg',qualified=True,permission=True)
        for change in (dict(qualified=1),dict(id='real-name'),dict(email='not-used'),dict(region='other')):
            self.assertEqual(self.call('/v1/leads',{**base,**change})[0],400)
    def test_duplicate(self):
        self.assertTrue(self.lead(2)[1]['applied']); self.assertFalse(self.lead(2)[1]['applied'])
        self.assertEqual(self.lead(2,False)[0],409)
    def test_permission(self):
        self.partner(); self.lead(2,False); self.assertEqual(self.reserve(2)[0],409)
        self.lead(3); self.assertEqual(self.reserve(3)[0],200)
        self.assertEqual(self.call('/v1/revoke',{'lead_id':'SIM-3'})[0],200)
        self.assertEqual(self.decide(3)[0],409)
    def test_paid_flow(self):
        self.partner()
        for i in (2,3,4):
            self.lead(i); self.assertEqual(self.reserve(i)[0],200); self.assertEqual(self.decide(i)[0],200)
        self.lead(5); self.assertEqual(self.reserve(5)[0],409)
        self.assertEqual(self.call('/v1/activate-paid',dict(partner_id='SIM-1',agreement=False))[0],409)
        self.assertEqual(self.call('/v1/activate-paid',dict(partner_id='SIM-1',agreement=True))[0],200)
        self.assertEqual(self.reserve(5)[0],200); self.assertEqual(self.decide(5)[0],200)
        self.assertEqual(self.call('/v1/invoice',dict(allocation_id='SIM-2'))[0],409)
        self.assertEqual(self.call('/v1/invoice',dict(allocation_id='SIM-5'))[0],200)
        self.assertEqual(self.call('/v1/totals')[1]['received_cents'],0)
        self.assertEqual(self.call('/v1/settle',dict(reference='SIM-9',allocation_id='SIM-5',amount_cents=5000))[0],200)
        self.assertEqual(self.call('/v1/settle',dict(reference='SIM-9',allocation_id='SIM-5',amount_cents=5000))[0],409)
        self.assertEqual(self.call('/v1/totals')[1]['received_cents'],5000)
    def test_invalid_tokens(self):
        with self.assertRaises(ValueError): make_server('unused','short','short')
        with self.assertRaises(ValueError): make_server('unused',self.admin,self.admin)

if __name__=='__main__': unittest.main()

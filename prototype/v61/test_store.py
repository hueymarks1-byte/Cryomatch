import sqlite3
import tempfile
import threading
import unittest
from pathlib import Path
from store import Store

class StoreTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.path=Path(self.tmp.name)/'synthetic.db'
        self.s=Store(self.path)
        self.s.partner('P','industry','Limburg',5,5000)

    def tearDown(self):
        self.s.db.close(); self.tmp.cleanup()

    def lead(self,i,**kw):
        self.s.intake('L'+str(i),kw.get('service','industry'),kw.get('region','Limburg'),kw.get('q',True),kw.get('permission',True))

    def reserve(self,i,period='2027-01'):
        return self.s.reserve('A'+str(i),'L'+str(i),'P',period)

    def accept_three(self):
        for i in range(3):
            self.lead(i); self.reserve(i); self.s.decide('A'+str(i),True)

    def test_duplicate(self):
        self.lead(0)
        self.assertFalse(self.s.intake('L0','industry','Limburg',True,True))
        with self.assertRaises(ValueError): self.s.intake('L0','industry','other',True,True)
        self.reserve(0); self.assertFalse(self.reserve(0))
        with self.assertRaises(sqlite3.IntegrityError): self.s.reserve('other','L0','P','2027-01')

    def test_invalid_leads(self):
        for i,kw in enumerate([{'q':False},{'permission':False},{'service':'rental'},{'region':'other'}]):
            self.lead(i,**kw)
            with self.assertRaises(ValueError): self.reserve(i)

    def test_revocation(self):
        self.lead(0); self.reserve(0); self.s.revoke('L0')
        with self.assertRaises(ValueError): self.s.decide('A0',True)
        self.assertEqual(self.s.one('SELECT state FROM allocation WHERE id=?',('A0',)),('cancelled',))

    def test_pilot_quota_and_agreement(self):
        self.accept_three(); self.lead(3)
        with self.assertRaises(ValueError): self.reserve(3)
        with self.assertRaises(ValueError): self.s.activate_paid('P',False)
        with self.assertRaises(ValueError): self.s.invoice('A0')
        self.s.activate_paid('P',True); self.reserve(3); self.s.decide('A3',True)
        self.assertEqual(self.s.totals(),(0,0)); self.s.invoice('A3')
        self.assertEqual(self.s.totals(),(5000,0)); self.s.settle('PAY','A3',5000)
        self.assertEqual(self.s.totals(),(5000,5000))
        with self.assertRaises(sqlite3.IntegrityError): self.s.settle('PAY','A3',5000)
        with self.assertRaises(sqlite3.IntegrityError): self.s.invoice('A3')

    def test_rejection_releases_quota(self):
        for i in range(4): self.lead(i)
        for i in range(3): self.reserve(i)
        with self.assertRaises(ValueError): self.reserve(3)
        self.s.decide('A0',False); self.reserve(3)

    def test_capacity(self):
        self.accept_three(); self.s.activate_paid('P',True)
        for i in (3,4): self.lead(i); self.reserve(i)
        self.lead(5)
        with self.assertRaises(ValueError): self.reserve(5)
        self.reserve(5,'2027-02')

    def test_restart(self):
        self.lead(0); self.reserve(0)
        other=Store(self.path)
        try: self.assertEqual(other.one('SELECT state FROM allocation WHERE id=?',('A0',)),('reserved',))
        finally: other.db.close()

    def test_concurrent_quota(self):
        for i in range(4): self.lead(i)
        barrier=threading.Barrier(4); outcomes=[]; lock=threading.Lock()
        def worker(i):
            db=Store(self.path)
            try:
                barrier.wait(timeout=5)
                try: db.reserve('A'+str(i),'L'+str(i),'P','2027-01'); result='ok'
                except ValueError: result='blocked'
                with lock: outcomes.append(result)
            finally: db.db.close()
        threads=[threading.Thread(target=worker,args=(i,)) for i in range(4)]
        for t in threads: t.start()
        for t in threads: t.join(10)
        self.assertEqual(sorted(outcomes),['blocked','ok','ok','ok'])

if __name__=='__main__': unittest.main()

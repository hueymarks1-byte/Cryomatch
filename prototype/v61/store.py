"""Synthetic-only SQLite reference. Not a production API or PostgreSQL migration."""
import sqlite3
from contextlib import contextmanager

SCHEMA = """
CREATE TABLE IF NOT EXISTS partner(id TEXT PRIMARY KEY, service TEXT NOT NULL, region TEXT NOT NULL,
 capacity INTEGER NOT NULL CHECK(capacity>0), phase TEXT NOT NULL CHECK(phase IN ('pilot','paid','stopped')),
 fee INTEGER NOT NULL CHECK(fee>0));
CREATE TABLE IF NOT EXISTS lead(id TEXT PRIMARY KEY, service TEXT NOT NULL, region TEXT NOT NULL,
 qualified INTEGER NOT NULL CHECK(qualified IN (0,1)), permission INTEGER NOT NULL CHECK(permission IN (0,1)));
CREATE TABLE IF NOT EXISTS allocation(id TEXT PRIMARY KEY, lead_id TEXT NOT NULL REFERENCES lead(id),
 partner_id TEXT NOT NULL REFERENCES partner(id), period TEXT NOT NULL,
 state TEXT NOT NULL CHECK(state IN ('reserved','accepted','rejected','cancelled')),
 fee INTEGER NOT NULL CHECK(fee>=0));
CREATE UNIQUE INDEX IF NOT EXISTS one_active ON allocation(lead_id) WHERE state IN ('reserved','accepted');
CREATE TABLE IF NOT EXISTS invoice(allocation_id TEXT PRIMARY KEY REFERENCES allocation(id),
 amount INTEGER NOT NULL CHECK(amount>0));
CREATE TABLE IF NOT EXISTS payment(ref TEXT PRIMARY KEY, allocation_id TEXT UNIQUE NOT NULL REFERENCES invoice(allocation_id),
 amount INTEGER NOT NULL CHECK(amount>0));
"""

class Store:
    def __init__(self, path):
        self.db = sqlite3.connect(path, isolation_level=None, timeout=5)
        self.db.execute('PRAGMA foreign_keys=ON')
        self.db.executescript(SCHEMA)

    @contextmanager
    def tx(self):
        self.db.execute('BEGIN IMMEDIATE')
        try:
            yield
            self.db.commit()
        except BaseException:
            self.db.rollback()
            raise

    def one(self, sql, args=()):
        row = self.db.execute(sql, args).fetchone()
        if row is None:
            raise ValueError('not found')
        return row

    def partner(self, pid, service, region, cap, fee):
        with self.tx():
            self.db.execute("INSERT INTO partner VALUES(?,?,?,?,'pilot',?)", (pid,service,region,cap,fee))

    def intake(self, lid, service, region, qualified, permission):
        payload = (service, region, int(qualified), int(permission))
        with self.tx():
            old = self.db.execute('SELECT service,region,qualified,permission FROM lead WHERE id=?',(lid,)).fetchone()
            if old is not None:
                if old != payload:
                    raise ValueError('conflicting duplicate')
                return False
            self.db.execute('INSERT INTO lead VALUES(?,?,?,?,?)',(lid,*payload))
            return True

    def revoke(self, lid):
        with self.tx():
            self.one('SELECT id FROM lead WHERE id=?',(lid,))
            self.db.execute('UPDATE lead SET permission=0 WHERE id=?',(lid,))
            self.db.execute("UPDATE allocation SET state='cancelled' WHERE lead_id=? AND state='reserved'",(lid,))

    def reserve(self, aid, lid, pid, period):
        with self.tx():
            old = self.db.execute('SELECT lead_id,partner_id,period FROM allocation WHERE id=?',(aid,)).fetchone()
            if old is not None:
                if old != (lid,pid,period):
                    raise ValueError('conflicting reservation ID')
                return False
            service,region,q,permission = self.one('SELECT service,region,qualified,permission FROM lead WHERE id=?',(lid,))
            ps,pr,cap,phase,fee = self.one('SELECT service,region,capacity,phase,fee FROM partner WHERE id=?',(pid,))
            if not(q and permission) or (service,region)!=(ps,pr) or phase=='stopped':
                raise ValueError('not eligible')
            used, = self.one("SELECT count(*) FROM allocation WHERE partner_id=? AND period=? AND state IN ('reserved','accepted')",(pid,period))
            if used>=cap:
                raise ValueError('capacity')
            if phase=='pilot':
                free, = self.one("SELECT count(*) FROM allocation WHERE partner_id=? AND fee=0 AND state IN ('reserved','accepted')",(pid,))
                if free>=3:
                    raise ValueError('pilot quota')
                fee=0
            self.db.execute("INSERT INTO allocation VALUES(?,?,?,?,'reserved',?)",(aid,lid,pid,period,fee))
            return True

    def decide(self, aid, accept):
        with self.tx():
            lid,pid,state,fee = self.one('SELECT lead_id,partner_id,state,fee FROM allocation WHERE id=?',(aid,))
            if state!='reserved':
                raise ValueError('not reserved')
            q,permission = self.one('SELECT qualified,permission FROM lead WHERE id=?',(lid,))
            phase, = self.one('SELECT phase FROM partner WHERE id=?',(pid,))
            if accept and (not(q and permission) or phase=='stopped' or (fee>0 and phase!='paid')):
                raise ValueError('not eligible')
            self.db.execute('UPDATE allocation SET state=? WHERE id=?',('accepted' if accept else 'rejected',aid))

    def activate_paid(self, pid, explicit_agreement):
        with self.tx():
            phase, = self.one('SELECT phase FROM partner WHERE id=?',(pid,))
            count, = self.one("SELECT count(*) FROM allocation WHERE partner_id=? AND fee=0 AND state='accepted'",(pid,))
            if phase!='pilot' or count!=3 or explicit_agreement is not True:
                raise ValueError('paid agreement required after pilot')
            self.db.execute("UPDATE partner SET phase='paid' WHERE id=?",(pid,))

    def invoice(self, aid):
        with self.tx():
            state,fee = self.one('SELECT state,fee FROM allocation WHERE id=?',(aid,))
            if state!='accepted' or fee<=0:
                raise ValueError('not billable')
            self.db.execute('INSERT INTO invoice VALUES(?,?)',(aid,fee))

    def settle(self, ref, aid, amount):
        with self.tx():
            due, = self.one('SELECT amount FROM invoice WHERE allocation_id=?',(aid,))
            if amount!=due:
                raise ValueError('prototype requires full settlement')
            self.db.execute('INSERT INTO payment VALUES(?,?,?)',(ref,aid,amount))

    def totals(self):
        return tuple(self.one('SELECT coalesce(sum(amount),0) FROM '+table)[0] for table in ('invoice','payment'))

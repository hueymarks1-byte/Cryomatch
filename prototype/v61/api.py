"""Loopback-only synthetic HTTP API. Never deploy publicly or submit real data."""
import hmac
import json
import re
import sqlite3
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from store import Store

LIMIT = 4096

def ident(v):
    return type(v) is str and re.fullmatch(r'SIM-[0-9]{1,6}', v) is not None

def integer(v):
    return type(v) is int and 1 <= v <= 10000000

def capacity(v):
    return type(v) is int and 1 <= v <= 100

def boolean(v):
    return type(v) is bool

def service(v):
    return type(v) is str and v in ('industry','automotive','rental','equipment')

def region(v):
    return type(v) is str and v in ('Limburg','Noord-Brabant')

def period(v):
    return type(v) is str and re.fullmatch(r'20[0-9]{2}-(0[1-9]|1[0-2])',v) is not None

ROUTES = {
    '/v1/partners': ('partner', (ident,service,region,capacity,integer), ('id','service','region','capacity','fee_cents')),
    '/v1/leads': ('intake', (ident,service,region,boolean,boolean), ('id','service','region','qualified','permission')),
    '/v1/revoke': ('revoke', (ident,), ('lead_id',)),
    '/v1/reserve': ('reserve', (ident,ident,ident,period), ('id','lead_id','partner_id','period')),
    '/v1/decide': ('decide', (ident,boolean), ('allocation_id','accept')),
    '/v1/activate-paid': ('activate_paid', (ident,boolean), ('partner_id','agreement')),
    '/v1/invoice': ('invoice', (ident,), ('allocation_id',)),
    '/v1/settle': ('settle', (ident,ident,integer), ('reference','allocation_id','amount_cents')),
}

def unique_object(pairs):
    result = {}
    for key,value in pairs:
        if key in result: raise ValueError('duplicate key')
        result[key] = value
    return result

def make_server(path, admin_token, viewer_token):
    for token in (admin_token,viewer_token):
        if type(token) is not str or not re.fullmatch(r'[A-Za-z0-9_-]{32,128}', token):
            raise ValueError('distinct random test tokens required')
    if admin_token == viewer_token: raise ValueError('distinct tokens required')
    class Handler(BaseHTTPRequestHandler):
        def setup(self):
            super().setup()
            self.connection.settimeout(5)
        def log_message(self,*args): pass
        def reply(self,status,data):
            self.close_connection = True
            body = json.dumps(data,separators=(',',':')).encode()
            self.send_response(status)
            self.send_header('Content-Type','application/json')
            self.send_header('Content-Length',str(len(body)))
            self.send_header('Cache-Control','no-store')
            self.send_header('X-Content-Type-Options','nosniff')
            self.send_header('Connection','close')
            if status == 401: self.send_header('WWW-Authenticate','Bearer')
            self.end_headers()
            if self.command != 'HEAD': self.wfile.write(body)
        def role(self):
            headers = self.headers.get_all('Authorization',[])
            if len(headers)!=1: return None
            actual = headers[0].encode('utf-8')
            for name,token in (('admin',admin_token),('viewer',viewer_token)):
                if hmac.compare_digest(actual,('Bearer '+token).encode()): return name
            return None
        def gate(self,write=False):
            if self.headers.get('Origin') is not None:
                self.reply(403,{'error':'browser origin not supported'}); return False
            role = self.role()
            if role is None:
                self.reply(401,{'error':'unauthorized'}); return False
            if write and role != 'admin':
                self.reply(403,{'error':'forbidden'}); return False
            return True
        def do_GET(self):
            if not self.gate(): return
            if self.path != '/v1/totals': return self.reply(404,{'error':'not found'})
            try:
                s=Store(path)
                try: invoiced,received=s.totals()
                finally: s.db.close()
            except sqlite3.Error: return self.reply(503,{'error':'storage unavailable'})
            self.reply(200,{'mode':'synthetic','invoiced_cents':invoiced,'received_cents':received})
        def do_POST(self):
            if not self.gate(write=True): return
            if self.path not in ROUTES: return self.reply(404,{'error':'not found'})
            if self.headers.get('Transfer-Encoding') is not None: return self.reply(400,{'error':'unsupported framing'})
            if self.headers.get_all('Content-Type',[]) != ['application/json']: return self.reply(415,{'error':'JSON required'})
            lengths=self.headers.get_all('Content-Length',[])
            if len(lengths)!=1 or not re.fullmatch(r'[0-9]{1,10}',lengths[0]): return self.reply(400,{'error':'invalid length'})
            size=int(lengths[0])
            if size>LIMIT: return self.reply(413,{'error':'body too large'})
            method,validators,keys=ROUTES[self.path]
            try:
                raw=self.rfile.read(size)
                if len(raw)!=size: raise ValueError('short body')
                data=json.loads(raw.decode('utf-8'),object_pairs_hook=unique_object)
                if type(data) is not dict or set(data)!=set(keys): raise ValueError('fields')
                args=[data[k] for k in keys]
                if not all(check(v) for check,v in zip(validators,args)): raise ValueError('values')
            except (ValueError,UnicodeError,TimeoutError,RecursionError): return self.reply(400,{'error':'invalid request'})
            try:
                s=Store(path)
                try: result=getattr(s,method)(*args)
                finally: s.db.close()
            except (ValueError,sqlite3.IntegrityError): return self.reply(409,{'error':'business rule conflict'})
            except sqlite3.Error: return self.reply(503,{'error':'storage unavailable'})
            self.reply(200,{'mode':'synthetic','applied':result is not False})
        def do_OPTIONS(self): self.reply(405,{'error':'method not allowed'})
        do_HEAD=do_OPTIONS
        do_PUT=do_OPTIONS
        do_PATCH=do_OPTIONS
        do_DELETE=do_OPTIONS
    return ThreadingHTTPServer(('127.0.0.1',0),Handler)

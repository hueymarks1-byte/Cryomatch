"""Local synthetic V6.3 dashboard; never deploy or enter actual customer data."""
import base64, hmac, html, http.client, json, secrets, sqlite3, tempfile, threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs
from api import make_server
from store import Store

ACTIONS = {'partner':('/v1/partners',dict(id='SIM-1',service='industry',region='Limburg',capacity=8,fee_cents=5000)),
 'paid':('/v1/activate-paid',dict(partner_id='SIM-1',agreement=True))}
for i in range(2,7):
    n=f'SIM-{i}'
    ACTIONS.update({f'lead{i}':('/v1/leads',dict(id=n,service='industry',region='Limburg',qualified=True,permission=i!=6)),
      f'reserve{i}':('/v1/reserve',dict(id=n,lead_id=n,partner_id='SIM-1',period='2027-01')),
      f'accept{i}':('/v1/decide',dict(allocation_id=n,accept=True)),
      f'revoke{i}':('/v1/revoke',dict(lead_id=n))})
ACTIONS.update({'invoice':('/v1/invoice',dict(allocation_id='SIM-5')),
 'settle':('/v1/settle',dict(reference='SIM-9',allocation_id='SIM-5',amount_cents=5000))})

def snapshot(path):
    s=Store(path)
    try:
        s.db.execute('BEGIN')
        result={t:s.db.execute('SELECT * FROM '+t+' ORDER BY 1').fetchall() for t in ('partner','lead','allocation','invoice','payment')}
        result['totals']=s.totals()
        s.db.commit()
        return result
    finally: s.db.close()

def make_dashboard(path, api_address, token, password, csrf):
    expected=('Basic '+base64.b64encode(('admin:'+password).encode()).decode()).encode()
    def request(action):
        route,data=ACTIONS[action]
        conn=http.client.HTTPConnection(*api_address,timeout=5)
        try:
            conn.request('POST',route,json.dumps(data),{'Authorization':'Bearer '+token,'Content-Type':'application/json'})
            r=conn.getresponse(); status=r.status; r.read(); return status
        finally: conn.close()
    def table(headers,rows):
        return '<table><thead><tr>'+''.join('<th>'+html.escape(x)+'</th>' for x in headers)+'</tr></thead><tbody>'+''.join('<tr>'+''.join('<td>'+html.escape(str(x))+'</td>' for x in row)+'</tr>' for row in rows)+'</tbody></table>'
    def button(action,label):
        return '<form method="post" action="/"><input type="hidden" name="csrf" value="'+html.escape(csrf,quote=True)+'"><button name="action" value="'+action+'">'+label+'</button></form>'
    def page(message=''):
        x=snapshot(path); inv,paid=x['totals']
        return ('<!doctype html><html lang="nl"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>CryoMatch V6.3 local</title><style>body{font:16px system-ui;background:#f4f8fa;color:#122a3a;margin:24px auto;max-width:1000px;padding:0 12px}header{background:#081e2d;color:white;padding:22px;border-radius:12px}section{background:white;border:1px solid #d5e2e7;padding:15px;margin-top:16px;border-radius:12px;overflow:auto}form{display:inline-block;margin:4px}button{background:#007b8e;color:white;border:0;padding:10px;border-radius:6px;cursor:pointer}table{border-collapse:collapse;font-size:13px;width:100%}td,th{padding:7px;text-align:left;border-bottom:1px solid #d5e2e7}h2{font-size:20px}</style><header><h1>CRYOMATCH V6.3</h1><p>Lokale integratietest — alleen fictieve gegevens</p></header><p role="status">'+html.escape(message)+'</p><section><h2>Partner Onboarding</h2>'+button('partner','Registreer testpartner')+button('paid','Simuleer expliciet betaald akkoord')+table(['ID','Dienst','Regio','Capaciteit','Fase','Tarief (cent)'],x['partner'])+'</section><section><h2>Lead Engine</h2>'+''.join('<div>SIM-'+str(i)+(' — zonder toestemming' if i==6 else '')+': '+button('lead'+str(i),'Intake')+button('reserve'+str(i),'Reserveer')+button('accept'+str(i),'Accepteer')+button('revoke'+str(i),'Trek toestemming in')+'</div>' for i in range(2,7))+table(['ID','Dienst','Regio','Gekwalificeerd','Toestemming'],x['lead'])+table(['Allocatie','Lead','Partner','Periode','Status','Tarief (cent)'],x['allocation'])+'</section><section><h2>Financiën — fictief</h2><p>Gefactureerd: EUR '+format(inv/100,'.2f')+' | Ontvangen: EUR '+format(paid/100,'.2f')+'</p>'+button('invoice','Registreer factuur SIM-5')+button('settle','Registreer betaling SIM-5')+table(['Allocatie','Cent'],x['invoice'])+table(['Referentie','Allocatie','Cent'],x['payment'])+'</section><p>Geen berichten, echte facturen of betalingen. Ververs om dezelfde lokale database te lezen.</p></html>')
    class Handler(BaseHTTPRequestHandler):
        def setup(self):
            super().setup(); self.connection.settimeout(5)
        def log_message(self,*args): pass
        def reply(self,status,body):
            data=body.encode(); self.close_connection=True
            self.send_response(status); self.send_header('Content-Type','text/html; charset=utf-8'); self.send_header('Content-Length',str(len(data)))
            self.send_header('Cache-Control','no-store'); self.send_header('X-Content-Type-Options','nosniff'); self.send_header('Referrer-Policy','no-referrer'); self.send_header('X-Frame-Options','DENY')
            self.send_header('Content-Security-Policy',"default-src 'none'; style-src 'unsafe-inline'; form-action 'self'; frame-ancestors 'none'; base-uri 'none'")
            if status==401: self.send_header('WWW-Authenticate','Basic realm="Local synthetic dashboard"')
            self.end_headers(); self.wfile.write(data)
        def gate(self):
            host='127.0.0.1:'+str(self.server.server_port)
            if self.headers.get_all('Host')!=[host] or self.headers.get('Origin') not in (None,'http://'+host): self.reply(403,'Denied'); return False
            a=self.headers.get_all('Authorization',[])
            if len(a)!=1 or not hmac.compare_digest(a[0].encode(),expected): self.reply(401,'Unauthorized'); return False
            if self.path!='/': self.reply(404,'Not found'); return False
            return True
        def render(self,status=200,message=''):
            try: body=page(message)
            except sqlite3.Error: return self.reply(503,'Storage unavailable')
            self.reply(status,body)
        def do_GET(self):
            if self.gate(): self.render()
        def do_POST(self):
            if not self.gate(): return
            if self.headers.get('Transfer-Encoding') or self.headers.get_all('Content-Type')!=['application/x-www-form-urlencoded']: return self.reply(400,'Invalid form')
            try:
                lengths=self.headers.get_all('Content-Length',[])
                if len(lengths)!=1 or not lengths[0].isascii() or not lengths[0].isdigit() or len(lengths[0])>4: raise ValueError()
                n=int(lengths[0]);
                if not 0<n<=1024: raise ValueError()
                form=parse_qs(self.rfile.read(n).decode(),strict_parsing=True,max_num_fields=2)
                if set(form)!={'csrf','action'} or any(len(v)!=1 for v in form.values()): raise ValueError()
            except (ValueError,UnicodeError,TimeoutError): return self.reply(400,'Invalid form')
            if not hmac.compare_digest(form['csrf'][0].encode(),csrf.encode()): return self.reply(403,'Denied')
            action=form['action'][0]
            if action not in ACTIONS: return self.reply(400,'Unknown action')
            try: status=request(action)
            except (OSError,http.client.HTTPException): return self.reply(503,'API unavailable — result not confirmed')
            self.render(status,'Testactie bevestigd of reeds geregistreerd.' if status==200 else 'Testactie niet bevestigd (API-status '+str(status)+').')
    return ThreadingHTTPServer(('127.0.0.1',0),Handler)

if __name__=='__main__':
    with tempfile.TemporaryDirectory() as tmp:
        path=Path(tmp)/'synthetic.db'; token=secrets.token_urlsafe(32); password=secrets.token_urlsafe(32)
        api=make_server(path,token,secrets.token_urlsafe(32)); thread=threading.Thread(target=api.serve_forever,daemon=True); thread.start()
        dashboard=make_dashboard(path,api.server_address,token,password,secrets.token_urlsafe(32))
        print('Local only: http://127.0.0.1:'+str(dashboard.server_port),flush=True); print('Username: admin | one-time test password: '+password,flush=True)
        try: dashboard.serve_forever()
        except KeyboardInterrupt: pass
        finally: dashboard.server_close(); api.shutdown(); api.server_close(); thread.join()

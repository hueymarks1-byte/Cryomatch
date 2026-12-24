import base64, os, unittest, threading, urllib.request, urllib.error
from unittest.mock import patch
from http.server import ThreadingHTTPServer
import server

class ControlTests(unittest.TestCase):
    def test_auth_and_routes(self):
        secret="demo-test-password-only-123"
        with patch.dict(os.environ,{"CONTROL_PASSWORD":secret}):
            http=ThreadingHTTPServer(("127.0.0.1",0),server.Handler)
            thread=threading.Thread(target=http.serve_forever,daemon=True);thread.start()
            base="http://127.0.0.1:"+str(http.server_address[1])
            try:
                def get(path,header=None,method="GET"):
                    req=urllib.request.Request(base+path,headers={"Authorization":header} if header else {},method=method)
                    try:
                        with urllib.request.urlopen(req,timeout=4) as r:
                            return r.status,r.read(),r.headers
                    except urllib.error.HTTPError as e:
                        return e.code,e.read(),e.headers
                valid="Basic "+base64.b64encode(("admin:"+secret).encode()).decode()
                self.assertEqual(get("/healthz")[0],200)
                code,body,headers=get("/")
                self.assertEqual(code,401)
                self.assertIn("WWW-Authenticate",headers)
                self.assertNotIn(b"Voorbeeldfabriek",body)
                self.assertEqual(get("/","Basic Zm9v")[0],401)
                code,body,headers=get("/",valid)
                self.assertEqual(code,200)
                self.assertIn(b"Control Center",body)
                self.assertEqual(headers["Cache-Control"],"no-store")
                self.assertEqual(get("/dashboard.html")[0],401)
                self.assertEqual(get("/dashboard.html",valid)[0],404)
                self.assertEqual(get("/",valid,"POST")[0],405)
                self.assertEqual(get("/media/../dashboard.html")[0],404)
            finally:
                http.shutdown();http.server_close();thread.join()
    def test_fail_closed(self):
        with patch.dict(os.environ,{"CONTROL_PASSWORD":""}):
            self.assertFalse(server.authorized("Basic YWRtaW46"))

if __name__=="__main__":
    unittest.main()

"""Runs in a container next to Mote and the login server: a stand-in for Caddy with a certificate, and a browser that signs in through it.

    python browser.py serve | sign-in PASSWORD
"""

import http.client
import http.cookiejar
import http.server
import json
import ssl
import sys
import urllib.request

LOGIN, MOTE = "login.example.com", "mote.example.com"
PLACES = {LOGIN: ("login", 9091), MOTE: ("app", 8430)}


class Proxy(http.server.BaseHTTPRequestHandler):
    def do_GET(self) -> None:
        name = self.headers["Host"]
        body = self.rfile.read(int(self.headers.get("Content-Length") or 0))
        up = http.client.HTTPConnection(*PLACES[name], timeout=20)
        sent = {k: v for k, v in self.headers.items() if k.lower() != "connection"}
        up.request(self.command, self.path, body, {**sent, "X-Forwarded-Proto": "https", "X-Forwarded-Host": name, "X-Forwarded-For": "100.64.0.9"})
        answer = up.getresponse()
        content = answer.read()
        self.send_response(answer.status)
        for key, value in answer.getheaders():
            if key.lower() not in {"content-length", "transfer-encoding", "connection"}:
                self.send_header(key, value)
        self.send_header("Content-Length", str(len(content)))
        self.end_headers()
        self.wfile.write(content)

    do_POST = do_GET


def serve() -> None:
    server = http.server.ThreadingHTTPServer(("", 443), Proxy)
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    context.load_cert_chain("/tls/cert.pem", "/tls/key.pem")
    server.socket = context.wrap_socket(server.socket, server_side=True)
    server.serve_forever()


def sign_in(password: str) -> None:
    browser = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()), urllib.request.ProxyHandler({}))

    def post(url: str, value: object) -> object:
        return json.load(browser.open(urllib.request.Request(url, json.dumps(value).encode(), {"Content-Type": "application/json", "X-Mote": "1"})))

    login_page = browser.open(f"https://{MOTE}/login?next=/settings").url
    assert login_page.startswith(f"https://{LOGIN}/"), login_page
    post(f"https://{LOGIN}/api/firstfactor", {"username": "roben", "password": password, "keepMeLoggedIn": False})
    arrived = browser.open(f"https://{MOTE}/login?next=/settings").url
    assert arrived == f"https://{MOTE}/settings", arrived
    print("signed in as", json.load(browser.open(f"https://{MOTE}/api/settings"))["user"])
    post(f"https://{MOTE}/api/logout", {})
    try:
        browser.open(f"https://{MOTE}/api/settings")
    except urllib.error.HTTPError as error:
        print("signed out:", error.code)


if sys.argv[1] == "serve":
    serve()
else:
    sign_in(sys.argv[2])

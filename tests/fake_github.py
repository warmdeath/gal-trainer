"""A tiny stand-in for GitHub's gist API (GET/POST /gists, GET/PATCH /gists/<id>), with CORS like
api.github.com, used by the gist sync tests of the terminal and of the browser."""
import http.server
import json
import socket
import threading


class FakeGitHub:
    def __init__(self, token="tok-ok"):
        self.token, self.gists, self.calls = token, {}, []
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            self.port = s.getsockname()[1]
        self.url = f"http://127.0.0.1:{self.port}"
        fake = self

        class H(http.server.BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def _send(self, code, obj=None):
                body = json.dumps(obj if obj is not None else {}).encode()
                self.send_response(code)
                self.send_header("Content-Type", "application/json")
                self.send_header("Access-Control-Allow-Origin", "*")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def do_OPTIONS(self):
                self.send_response(204)
                self.send_header("Access-Control-Allow-Origin", "*")
                self.send_header("Access-Control-Allow-Methods", "GET, POST, PATCH")
                self.send_header("Access-Control-Allow-Headers", "Authorization, Accept, Content-Type, X-GitHub-Api-Version")
                self.end_headers()

            def _auth(self):
                fake.calls.append((self.command, self.path))
                if self.headers.get("Authorization") != f"Bearer {fake.token}":
                    self._send(401, {"message": "Bad credentials"})
                    return False
                return True

            def _body(self):
                n = int(self.headers.get("Content-Length") or 0)
                return json.loads(self.rfile.read(n) or b"{}")

            def _view(self, gid):
                g = fake.gists[gid]
                return {"id": gid, "description": g["description"], "public": g["public"],
                        "files": {k: {"filename": k, "content": v, "truncated": False} for k, v in g["files"].items()}}

            def do_GET(self):
                if not self._auth():
                    return
                path = self.path.split("?")[0]
                if path == "/gists":
                    return self._send(200, [self._view(g) for g in fake.gists])
                gid = path.rsplit("/", 1)[-1]
                if path.startswith("/gists/") and gid in fake.gists:
                    return self._send(200, self._view(gid))
                self._send(404, {"message": "Not Found"})

            def do_POST(self):
                if not self._auth():
                    return
                b = self._body()
                gid = f"g{len(fake.gists) + 1}"
                fake.gists[gid] = {"description": b.get("description", ""), "public": b.get("public", True),
                                   "files": {k: v["content"] for k, v in b["files"].items()}}
                self._send(201, self._view(gid))

            def do_PATCH(self):
                if not self._auth():
                    return
                gid = self.path.rsplit("/", 1)[-1]
                if gid not in fake.gists:
                    return self._send(404, {"message": "Not Found"})
                for k, v in self._body()["files"].items():
                    fake.gists[gid]["files"][k] = v["content"]
                self._send(200, self._view(gid))

        self.srv = http.server.ThreadingHTTPServer(("127.0.0.1", self.port), H)

    def __enter__(self):
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()
        return self

    def __exit__(self, *a):
        self.srv.shutdown()
        self.srv.server_close()

    def profile(self, name="gal-profile.json"):
        assert len(self.gists) == 1, self.gists.keys()
        g = next(iter(self.gists.values()))
        return json.loads(g["files"][name])

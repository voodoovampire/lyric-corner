"""Optional Spotify login (PKCE in the browser, no password or secret here), Premium check, save song."""
import base64, hashlib, json, secrets, time, urllib.error, urllib.parse, urllib.request, webbrowser
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

PORT = 8766
REDIRECT = f"http://127.0.0.1:{PORT}/callback"
DASHBOARD = "https://developer.spotify.com/dashboard"
SCOPES = "user-read-private user-read-playback-state user-read-currently-playing user-library-modify"
FILE = Path.home() / ".lyric-corner-spotify.json"


def load():
    try:
        return json.loads(FILE.read_text("utf-8"))
    except (OSError, ValueError):
        return None


def forget():
    FILE.unlink(missing_ok=True)


def request(method, url, data=None, headers=None):
    body = urllib.parse.urlencode(data).encode() if data is not None else (b"" if method != "GET" else None)
    with urllib.request.urlopen(urllib.request.Request(url, body, headers or {}, method=method), timeout=20) as r:
        text = r.read()
    try:
        return json.loads(text) if text else None
    except ValueError:
        return None


def tokens(client, data, old=None):
    t = request("POST", "https://accounts.spotify.com/api/token", {**data, "client_id": client})
    saved = dict(client=client, access=t["access_token"], refresh=t.get("refresh_token") or old,
                 expires=time.time() + t["expires_in"] - 60)
    FILE.write_text(json.dumps(saved), "utf-8")
    return saved


def login(client, wait=240):
    verifier, state, result = secrets.token_urlsafe(64), secrets.token_urlsafe(16), {}

    class Callback(BaseHTTPRequestHandler):
        def do_GET(self):
            url = urllib.parse.urlparse(self.path)
            q = dict(urllib.parse.parse_qsl(url.query))
            ok = url.path == "/callback" and q.get("state") == state
            if ok:
                result.update(q)
            self.send_response(200 if ok else 404)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.end_headers()
            self.wfile.write(b"<h2>Done. You can close this tab and go back to Lyric Corner.</h2>" if ok else b"")

        def log_message(self, *a):
            pass

    with HTTPServer(("127.0.0.1", PORT), Callback) as server:
        server.timeout = 1
        challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()
        webbrowser.open("https://accounts.spotify.com/authorize?" + urllib.parse.urlencode(dict(
            client_id=client, response_type="code", redirect_uri=REDIRECT, scope=SCOPES, state=state,
            code_challenge_method="S256", code_challenge=challenge)))
        end = time.time() + wait
        while not result and time.time() < end:
            server.handle_request()
    if "code" not in result:
        raise RuntimeError("Login was cancelled" if result else "Login timed out")
    tokens(client, dict(grant_type="authorization_code", code=result["code"],
                        redirect_uri=REDIRECT, code_verifier=verifier))


def api(method, path):
    a = load()
    if not a:
        raise RuntimeError("Not connected")
    if time.time() > a["expires"]:
        try:
            a = tokens(a["client"], dict(grant_type="refresh_token", refresh_token=a["refresh"]), a["refresh"])
        except urllib.error.HTTPError as e:
            if e.code in (400, 401):
                forget()
                raise RuntimeError("Login expired") from e
            raise
    return request(method, "https://api.spotify.com/v1" + path, headers={"Authorization": "Bearer " + a["access"]})


def status():
    """'premium', 'free' or 'connected' (Spotify no longer tells every app which plan it is)."""
    try:
        plan = (api("GET", "/me") or {}).get("product")
        if plan:
            return "premium" if plan == "premium" else "free"
        api("GET", "/me/player")
        return "connected"
    except urllib.error.HTTPError as e:
        if e.code == 403:
            return "free"  # Spotify blocks these apps unless the owner has Premium
        raise


def save_current():
    now = api("GET", "/me/player/currently-playing")
    if not now or not now.get("item"):
        raise RuntimeError("Nothing is playing")
    api("PUT", "/me/library?uris=" + urllib.parse.quote(now["item"]["uri"]))

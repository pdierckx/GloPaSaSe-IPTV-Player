"""Remote control for the player from an iPad or phone (Safari), while sharing is on.

RemoteServer serves one small web page on the home network: http://<PC>:<port>/<key>, with
play/pause, ±10 s, a progress bar, the PC's volume, and for live TV channel up/down, the
previous channel and the favourites. Its buttons act on the PC player, so pausing there also
pauses the shared stream (VLC for iOS's own pause only stops the iPad, while the PC plays on).

Tk is main-thread only, so the HTTP threads never touch the player: the player publishes a
snapshot of its state (`server.state`, a dict replaced as a whole) and reads the commands the
page sends from `server.commands` (a queue), both in its own `after` loop (ShareMixin).
The key is random, kept in app_settings.json so a bookmark on the iPad keeps working; requests
without it get 404.
"""
import json
import re
import queue
import secrets
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

from i18n import T

PORTS = range(8091, 8100)            # the stream relay uses 8080–8090
MAX_BODY = 1024

# What the page may send: action → the type of its value (None: no value)
ACTIONS = {"toggle": None, "seek": int, "seek_to": float, "volume": int,
           "zap": int, "back": None, "channel": str,
           "open": str,          # a search result, by the token /search gave it
           "resume": str}        # a Continue watching item, by its stream id ("movie/123")
SEARCH_PER_KIND = 12
RESUME_RE = re.compile(r"^(movie|series)/\d{1,12}$")


def new_key():
    return secrets.token_urlsafe(9)


def parse_command(body):
    """A command from the page ({"a": action, "v": value}) as (action, value), or None when it
    isn't one: unknown action, wrong or missing value, or values out of range."""
    try:
        data = json.loads(body)
    except (ValueError, TypeError):
        return None
    if not isinstance(data, dict) or data.get("a") not in ACTIONS:
        return None
    action, kind = data["a"], ACTIONS[data["a"]]
    if kind is None:
        return action, None
    value = data.get("v")
    if isinstance(value, bool) or not isinstance(value, (int, float) if kind is not str else str):
        return None
    value = kind(value)
    if action == "seek" and not -3600 <= value <= 3600:
        return None
    if action == "seek_to" and not 0 <= value <= 1:
        return None
    if action == "volume" and not 0 <= value <= 100:
        return None
    if action == "zap" and value not in (-1, 1):
        return None
    if action == "channel" and not 0 < len(value) <= 300:
        return None
    if action == "open" and not re.fullmatch(r"[A-Za-z0-9_-]{8,40}", value):
        return None
    if action == "resume" and not RESUME_RE.match(value):
        return None
    return action, value


def search_results(index, query, tokens, per_kind=SEARCH_PER_KIND, allowed=None):
    """Search results for the page: [{t, kind, name, sub}]. An entry's own key is the stream
    URL, which holds the provider login, so the page only gets a random token; `tokens`
    (token -> entry) is how the player finds the entry again."""
    found = index.search(query[:100], per_kind=per_kind, allowed=allowed)
    result = []
    for kind in ("Live", "Radio", "Movies", "Series"):
        for entry in found.get(kind, ([], 0))[0]:
            token = secrets.token_urlsafe(9)
            tokens[token] = entry
            sub = entry.get("group") or ""
            if kind == "Series" and entry.get("episodes"):
                sub = T("{count} episodes", count=entry["episodes"])
            result.append({"t": token, "kind": kind, "name": entry["name"], "sub": sub})
    try:
        while len(tokens) > 2000:            # oldest searches first
            tokens.pop(next(iter(tokens)), None)
    except RuntimeError:                     # another request changed it meanwhile
        pass
    return result


class RemoteServer:
    def __init__(self, port, key):
        self.port = port
        self.key = key
        self.state = {"kind": "none"}        # replaced by the player every 0.5 s
        self.commands = queue.Queue()
        self.tokens = {}                     # search result token -> global_search entry
        self.index = None                    # global_search.INDEX (set by the player)
        self.allowed = None                  # entry -> bool: hides locked categories (parental_lock)
        self.server = None

    def start(self):
        """Raises OSError when the port can't be opened."""
        remote = self

        class Handler(BaseHTTPRequestHandler):
            def _route(self):
                """The part after /<key>, or None for a wrong key."""
                path = self.path.split("?")[0]
                key, _, rest = path.lstrip("/").partition("/")
                if not secrets.compare_digest(key.encode(), remote.key.encode()):
                    return None
                return rest

            def _send(self, status, body, kind):
                data = body.encode("utf-8")
                self.send_response(status)
                self.send_header("Content-Type", kind)
                self.send_header("Content-Length", str(len(data)))
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                self.wfile.write(data)

            def do_GET(self):
                route = self._route()
                if route == "":
                    self._send(200, page_html(), "text/html; charset=utf-8")
                elif route == "state":
                    self._send(200, json.dumps(remote.state), "application/json")
                elif route == "search" and remote.index is not None:
                    query = parse_qs(urlsplit(self.path).query).get("q", [""])[0]
                    if remote.index.state != "ready":
                        remote.index.load_async()
                    results = search_results(remote.index, query, remote.tokens, allowed=remote.allowed) \
                        if query.strip() else []
                    self._send(200, json.dumps({"results": results, "ready": remote.index.state == "ready"}),
                               "application/json")
                else:
                    self.send_error(404)

            def do_POST(self):
                route = self._route()
                length = int(self.headers.get("Content-Length") or 0)
                if route != "cmd" or not 0 < length <= MAX_BODY:
                    self.send_error(404 if route != "cmd" else 400)
                    return
                command = parse_command(self.rfile.read(length))
                if command is None:
                    self.send_error(400)
                    return
                remote.commands.put(command)
                self._send(200, "{}", "application/json")

            def log_message(self, *args):    # keep the console quiet
                pass

        self.server = ThreadingHTTPServer(("", self.port), Handler)
        self.server.daemon_threads = True
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def stop(self):
        if self.server:
            self.server.shutdown()
            self.server.server_close()
            self.server = None

    @property
    def running(self):
        return self.server is not None


def start_server(key):
    """A started RemoteServer on the first free port of PORTS, or None."""
    for port in PORTS:
        server = RemoteServer(port, key)
        try:
            server.start()
            return server
        except OSError:
            continue
    return None


def page_html():
    words = {k: T(v) for k, v in {
        "title": "Remote control", "nothing": "Nothing playing", "paused": "Paused",
        "watch": "Watch on this device in VLC", "volume": "Sound on the PC",
        "mute": "Mute", "unmute": "Unmute", "favourites": "Favorites", "previous": "Previous channel",
        "offline": "No connection with the PC", "channel": "Channel",
        "search": "Search channels, movies and series…", "continue": "Continue watching",
        "Live": "LIVE", "Radio": "RADIO", "Movies": "MOVIES", "Series": "SERIES", "noresults": "Nothing found",
        "loading": "Loading…", "starting": "Starting on the PC…",
    }.items()}
    return PAGE.replace("__WORDS__", json.dumps(words)).replace("__TITLE__", words["title"])


PAGE = """<!DOCTYPE html>
<html><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, maximum-scale=1, user-scalable=no">
<meta name="apple-mobile-web-app-capable" content="yes">
<meta name="apple-mobile-web-app-title" content="GloPaSaSe">
<title>__TITLE__</title>
<style>
  :root { color-scheme: dark; --bg:#111418; --panel:#1d2229; --button:#2b323c; --accent:#1f8fbf; --muted:#8a96a3; }
  * { box-sizing: border-box; -webkit-tap-highlight-color: transparent; }
  body { margin:0; background:var(--bg); color:#eef2f5; font:17px -apple-system, system-ui, sans-serif;
         padding: max(14px, env(safe-area-inset-top)) 16px 24px; max-width:560px; margin:auto; user-select:none; }
  h1 { font-size:15px; color:var(--muted); font-weight:600; margin:0 0 10px; letter-spacing:.04em; text-transform:uppercase; }
  .card { background:var(--panel); border-radius:16px; padding:16px; margin-bottom:14px; }
  #name { font-size:21px; font-weight:700; line-height:1.25; word-break:break-word; }
  #sub { color:var(--muted); font-size:14px; margin-top:5px; min-height:18px; }
  .row { display:flex; gap:10px; align-items:center; }
  button { flex:1; border:0; border-radius:14px; background:var(--button); color:#eef2f5; font-size:22px;
           padding:16px 0; font-family:inherit; }
  button:active { filter:brightness(1.4); }
  button.main { background:var(--accent); font-size:30px; flex:1.4; }
  button.small { font-size:15px; padding:12px 0; }
  button:disabled { opacity:.35; }
  #bar { height:28px; position:relative; margin:14px 0 4px; touch-action:none; }
  #track { position:absolute; left:0; right:0; top:11px; height:6px; background:#39424d; border-radius:3px; }
  #fill { position:absolute; left:0; top:11px; height:6px; background:var(--accent); border-radius:3px; width:0; }
  #times { display:flex; justify-content:space-between; color:var(--muted); font-size:13px; }
  input[type=range] { flex:1; accent-color:var(--accent); height:30px; }
  #vol { width:3.2em; text-align:right; color:var(--muted); font-size:15px; }
  a.watch { display:block; text-align:center; background:var(--button); color:#eef2f5; text-decoration:none;
            border-radius:14px; padding:14px; font-size:16px; }
  #favs button { display:block; width:100%; text-align:left; font-size:16px; padding:13px 14px; margin-top:8px; }
  #favs button.on { background:var(--accent); }
  #offline { display:none; background:#7a2a2a; border-radius:12px; padding:10px 14px; margin-bottom:14px; font-size:15px; }
  .hidden { display:none !important; }
  #q { width:100%; border:0; border-radius:12px; background:var(--button); color:#eef2f5; font-size:17px;
       padding:13px 14px; font-family:inherit; -webkit-user-select:text; user-select:text; }
  .list button { display:block; width:100%; text-align:left; font-size:16px; padding:11px 14px; margin-top:8px; }
  .list button small { display:block; color:var(--muted); font-size:13px; margin-top:2px; }
  .list h2 { font-size:13px; color:var(--muted); margin:14px 0 0; letter-spacing:.04em; }
  #hint { color:var(--muted); font-size:14px; margin-top:10px; }
</style></head>
<body>
<h1 id="h"></h1>
<div id="offline"></div>
<div class="card">
  <div id="name"></div><div id="sub"></div>
  <div id="seekbox">
    <div id="bar"><div id="track"></div><div id="fill"></div></div>
    <div id="times"><span id="pos"></span><span id="len"></span></div>
  </div>
</div>
<div class="card">
  <div class="row">
    <button id="back10" onclick="send('seek',-10)">⏪</button>
    <button id="play" class="main" onclick="send('toggle')">⏯</button>
    <button id="fwd10" onclick="send('seek',10)">⏩</button>
  </div>
  <div class="row" id="zaprow" style="margin-top:10px">
    <button onclick="send('zap',-1)">▲</button>
    <button class="small" id="prev" onclick="send('back')"></button>
    <button onclick="send('zap',1)">▼</button>
  </div>
</div>
<div class="card">
  <div class="row"><span id="voltitle" style="font-size:15px;color:var(--muted)"></span></div>
  <div class="row">
    <button class="small" id="mute" style="flex:0 0 5.5em"></button>
    <input id="volume" type="range" min="0" max="100" step="5">
    <span id="vol"></span>
  </div>
</div>
<div class="card">
  <input id="q" type="search" autocomplete="off" autocorrect="off" spellcheck="false">
  <div id="hint" class="hidden"></div>
  <div id="results" class="list"></div>
</div>
<div class="card hidden" id="contcard"><h1 id="conttitle" style="margin:0"></h1><div id="cont" class="list"></div></div>
<a class="watch hidden" id="watch"></a>
<div class="card hidden" id="favcard" style="margin-top:14px"><h1 id="favtitle" style="margin:0"></h1><div id="favs"></div></div>
<script>
const W = __WORDS__;
const base = location.pathname.replace(/\\/$/, "");
const $ = id => document.getElementById(id);
$("h").textContent = W.title; $("prev").textContent = "↩ " + W.previous;
$("voltitle").textContent = W.volume; $("favtitle").textContent = W.favourites; $("watch").textContent = "▶ " + W.watch;
$("offline").textContent = W.offline;
$("q").placeholder = W.search; $("conttitle").textContent = W.continue;
let S = {}, dragging = false, volBusy = 0, beforeMute = 50, favKey = "", contKey = "", searchTimer = 0, searchNo = 0;
const ICON = {Live: "📡", Radio: "📻", Movies: "🎥", Series: "📺"};

function item(text, sub, onclick) {
  const b = document.createElement("button");
  b.textContent = text;
  if (sub) { const s = document.createElement("small"); s.textContent = sub; b.appendChild(s); }
  b.onclick = onclick;
  return b;
}
function started() {
  $("hint").textContent = W.starting; $("hint").classList.remove("hidden");
  setTimeout(() => $("hint").classList.add("hidden"), 4000);
  window.scrollTo({top: 0, behavior: "smooth"});
}
function search() {
  const q = $("q").value.trim(), no = ++searchNo;
  if (!q) { $("results").innerHTML = ""; $("hint").classList.add("hidden"); return; }
  fetch(base + "/search?q=" + encodeURIComponent(q), {cache: "no-store"}).then(r => r.json()).then(d => {
    if (no !== searchNo) return;
    $("results").innerHTML = "";
    $("hint").classList.toggle("hidden", d.results.length > 0);
    $("hint").textContent = d.ready ? W.noresults : W.loading;
    if (!d.ready) setTimeout(search, 1500);
    let kind = "";
    for (const r of d.results) {
      if (r.kind !== kind) {
        kind = r.kind; const h = document.createElement("h2");
        h.textContent = ICON[kind] + " " + W[kind]; $("results").appendChild(h);
      }
      $("results").appendChild(item(r.name, r.sub, () => { send("open", r.t); started(); }));
    }
  }).catch(() => {});
}
$("q").oninput = () => { clearTimeout(searchTimer); searchTimer = setTimeout(search, 300); };
$("q").onkeydown = e => { if (e.key === "Enter") { clearTimeout(searchTimer); search(); $("q").blur(); } };

function send(a, v) {
  fetch(base + "/cmd", {method: "POST", body: JSON.stringify(v === undefined ? {a} : {a, v})})
    .then(() => setTimeout(poll, 250)).catch(() => {});
}
function clock(ms) {
  const s = Math.max(0, Math.floor(ms / 1000)), h = Math.floor(s / 3600), m = Math.floor(s / 60) % 60;
  return (h ? h + ":" + String(m).padStart(2, "0") : m) + ":" + String(s % 60).padStart(2, "0");
}
function render() {
  const none = S.kind === "none";
  $("name").textContent = none ? W.nothing : S.title;
  $("sub").textContent = (S.paused ? "⏸ " + W.paused + (S.subtitle ? "  ·  " : "") : "") + (S.subtitle || "");
  $("play").textContent = S.playing ? "⏸" : "▶";
  $("play").disabled = none;
  const vod = S.kind === "vod" && S.length > 0;
  $("seekbox").classList.toggle("hidden", !vod);
  $("back10").disabled = $("fwd10").disabled = !vod;
  if (vod && !dragging) {
    $("fill").style.width = (100 * S.position / S.length) + "%";
    $("pos").textContent = clock(S.position); $("len").textContent = clock(S.length);
  }
  $("zaprow").classList.toggle("hidden", !S.zap);
  if (Date.now() > volBusy) { $("volume").value = S.volume; $("vol").textContent = S.volume + "%"; }
  if (S.volume > 0) beforeMute = S.volume;
  $("mute").textContent = S.volume > 0 ? "🔇 " + W.mute : "🔊 " + W.unmute;
  $("watch").classList.toggle("hidden", !S.watch);
  if (S.watch) $("watch").href = S.watch;
  const cont = S.continue || [], ck = JSON.stringify(cont);
  $("contcard").classList.toggle("hidden", !cont.length);
  if (ck !== contKey) {
    contKey = ck; $("cont").innerHTML = "";
    for (const c of cont) $("cont").appendChild(item(c.name, c.detail, () => { send("resume", c.key); started(); }));
  }
  const favs = S.favourites || [], key = JSON.stringify([favs, S.title]);
  $("favcard").classList.toggle("hidden", !favs.length);
  if (key !== favKey) {
    favKey = key; $("favs").innerHTML = "";
    for (const name of favs) {
      const b = document.createElement("button");
      b.textContent = name; b.className = name === S.title ? "on" : "";
      b.onclick = () => send("channel", name);
      $("favs").appendChild(b);
    }
  }
}
function poll() {
  fetch(base + "/state", {cache: "no-store"}).then(r => r.json())
    .then(s => { S = s; $("offline").style.display = "none"; render(); })
    .catch(() => { $("offline").style.display = "block"; });
}
$("volume").oninput = e => { volBusy = Date.now() + 1500; $("vol").textContent = e.target.value + "%"; };
$("volume").onchange = e => { volBusy = Date.now() + 1500; send("volume", +e.target.value); };
$("mute").onclick = () => send("volume", S.volume > 0 ? 0 : beforeMute);
function seekAt(x) {
  const r = $("track").getBoundingClientRect(), f = Math.min(1, Math.max(0, (x - r.left) / r.width));
  $("fill").style.width = (100 * f) + "%"; $("pos").textContent = clock(f * S.length);
  return f;
}
const bar = $("bar");
bar.addEventListener("pointerdown", e => { dragging = true; bar.setPointerCapture(e.pointerId); seekAt(e.clientX); });
bar.addEventListener("pointermove", e => { if (dragging) seekAt(e.clientX); });
bar.addEventListener("pointerup", e => { dragging = false; send("seek_to", seekAt(e.clientX)); });
bar.addEventListener("pointercancel", () => { dragging = false; });
poll(); setInterval(poll, 1000);
</script>
</body></html>
"""

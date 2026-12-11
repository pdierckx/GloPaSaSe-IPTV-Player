"""Share the video playing in the player with an iPad or other device on the home network.

libVLC duplicates the stream it plays: one copy goes to the player window, the other to a
small HTTP server inside VLC on this PC only (`sout_option`, 127.0.0.1:<source port>/feed).
That server exists only while one video plays: VLC rebuilds it on every channel change.
So the device does not connect to it but to `Relay`, which keeps one fixed address,
http://<this PC>:<port>/live, for as long as sharing is on: it pulls VLC's feed, reconnects
after each change, and passes the MPEG-TS packets on to every connected device. In the gap
while the next channel starts it sends null packets, so the device's player keeps the
connection and simply continues with the new channel. VLC for iOS (or any VLC) opens the
address. Only one provider connection is used, and the provider's login stays on this PC.
"""
import http.client
import queue
import socket
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import quote

PORTS = range(8080, 8091)       # first free one is used
PATH = "/live"
SOURCE_PATH = "/feed"
TS_PACKET = 188
NULL_PACKET = b"\x47\x1f\xff\x10" + b"\xff" * 184     # MPEG-TS filler (PID 0x1FFF)
KEEPALIVE_CHUNK = NULL_PACKET * 7
KEEPALIVE = 0.5                 # seconds without video before null packets are sent
CLIENT_BACKLOG = 64 * 1024 * 1024   # bytes queued for a device that stopped reading before it is dropped


def local_ip():
    """This PC's address on the local network (the one a device on the same Wi-Fi reaches).
    Connecting a UDP socket sends nothing; it only makes Windows pick the outgoing interface."""
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        try:
            s.connect(("10.254.254.254", 1))
            return s.getsockname()[0]
        except OSError:
            return "127.0.0.1"


def free_port():
    """First port in PORTS that nothing listens on, or None."""
    for port in PORTS:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            try:
                s.bind(("", port))
                return port
            except OSError:
                continue
    return None


def local_port():
    """A free port on 127.0.0.1 for VLC's feed to the relay."""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def sout_option(source_port):
    """Media option: show the video here and serve the same MPEG-TS stream to the relay
    (HTTP on 127.0.0.1 only: devices on the network reach it through Relay)."""
    return (f":sout=#duplicate{{dst=display,"
            f"dst=std{{access=http,mux=ts,dst=127.0.0.1:{source_port}{SOURCE_PATH}}}}}")


WRAP = 1 << 33                       # PTS/DTS/PCR base wrap (90 kHz ticks)
SWITCH_GAP = 9000                    # 100 ms between the last old and first new timestamp
HOLD_LIMIT = 2 * 1024 * 1024         # bytes held back while waiting for a new feed's first PCR


def _crc32_mpeg(data):
    crc = 0xFFFFFFFF
    for byte in data:
        crc ^= byte << 24
        for _ in range(8):
            crc = ((crc << 1) ^ 0x04C11DB7) if crc & 0x80000000 else crc << 1
            crc &= 0xFFFFFFFF
    return crc


def _read_ts(b, i):
    """33-bit PTS/DTS from the 5 bytes at b[i]."""
    return (((b[i] >> 1) & 7) << 30) | (b[i + 1] << 22) | ((b[i + 2] >> 1) << 15) | (b[i + 3] << 7) | (b[i + 4] >> 1)


def _write_ts(b, i, value):
    b[i] = (b[i] & 0xF0) | (((value >> 30) & 7) << 1) | 1
    b[i + 1] = (value >> 22) & 0xFF
    b[i + 2] = (((value >> 15) & 0x7F) << 1) | 1
    b[i + 3] = (value >> 7) & 0xFF
    b[i + 4] = ((value & 0x7F) << 1) | 1


class TsSplicer:
    """Joins the MPEG-TS feeds of successive channels into one stream a device can play
    without reconnecting. Every feed comes from a new VLC mux with the same PIDs but its own
    clock and the same PAT/PMT version, so a player would treat the next channel as the old
    one: its clock jumps (stalls, 'timestamp conversion failed') and its decoders keep the old
    settings. So, per feed:
    - all PCR/PTS/DTS values are shifted so the new feed's first PCR comes SWITCH_GAP after
      the latest timestamp sent so far: one continuous timeline;
    - the PAT and PMT get a new version number (CRC recalculated), which tells the player the
      programme changed, so it sets its decoders up again.
    Packets before the new feed's first PCR are held back (normally ~0.1 s) to know the shift."""

    def __init__(self):
        self.version = 0
        self.last_time = None            # latest PCR base / PTS / DTS sent (90 kHz)
        self.offset = None
        self.held = []
        self.held_bytes = 0
        self.pmt_pids = set()

    def new_feed(self):
        self.version = (self.version + 1) % 32
        self.offset = None
        self.held, self.held_bytes = [], 0
        self.pmt_pids = set()

    def process(self, chunk):
        """Whole TS packets of the current feed in, packets to send out (maybe none yet)."""
        data = bytearray(chunk)
        if self.offset is None:
            pcr = self._first_pcr(data)
            if pcr is None and self.held_bytes + len(data) < HOLD_LIMIT:
                self.held.append(data)
                self.held_bytes += len(data)
                return b""
            if pcr is None:              # no PCR at all: continue without shifting
                pcr = self.last_time if self.last_time is not None else 0
            target = pcr if self.last_time is None else (self.last_time + SWITCH_GAP) % WRAP
            self.offset = (target - pcr) % WRAP
            data = bytearray().join(self.held + [data])
            self.held, self.held_bytes = [], 0
        self._rewrite(data)
        return bytes(data)

    @staticmethod
    def _first_pcr(data):
        for i in range(0, len(data) - TS_PACKET + 1, TS_PACKET):
            if data[i + 3] & 0x20 and data[i + 4] >= 7 and data[i + 5] & 0x10:
                return ((data[i + 6] << 25) | (data[i + 7] << 17) | (data[i + 8] << 9)
                        | (data[i + 9] << 1) | (data[i + 10] >> 7))
        return None

    def _later(self, value):
        """Remember value if it is later than last_time (with wrap-around)."""
        if self.last_time is None or 0 < (value - self.last_time) % WRAP < WRAP // 2:
            self.last_time = value

    def _rewrite(self, data):
        offset = self.offset
        for i in range(0, len(data) - TS_PACKET + 1, TS_PACKET):
            if data[i] != 0x47:
                continue
            pid = ((data[i + 1] & 0x1F) << 8) | data[i + 2]
            payload = i + 4
            if data[i + 3] & 0x20:                       # adaptation field
                length = data[i + 4]
                if length >= 7 and data[i + 5] & 0x10:   # PCR: shift its 33-bit base
                    base = ((data[i + 6] << 25) | (data[i + 7] << 17) | (data[i + 8] << 9)
                            | (data[i + 9] << 1) | (data[i + 10] >> 7))
                    base = (base + offset) % WRAP
                    data[i + 6] = (base >> 25) & 0xFF
                    data[i + 7] = (base >> 17) & 0xFF
                    data[i + 8] = (base >> 9) & 0xFF
                    data[i + 9] = (base >> 1) & 0xFF
                    data[i + 10] = ((base & 1) << 7) | (data[i + 10] & 0x7F)
                    self._later(base)
                payload = i + 5 + length
            if not data[i + 1] & 0x40 or payload >= i + TS_PACKET:
                continue                                 # no payload unit starts here
            if pid == 0 or pid in self.pmt_pids:
                self._new_version(data, i, payload, pid)
            elif data[payload:payload + 3] == b"\x00\x00\x01" and payload + 14 <= i + TS_PACKET:
                stream_id = data[payload + 3]
                if stream_id in (0xBC, 0xBE, 0xBF, 0xF0, 0xF1, 0xF2, 0xF8, 0xFF):
                    continue                             # no PTS in these
                flags = data[payload + 7] >> 6
                if flags & 2:                            # PTS (and DTS when flags == 3)
                    for at in ((payload + 9, payload + 14) if flags == 3 else (payload + 9,)):
                        if at + 5 <= i + TS_PACKET:
                            value = (_read_ts(data, at) + offset) % WRAP
                            _write_ts(data, at, value)
                            self._later(value)

    def _new_version(self, data, i, payload, pid):
        """Give a PAT/PMT section (VLC's fit in one packet) this feed's version number."""
        start = payload + 1 + data[payload]              # after the pointer field
        if start + 8 > i + TS_PACKET:
            return
        length = ((data[start + 1] & 0x0F) << 8) | data[start + 2]
        end = start + 3 + length                         # CRC is the last 4 bytes
        if end > i + TS_PACKET or length < 9:
            return
        if pid == 0:                                     # PAT: learn the PMT PIDs
            for at in range(start + 8, end - 4, 4):
                if (data[at] << 8) | data[at + 1]:       # program 0 is the network PID
                    self.pmt_pids.add(((data[at + 2] & 0x1F) << 8) | data[at + 3])
        data[start + 5] = (data[start + 5] & 0xC1) | (self.version << 1)
        crc = _crc32_mpeg(data[start:end - 4])
        data[end - 4:end] = crc.to_bytes(4, "big")


class Relay:
    """Fixed HTTP address for devices that survives channel changes (see the module docstring)."""

    def __init__(self, port):
        self.port = port                     # on the network: http://<PC>:port/live
        self.source_port = local_port()      # VLC's feed: 127.0.0.1:source_port/feed
        self.clients = []                    # one queue per connected device
        self.lock = threading.Lock()
        self.running = False
        self.server = None
        self.splicer = TsSplicer()
        self.last_data = time.monotonic()   # when VLC's feed last delivered packets
        self.feed_errors = 0                 # failed attempts to reach the feed since then
        self.last_error = ""

    def feed_idle(self):
        """Seconds since VLC's feed last delivered video."""
        return time.monotonic() - self.last_data

    def expect_feed(self):
        """A new stream is being opened: give VLC time to set up its feed again."""
        self.last_data = time.monotonic()
        self.feed_errors = 0

    @property
    def client_count(self):
        with self.lock:
            return len(self.clients)

    def start(self):
        """Raises OSError when the port can't be opened."""
        relay = self

        class Handler(BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.0"    # no length: the stream lasts until either side stops

            def do_GET(self):
                if self.path.split("?")[0] != PATH:
                    self.send_error(404)
                    return
                self.send_response(200)
                self.send_header("Content-Type", "video/mp2t")
                self.send_header("Cache-Control", "no-cache")
                self.end_headers()
                relay._serve_client(self.wfile)

            def log_message(self, *args):    # keep the console quiet
                pass

        self.server = ThreadingHTTPServer(("", self.port), Handler)
        self.server.daemon_threads = True
        self.running = True
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        threading.Thread(target=self._pull, daemon=True).start()

    def stop(self):
        self.running = False
        if self.server:
            self.server.shutdown()
            self.server.server_close()
            self.server = None
        with self.lock:
            for q in self.clients:
                q.put(None)                  # ends each device's response
            self.clients = []

    # ---------- devices ----------
    def _serve_client(self, out):
        q = queue.Queue()
        q.backlog = 0                        # bytes waiting
        with self.lock:
            self.clients.append(q)
        try:
            while self.running:
                try:
                    chunk = q.get(timeout=KEEPALIVE)
                except queue.Empty:
                    chunk = KEEPALIVE_CHUNK  # nothing from VLC (channel change, pause): keep alive
                else:
                    if chunk is None:
                        break
                    with self.lock:
                        q.backlog -= len(chunk)
                out.write(chunk)
                out.flush()
        except OSError:                      # the device closed the stream
            pass
        finally:
            with self.lock:
                if q in self.clients:
                    self.clients.remove(q)

    def _broadcast(self, chunk):
        with self.lock:
            for q in list(self.clients):
                if q.backlog > CLIENT_BACKLOG:   # a device that stopped reading: let it go
                    self.clients.remove(q)
                    q.put(None)
                    continue
                q.backlog += len(chunk)
                q.put(chunk)

    # ---------- VLC's feed ----------
    def _pull(self):
        """Read VLC's feed, reconnecting whenever it ends (a new channel opens a new one);
        only whole 188-byte TS packets are passed on, so a cut never splits one."""
        while self.running:
            conn = None
            try:
                conn = http.client.HTTPConnection("127.0.0.1", self.source_port, timeout=5)
                conn.request("GET", SOURCE_PATH)
                response = conn.getresponse()
                if response.status != 200:
                    raise OSError(response.status)
                rest = b""
                synced = False
                while self.running:
                    data = response.read1(65536)
                    if not data:
                        break                # VLC closed it: the channel changed or playback stopped
                    data = rest + data
                    if not synced:           # start at a packet: sync byte twice, 188 bytes apart
                        start = next((i for i in range(min(len(data) - TS_PACKET, TS_PACKET))
                                      if data[i] == 0x47 and data[i + TS_PACKET] == 0x47), None)
                        if start is None:
                            rest = data[-4 * TS_PACKET:]
                            continue
                        data, synced = data[start:], True
                        self.splicer.new_feed()
                    cut = len(data) - len(data) % TS_PACKET
                    rest = data[cut:]
                    if cut:
                        chunk = self.splicer.process(data[:cut])
                        self.last_data = time.monotonic()
                        self.feed_errors = 0
                        if chunk:
                            self._broadcast(chunk)
            except (OSError, http.client.HTTPException) as e:
                self.feed_errors += 1        # nothing playing yet, or VLC is switching
                self.last_error = repr(e)
            finally:
                if conn:
                    conn.close()
            if self.running:
                time.sleep(0.2)


def stream_url(port):
    return f"http://{local_ip()}:{port}{PATH}"


def vlc_link(url):
    """Link that opens `url` directly in VLC for iOS (e.g. from a scanned QR code)."""
    return "vlc-x-callback://x-callback-url/stream?url=" + quote(url, safe="")


def qr_image(text, size=220):
    """PIL image of a QR code for `text`, or None when the qrcode package is not installed."""
    try:
        import qrcode
    except ImportError:
        return None
    image = qrcode.make(text, border=2).convert("RGB")
    return image.resize((size, size))

"""Share the video playing in the player with an iPad or other device on the home network.

libVLC duplicates the stream it plays: one copy goes to the player window, the other to a
small HTTP server inside VLC (`sout_option`). VLC for iOS (or any VLC) opens
http://<this PC>:<port>/live. Only one provider connection is used, and the provider's
login stays on this PC. The server exists only while a video plays with sharing on, so
the device has to reopen the stream after a channel change.
"""
import socket
from urllib.parse import quote

PORTS = range(8080, 8091)       # first free one is used
PATH = "/live"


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


def sout_option(port):
    """Media option: show the video here and serve the same MPEG-TS stream over HTTP."""
    return f":sout=#duplicate{{dst=display,dst=std{{access=http,mux=ts,dst=:{port}{PATH}}}}}"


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

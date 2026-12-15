"""Pairing: the phone proves it's allowed in by knowing a secret token."""

import secrets
import socket
import subprocess

import qrcode
from qrcode.image.svg import SvgPathImage

from config import DATA

TOKEN_FILE = DATA / "token"


def get_token() -> str:
    """Return the saved token, creating it the first time."""
    if not TOKEN_FILE.exists():
        DATA.mkdir(parents=True, exist_ok=True)
        TOKEN_FILE.touch(mode=0o600)  # only your Mac user can read it
        TOKEN_FILE.write_text(secrets.token_urlsafe(32))
    return TOKEN_FILE.read_text()


def reset_token() -> None:
    """Forget the token, so every paired phone has to scan again."""
    TOKEN_FILE.unlink(missing_ok=True)


def is_valid(token: object, expected: str) -> bool:
    # compare_digest takes the same time wherever the first difference is,
    # so response times don't leak how much of a guess was right.
    return isinstance(token, str) and secrets.compare_digest(
        token.encode(), expected.encode()
    )


def local_ip() -> str:
    """Find this Mac's Wi-Fi address. Connecting a UDP socket sends no data."""
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        try:
            s.connect(("192.0.2.1", 80))  # an address reserved for documentation
            return s.getsockname()[0]
        except OSError:
            return "127.0.0.1"


def local_name() -> str:
    """This Mac's network name. It stays the same when the Wi-Fi address changes."""
    result = subprocess.run(["scutil", "--get", "LocalHostName"], capture_output=True, text=True)
    return f"{result.stdout.strip()}.local"


def pairing_url(port: int, by_name: bool = False) -> str:
    # Browsers never send the part after "#" to a server, so the token
    # stays out of request logs.
    host = local_name() if by_name else local_ip()
    return f"http://{host}:{port}/#token={get_token()}"


def qr_svg(port: int, by_name: bool = False) -> str:
    """The same code as an image, for the settings page."""
    image = qrcode.make(pairing_url(port, by_name), image_factory=SvgPathImage, border=2)
    return image.to_string(encoding="unicode")


def print_qr(port: int, by_name: bool = False) -> None:
    url = pairing_url(port, by_name)
    code = qrcode.QRCode(border=2)
    code.add_data(url)
    code.print_ascii(invert=True)
    print("Scan this with your phone, on the same Wi-Fi as this Mac.")
    print(f"Or open: {url}\nKeep it private: anyone with it can use your remote.\n")

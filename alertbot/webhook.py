"""TradingView (or any service) → Telegram. Receives webhook POSTs and forwards them as messages.

TradingView alert setup: Webhook URL = http://YOUR_SERVER/tv/YOUR_SECRET
Message can be plain text, or JSON like {"ticker":"{{ticker}}","price":"{{close}}","action":"buy","message":"..."}
Note: TradingView only sends webhooks to ports 80 and 443, and webhooks need a paid TradingView plan.
"""
import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

MAX_BODY = 64 * 1024


def format_alert(body: str) -> str:
    body = body.strip()
    try:
        data = json.loads(body)
    except ValueError:
        return "📈 Alert\n" + body[:3500]
    if not isinstance(data, dict):
        return "📈 Alert\n" + body[:3500]
    ticker = data.get("ticker") or data.get("symbol")
    price = data.get("price") or data.get("close")
    action = data.get("action") or data.get("side")
    msg = data.get("message") or data.get("text")
    icon = {"buy": "🟢", "long": "🟢", "sell": "🔴", "short": "🔴"}.get(str(action).lower(), "📈")
    lines = [f"{icon} Alert" + (f": {ticker}" if ticker else "")]
    if action:
        lines.append(f"Action: {action}")
    if price is not None:
        lines.append(f"Price: {price}")
    if msg:
        lines.append(str(msg))
    if len(lines) == 1:
        lines.append(json.dumps(data)[:3500])
    return "\n".join(lines)


def make_handler(secret: str, deliver):
    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            if self.path.rstrip("/") != f"/tv/{secret}":
                self.send_response(404)
                self.end_headers()
                return
            length = min(int(self.headers.get("Content-Length") or 0), MAX_BODY)
            body = self.rfile.read(length).decode("utf-8", "replace")
            deliver(format_alert(body))
            self.send_response(200)
            self.end_headers()
            self.wfile.write(b"ok")

        def do_GET(self):  # health check: GET / → 200
            self.send_response(200 if self.path == "/" else 404)
            self.end_headers()

        def log_message(self, *args):
            pass

    return Handler


def start(port: int, secret: str, deliver) -> ThreadingHTTPServer:
    if not secret:
        raise SystemExit("Set WEBHOOK_SECRET in .env (a long random string) before enabling the webhook.")
    server = ThreadingHTTPServer(("0.0.0.0", port), make_handler(secret, deliver))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server

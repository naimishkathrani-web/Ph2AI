"""Standalone Siebel CRM Chat Web Server for Ph2AI.

Exposes:
- Web Chat UI: http://127.0.0.1:8088/chat
- Chat API:    http://127.0.0.1:8088/api/chat  (mode=demo|lab)

Production split-host setup:
- Prefer the main Ph2AI service routes: https://ph2ai.shreejientserv.in/siebel/api/chat
- Training HTML (siebel_ai_chat.html) should set window.SIEBEL_CHAT_API to that URL
  when the portal is not co-located with this :8088 process.
"""
import sys
import os
import json
from http.server import HTTPServer, BaseHTTPRequestHandler
from pathlib import Path

# Add src to path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "src")))

# Ensure Vertex project for Lab Gemini when service env is sparse
os.environ.setdefault("GOOGLE_CLOUD_PROJECT", "motabhai-514305")
os.environ.setdefault("GOOGLE_CLOUD_LOCATION", "us")

from motabhai.siebel_chat import process_chat_message, HTML_PAGE
from motabhai.siebel_lab_agent import process_lab_message
from motabhai.siebel_session import build_welcome_greeting
from urllib.parse import urlparse, parse_qs

PORT = int(os.getenv("PORT", "8088"))
HOST = "0.0.0.0"

# Prefer redesigned portal HTML when present next to training docs
_PORTAL_CHAT = Path(r"C:\Dev\SiebelTraining\docs\siebel_ai_chat.html")
_SITES_CHAT = Path(r"C:\sites\SiebelTraining\docs\siebel_ai_chat.html")
_ROOT_CHAT = Path(r"C:\Siebel\applicationcontainer_external\webapps\ROOT\siebel_ai_chat.html")


def _load_chat_html() -> bytes:
    for path in (_PORTAL_CHAT, _SITES_CHAT, _ROOT_CHAT):
        try:
            if path.is_file():
                return path.read_text(encoding="utf-8").encode("utf-8")
        except Exception:
            continue
    return HTML_PAGE.encode("utf-8")


class SiebelChatHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        parsed = urlparse(self.path)
        path = parsed.path
        if path in ("/", "/chat", "/siebel/chat"):
            body = _load_chat_html()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)
        elif path in ("/api/greeting", "/siebel/api/greeting"):
            qs = parse_qs(parsed.query or "")
            user = (qs.get("user") or qs.get("current_user") or ["TRAINEE10"])[0]
            mode = (qs.get("mode") or ["demo"])[0]
            result = build_welcome_greeting(user, mode=mode)
            resp_bytes = json.dumps(result).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Access-Control-Allow-Origin", "*")
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(resp_bytes)
        elif path == "/health":
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(
                b'{"status":"ok","service":"ph2ai-siebel-chat","modes":["demo","lab"]}'
            )
        else:
            self.send_response(404)
            self.end_headers()

    def do_POST(self):
        if self.path in ("/api/chat", "/siebel/api/chat"):
            length = int(self.headers.get("Content-Length", 0))
            body_bytes = self.rfile.read(length) if length > 0 else b"{}"
            try:
                payload = json.loads(body_bytes.decode("utf-8"))
            except Exception:
                payload = {}

            msg = payload.get("message", "")
            user = (
                payload.get("current_user")
                or payload.get("username")
                or payload.get("user")
                or "TRAINEE10"
            )
            phone = payload.get("customer_phone", "+919876543210")
            mode = (payload.get("mode") or "demo").lower().strip()
            history = payload.get("history") or []

            if mode == "lab":
                result = process_lab_message(msg, current_user=user, history=history)
            else:
                result = process_chat_message(msg, current_user=user, customer_phone=phone)
                result.setdefault("mode", "demo")

            resp_bytes = json.dumps(result).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Access-Control-Allow-Origin", "*")
            self.end_headers()
            self.wfile.write(resp_bytes)
        else:
            self.send_response(404)
            self.end_headers()

    def do_OPTIONS(self):
        self.send_response(200)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.end_headers()

    def log_message(self, fmt, *args):
        sys.stderr.write("%s - %s\n" % (self.address_string(), fmt % args))


def main():
    server = HTTPServer((HOST, PORT), SiebelChatHandler)
    print("=" * 70)
    print("  Ph2AI & Siebel CRM Interactive Chat Server")
    print(f"  Local URL:  http://127.0.0.1:{PORT}/chat")
    print(f"  Modes:      demo (Options 3-5) | lab (TRAINEE00-09 + curriculum)")
    print("=" * 70)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down server...")
        server.server_close()


if __name__ == "__main__":
    main()

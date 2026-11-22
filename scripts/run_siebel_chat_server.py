"""Standalone Siebel CRM Chat Web Server for Ph2AI.

Runs using Python's built-in http.server (no pip dependencies required).
Exposes:
- Web Chat UI: http://127.0.0.1:8088/chat
- Chat API:    http://127.0.0.1:8088/api/chat
"""
import sys
import os
import json
from http.server import HTTPServer, BaseHTTPRequestHandler

# Add src to path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "src")))

from motabhai.siebel_chat import process_chat_message, HTML_PAGE

PORT = int(os.getenv("PORT", "8088"))
HOST = "0.0.0.0"

class SiebelChatHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path in ("/", "/chat", "/siebel/chat"):
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.end_headers()
            self.wfile.write(HTML_PAGE.encode("utf-8"))
        elif self.path == "/health":
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(b'{"status":"ok","service":"ph2ai-siebel-chat"}')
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
            user = payload.get("current_user", "TRAINEE01")
            phone = payload.get("customer_phone", "+919876543210")

            result = process_chat_message(msg, current_user=user, customer_phone=phone)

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

def main():
    server = HTTPServer((HOST, PORT), SiebelChatHandler)
    print("=" * 70)
    print(f"  Ph2AI & Siebel CRM Interactive Chat Server Running")
    print(f"  Local URL:  http://127.0.0.1:{PORT}/chat")
    print(f"  Network:    http://{HOST}:{PORT}/chat")
    print("=" * 70)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down server...")
        server.server_close()

if __name__ == "__main__":
    main()

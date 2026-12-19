"""Disposable local OpenAI-compatible mock Groq server for isolated E2E testing.

Safety guarantees:
- Binds strictly to loopback (127.0.0.1) only; refuses non-loopback hosts.
- Returns deterministic, schema-valid OpenAI chat-completion payloads for PeriodBio's
  BioPulseService (POST /v1/chat/completions) without ever contacting api.groq.com.
- Exposes GET /health and GET /stats so pre-flight verification can prove that
  backend :8001 is genuinely routed to this local mock server before Selenium starts.
"""

from __future__ import annotations

import argparse
import json
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any


class _MockGroqState:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self.requests_served = 0
        self.last_model = ""

    def record(self, model: str) -> int:
        with self._lock:
            self.requests_served += 1
            self.last_model = model
            return self.requests_served

    def snapshot(self) -> dict[str, Any]:
        with self._lock:
            return {
                "requests_served": self.requests_served,
                "last_model": self.last_model,
            }


def _build_reply(messages: list[dict[str, Any]]) -> str:
    last_user = ""
    for msg in reversed(messages):
        if msg.get("role") == "user":
            last_user = str(msg.get("content") or "").strip()
            break
    snippet = last_user[:80] if last_user else "your cycle wellness question"
    return (
        f"Here is supportive, cycle-aware wellness guidance for {snippet}:\n\n"
        "- **Nourishing Indian options:** Warm moong dal khichdi, ragi malt, poha with peanuts, "
        "and iron-rich palak with a squeeze of lemon support steady energy.\n"
        "- **Gentle rhythm:** Prioritise hydration, balanced complex carbohydrates, magnesium-rich "
        "seeds (pumpkin or sesame), and restful sleep across cycle shifts.\n"
        "- **Reminder:** This is educational general wellness information and not medical advice."
    )


def build_handler(state: _MockGroqState):
    class MockGroqHandler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
            return

        def _send_json(self, code: int, payload: dict[str, Any]) -> None:
            body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self) -> None:  # noqa: N802
            if self.path == "/health":
                snap = state.snapshot()
                self._send_json(
                    200,
                    {
                        "status": "ok",
                        "service": "PeriodBio Local Mock Groq",
                        "mock_ai": True,
                        "provider": "local_mock_groq",
                        "requests_served": snap["requests_served"],
                    },
                )
                return
            if self.path == "/stats":
                snap = state.snapshot()
                self._send_json(
                    200,
                    {
                        "mock_ai": True,
                        "provider": "local_mock_groq",
                        "requests_served": snap["requests_served"],
                        "last_model": snap["last_model"],
                    },
                )
                return
            self._send_json(404, {"detail": "Not found"})

        def do_POST(self) -> None:  # noqa: N802
            if self.path.rstrip("/") != "/v1/chat/completions":
                self._send_json(404, {"detail": "Not found"})
                return

            length = int(self.headers.get("Content-Length") or "0")
            raw = self.rfile.read(length) if length > 0 else b"{}"
            try:
                req = json.loads(raw.decode("utf-8"))
            except Exception:
                self._send_json(400, {"error": {"message": "Invalid JSON body"}})
                return

            model = str(req.get("model") or "openai/gpt-oss-120b")
            messages = req.get("messages") if isinstance(req.get("messages"), list) else []
            count = state.record(model)
            reply = _build_reply(messages)
            self._send_json(
                200,
                {
                    "id": f"mock-chatcmpl-{count}",
                    "object": "chat.completion",
                    "created": int(time.time()),
                    "model": model,
                    "choices": [
                        {
                            "index": 0,
                            "finish_reason": "stop",
                            "message": {
                                "role": "assistant",
                                "content": reply,
                            },
                        }
                    ],
                    "usage": {
                        "prompt_tokens": 64,
                        "completion_tokens": 96,
                        "total_tokens": 160,
                    },
                },
            )

    return MockGroqHandler


def create_server(host: str = "127.0.0.1", port: int = 8002) -> tuple[ThreadingHTTPServer, _MockGroqState]:
    if host not in {"127.0.0.1", "localhost"}:
        raise ValueError(f"Mock Groq server must bind strictly to loopback, refusing host={host!r}")
    state = _MockGroqState()
    server = ThreadingHTTPServer((host, port), build_handler(state))
    return server, state


def main() -> int:
    parser = argparse.ArgumentParser(description="Run isolated local mock Groq OpenAI-compatible server.")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8002)
    args = parser.parse_args()

    server, _ = create_server(host=args.host, port=args.port)
    print(f"PeriodBio Local Mock Groq listening on http://{args.host}:{args.port}", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

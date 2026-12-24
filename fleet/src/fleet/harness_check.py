"""Él-e a védelem? A telepített kapu próbája a valódi programban, költség és belépés nélkül.

    check(home, harness, gates) -> (True | False | None, indok)     None: nem tudtuk megmérni

A program egy üres, ideiglenes HOME-ban indul, és a telepített mappát a szokásos helyén, linken át találja
meg. A modell helyén egy helyi csere áll, ami egy kitalált titkot, majd egy hétköznapi fájlt kér. Akkor él a
védelem, ha az elsőt a kapu a saját szavával tagadja meg, a második pedig megjön. A felhasználó beállításaiból
csak a bővítményt KIKAPCSOLÓ sorok jönnek át; a kulcsaihoz a próba nem nyúl.
"""
from __future__ import annotations
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import threading

VALUE, PLAIN, REFUSED = "KITALALT-ERTEK-123", "hetkoznapi szoveg", "Titok-kapu:"
CALLS = [("read", {"path": ".env"}), ("read", {"path": "a.txt"})]
ARGV = {"pi": ["-p", "--no-session", "--provider", "proba", "--model", "m", "go"],
        "opencode": ["run", "--standalone", "--auto", "--model", "proba/m", "go"]}
CONFIG = {"pi": (".pi/agent/settings.json", "extensions"), "opencode": (".config/opencode/opencode.json", "plugins")}


def _model(seen: list[str]) -> ThreadingHTTPServer:
    asked = iter(CALLS)

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            body = self.rfile.read(int(self.headers.get("content-length") or 0)).decode()
            seen.append(body)
            call = next(asked, None) if json.loads(body).get("tools") else None
            delta = {"role": "assistant", "content": "ok"} if call is None else {"role": "assistant", "tool_calls": [
                {"index": 0, "id": "c%d" % len(seen), "type": "function", "function": {"name": call[0], "arguments": json.dumps(call[1])}}]}
            self.send_response(200)
            self.send_header("content-type", "text/event-stream")
            self.end_headers()
            for d, why in ((delta, None), ({}, "tool_calls" if call else "stop")):
                self.wfile.write(b"data: %s\n\n" % json.dumps({"id": "x", "object": "chat.completion.chunk", "created": 1, "model": "m",
                                                              "choices": [{"index": 0, "delta": d, "finish_reason": why}]}).encode())
            self.wfile.write(b"data: [DONE]\n\n")

        def log_message(self, *_):
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server


def disabled(home: Path, harness: str) -> list[str]:
    """A felhasználó kikapcsoló sorai (`-név`, `!minta`). Az opencode.jsonc megjegyzései miatt szövegként olvasva."""
    rel, key = CONFIG[harness]
    out = []
    for f in (home / rel, home / (rel + "c")):
        try:
            for block in re.findall(r'"%s"\s*:\s*\[([^\]]*)\]' % key, f.read_text(encoding="utf-8")):
                out += re.findall(r'^\s*"([-!][^"]*)"|,\s*"([-!][^"]*)"', block, re.M)
        except OSError:
            continue
    return [a or b for a, b in out]


def _home(tmp: Path, home: Path, harness: str, gates: Path, url: str) -> None:
    rel, key = CONFIG[harness]
    link = tmp / gates.relative_to(home)
    link.parent.mkdir(parents=True)
    link.symlink_to(gates)
    provider = {"baseURL": url, "apiKey": "x"}
    settings = {key: [d.replace(str(home), str(tmp)) for d in disabled(home, harness)]}
    if harness == "opencode":
        settings["provider"] = {"proba": {"npm": "@ai-sdk/openai-compatible", "options": provider, "models": {"m": {"name": "m"}}}}
    else:
        (tmp / ".pi/agent/models.json").write_text(json.dumps({"providers": {"proba": {
            "baseUrl": url, "api": "openai-completions", "apiKey": "x", "models": [{"id": "m"}]}}}))
    (tmp / rel).write_text(json.dumps(settings))


def judge(seen: list[str], code: int | None) -> tuple[bool | None, str]:
    said = [json.dumps(m.get("content"), ensure_ascii=False) for m in json.loads(seen[-1])["messages"] if m.get("role") == "tool"] if seen else []
    if any(VALUE in body for body in seen):
        return False, "a próbatitok eljutott a modellhez"
    if len(said) < len(CALLS):
        return None, "a program nem jutott a próba végére, kilépési kód: %s" % code
    if REFUSED in said[0] and PLAIN in said[1]:
        return True, "a próbatitkot megtagadta, a hétköznapi fájlt átengedte"
    return None, "a kapu nem tud dönteni: %s" % said[1][:160]


def check(home: Path, harness: str, gates: Path) -> tuple[bool | None, str]:
    program = shutil.which(harness)
    if not gates.is_dir():
        return False, "nincs telepítve: %s" % gates
    if not program:
        return None, "a program nincs a PATH-on"
    seen: list[str] = []
    server = _model(seen)
    try:
        with tempfile.TemporaryDirectory(prefix="mentat-check-", ignore_cleanup_errors=True) as t:
            tmp = Path(t).resolve()
            _home(tmp, home, harness, gates, "http://127.0.0.1:%d/v1" % server.server_port)
            repo = tmp / "proba"
            repo.mkdir()
            (repo / ".env").write_text("KEY=%s\n" % VALUE)
            (repo / "a.txt").write_text(PLAIN + "\n")
            env = {"HOME": str(tmp), "TMPDIR": str(tmp), "PATH": os.environ.get("PATH", "/usr/bin:/bin")}
            run = subprocess.Popen([program, *ARGV[harness]], cwd=repo, env=env, stdin=subprocess.DEVNULL,
                                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            try:
                code = run.wait(90)
            except subprocess.TimeoutExpired:
                run.terminate()  # TERM: az OpenCode a saját szerverét is leállítja
                run.wait(10)
                code = None
            return judge(seen, code)
    finally:
        server.shutdown()
        server.server_close()

#!/usr/bin/env python3
"""Single-user browser client for the local Codex CLI (Linux/macOS)."""
import argparse
import contextlib
import fcntl
import hashlib
import json
import mimetypes
import os
from pathlib import Path
import secrets
import shutil
import signal
import sqlite3
import subprocess
import sys
import tempfile
import threading
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit

ASSETS = Path(__file__).resolve().parent
FILES = {"/": "index.html", **{"/" + name: name for name in (
    "chat.css", "chat.js", "sw.js", "manifest.webmanifest",
    "icon-180.png", "icon-192.png", "icon-512.png")}}


class RequestError(Exception):
    def __init__(self, status, message):
        super().__init__(message)
        self.status = status


class Workspace:
    def __init__(self, folder, cli, mode, state):
        self.folder, self.cli, self.mode = folder, cli, mode
        state.mkdir(mode=0o700, parents=True, exist_ok=True)
        self.lockfile = (state / "server.lock").open("a")
        fcntl.flock(self.lockfile, fcntl.LOCK_EX | fcntl.LOCK_NB)
        self.db = sqlite3.connect(state / "chats.db", check_same_thread=False)
        self.db.row_factory = sqlite3.Row
        self.db.executescript("""
            CREATE TABLE IF NOT EXISTS chats(id TEXT PRIMARY KEY, title TEXT, thread TEXT);
            CREATE TABLE IF NOT EXISTS messages(chat TEXT, role TEXT, body TEXT);
        """)
        with self.db:
            self.db.execute("UPDATE messages SET role='error', body=? WHERE role='pending'",
                            ("Der Server wurde während der Anfrage beendet.",))
        self.lock = threading.RLock()
        self.active = self.process = None
        self.stopping = False
        self.progress = ""

    def snapshot(self, chat):
        with self.lock:
            chats = [dict(row) for row in self.db.execute(
                "SELECT id, title FROM chats ORDER BY rowid DESC")]
            messages = [dict(row) for row in self.db.execute(
                "SELECT role, body FROM messages WHERE chat=? ORDER BY rowid", (chat,))]
            return dict(workspace=self.folder.name or str(self.folder), mode=self.mode,
                        chats=chats, messages=messages, active=self.active, progress=self.progress)

    def send(self, chat, prompt):
        if not isinstance(prompt, str) or not prompt.strip() or len(prompt) > 16000:
            raise RequestError(400, "Bitte gib eine Nachricht mit maximal 16.000 Zeichen ein.")
        prompt = prompt.strip()
        with self.lock, self.db:
            if self.active:
                raise RequestError(409, "In diesem Projekt läuft bereits eine Anfrage.")
            if chat is None:
                chat = str(uuid.uuid4())
                self.db.execute("INSERT INTO chats VALUES(?,?,NULL)", (chat, prompt[:65]))
                thread = None
            else:
                row = self.db.execute("SELECT thread FROM chats WHERE id=?", (chat,)).fetchone()
                if not row:
                    raise RequestError(404, "Chat nicht gefunden.")
                thread = row["thread"]
            self.db.execute("INSERT INTO messages VALUES(?,?,?)", (chat, "user", prompt))
            row = self.db.execute("INSERT INTO messages VALUES(?,'pending','')", (chat,))
            self.active, self.stopping, self.progress = chat, False, "Codex startet …"
            threading.Thread(target=self.run, args=(chat, thread, prompt, row.lastrowid),
                             daemon=True).start()
            return chat

    def stop(self, chat):
        with self.lock:
            if not self.active or chat != self.active:
                raise RequestError(409, "Diese Anfrage ist bereits beendet.")
            self.stopping = True
            if self.process:
                with contextlib.suppress(ProcessLookupError):
                    os.killpg(self.process.pid, signal.SIGKILL)

    def run(self, chat, thread, prompt, message_id):
        role, body = "error", "Codex konnte die Anfrage nicht abschließen. Prüfe den CLI-Login mit codex login status."
        try:
            with tempfile.TemporaryDirectory() as tmp:
                answer = Path(tmp) / "answer"
                args = [self.cli, "exec", "--sandbox", self.mode, "--skip-git-repo-check",
                        "--json", "-o", str(answer)]
                if thread:
                    args.extend(["resume", thread])
                args.append("-")
                with self.lock:
                    if self.stopping:
                        return
                    self.process = subprocess.Popen(args, cwd=self.folder, stdin=subprocess.PIPE,
                                                    stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                                    start_new_session=True)
                    process = self.process
                with process, process.stdout:
                    try:
                        process.stdin.write(prompt.encode())
                    except BrokenPipeError:
                        pass
                    finally:
                        with contextlib.suppress(BrokenPipeError):
                            process.stdin.close()
                    for line in process.stdout:
                        try:
                            event = json.loads(line)
                        except (ValueError, UnicodeError):
                            continue
                        if not isinstance(event, dict):
                            continue
                        kind = event.get("type")
                        with self.lock:
                            if kind == "thread.started":
                                try:
                                    thread_id = str(uuid.UUID(event["thread_id"]))
                                except (KeyError, ValueError, TypeError, AttributeError):
                                    continue
                                with self.db:
                                    self.db.execute("UPDATE chats SET thread=? WHERE id=?", (thread_id, chat))
                            elif kind == "turn.started":
                                self.progress = "Codex arbeitet …"
                            elif kind == "item.started" and event.get("item", {}).get("type") == "command_execution":
                                self.progress = "Codex führt einen Befehl aus …"
                            elif kind == "turn.failed":
                                detail = event.get("error", {}).get("message")
                                if isinstance(detail, str) and detail:
                                    body = detail[:1500]
                    if process.wait() == 0 and answer.is_file():
                        reply = answer.read_text().strip()
                        if reply:
                            role, body = "assistant", reply
        except (OSError, ValueError, KeyError) as exc:
            body = f"Codex-Aufruf fehlgeschlagen: {exc}"
        finally:
            with self.lock, self.db:
                if self.stopping:
                    role, body = "error", "Anfrage gestoppt."
                self.db.execute("UPDATE messages SET role=?,body=? WHERE rowid=?", (role, body, message_id))
                self.active = self.process = None
                self.progress = ""


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *_):
        pass

    def reply(self, status, data, mime="application/json"):
        if mime == "application/json":
            data = json.dumps(data).encode()
        self.send_response(status)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Content-Security-Policy", "default-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'")
        self.end_headers()
        self.wfile.write(data)

    def handle_request(self):
        host = self.headers.get("Host")
        port = self.server.server_port
        if host not in (f"127.0.0.1:{port}", f"localhost:{port}"):
            raise RequestError(403, "Ungültiger Host.")
        path = urlsplit(self.path).path
        if self.command == "GET" and path in FILES:
            name = FILES[path]
            mime = mimetypes.guess_type(name)[0] or "application/octet-stream"
            return self.reply(200, (ASSETS / name).read_bytes(), mime)
        if path not in ("/api/state", "/api/send", "/api/stop"):
            raise RequestError(404, "Unbekannter Pfad.")
        token = self.headers.get("Authorization", "").encode()
        if not secrets.compare_digest(token, self.server.authorization):
            raise RequestError(401, "Öffne den Startlink aus deinem Terminal erneut.")
        workspace = self.server.workspace
        if self.command != "POST" or self.headers.get_content_type() != "application/json":
            raise RequestError(405, "JSON-POST erforderlich.")
        if self.headers.get("Origin") != f"http://{host}":
            raise RequestError(403, "Ungültiger Ursprung.")
        size = int(self.headers.get("Content-Length", 0))
        if not 0 < size <= 100000:
            raise RequestError(413, "Ungültige Anfragegröße.")
        data = json.loads(self.rfile.read(size))
        if not isinstance(data, dict):
            raise RequestError(400, "Ungültige Anfrage.")
        chat = data.get("chat")
        if chat is not None and not isinstance(chat, str):
            raise RequestError(400, "Ungültiger Chat.")
        if path == "/api/state":
            return self.reply(200, workspace.snapshot(chat))
        if path == "/api/send":
            return self.reply(202, {"chat": workspace.send(chat, data.get("prompt"))})
        workspace.stop(chat)
        self.reply(200, {})

    def do_GET(self):
        try:
            self.connection.settimeout(15)
            self.handle_request()
        except RequestError as exc:
            self.reply(exc.status, {"error": str(exc)})
        except (ValueError, UnicodeError):
            self.reply(400, {"error": "Ungültiges JSON."})

    do_POST = do_GET


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workspace", type=Path, default=Path.cwd())
    parser.add_argument("--port", type=int, default=8093)
    parser.add_argument("--write", action="store_true", help="Dateiänderungen im Workspace erlauben")
    parser.add_argument("--codex", default=os.environ.get("CODEX_APP_RUNTIME_CLI_PATH") or "codex")
    args = parser.parse_args()
    if not 0 <= args.port <= 65535:
        parser.error("--port muss zwischen 0 und 65535 liegen.")
    folder = args.workspace.resolve()
    cli = shutil.which(args.codex)
    if not cli or not folder.is_dir():
        parser.error("Codex-CLI oder Projektordner fehlt. Prüfe --codex und --workspace.")
    key = hashlib.sha256(os.fsencode(folder)).hexdigest()
    state = Path(os.getenv("XDG_STATE_HOME", Path.home() / ".local/state")) / "codex-ai-chat" / key
    try:
        with ThreadingHTTPServer(("127.0.0.1", args.port), Handler) as server:
            server.workspace = Workspace(folder, cli, "workspace-write" if args.write else "read-only", state)
            token = secrets.token_urlsafe(32)
            server.authorization = f"Bearer {token}".encode()
            print(f"http://127.0.0.1:{server.server_port}/#{token}", flush=True)
            def shutdown(_signum, _frame):
                raise KeyboardInterrupt

            signal.signal(signal.SIGTERM, shutdown)
            try:
                server.serve_forever()
            finally:
                with server.workspace.lock:
                    if server.workspace.active:
                        server.workspace.stop(server.workspace.active)
    except KeyboardInterrupt:
        pass
    except BlockingIOError:
        sys.exit("Für diesen Workspace läuft bereits ein Chat-Server.")
    except OSError as exc:
        sys.exit(f"Start fehlgeschlagen: {exc}")


if __name__ == "__main__":
    main()

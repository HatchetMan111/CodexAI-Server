"""Regression tests for the CLI protocol and persisted chat state."""
import importlib.util
import os
import tempfile
import time
import unittest
from pathlib import Path

SERVER = Path(__file__).resolve().parents[1] / "app/chat/server.py"
spec = importlib.util.spec_from_file_location("chat_server", SERVER)
chat_server = importlib.util.module_from_spec(spec)
spec.loader.exec_module(chat_server)
MOCK = """#!/usr/bin/env python3
from pathlib import Path
import json, sys, time
args = sys.argv[1:]
prompt = sys.stdin.read()
thread = "ccc031f8-e242-4bf8-aa54-28443226e70a"
assert args[:4] == ["exec", "--sandbox", "read-only", "--skip-git-repo-check"]
assert args[-1] == "-"
print(json.dumps({"type": "thread.started", "thread_id": thread}), flush=True)
if prompt == "follow up":
    assert args[-3:] == ["resume", thread, "-"]
if prompt == "slow":
    time.sleep(20)
if prompt == "failed":
    print(json.dumps({"type": "turn.failed", "error": {"message": "Testfehler"}}))
    sys.exit(1)
Path(args[args.index("-o") + 1]).write_text(prompt)
"""


class ChatTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.cli = self.root / "codex"
        self.cli.write_text(MOCK)
        os.chmod(self.cli, 0o700)
        self.open_workspace()

    def open_workspace(self):
        self.ws = chat_server.Workspace(self.root, self.cli, "read-only", self.root / "state")
        self.addCleanup(self.ws.db.close)
        self.addCleanup(self.ws.lockfile.close)

    def done(self, chat):
        for _ in range(200):
            state = self.ws.snapshot(chat)
            if state["active"] is None:
                return state["messages"][-1]
            time.sleep(.025)
        self.fail("Codex did not finish")

    def test_resume_after_restart(self):
        chat = self.ws.send(None, "--literal <script>\nZeile 2")
        self.assertEqual(self.done(chat)["body"], "--literal <script>\nZeile 2")
        self.ws.db.close()
        self.ws.lockfile.close()
        self.open_workspace()
        self.ws.send(chat, "follow up")
        self.assertEqual(self.done(chat), {"role": "assistant", "body": "follow up"})

    def test_abort_and_retry(self):
        chat = self.ws.send(None, "slow")
        with self.assertRaises(chat_server.RequestError):
            self.ws.send(None, "parallel")
        self.ws.stop(chat)
        self.assertEqual(self.done(chat)["body"], "Anfrage gestoppt.")
        self.ws.send(chat, "failed")
        self.assertEqual(self.done(chat), {"role": "error", "body": "Testfehler"})
        self.ws.send(chat, "erneut")
        self.assertEqual(self.done(chat)["role"], "assistant")

    def test_invalid_input(self):
        for chat, prompt in [(None, "  "), (None, "a" * 16001), ("unknown", "test")]:
            with self.assertRaises(chat_server.RequestError):
                self.ws.send(chat, prompt)
        self.assertEqual(self.ws.snapshot(None)["chats"], [])


if __name__ == "__main__":
    unittest.main()

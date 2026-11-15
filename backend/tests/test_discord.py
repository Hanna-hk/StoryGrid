"""Sending posts to Discord, tested against a small fake Discord server (no real network)."""
import json
import os
import tempfile
import threading
from email import policy
from email.parser import BytesParser
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

_tmp = tempfile.mkdtemp()
os.environ.setdefault("CONTENT_HUB_DB", os.path.join(_tmp, "test.db"))
os.environ.setdefault("CONTENT_HUB_STORAGE", os.path.join(_tmp, "storage"))

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app import discord  # noqa: E402
from app.main import app  # noqa: E402
from app.routers import campaign as campaign_router  # noqa: E402

SAMPLES = Path(__file__).resolve().parent.parent / "samples"
ALL = ["instagram", "linkedin", "x", "tiktok"]


class FakeDiscord:
    """Records every webhook call; `script` lists status codes to answer with, in order (default 200)."""

    def __init__(self):
        self.calls, self.script = [], []
        outer = self

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self):
                body = self.rfile.read(int(self.headers.get("Content-Length", 0)))
                fields, files = {}, []
                if self.headers["Content-Type"].startswith("application/json"):
                    fields["payload_json"] = body.decode()  # a text-only message is plain JSON
                else:
                    message = BytesParser(policy=policy.default).parsebytes(b"Content-Type: " + self.headers["Content-Type"].encode() + b"\r\n\r\n" + body)
                    for part in message.iter_parts():
                        name = part.get_param("name", header="content-disposition")
                        if part.get_filename():
                            files.append({"field": name, "filename": part.get_filename(), "size": len(part.get_payload(decode=True))})
                        else:
                            fields[name] = part.get_content()
                status = outer.script.pop(0) if outer.script else 200
                outer.calls.append({"path": self.path, "fields": fields, "files": files, "status": status})
                self.send_response(status)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(json.dumps({"retry_after": 0.05, "message": "Unknown Webhook"} if status >= 400 else {"id": "1"}).encode())

            def log_message(self, *args):
                pass

        self.server = HTTPServer(("127.0.0.1", 0), Handler)
        self.url = f"http://127.0.0.1:{self.server.server_port}/api/webhooks/1/token"
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def stop(self):
        self.server.shutdown()


@pytest.fixture(scope="module")
def client():
    campaign_router.SYNC_JOBS = True
    with TestClient(app) as c:
        yield c


@pytest.fixture(autouse=True)
def env(monkeypatch):
    for key in ("ANTHROPIC_API_KEY", "OPENAI_API_KEY", "DEEPL_API_KEY", "DISCORD_WEBHOOK_URL"):
        monkeypatch.delenv(key, raising=False)
    monkeypatch.setenv("CONTENT_HUB_IMAGE_PROVIDER", "off")
    monkeypatch.setenv("DISCORD_SEND_DELAY", "0")


@pytest.fixture(scope="module")
def campaign(client):
    campaign_router.SYNC_JOBS = True
    project = client.get("/api/projects").json()[0]
    files = [("sample_layout.pdf", (SAMPLES / "sample_layout.pdf").read_bytes()), ("detail_rgb.jpg", (SAMPLES / "detail_rgb.jpg").read_bytes())]
    edition = client.post(
        "/api/upload", data={"project_id": project["id"], "title": "Discord Test Issue", "issue_label": "Issue 9", "publish_date": "2026-12-01"},
        files=[("files", (n, d, "application/octet-stream")) for n, d in files],
    ).json()
    camp = client.post(f"/api/editions/{edition['id']}/campaign/analyze", json={"count": 2, "channels": ALL}).json()
    assert camp["stage"] == "ideas", camp["error"]
    camp = client.post(f"/api/campaigns/{camp['id']}/ideas/approve").json()
    assert camp["stage"] == "posts", camp["error"]
    return camp


def test_status_and_not_connected(client, campaign):
    assert client.get("/api/discord/status").json() == {"connected": False}
    post_id = campaign["ideas"][0]["posts"][0]["id"]
    response = client.post(f"/api/posts/{post_id}/discord")
    assert response.status_code == 409 and "Webhook" in response.json()["detail"]
    assert client.post(f"/api/campaigns/{campaign['id']}/discord").status_code == 409


def test_send_one_post_with_picture_and_video(client, campaign, monkeypatch):
    fake = FakeDiscord()
    monkeypatch.setenv("DISCORD_WEBHOOK_URL", fake.url)
    try:
        assert client.get("/api/discord/status").json() == {"connected": True}
        tiktok = next(p for i in campaign["ideas"] for p in i["posts"] if p["channel"] == "tiktok")
        response = client.post(f"/api/posts/{tiktok['id']}/discord")
        assert response.status_code == 200 and response.json()["sent"] == 1, response.text
        call = fake.calls[0]
        payload = json.loads(call["fields"]["payload_json"])
        assert call["path"].endswith("wait=true")
        assert payload["content"].startswith("**TikTok**") and len(payload["content"]) <= 2000
        assert tiktok["caption"].split("\n")[0][:30] in payload["content"]
        assert payload["allowed_mentions"] == {"parse": []}
        names = [f["filename"] for f in call["files"]]
        assert any(n.endswith(".png") or n.endswith(".jpg") for n in names) and any(n.endswith(".mp4") for n in names)
        assert all(f["size"] > 1000 for f in call["files"])
    finally:
        fake.stop()


def test_send_whole_campaign_in_order(client, campaign, monkeypatch):
    fake = FakeDiscord()
    monkeypatch.setenv("DISCORD_WEBHOOK_URL", fake.url)
    try:
        total = sum(len(i["posts"]) for i in campaign["ideas"])
        result = client.post(f"/api/campaigns/{campaign['id']}/discord", json={}).json()
        assert result["sent"] == total and result["failed"] == []
        assert len(fake.calls) == total + 1  # one intro message + one message per post
        assert "New posts from" in json.loads(fake.calls[0]["fields"]["payload_json"])["content"]
        labels = [json.loads(c["fields"]["payload_json"])["content"].split("**")[1] for c in fake.calls[1:]]
        first_idea = [p["channel"] for p in campaign["ideas"][0]["posts"]]
        assert labels[: len(first_idea)] == [{"instagram": "Instagram", "linkedin": "LinkedIn", "x": "X", "tiktok": "TikTok"}[c] for c in first_idea]
    finally:
        fake.stop()


def test_large_files_are_left_out_with_a_note(client, campaign, monkeypatch):
    fake = FakeDiscord()
    monkeypatch.setenv("DISCORD_WEBHOOK_URL", fake.url)
    monkeypatch.setenv("DISCORD_MAX_UPLOAD_MB", "0.001")  # everything is "too large"
    try:
        post_id = campaign["ideas"][0]["posts"][0]["id"]
        result = client.post(f"/api/posts/{post_id}/discord").json()
        assert fake.calls[0]["files"] == [] and result["notes"]
        assert "too large" in json.loads(fake.calls[0]["fields"]["payload_json"])["content"]
    finally:
        fake.stop()


def test_discord_errors_are_explained(client, campaign, monkeypatch):
    fake = FakeDiscord()
    monkeypatch.setenv("DISCORD_WEBHOOK_URL", fake.url)
    post_id = campaign["ideas"][0]["posts"][0]["id"]
    try:
        fake.script = [404]
        response = client.post(f"/api/posts/{post_id}/discord")
        assert response.status_code == 502 and "deleted" in response.json()["detail"]
        fake.script = [429, 200]  # rate limited once, then accepted
        assert client.post(f"/api/posts/{post_id}/discord").status_code == 200
        assert [c["status"] for c in fake.calls[-2:]] == [429, 200]
    finally:
        fake.stop()
    monkeypatch.setenv("DISCORD_WEBHOOK_URL", "http://127.0.0.1:9/api/webhooks/x/y")  # nothing listens here
    response = client.post(f"/api/posts/{post_id}/discord")
    assert response.status_code == 502 and "Could not reach Discord" in response.json()["detail"]


def test_long_text_is_trimmed_to_discord_limit():
    text = discord.build_content("linkedin", "Title", "word " * 1000, ["note"])
    assert len(text) <= 2000 and text.startswith("**LinkedIn**") and text.rstrip().endswith("_note_")

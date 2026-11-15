"""End-to-end test of the 7-step social campaign flow (offline mode and a mocked AI)."""
import io
import json
import os
import tempfile
import zipfile
from pathlib import Path

_tmp = tempfile.mkdtemp()
os.environ.setdefault("CONTENT_HUB_DB", os.path.join(_tmp, "test.db"))
os.environ.setdefault("CONTENT_HUB_STORAGE", os.path.join(_tmp, "storage"))

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app import ai  # noqa: E402
from app.main import app  # noqa: E402
from app.routers import campaign as campaign_router  # noqa: E402

SAMPLES = Path(__file__).resolve().parent.parent / "samples"
ALL = ["instagram", "linkedin", "x", "tiktok"]


@pytest.fixture(scope="module")
def client():
    campaign_router.SYNC_JOBS = True
    with TestClient(app) as c:
        yield c


@pytest.fixture(autouse=True)
def no_ai_keys(monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.delenv("DEEPL_API_KEY", raising=False)
    monkeypatch.setenv("CONTENT_HUB_IMAGE_PROVIDER", "off")  # no network in tests


def make_edition(client, files):
    project = client.get("/api/projects").json()[0]
    response = client.post(
        "/api/upload",
        data={"project_id": project["id"], "title": "Spring Magazine", "issue_label": "Issue 3", "publish_date": "2026-12-01"},
        files=[("files", (name, data, "application/octet-stream")) for name, data in files],
    )
    assert response.status_code == 201, response.text
    return response.json()


def test_full_flow_offline(client):
    edition = make_edition(
        client,
        [("sample_layout.pdf", (SAMPLES / "sample_layout.pdf").read_bytes()), ("detail_rgb.jpg", (SAMPLES / "detail_rgb.jpg").read_bytes())],
    )
    camp = client.get(f"/api/editions/{edition['id']}/campaign").json()
    assert camp["stage"] == "new" and camp["ai"]["enabled"] is False

    # Step 1-2: analyze -> ideas
    camp = client.post(f"/api/editions/{edition['id']}/campaign/analyze", json={"count": 2, "channels": ALL}).json()
    assert camp["error"] == "" and camp["stage"] == "ideas", camp["error"]
    assert 1 <= len(camp["ideas"]) <= 2 and camp["pages"]
    first = camp["ideas"][0]

    # reject + edit + approve
    camp = client.patch(f"/api/ideas/{first['id']}", json={"title": "Edited title", "status": "approved"}).json()
    assert camp["ideas"][0]["title"] == "Edited title"
    assert client.patch(f"/api/ideas/{first['id']}", json={"image_path": "../../etc/passwd"}).status_code == 400

    # Step 3: generate posts for all four platforms
    camp = client.post(f"/api/campaigns/{camp['id']}/ideas/approve").json()
    assert camp["stage"] == "posts", camp["error"]
    posts = [p for i in camp["ideas"] for p in i["posts"]]
    assert {p["channel"] for p in posts} == set(ALL)
    sizes = {p["channel"]: (p["width"], p["height"]) for p in posts}
    assert sizes == {"instagram": (1080, 1350), "linkedin": (1200, 1200), "x": (1600, 900), "tiktok": (1080, 1920)}
    for post in posts:
        assert client.get(post["image_url"]).status_code == 200
    tiktok = next(p for p in posts if p["channel"] == "tiktok")
    assert tiktok["video_url"] and client.get(tiktok["video_url"]).content[4:8] == b"ftyp"
    x_post = next(p for p in posts if p["channel"] == "x")
    assert x_post["characters"] <= 280

    # Step 4: feedback, edit, regenerate
    bad = client.patch(f"/api/posts/{x_post['id']}", json={"caption": "x" * 300})
    assert bad.status_code == 400
    camp = client.patch(f"/api/posts/{x_post['id']}", json={"status": "changes_requested", "feedback": "shorter"}).json()
    assert client.post(f"/api/campaigns/{camp['id']}/posts/approve").status_code == 400
    camp = client.post(f"/api/posts/{x_post['id']}/regenerate", json={"feedback": "shorter"}).json()
    regenerated = next(p for i in camp["ideas"] for p in i["posts"] if p["id"] == x_post["id"])
    assert regenerated["version"] == 2 and regenerated["status"] == "draft"
    camp = client.patch(f"/api/posts/{tiktok['id']}", json={"headline": "A new headline", "slides": ["One", "Two"]}).json()
    edited = next(p for i in camp["ideas"] for p in i["posts"] if p["id"] == tiktok["id"])
    assert edited["headline"] == "A new headline" and edited["video_url"] != tiktok["video_url"]

    # Step 5: schedule
    camp = client.post(f"/api/campaigns/{camp['id']}/posts/approve").json()
    assert camp["stage"] == "schedule"
    times = {p["channel"]: p["scheduled_at"] for i in camp["ideas"] for p in i["posts"]}
    assert all(times.values()) and times["linkedin"].endswith("08:30") and times["tiktok"].endswith("18:30")

    # Step 6: move dates, then approve
    camp = client.post(f"/api/campaigns/{camp['id']}/schedule", json={"start_date": "2030-03-04", "posts_per_week": 2}).json()
    linkedin = next(p for i in camp["ideas"] for p in i["posts"] if p["channel"] == "linkedin")
    assert linkedin["scheduled_at"] == "2030-03-05T08:30"  # Tuesday
    camp = client.patch(f"/api/posts/{linkedin['id']}", json={"scheduled_at": "2020-01-01T07:15"}).json()
    camp = client.post(f"/api/campaigns/{camp['id']}/schedule/approve").json()
    assert camp["stage"] == "scheduled"

    # Step 7: reminders, calendar, export, mark posted
    due = client.get("/api/reminders", params={"within_minutes": 0}).json()
    assert [d["id"] for d in due] == [linkedin["id"]]
    ics = client.get(f"/api/campaigns/{camp['id']}/calendar.ics").text
    total = sum(len(i["posts"]) for i in camp["ideas"])
    assert ics.count("BEGIN:VEVENT") == total and "TRIGGER:-PT10M" in ics and "DTSTART:20200101T061500Z" in ics
    kit = zipfile.ZipFile(io.BytesIO(client.get(f"/api/campaigns/{camp['id']}/export.zip").content))
    names = kit.namelist()
    assert "schedule.csv" in names and any(n.endswith("tiktok.mp4") for n in names) and "posting-schedule.ics" in names
    client.post(f"/api/posts/{linkedin['id']}/posted", json={"posted": True})
    assert client.get("/api/reminders", params={"within_minutes": 0}).json() == []
    assert len(client.get("/api/schedule").json()) == total

    # deleting the edition cleans up the campaign
    assert client.delete(f"/api/editions/{edition['id']}").status_code == 204


def test_ai_path_translates_and_crops(client, monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key")
    calls = []

    def fake(system, prompt, images=None, max_tokens=6000):
        calls.append((prompt, len(images or [])))
        if '"ideas"' in prompt:
            return {
                "source_language": "de",
                "ideas": [
                    {"title": "Energy research in a private basement", "angle": "A family home becomes a grid lab.", "why": "people",
                     "pages": [1], "image_page": 1, "photo_box": [0.1, 0.1, 0.9, 0.7], "facts": ["Heat pump, PV and battery"]},
                ],
            }
        return {
            c: {"headline": "Your basement, a lab", "subline": "HTW Berlin research", "caption": "We turned a basement into a grid lab.",
                "hashtags": ["#Energy", "Research"], "slides": ["Hook", "Fact", "Read more"]}
            for c in ALL
        }

    monkeypatch.setattr(ai, "complete_json", fake)
    edition = make_edition(client, [("detail_rgb.jpg", (SAMPLES / "detail_rgb.jpg").read_bytes())])
    camp = client.post(f"/api/editions/{edition['id']}/campaign/analyze", json={"channels": ALL}).json()
    assert camp["translated"] and camp["source_language"] == "de" and camp["ai_used"].startswith("anthropic")
    assert camp["ideas"][0]["title"] == "Energy research in a private basement" and calls[0][1] == 1
    camp = client.post(f"/api/campaigns/{camp['id']}/ideas/approve").json()
    post = camp["ideas"][0]["posts"][0]
    assert post["hashtags"] == ["#Energy", "#Research"] and post["caption"].startswith("We turned")


def test_indd_rejected_with_help_and_idml_accepted(client):
    project = client.get("/api/projects").json()[0]
    form = {"project_id": project["id"], "title": "x", "issue_label": "y", "publish_date": "2026-12-01"}
    bad = client.post("/api/upload", data=form, files=[("files", ("issue.indd", b"\x06\x06\xed\xf5", "application/octet-stream"))])
    assert bad.status_code == 400 and "IDML" in bad.json()["detail"]
    idml = io.BytesIO()
    with zipfile.ZipFile(idml, "w") as z:
        z.writestr("mimetype", "application/vnd.adobe.indesign-idml-package")
        z.writestr(
            "Stories/Story_u1.xml",
            "<Story><ParagraphStyleRange><CharacterStyleRange><Content>Big headline here</Content></CharacterStyleRange></ParagraphStyleRange>"
            "<ParagraphStyleRange><CharacterStyleRange><Content>" + "Body text sentence. " * 20 + "</Content></CharacterStyleRange></ParagraphStyleRange></Story>",
        )
    ok = client.post("/api/upload", data=form, files=[("files", ("issue.idml", idml.getvalue(), "application/octet-stream"))])
    assert ok.status_code == 201, ok.text
    assert ok.json()["blocks"][0]["content"] == "Big headline here"


GERMAN = (
    "SECTION: Forschung\nHEADLINE: Energieforschung zu Gast im privaten Keller\n"
    "DECK: Im Fokus steht das Berliner Niederspannungsnetz und die Zukunft der Energie.\n"
    "BODY: Je nach Uhrzeit und Wetter wird Strom abwechselnd erzeugt, verbraucht, gespeichert und umgewandelt. "
    "Was bedeutet diese dezentrale Energieversorgung für das Netz und wie muss es weiterentwickelt werden? "
    "Antworten auf diese Fragen wollen die Forscher mit der Stromnetz Berlin GmbH geben. "
    "Gefördert werden sie von der Senatsverwaltung für Mobilität, Verkehr und Umweltschutz des Landes.\n"
)


def fake_translator(text, source):
    words = {"Energieforschung": "Energy research", "Forschung": "Research", "Ausgabe": "Issue"}
    for de, en in words.items():
        text = text.replace(de, en)
    return "EN: " + text.replace("ä", "ae").replace("ö", "oe").replace("ü", "ue").replace("ß", "ss").replace(" und ", " and ").replace(" die ", " the ").replace(" der ", " the ")


def test_german_source_never_reaches_posts(client, monkeypatch):
    from app import imagegen, translate
    from PIL import Image

    monkeypatch.setitem(translate._ENGINE_FN, "google", fake_translator)
    monkeypatch.setenv("CONTENT_HUB_TRANSLATOR", "google")
    translate._translate_one.cache_clear()
    monkeypatch.setenv("CONTENT_HUB_IMAGE_PROVIDER", "pollinations")
    monkeypatch.setattr(imagegen, "generate_image", lambda prompt, portrait=True, seed=None: Image.new("RGB", (1024, 1536), "#335577"))

    edition = make_edition(client, [("story.txt", GERMAN.encode())])
    client.patch(f"/api/editions/{edition['id']}", json={"template_id": "cover-story"})
    camp = client.post(f"/api/editions/{edition['id']}/campaign/analyze", json={"count": 1, "channels": ALL}).json()
    assert camp["error"] == "" and camp["source_language"] == "de" and camp["translated"]
    idea = camp["ideas"][0]
    assert idea["title"].startswith("EN:") and all(f.startswith("EN:") for f in idea["facts"])
    # no photo in a text-only upload: a picture was generated instead of showing a page
    assert idea["image_source"] == "generated" and idea["generated"]
    camp = client.post(f"/api/campaigns/{camp['id']}/ideas/approve").json()
    for post in camp["ideas"][0]["posts"]:
        assert "Ausgabe" not in post["full_text"] and "ä" not in post["full_text"], post["full_text"]
    # user asks for another generated picture
    camp = client.post(f"/api/ideas/{idea['id']}/generate-image", json={"prompt": "Solarzellen auf einem Dach"}).json()
    idea = camp["ideas"][0]
    assert len(idea["generated"]) >= 2 and idea["image_prompt"].startswith("EN:")
    assert all(p["version"] >= 2 for p in idea["posts"])


def test_untranslatable_text_stops_with_clear_error(client, monkeypatch):
    from app import translate

    def broken(text, source):
        raise ConnectionError("offline")

    for name in translate.ENGINES:
        monkeypatch.setitem(translate._ENGINE_FN, name, broken)
    translate._translate_one.cache_clear()
    edition = make_edition(client, [("story.txt", GERMAN.replace("Energieforschung", "Netzforschung").encode())])
    camp = client.post(f"/api/editions/{edition['id']}/campaign/analyze", json={"count": 1, "channels": ALL}).json()
    assert camp["stage"] == "new" and camp["ideas"] == []
    assert "Could not translate" in camp["error"]


def test_photo_detection_finds_photo_not_text(tmp_path):
    from PIL import Image, ImageDraw

    from app.photos import find_photo_boxes

    page = Image.new("RGB", (1000, 1400), (250, 248, 244))
    draw = ImageDraw.Draw(page)
    for y in range(700, 1300, 22):  # a text column
        draw.text((80, y), "Lorem ipsum dolor sit amet consectetur " * 2, fill=(30, 30, 30))
    photo = Image.radial_gradient("L").resize((700, 450)).convert("RGB")
    noise = Image.effect_noise((700, 450), 60).convert("RGB")
    page.paste(Image.blend(photo, noise, 0.5), (150, 100))
    path = tmp_path / "page.jpg"
    page.save(path)
    boxes = find_photo_boxes(path)
    assert len(boxes) == 1
    x0, y0, x1, y1 = boxes[0]
    assert abs(x0 - 0.15) < 0.05 and abs(y0 - 0.07) < 0.04 and abs(x1 - 0.85) < 0.05 and y1 < 0.45

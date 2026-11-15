import os
import tempfile

_tmp = tempfile.mkdtemp()
os.environ["CONTENT_HUB_DB"] = os.path.join(_tmp, "test.db")
os.environ["CONTENT_HUB_STORAGE"] = os.path.join(_tmp, "storage")

from pathlib import Path  # noqa: E402

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402

SAMPLES = Path(__file__).resolve().parent.parent / "samples"
ALL = ["print", "newsletter", "instagram", "linkedin", "x"]


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c


def as_role(role):
    return {"X-Role": role}


def upload(client, template="cover-story", story="story_cover.txt", images=("cover_cmyk.tif", "detail_rgb.jpg")):
    project = client.get("/api/projects").json()[0]
    files = [("files", (story, (SAMPLES / story).read_bytes(), "text/plain"))]
    for name in images:
        files.append(("files", (name, (SAMPLES / name).read_bytes(), "application/octet-stream")))
    response = client.post(
        "/api/upload",
        data={"project_id": project["id"], "title": "Winter 2026", "issue_label": "Issue 14", "publish_date": "2026-12-01", "template_id": template},
        files=files,
    )
    assert response.status_code == 201, response.text
    return response.json()


def test_seed_and_templates(client):
    assert client.get("/api/health").json() == {"status": "ok"}
    assert len(client.get("/api/brands").json()) == 1
    assert {t["id"] for t in client.get("/api/templates").json()} == {"cover-story", "news-brief", "interview"}


def test_upload_flags_color_space_and_parses_blocks(client):
    edition = upload(client)
    types = [b["block_type"] for b in edition["blocks"]]
    assert types[0] == "section" and "headline" in types and types.count("body") == 4
    spaces = {a["filename"]: a["color_space"] for a in edition["assets"] if a["kind"] == "image"}
    assert spaces == {"cover_cmyk.tif": "CMYK", "detail_rgb.jpg": "sRGB"}


def test_rejects_bad_uploads(client):
    project = client.get("/api/projects").json()[0]
    bad = client.post(
        "/api/upload",
        data={"project_id": project["id"], "title": "x", "issue_label": "y", "publish_date": "2026-12-01", "template_id": "cover-story"},
        files=[("files", ("evil.exe", b"MZ", "application/octet-stream"))],
    )
    assert bad.status_code == 400
    broken = client.post(
        "/api/upload",
        data={"project_id": project["id"], "title": "x", "issue_label": "y", "publish_date": "2026-12-01", "template_id": "cover-story"},
        files=[("files", ("meta.json", b"{not json", "application/json"))],
    )
    assert broken.status_code == 400 and "JSON" in broken.json()["detail"]


def test_generate_all_channels_and_templates(client):
    edition = upload(client, template="news-brief")
    result = client.post(f"/api/editions/{edition['id']}/generate", json={"channels": ALL}).json()
    outputs = {o["channel"]: o for o in result["outputs"]}
    assert list(outputs) == ALL and not result["stale"]
    assert outputs["print"]["meta"]["cmyk_images"] == 1
    assert client.get(outputs["print"]["file_url"]).content.startswith(b"%PDF")
    assert client.get(outputs["instagram"]["file_url"]).content[:4] == b"\x89PNG"
    html = outputs["newsletter"]["html"]
    assert html and "The rest of this story stays in the print edition." in html
    assert outputs["newsletter"]["meta"]["paragraphs_included"] == 2
    assert len(outputs["x"]["copy_text"]) <= 280
    assert client.post(f"/api/editions/{edition['id']}/generate", json={"channels": ["fax"]}).status_code == 400


def test_interview_and_json_ingest(client):
    interview = upload(client, template="interview", story="story_interview.txt", images=())
    out = client.post(f"/api/editions/{interview['id']}/generate", json={"channels": ["newsletter", "x"]}).json()
    news = next(o for o in out["outputs"] if o["channel"] == "newsletter")
    assert "<strong>Q:</strong>" in news["html"]
    x = next(o for o in out["outputs"] if o["channel"] == "x")
    assert x["copy_text"].startswith("Paper makes you commit")
    project = client.get("/api/projects").json()[0]
    meta = client.post(
        "/api/upload",
        data={"project_id": project["id"], "title": "Biz", "issue_label": "Issue 15", "publish_date": "2026-12-02", "template_id": "cover-story"},
        files=[("files", ("story_meta.json", (SAMPLES / "story_meta.json").read_bytes(), "application/json"))],
    )
    assert meta.status_code == 201 and meta.json()["blocks"][1]["content"].startswith("Regional Printers")


def test_workflow_roles_staleness_and_reopen(client):
    edition = upload(client)
    eid = edition["id"]
    step = lambda action, role, comment="": client.post(  # noqa: E731
        f"/api/editions/{eid}/workflow", json={"action": action, "reviewer": "Sam", "comment": comment}, headers=as_role(role)
    )
    assert step("approve", "publisher").status_code == 400  # not in review yet
    assert step("submit", "publisher").status_code == 403
    assert step("submit", "editor").json()["status"] == "in_review"
    client.post(f"/api/editions/{eid}/generate", json={"channels": ALL})
    assert step("request_changes", "publisher").status_code == 400  # needs a note
    assert step("approve", "editor").status_code == 403

    # Editing withdraws the review and marks outputs stale; approval then needs a regenerate.
    headline = next(b for b in edition["blocks"] if b["block_type"] == "headline")
    edited = client.put(f"/api/editions/{eid}/blocks/{headline['id']}", json={"content": "New headline"}).json()
    assert edited["status"] == "draft" and edited["stale"] is True
    assert step("submit", "editor").json()["status"] == "in_review"
    stale_approve = step("approve", "publisher")
    assert stale_approve.status_code == 409
    client.post(f"/api/editions/{eid}/generate", json={"channels": ALL})
    assert step("approve", "publisher").json()["status"] == "approved"
    assert step("distribute", "publisher").json()["status"] == "distributed"
    assert client.put(f"/api/editions/{eid}/blocks/{headline['id']}", json={"content": "Nope"}).status_code == 409
    assert client.delete(f"/api/editions/{eid}").status_code == 409


def test_distribute_requires_all_channels(client):
    edition = upload(client)
    eid = edition["id"]
    run = lambda a, r: client.post(  # noqa: E731
        f"/api/editions/{eid}/workflow", json={"action": a, "reviewer": "Pat"}, headers=as_role(r)
    )
    client.post(f"/api/editions/{eid}/generate", json={"channels": ["print"]})
    run("submit", "editor")
    assert run("approve", "publisher").status_code == 200
    blocked = run("distribute", "publisher")
    assert blocked.status_code == 400 and "newsletter" in blocked.json()["detail"]


def test_brand_update_marks_outputs_stale_and_logo(client, tmp_path):
    from PIL import Image

    edition = upload(client)
    client.post(f"/api/editions/{edition['id']}/generate", json={"channels": ["x"]})
    brand = client.get("/api/brands").json()[0]
    body = {k: brand[k] for k in ("name", "primary_color", "secondary_color", "accent_color", "heading_font", "body_font", "voice_notes")}
    body["accent_color"] = "#FF3366"
    assert client.put(f"/api/brands/{brand['id']}", json=body).status_code == 200
    assert client.get(f"/api/editions/{edition['id']}").json()["stale"] is True
    body["accent_color"] = "red"
    assert client.put(f"/api/brands/{brand['id']}", json=body).status_code == 400
    logo = tmp_path / "logo.png"
    Image.new("RGBA", (300, 100), (255, 0, 0, 255)).save(logo)
    with_logo = client.post(f"/api/brands/{brand['id']}/logo", files={"file": ("logo.png", logo.read_bytes(), "image/png")})
    assert with_logo.status_code == 200 and with_logo.json()["logo_url"]
    regen = client.post(f"/api/editions/{edition['id']}/generate", json={"channels": ALL})
    assert regen.status_code == 200


def test_dashboard_and_assets(client):
    dash = client.get("/api/dashboard").json()
    assert dash["total"] >= 5 and "draft" in dash["counts"]
    assert any(a["color_space"] == "CMYK" for a in client.get("/api/assets", params={"kind": "image"}).json())


def _post_pdf(client, name, data, title="From PDF"):
    project = client.get("/api/projects").json()[0]
    return client.post(
        "/api/upload",
        data={"project_id": project["id"], "title": title, "issue_label": "Issue 20", "publish_date": "2026-12-05", "template_id": "cover-story"},
        files=[("files", (name, data, "application/pdf"))],
    )


def test_pdf_ingest_round_trip(client):
    response = _post_pdf(client, "sample_layout.pdf", (SAMPLES / "sample_layout.pdf").read_bytes())
    assert response.status_code == 201, response.text
    edition = response.json()
    by_type = {}
    for block in edition["blocks"]:
        by_type.setdefault(block["block_type"], []).append(block["content"])
    assert by_type["headline"] == ["The Last Typesetters of Leipzig"]
    assert by_type["section"] == ["Culture"]
    assert by_type["deck"][0].startswith("In a city that taught Europe")
    assert by_type["byline"] == ["By Mara Lindqvist"]
    assert by_type["pullquote"][0].startswith("A machine can place a letter")
    assert len(by_type["body"]) == 4
    assert len(by_type["caption"]) == 2
    assert "Northlight Magazine" not in sum(by_type.values(), [])  # running header ignored
    assert [a["kind"] for a in edition["assets"]].count("image") == 2
    generated = client.post(f"/api/editions/{edition['id']}/generate", json={"channels": ALL})
    assert generated.status_code == 200


def test_pdf_with_different_typography(client):
    import io

    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.platypus import Paragraph, SimpleDocTemplate

    buffer = io.BytesIO()
    h = ParagraphStyle("h", fontName="Helvetica-Bold", fontSize=26, leading=30)
    b = ParagraphStyle("b", fontName="Times-Roman", fontSize=11, leading=15, spaceAfter=8)
    SimpleDocTemplate(buffer, pagesize=A4).build(
        [Paragraph("Council Approves New Bike Lanes", h), Paragraph("By Priya Nair", b)]
        + [Paragraph(f"Paragraph {i} of the report, with enough words to read as body text in the layout.", b) for i in range(3)]
    )
    response = _post_pdf(client, "report.pdf", buffer.getvalue())
    assert response.status_code == 201, response.text
    blocks = response.json()["blocks"]
    assert blocks[0]["block_type"] == "headline" and blocks[0]["content"] == "Council Approves New Bike Lanes"
    assert any(x["block_type"] == "byline" for x in blocks)
    assert [x["block_type"] for x in blocks].count("body") == 3


def test_bad_pdfs_rejected(client):
    assert _post_pdf(client, "broken.pdf", b"%PDF-1.4 not really").status_code == 400
    import pymupdf

    blank = pymupdf.open()
    blank.new_page()
    empty = _post_pdf(client, "blank.pdf", blank.tobytes())
    assert empty.status_code == 400 and "no readable text" in empty.json()["detail"]

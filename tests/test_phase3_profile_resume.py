import io
import tempfile
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest
from docx import Document
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.api.main import create_app
from app.config.settings import AppSettings
from app.db.base import Base
from app.db.seed import seed_database
from app.db.session import get_db
from app.services.resume_parser_service import (
    ParsedEducationSchema,
    ParsedExperienceSchema,
    ParsedProjectSchema,
    ParsedResumeSchema,
    ParsedSkillSchema,
)


def _make_docx_bytes(text: str) -> bytes:
    doc = Document()
    for line in text.splitlines():
        doc.add_paragraph(line)
    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


@pytest.fixture()
def profile_client():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
        future=True,
    )
    Base.metadata.create_all(engine)
    factory = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)
    with factory() as s:
        seed_database(s)

    def _override_db():
        db: Session = factory()
        try:
            yield db
        finally:
            db.close()

    with tempfile.TemporaryDirectory() as tmp:
        test_settings = AppSettings(_env_file=None, data_dir=tmp, groq_api_key="gsk_test")
        app = create_app()
        app.dependency_overrides[get_db] = _override_db
        with (
            patch("app.api.main._reconcile_stale_runs"),
            patch("app.services.resume_parser_service.get_settings", return_value=test_settings),
            patch("app.services.prompt_compiler_service.get_settings", return_value=test_settings),
        ):
            with TestClient(app) as client:
                yield client, Path(tmp)

    engine.dispose()


def test_resume_upload_validation_and_sha256_dedupe(profile_client):
    client, _ = profile_client

    # Reject invalid extension
    bad_ext = client.post(
        "/api/resumes",
        files={"file": ("resume.txt", b"hello", "text/plain")},
    )
    assert bad_ext.status_code == 400

    # Reject fake PDF magic bytes
    bad_sig = client.post(
        "/api/resumes",
        files={"file": ("fake.pdf", b"not-a-pdf", "application/pdf")},
    )
    assert bad_sig.status_code == 400

    docx_bytes = _make_docx_bytes(
        "Jane Doe\njane@example.com\n+1 415 555 0199\nhttps://github.com/janedoe\nPython, FastAPI"
    )
    up1 = client.post(
        "/api/resumes",
        files={
            "file": (
                "jane_resume.docx",
                docx_bytes,
                "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            )
        },
    )
    assert up1.status_code == 201
    r1 = up1.json()
    assert r1["is_active"] is True
    assert r1["has_extracted_text"] is True

    # Re-uploading identical bytes deduplicates to the same resume ID
    up2 = client.post(
        "/api/resumes",
        files={
            "file": (
                "jane_copy.docx",
                docx_bytes,
                "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            )
        },
    )
    assert up2.status_code == 201
    assert up2.json()["id"] == r1["id"]

    # Download works
    dl = client.get(f"/api/resumes/{r1['id']}/download")
    assert dl.status_code == 200


def test_non_destructive_resume_parse_merge_and_prompt_compile(profile_client):
    client, tmp_dir = profile_client

    # Candidate manually sets phone & preferences first
    upd = client.put(
        "/api/profile",
        json={
            "phone": "+91 9876543210",
            "notice_period_days": 30,
            "notice_period_label": "30 days",
            "expected_ctc": 18.0,
            "preferred_tech_stack_json": ["Python", "FastAPI", "MySQL"],
            "skill_self_rating_default": 9,
        },
    )
    assert upd.status_code == 200
    assert upd.json()["field_sources_json"]["phone"] == "manual"

    docx_bytes = _make_docx_bytes(
        "Jane Doe\njane@example.com\n+1 202 555 0100\nhttps://linkedin.com/in/janedoe\nSenior Python Engineer"
    )
    r_id = client.post(
        "/api/resumes",
        files={
            "file": (
                "resume.docx",
                docx_bytes,
                "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            )
        },
    ).json()["id"]

    parsed_mock = ParsedResumeSchema(
        full_name="Jane Doe",
        email="jane@example.com",
        phone="+1 202 555 0100",
        location="Bengaluru, India",
        headline="Senior Backend Engineer",
        summary="5 years building distributed Python backends.",
        linkedin_url="https://linkedin.com/in/janedoe",
        total_years_exp=5.0,
        skills=[ParsedSkillSchema(name="Python"), ParsedSkillSchema(name="Docker")],
        experiences=[
            ParsedExperienceSchema(
                company="Acme",
                title="Senior Engineer",
                start_date="2021-01",
                is_current=True,
                description="Built FastAPI services",
            )
        ],
        projects=[ParsedProjectSchema(name="Zozo", description="Automation", tech_stack=["Python"])],
        educations=[ParsedEducationSchema(institution="IIT", degree="B.Tech", end_year=2020)],
    )
    structured_mock = MagicMock()
    structured_mock.invoke.return_value = parsed_mock
    fake_llm = MagicMock()
    fake_llm.model_name = "openai/gpt-oss-120b"
    fake_llm.with_structured_output.return_value = structured_mock

    with patch("app.services.resume_parser_service.get_llm", return_value=fake_llm):
        preview_resp = client.post(f"/api/resumes/{r_id}/parse")
    assert preview_resp.status_code == 200
    preview = preview_resp.json()

    diffs_by_field = {d["field"]: d for d in preview["scalar_diffs"]}
    # Manual phone should NOT be recommended for overwrite
    assert diffs_by_field["phone"]["current_source"] == "manual"
    assert diffs_by_field["phone"]["recommended_apply"] is False
    # Empty full_name SHOULD be recommended
    assert diffs_by_field["full_name"]["recommended_apply"] is True

    recommended_fields = [d["field"] for d in preview["scalar_diffs"] if d["recommended_apply"]]
    apply_resp = client.post(
        f"/api/resumes/{r_id}/apply-parse",
        json={
            "selected_fields": recommended_fields,
            "apply_skills": True,
            "apply_experiences": True,
            "apply_projects": True,
            "apply_educations": True,
        },
    )
    assert apply_resp.status_code == 200
    profile = apply_resp.json()
    assert profile["full_name"] == "Jane Doe"
    assert profile["phone"] == "+91 9876543210"  # Manual value preserved!
    assert len(profile["skills"]) == 2
    assert len(profile["experiences"]) == 1

    # Compiled system_prompt.md includes manual preferences & exists on disk
    prompt_resp = client.get("/api/profile/prompt-preview").json()
    assert "- Notice Period: 30 days\n" in prompt_resp["prompt"]
    assert "18.00 INR" in prompt_resp["prompt"]
    assert "Python, FastAPI, MySQL" in prompt_resp["prompt"]
    assert (tmp_dir / "system_prompt.md").exists()

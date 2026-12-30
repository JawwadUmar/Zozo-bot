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


def test_all_saved_profile_details_included_in_compiled_prompt_and_override(profile_client):
    client, _ = profile_client

    upd = client.put(
        "/api/profile",
        json={
            "full_name": "Jane Doe",
            "email": "jane@example.com",
            "phone": "+91 9876543210",
            "location": "Bengaluru",
            "headline": "Staff Backend Engineer",
            "summary": "Distributed systems engineer specializing in Python.",
            "linkedin_url": "https://linkedin.com/in/janedoe",
            "github_url": "https://github.com/janedoe",
            "portfolio_url": "https://janedoe.dev",
            "total_years_exp": 6.5,
            "serving_notice": True,
            "notice_period_days": None,
            "notice_period_label": None,
            "preferred_locations_json": ["Bengaluru", "Remote"],
            "preferred_work_modes_json": ["Remote", "Hybrid"],
            "preferred_tech_stack_json": ["Python", "FastAPI"],
            "preferred_roles_json": ["Backend Engineer"],
            "skills": [
                {"name": "FastAPI", "category": "Backend", "years_exp": 4.0, "proficiency": "Expert"}
            ],
            "experiences": [
                {
                    "company": "Acme Corp",
                    "title": "Senior Engineer",
                    "location": "Bengaluru",
                    "start_date": "2021-01",
                    "is_current": True,
                    "description": "Owned core API platform.",
                    "highlights_json": ["Cut p99 latency by 40%"],
                }
            ],
            "projects": [
                {
                    "name": "Zozo-bot",
                    "description": "Job application assistant.",
                    "tech_stack_json": ["Python", "LangGraph"],
                    "project_url": "https://zozo.dev",
                    "repo_url": "https://github.com/janedoe/zozo",
                }
            ],
            "educations": [
                {
                    "institution": "IIT Bombay",
                    "degree": "B.Tech",
                    "field_of_study": "Computer Science",
                    "start_year": 2015,
                    "end_year": 2019,
                    "grade": "9.1 CGPA",
                }
            ],
        },
    )
    assert upd.status_code == 200

    prompt = client.get("/api/profile/prompt-preview").json()["prompt"]
    for expected in (
        "- Candidate Name: Jane Doe",
        "- Email: jane@example.com",
        "- Phone: +91 9876543210",
        "- Current Location: Bengaluru",
        "- Headline: Staff Backend Engineer",
        "- LinkedIn URL: https://linkedin.com/in/janedoe",
        "- GitHub URL: https://github.com/janedoe",
        "- Portfolio URL: https://janedoe.dev",
        "- Total Years of Experience: 6.5",
        "- Notice Period: currently serving notice period",
        "- Preferred Locations: Bengaluru, Remote",
        "- Preferred Work Modes: Remote, Hybrid",
        "- Preferred Tech Stack: Python, FastAPI",
        "- Target Roles: Backend Engineer",
        "Distributed systems engineer specializing in Python.",
        "- FastAPI (4.0 yrs, Expert, Backend)",
        "- Senior Engineer at Acme Corp | Bengaluru (2021-01 - Present)",
        "Owned core API platform.",
        "Cut p99 latency by 40%",
        "- Zozo-bot | Tech: Python, LangGraph",
        "Project URL: https://zozo.dev",
        "Repo URL: https://github.com/janedoe/zozo",
        "- B.Tech in Computer Science - IIT Bombay (2015-2019) | Grade: 9.1 CGPA",
    ):
        assert expected in prompt

    # Custom prompt override still includes saved profile details
    client.put(
        "/api/profile",
        json={
            "use_custom_prompt_override": True,
            "custom_prompt_override": "Custom instructions header only.",
        },
    )
    override_prompt = client.get("/api/profile/prompt-preview").json()["prompt"]
    assert override_prompt.startswith("Custom instructions header only.")
    assert "- Email: jane@example.com" in override_prompt
    assert "- Senior Engineer at Acme Corp" in override_prompt
    assert "- FastAPI (4.0 yrs, Expert, Backend)" in override_prompt


def test_qa_node_and_load_resume_always_include_profile_context(tmp_path):
    import asyncio
    import json
    from unittest.mock import AsyncMock

    from app.agent.hooks import set_hooks
    from app.agent.node import generate_question_answers_node as qa_node
    from app.agent.node.load_resume_node import load_resume_node
    from app.services.prompt_compiler_service import PROFILE_SECTION_HEADER

    sample_question = {
        "question": "Share your portfolio URL",
        "required": True,
        "controls": [
            {
                "id": "portfolio",
                "tag": "input",
                "type": "text",
                "expected_type": "text",
                "label": "Portfolio",
                "disabled": False,
                "valid": False,
                "value": "",
                "options": [],
                "constraints": {},
            }
        ],
    }

    async def _run_qa():
        captured = []

        async def _fake_ainvoke(messages):
            captured.append(json.loads(messages[1].content))
            return qa_node.QuestionAnswer(text="https://janedoe.dev")

        fake_model = MagicMock()
        fake_model.ainvoke = AsyncMock(side_effect=_fake_ainvoke)
        fake_llm = MagicMock()
        fake_llm.with_structured_output.return_value = fake_model

        profile = {"full_name": "Jane Doe", "portfolio_url": "https://janedoe.dev"}

        with patch.object(qa_node, "llm", fake_llm):
            # When system prompt lacks the profile section, payload includes candidate_profile
            await qa_node.generate_question_answers_node(
                {
                    "additional_questions": [sample_question],
                    "answer_system_prompt": "Custom prompt without profile section.",
                    "candidate_profile": profile,
                    "resume_context": "resume text",
                }
            )
            # When system prompt already has the compiled profile section, payload avoids duplication
            await qa_node.generate_question_answers_node(
                {
                    "additional_questions": [sample_question],
                    "answer_system_prompt": f"Base.\n\n{PROFILE_SECTION_HEADER}\n- Candidate Name: Jane Doe",
                    "candidate_profile": profile,
                    "resume_context": "resume text",
                }
            )
        return captured

    payloads = asyncio.run(_run_qa())
    assert payloads[0]["candidate_profile"]["portfolio_url"] == "https://janedoe.dev"
    assert "candidate_profile" not in payloads[1]

    # load_resume_node preserves db_prompt even when falling back to PDF on disk
    fake_pdf = tmp_path / "resume.pdf"
    fake_pdf.write_bytes(b"%PDF-1.4")
    fake_page = MagicMock()
    fake_page.extract_text.return_value = "PDF resume text"
    fake_reader = MagicMock()
    fake_reader.pages = [fake_page]

    class _Hooks:
        async def get_active_resume_and_prompt(self):
            return str(fake_pdf), None, f"Compiled DB prompt\n\n{PROFILE_SECTION_HEADER}\n- Email: jane@example.com"

        async def get_candidate_profile_dict(self):
            return {"email": "jane@example.com"}

    prev_hooks = set_hooks(_Hooks())
    try:
        with patch("app.agent.node.load_resume_node.PdfReader", return_value=fake_reader):
            state_out = asyncio.run(load_resume_node({}))
    finally:
        set_hooks(prev_hooks)

    assert state_out["resume_context"] == "PDF resume text"
    assert "Compiled DB prompt" in state_out["answer_system_prompt"]
    assert "- Email: jane@example.com" in state_out["answer_system_prompt"]
    assert state_out["candidate_profile"] == {"email": "jane@example.com"}


def test_db_hooks_get_candidate_profile_dict_returns_full_serializable_profile(profile_client):
    import asyncio
    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker
    from sqlalchemy.pool import StaticPool

    from app.db.base import Base
    from app.db.seed import seed_database
    from app.services.profile_service import ProfileService
    from app.worker.db_hooks import DatabaseEventHooks

    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
        future=True,
    )
    Base.metadata.create_all(engine)
    factory = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)
    try:
        with factory() as s:
            seed_database(s)
            ProfileService.update_profile(
                s,
                {
                    "full_name": "Jane Doe",
                    "headline": "Backend Engineer",
                    "summary": "Builds reliable APIs.",
                    "portfolio_url": "https://janedoe.dev",
                    "total_years_exp": 4.5,
                    "current_ctc": 12.0,
                    "expected_ctc": 18.5,
                    "preferred_locations_json": ["Remote"],
                    "skills": [{"name": "Python", "years_exp": 4.5, "proficiency": "Expert"}],
                    "experiences": [{"company": "Acme", "title": "SWE", "start_date": "2022"}],
                    "projects": [{"name": "Proj", "description": "Desc", "tech_stack_json": ["FastAPI"]}],
                    "educations": [{"institution": "IIT", "degree": "B.Tech", "end_year": 2021}],
                },
                sync_prompt=False,
            )

        hooks = DatabaseEventHooks(factory, 1)
        data = asyncio.run(hooks.get_candidate_profile_dict())
        import json

        json.dumps(data)  # must be strictly JSON-serializable (no Decimal)
        assert data["full_name"] == "Jane Doe"
        assert data["headline"] == "Backend Engineer"
        assert data["summary"] == "Builds reliable APIs."
        assert data["portfolio_url"] == "https://janedoe.dev"
        assert data["total_years_exp"] == 4.5
        assert data["preferred_locations_json"] == ["Remote"]
        assert data["skills"][0]["name"] == "Python"
        assert data["skills"][0]["years_exp"] == 4.5
        assert data["experiences"][0]["company"] == "Acme"
        assert data["projects"][0]["tech_stack"] == ["FastAPI"]
        assert data["educations"][0]["institution"] == "IIT"
    finally:
        engine.dispose()

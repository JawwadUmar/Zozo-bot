import logging
from pathlib import Path

from pypdf import PdfReader

from app.agent.hooks import get_hooks
from app.config.config import DATA_DIRECTORY

logger = logging.getLogger(__name__)


async def load_resume_node(state):
    hooks = get_hooks()
    db_path, db_text, db_prompt = await hooks.get_active_resume_and_prompt()
    profile_dict = await hooks.get_candidate_profile_dict()

    if db_text and db_prompt:
        logger.info("Loaded active resume and compiled prompt from profile/database")
        return {
            "resume_path": db_path or "",
            "resume_context": db_text.strip(),
            "answer_system_prompt": db_prompt.strip(),
            "candidate_profile": profile_dict,
            "action_status": "resume_loaded",
            "error": None,
        }

    path = Path(state.get("resume_path") or db_path or Path(DATA_DIRECTORY) / "resume.pdf")
    text = "\n".join(page.extract_text() or "" for page in PdfReader(path).pages).strip()
    prompt = (db_prompt or "").strip() or (Path(DATA_DIRECTORY) / "system_prompt.md").read_text(encoding="utf-8").strip()
    if not text or not prompt:
        raise RuntimeError("Resume PDF or system prompt has no readable text.")
    logger.info(
        "Loaded resume from %s (%s prompt)",
        path,
        "compiled DB" if (db_prompt or "").strip() else "file",
    )
    return {
        "resume_path": str(path),
        "resume_context": text,
        "answer_system_prompt": prompt,
        "candidate_profile": profile_dict,
        "action_status": "resume_loaded",
        "error": None,
    }

import logging
from pathlib import Path
from pypdf import PdfReader
from app.config.config import DATA_DIRECTORY

logger = logging.getLogger(__name__)


async def load_resume_node(state):
    path = Path(state.get("resume_path") or Path(DATA_DIRECTORY) / "resume.pdf")
    text = "\n".join(page.extract_text() or "" for page in PdfReader(path).pages).strip()
    prompt = (Path(DATA_DIRECTORY) / "system_prompt.md").read_text(encoding="utf-8").strip()
    if not text or not prompt:
        raise RuntimeError("Resume PDF or system prompt has no readable text.")
    logger.info("Loaded resume from %s", path)
    return {"resume_context": text, "answer_system_prompt": prompt, "action_status": "resume_loaded", "error": None}

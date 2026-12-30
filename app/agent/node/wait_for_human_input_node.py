import asyncio
import logging

from app.agent.hooks import get_hooks
from app.agent.state import ApplicationState

logger = logging.getLogger(__name__)


async def wait_for_human_input_node(state: ApplicationState) -> dict[str, object]:
    """Pause the workflow via UI checkpoint (worker mode) or terminal prompt (CLI mode)."""
    logger.info("At wait_for_human_input node")
    if state.get("error"):
        logger.warning(
            "Workflow paused in %s: %s",
            state.get("failed_node") or "unknown node",
            state["error"],
        )
    elif state.get("action_status") in ("unsupported_section", "section_detected"):
        logger.info(
            "Paused at application section: %s",
            state.get("current_form_step", "other"),
        )
    else:
        logger.info("Workflow paused (%s)", state.get("action_status", "finished"))

    hooks = get_hooks()
    if not getattr(hooks, "is_interactive_cli", True):
        human_action = await hooks.request_human_input(dict(state))
    else:
        try:
            choice = await asyncio.to_thread(
                input,
                "Inspect the browser, then press Enter to resume or type q to exit: ",
            )
            human_action = (
                "exit" if choice.strip().lower() in ("q", "quit", "exit") else "resume"
            )
        except EOFError:
            logger.warning("Terminal input unavailable; exiting pause node.")
            human_action = "exit"

    logger.info("Human input decision: %s", human_action)
    return {
        "human_action": human_action,
        "work_experience_attempted": False,
        "work_experience_questions_signature": None,
        "failed_node": None,
        "error": None,
    }

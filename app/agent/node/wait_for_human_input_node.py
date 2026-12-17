import asyncio
import logging

from app.agent.state import ApplicationState

logger = logging.getLogger(__name__)


async def wait_for_human_input_node(state: ApplicationState) -> dict[str, object]:
    """Pause the workflow while the existing browser session remains active."""
    logger.info("At wait_for_human_input node")
    if state.get("error"):
        print(f"Workflow failed in {state.get('failed_node') or 'unknown node'}: {state['error']}", flush=True)
    elif state.get("action_status") in ("unsupported_section", "section_detected"):
        print(f"Paused at application section: {state.get('current_form_step', 'other')}.", flush=True)
    else:
        print(f"Workflow completed its current task ({state.get('action_status', 'finished')}).", flush=True)
    try:
        choice = await asyncio.to_thread(input, "Inspect the browser, then press Enter to resume or type q to exit: ")
    except EOFError:
        print("Terminal input is unavailable; waiting for confirmation.", flush=True)
        await asyncio.Event().wait()
    human_action = "exit" if choice.strip().lower() in ("q", "quit", "exit") else "resume"
    logger.info("Human input decision: %s", human_action)
    return {"human_action": human_action,
            "work_experience_attempted": False,
            "failed_node": None, "error": None}

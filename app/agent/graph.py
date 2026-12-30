from langgraph.graph import END, START, StateGraph

from app.agent.node.wait_for_human_input_node import wait_for_human_input_node
from app.agent.node.load_resume_node import load_resume_node
from app.agent.node.generate_question_answers_node import generate_question_answers_node
from app.agent.node.handle_work_experience_node import handle_work_experience_node
from app.agent.node.review_application_node import review_application_node
from app.agent.node.click_not_now_node import click_not_now_node

from app.agent.node.handle_login_node import handle_login
from app.agent.node.initialize_browser import initialize_browser
from app.agent.node.load_job_page_node import load_jobs_page
from app.agent.node.extract_jobs_node import extract_jobs_node
from app.agent.node.should_apply_node import should_apply_node
from app.agent.node.click_job_node import click_job_node
from app.agent.node.advance_job_node import advance_job_node
from app.agent.node.next_page_node import next_page_node
from app.agent.node.click_easy_apply_node import click_easy_apply_node
from app.agent.node.inspect_contact_info_node import inspect_contact_info_node
from app.agent.node.fill_contact_info_node import fill_contact_info_node
from app.agent.node.click_next_node import click_next_node
from app.agent.node.detect_application_section_node import detect_application_section_node
from app.agent.node.handle_resume_section_node import handle_resume_section_node
from app.agent.node.inspect_additional_questions_node import inspect_additional_questions_node
from app.agent.node.handle_additional_questions_node import handle_additional_questions_node
from app.agent.hooks import AutomationHooks, get_hooks, set_hooks
from app.agent.state import ApplicationState
from app.config.config import JOBLINK
from app.config.settings import get_settings
import logging
from app.config.session_manager import browser_manager
from app.utils.redaction import SecretRedactingFilter


logger = logging.getLogger(__name__)


def configure_logging() -> None:
    """Configure console logging so INFO-level node and click logs are visible."""
    logging.basicConfig(
        level=logging.WARNING,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )
    app_logger = logging.getLogger("app")
    app_logger.setLevel(logging.INFO)
    if not any(isinstance(f, SecretRedactingFilter) for f in app_logger.filters):
        app_logger.addFilter(SecretRedactingFilter())


configure_logging()


def _format_node_label(name: str) -> str:
    return name[:-5] if name.endswith("_node") else name


def _route_after_extract(state: ApplicationState) -> str:
    if state.get("action_status") == "job_extraction_failed":
        return "end"
    return "evaluate" if state.get("current_page_jobs") else "paginate"


def _route_after_evaluation(state: ApplicationState) -> str:
    return "click" if state.get("should_apply") else "advance"


def _route_after_advance(state: ApplicationState) -> str:
    if state.get("stop_requested"):
        return "stop"
    if state.get("current_card_index", 0) < len(state.get("current_page_jobs", [])):
        return "evaluate"
    return "paginate"


def _route_after_pagination(state: ApplicationState) -> str:
    return "extract" if state.get("has_next_page") else "end"


def _guard_node(name, node):
    node_label = _format_node_label(name)

    async def guarded(state):
        logger.info("At %s node", node_label)
        await get_hooks().on_node_enter(name, dict(state))
        try:
            result = await node(state)
            status = str(result.get("action_status", ""))
            if status.endswith("_failed") or result.get("error"):
                error_msg = result.get("error") or f"{name} failed: {status}"
                logger.warning("Node %s failed: %s", node_label, error_msg)
                return {**result, "failed_node": name,
                        "error": error_msg}
            return result
        except Exception as exc:
            logger.exception("Node %s raised an exception", node_label)
            return {"action_status": "node_failed", "failed_node": name,
                    "error": f"{type(exc).__name__}: {exc}"}
    return guarded


def _route(route):
    def guarded_route(state):
        return "checkpoint" if state.get("failed_node") else route(state)
    return guarded_route


builder = StateGraph(ApplicationState)
nodes = {
    "load_resume_node": load_resume_node, "generate_question_answers_node": generate_question_answers_node,
    "handle_work_experience_node": handle_work_experience_node,
    "review_application_node": review_application_node,
    "click_not_now_node": click_not_now_node,
    "initialize_browser": initialize_browser, "handle_login": handle_login,
    "load_jobs_page": load_jobs_page, "extract_jobs_node": extract_jobs_node,
    "should_apply_node": should_apply_node, "click_job_node": click_job_node,
    "advance_job_node": advance_job_node, "next_page_node": next_page_node,
    "click_easy_apply_node": click_easy_apply_node,
    "inspect_contact_info_node": inspect_contact_info_node,
    "fill_contact_info_node": fill_contact_info_node, "click_next_node": click_next_node,
    "detect_application_section_node": detect_application_section_node,
    "handle_resume_section_node": handle_resume_section_node,
    "inspect_additional_questions_node": inspect_additional_questions_node,
    "handle_additional_questions_node": handle_additional_questions_node,
}
for name, node in nodes.items():
    builder.add_node(name, _guard_node(name, node))
builder.add_node("wait_for_human_input_node", wait_for_human_input_node)
builder.add_conditional_edges(START, lambda s: "resume" if s.get("resume_from_checkpoint") else "start",
                              {"resume": "detect_application_section_node", "start": "initialize_browser"})


def connect(name, route, destinations):
    builder.add_conditional_edges(name, _route(route),
                                  {**destinations, "checkpoint": "wait_for_human_input_node"})

connect("initialize_browser", lambda s: "next", {"next": "load_resume_node"})
connect("load_resume_node", lambda s: "next", {"next": "handle_login"})
connect("handle_login", lambda s: "next" if s.get("is_logged_in") else "checkpoint", {"next": "load_jobs_page"})
connect("load_jobs_page", lambda s: "next", {"next": "extract_jobs_node"})
connect("extract_jobs_node", _route_after_extract, {"evaluate": "should_apply_node", "paginate": "next_page_node", "end": "wait_for_human_input_node"})
connect("should_apply_node", _route_after_evaluation, {"click": "click_job_node", "advance": "advance_job_node"})
connect("click_job_node", lambda s: "next", {"next": "click_easy_apply_node"})
connect("click_easy_apply_node", lambda s: "advance" if s.get("action_status") == "easy_apply_unavailable" else "detect", {"detect": "detect_application_section_node", "advance": "advance_job_node"})
connect("inspect_contact_info_node", lambda s: "next", {"next": "fill_contact_info_node"})
connect("fill_contact_info_node", lambda s: "next", {"next": "click_next_node"})
connect("click_next_node", lambda s: "detect", {"detect": "detect_application_section_node"})
connect("detect_application_section_node", lambda s: s.get("current_form_step", "other"),
        {"resume": "handle_resume_section_node", "additional_questions": "inspect_additional_questions_node",
         "work_experience": "handle_work_experience_node", "contact_info": "inspect_contact_info_node", "review_application": "review_application_node", "other": "click_next_node"})
connect(
    "review_application_node",
    lambda s: "advance" if s.get("action_status") == "review_ready" else "not_now",
    {"not_now": "click_not_now_node", "advance": "advance_job_node"},
)
connect("click_not_now_node", lambda s: "advance", {"advance": "advance_job_node"})
connect("handle_resume_section_node", lambda s: "next", {"next": "click_next_node"})
connect("inspect_additional_questions_node", lambda s: "generate", {"generate": "generate_question_answers_node"})
connect("generate_question_answers_node", lambda s: "fill", {"fill": "handle_additional_questions_node"})
connect(
    "handle_work_experience_node",
    lambda s: "questions" if s.get("action_status") == "work_experience_questions_detected" else "next",
    {"questions": "inspect_additional_questions_node", "next": "click_next_node"},
)
connect("handle_additional_questions_node", lambda s: "next", {"next": "click_next_node"})
connect("advance_job_node", _route_after_advance, {"evaluate": "should_apply_node", "paginate": "next_page_node", "stop": END})
connect("next_page_node", _route_after_pagination, {"extract": "extract_jobs_node", "end": "wait_for_human_input_node"})
builder.add_conditional_edges(
    "wait_for_human_input_node",
    lambda s: s.get("human_action") if s.get("human_action") in ("exit", "skip_job") else "resume",
    {"exit": END, "skip_job": "advance_job_node", "resume": "detect_application_section_node"},
)

graph = builder.compile()

async def runAgent(
    *,
    hooks: AutomationHooks | None = None,
    job_link: str | None = None,
    bot_run_id: int | None = None,
    is_dry_run: bool = False,
    max_applications: int | None = None,
):
    configure_logging()
    set_hooks(hooks)
    settings = get_settings()
    resolved_job_link = job_link or settings.linkedin_job_link or JOBLINK
    initial_state: ApplicationState = {
        "session_id": "",
        "bot_run_id": bot_run_id,
        "is_dry_run": is_dry_run,
        "max_applications": max_applications,
        "stop_requested": False,
        "active_application_id": None,
        "candidate_profile": {},
        "job_link": resolved_job_link,
        "start": 0,
        "current_page": 1,
        "is_search_page": False,
        "total_cards_on_page": 0,
        "current_card_index": 0,
        "current_page_jobs": [],
        "processed_jobs": [],
        "should_apply": False,
        "has_next_page": False,
        "current_company": None,
        "applied_count": 0,
        "resume_path": "",
        "is_logged_in": False,
        "jobs": [],
        "current_job": {},
        "current_form_step": None,
        "contact_info_fields": [],
        "application_answers": {},
        "work_experience_attempted": False,
        "work_experience_questions_signature": None,
        "action_status": "starting",
        "application_status": "not_started",
        "error": None,
    }

    existing_sessions = set(browser_manager.sessions)
    run_state = initial_state
    while True:
        try:
            async for chunk in graph.astream(
                run_state,
                config={"recursion_limit": 10000},
                stream_mode="updates",
            ):
                for _node_name, update in chunk.items():
                    if isinstance(update, dict):
                        run_state = {**run_state, **update}
            break
        except Exception as exc:
            failure_state = {**run_state, "failed_node": "graph", "error": f"{type(exc).__name__}: {exc}"}
            decision = await wait_for_human_input_node(failure_state)
            if decision["human_action"] == "exit":
                break
            sessions = set(browser_manager.sessions) - existing_sessions
            session_id = run_state.get("session_id") or next(iter(sessions), "")
            run_state = {**run_state, **decision, "session_id": session_id,
                            "resume_from_checkpoint": bool(session_id)}
    logger.info("Workflow finished. Closing browser after confirmation.")
    for session_id in set(browser_manager.sessions) - existing_sessions:
        await browser_manager.close(session_id)

import importlib
import sys
import types
import unittest
from unittest.mock import AsyncMock, Mock, patch

from playwright.async_api import async_playwright


def _import_graph_with_stub_llm():
    if "app.agent.graph" in sys.modules:
        return sys.modules["app.agent.graph"]
    had_llm = "app.agent.llm" in sys.modules
    prev_llm = sys.modules.get("app.agent.llm")
    stub_llm = types.ModuleType("app.agent.llm")
    stub_llm.llm = None
    sys.modules["app.agent.llm"] = stub_llm
    try:
        return importlib.import_module("app.agent.graph")
    finally:
        if had_llm:
            sys.modules["app.agent.llm"] = prev_llm
        else:
            sys.modules.pop("app.agent.llm", None)


class GraphRoutingTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.playwright = await async_playwright().start()
        self.browser = await self.playwright.chromium.launch()
        self.page = await self.browser.new_page()
        self.page_patch = patch("app.config.session_manager.browser_manager.get_page", return_value=self.page)
        self.page_patch.start()

    async def asyncTearDown(self):
        self.page_patch.stop()
        await self.browser.close()
        await self.playwright.stop()

    async def test_review_application_routes_to_click_not_now_and_advances_to_next_job(self):
        graph_module = _import_graph_with_stub_llm()
        edges = {(e.source, e.target, e.data) for e in graph_module.graph.get_graph().edges}
        self.assertIn(("review_application_node", "click_not_now_node", "not_now"), edges)
        self.assertIn(("click_not_now_node", "advance_job_node", "advance"), edges)

        await self.page.set_content('''
            <div role="dialog" id="easy-apply-dialog">
              <h4>Review your application</h4>
              <footer>
                <button type="button" id="submit-btn">Submit application</button>
              </footer>
            </div>
            <script>
              document.getElementById('submit-btn').addEventListener('click', () => {
                document.getElementById('easy-apply-dialog').remove();
                const modal = document.createElement('div');
                modal.setAttribute('role', 'dialog');
                modal.id = 'post-apply-modal';
                const btn = document.createElement('button');
                btn.type = 'button';
                btn.textContent = 'Not now';
                btn.addEventListener('click', () => modal.remove());
                modal.appendChild(btn);
                document.body.appendChild(modal);
              });
            </script>
        ''')

        job0 = {"title": "Backend Engineer", "selector": "div.job-0"}
        job1 = {"title": "Platform Engineer", "selector": "div.job-1"}
        initial_state = {
            "session_id": "s1",
            "resume_from_checkpoint": True,
            "current_card_index": 0,
            "current_page_jobs": [job0, job1],
            "processed_jobs": [],
            "current_job": dict(job0),
            "should_apply": True,
            "applied_count": 0,
        }

        from app.agent.node.should_apply_node import JobSuitabilityDecision

        structured = Mock()
        structured.ainvoke = AsyncMock(
            return_value=JobSuitabilityDecision(is_suitable=True, reason="Matches")
        )
        fake_llm = Mock()
        fake_llm.with_structured_output = Mock(return_value=structured)

        visited_nodes = []
        node_outputs = {}
        latest_values = {}
        with patch("app.agent.node.should_apply_node.llm", fake_llm):
            async for chunk in graph_module.graph.astream(initial_state, stream_mode="updates"):
                for node_name, update in chunk.items():
                    visited_nodes.append(node_name)
                    node_outputs[node_name] = update
                    if isinstance(update, dict):
                        latest_values.update(update)
                if visited_nodes[-1] == "should_apply_node":
                    break

        self.assertEqual(
            visited_nodes,
            [
                "detect_application_section_node",
                "review_application_node",
                "click_not_now_node",
                "advance_job_node",
                "should_apply_node",
            ],
        )
        self.assertNotIn("wait_for_human_input_node", visited_nodes)
        self.assertEqual(node_outputs["review_application_node"]["action_status"], "application_submitted")
        self.assertEqual(node_outputs["click_not_now_node"]["action_status"], "not_now_clicked")
        self.assertEqual(latest_values["applied_count"], 1)
        self.assertEqual(latest_values["current_card_index"], 1)
        self.assertEqual(latest_values["current_job"]["title"], "Platform Engineer")
        self.assertEqual(len(latest_values["processed_jobs"]), 1)
        self.assertEqual(latest_values["processed_jobs"][0]["application_status"], "submitted")
        self.assertEqual(await self.page.locator("#post-apply-modal").count(), 0)

    async def test_review_application_error_still_routes_to_wait_for_human_input(self):
        graph_module = _import_graph_with_stub_llm()
        await self.page.set_content('''
            <div role="dialog">
              <footer><button type="button" disabled>Submit application</button></footer>
            </div>
        ''')

        initial_state = {
            "session_id": "s1",
            "resume_from_checkpoint": True,
            "current_card_index": 0,
            "current_page_jobs": [{"title": "Backend Engineer", "selector": "div.job-0"}],
            "processed_jobs": [],
            "current_job": {"title": "Backend Engineer", "selector": "div.job-0"},
            "should_apply": True,
            "applied_count": 0,
        }

        visited_nodes = []
        with patch("builtins.input", return_value="q"):
            async for chunk in graph_module.graph.astream(initial_state, stream_mode="updates"):
                for node_name in chunk:
                    visited_nodes.append(node_name)

        self.assertEqual(
            visited_nodes,
            [
                "detect_application_section_node",
                "review_application_node",
                "wait_for_human_input_node",
            ],
        )

    async def test_additional_questions_consent_checks_box_and_clicks_review(self):
        graph_module = _import_graph_with_stub_llm()
        await self.page.set_content('''
            <div role="dialog" id="easy-apply-dialog">
              <div id="step-content">
                <p>Additional Questions</p>
                <p>Here you can find details of our privacy notice.</p>
                <p>I allow PhonePe to collect, use, store, and process my information.</p>
                <p>*</p>
                <div>
                  <input id="consent-cb" type="checkbox">
                  <label for="consent-cb"></label>
                  <p id="consent-text">I consent</p>
                </div>
              </div>
              <footer>
                <button type="button">Back</button>
                <button type="button" id="review-btn">Review</button>
              </footer>
            </div>
            <script>
              document.getElementById('consent-text').addEventListener('click', () => {
                document.getElementById('consent-cb').checked = true;
              });
              document.getElementById('review-btn').addEventListener('click', () => {
                if (!document.getElementById('consent-cb').checked) return;
                document.getElementById('step-content').innerHTML = '<p>Review your application</p>';
                document.querySelector('footer').innerHTML = '<button type="button">Submit application</button>';
              });
            </script>
        ''')

        initial_state = {
            "session_id": "s1",
            "resume_from_checkpoint": True,
            "answer_system_prompt": "Answer.",
            "resume_context": "",
            "application_answers": {},
        }

        visited_nodes = []
        latest_values = {}
        async for chunk in graph_module.graph.astream(initial_state, stream_mode="updates"):
            for node_name, update in chunk.items():
                visited_nodes.append(node_name)
                if isinstance(update, dict):
                    latest_values.update(update)
            if visited_nodes[-1] == "detect_application_section_node" and latest_values.get("current_form_step") == "review_application":
                break

        self.assertEqual(
            visited_nodes,
            [
                "detect_application_section_node",
                "inspect_additional_questions_node",
                "generate_question_answers_node",
                "handle_additional_questions_node",
                "click_next_node",
                "detect_application_section_node",
            ],
        )
        self.assertEqual(latest_values["current_form_step"], "review_application")


if __name__ == "__main__":
    unittest.main()

import importlib
import sys
import types
import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

from playwright.async_api import async_playwright

from app.agent.node.click_easy_apply_node import click_easy_apply_node
from app.agent.node.click_job_node import click_job_node
from app.agent.node.click_next_node import click_next_node
from app.agent.node.click_not_now_node import click_not_now_node
from app.agent.node.next_page_node import next_page_node
from app.agent.node.review_application_node import review_application_node
from app.agent.node.wait_for_human_input_node import wait_for_human_input_node


def _import_graph_with_stub_llm():
    stub_llm = types.ModuleType("app.agent.llm")
    stub_llm.llm = None
    with patch.dict(sys.modules, {"app.agent.llm": stub_llm}):
        if "app.agent.graph" in sys.modules:
            return importlib.reload(sys.modules["app.agent.graph"])
        return importlib.import_module("app.agent.graph")


class NodeAndClickLoggingTests(unittest.IsolatedAsyncioTestCase):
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

    async def test_guard_node_logs_node_entry(self):
        graph_module = _import_graph_with_stub_llm()
        sample_node = AsyncMock(return_value={"action_status": "ok"})
        guarded_questions = graph_module._guard_node("handle_additional_questions_node", sample_node)
        guarded_browser = graph_module._guard_node("initialize_browser", sample_node)

        with self.assertLogs("app.agent.graph", level="INFO") as logs:
            await guarded_questions({})
            await guarded_browser({})

        self.assertTrue(any("At handle_additional_questions node" in msg for msg in logs.output))
        self.assertTrue(any("At initialize_browser node" in msg for msg in logs.output))

    async def test_wait_for_human_input_node_logs_node_entry(self):
        with patch("builtins.input", return_value="q"), self.assertLogs(
            "app.agent.node.wait_for_human_input_node", level="INFO"
        ) as logs:
            result = await wait_for_human_input_node({"action_status": "finished"})

        self.assertEqual(result["human_action"], "exit")
        self.assertTrue(any("At wait_for_human_input node" in msg for msg in logs.output))

    async def test_review_application_logs_submit_and_follow_clicks(self):
        await self.page.set_content('''
            <div role="dialog">
              <div>
                <input id="follow" type="checkbox" aria-label="Follow Acme Corp" checked>
                <label for="follow">Follow Acme Corp</label>
              </div>
              <footer><button type="button">Submit application</button></footer>
            </div>
        ''')
        with self.assertLogs("app.agent.node.review_application_node", level="INFO") as logs:
            result = await review_application_node({"session_id": "s1"})

        self.assertEqual(result["action_status"], "application_submitted")
        self.assertTrue(any("Clicked Follow Company checkbox to uncheck" in msg for msg in logs.output))
        self.assertTrue(any("Clicked Submit application" in msg for msg in logs.output))

    async def test_click_next_node_logs_next_and_review_button_labels(self):
        await self.page.set_content('<div role="dialog"><footer><button type="button">Next</button></footer></div>')
        with self.assertLogs("app.agent.node.click_next_node", level="INFO") as next_logs:
            res_next = await click_next_node({"session_id": "s1"})
        self.assertEqual(res_next["action_status"], "next_section_loaded")
        self.assertTrue(any("Clicked Next" in msg for msg in next_logs.output))

        await self.page.set_content('<div role="dialog"><footer><button type="button">Review</button></footer></div>')
        with self.assertLogs("app.agent.node.click_next_node", level="INFO") as review_logs:
            res_review = await click_next_node({"session_id": "s1"})
        self.assertEqual(res_review["action_status"], "next_section_loaded")
        self.assertTrue(any("Clicked Review" in msg for msg in review_logs.output))

    async def test_click_not_now_and_easy_apply_and_job_and_next_page_log_clicks(self):
        await self.page.set_content('<div role="dialog"><button type="button">Not now</button></div>')
        with self.assertLogs("app.agent.node.click_not_now_node", level="INFO") as not_now_logs:
            await click_not_now_node({"session_id": "s1"})
        self.assertTrue(any("Clicked Not now" in msg for msg in not_now_logs.output))

        await self.page.set_content('''
            <button aria-label="Easy Apply to Software Engineer"
                    onclick="document.body.insertAdjacentHTML('beforeend', '<div role=dialog><p>Contact info</p></div>')">
              Easy Apply
            </button>
        ''')
        with self.assertLogs("app.agent.node.click_easy_apply_node", level="INFO") as easy_logs:
            await click_easy_apply_node({"session_id": "s1"})
        self.assertTrue(any("Clicked Easy Apply" in msg for msg in easy_logs.output))

        await self.page.set_content('<div role="button" componentkey="job-card-component-ref-1">Backend Engineer</div>')
        with patch("app.agent.node.click_job_node.human_delay", new=AsyncMock()), self.assertLogs(
            "app.agent.node.click_job_node", level="INFO"
        ) as job_logs:
            await click_job_node({
                "session_id": "s1",
                "current_job": {
                    "title": "Backend Engineer",
                    "selector": 'div[role="button"][componentkey="job-card-component-ref-1"]',
                },
            })
        self.assertTrue(any("Clicked job card: Backend Engineer" in msg for msg in job_logs.output))

        await self.page.set_content('''
            <button data-testid="pagination-controls-next-button-visible">Next</button>
        ''')
        with patch("app.agent.node.next_page_node.human_delay", new=AsyncMock()), self.assertLogs(
            "app.agent.node.next_page_node", level="INFO"
        ) as page_logs:
            await next_page_node({"session_id": "s1", "current_page": 1, "start": 0})
        self.assertTrue(any("Clicked Next page (page 1 -> 2)" in msg for msg in page_logs.output))


if __name__ == "__main__":
    unittest.main()

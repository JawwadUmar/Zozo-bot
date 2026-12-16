import unittest
from pathlib import Path
from unittest.mock import patch

from playwright.async_api import async_playwright

from app.agent.node import click_not_now_node as not_now_module
from app.agent.node.click_not_now_node import click_not_now_node
from app.agent.node.review_application_node import review_application_node


class ReviewApplicationTests(unittest.IsolatedAsyncioTestCase):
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

    async def _attach_submit_tracker(self):
        await self.page.evaluate("""() => {
            window.__submitted = false;
            document.querySelectorAll('footer button').forEach(btn => {
                if (/submit application/i.test(btn.textContent || '')) {
                    btn.addEventListener('click', () => { window.__submitted = true; });
                }
            });
        }""")

    async def test_unchecks_follow_company_and_submits_on_review_html_snapshot(self):
        html = (Path(__file__).resolve().parent.parent / "data" / "review_application.html").read_text(encoding="utf-8")
        await self.page.set_content(f'<div role="dialog">{html}</div>')
        await self._attach_submit_tracker()
        result = await review_application_node({"current_job": {"title": "SDE"}, "applied_count": 2})
        self.assertEqual(result["action_status"], "application_submitted")
        self.assertEqual(result["application_status"], "submitted")
        self.assertEqual(result["applied_count"], 3)
        self.assertEqual(result["current_job"]["application_status"], "submitted")
        self.assertTrue(result["review_details"]["submitted"])
        self.assertFalse(result["review_details"]["follow_company"])
        self.assertFalse(await self.page.locator("#_r_dr_").is_checked())
        self.assertTrue(await self.page.evaluate("() => window.__submitted"))
        self.assertEqual(len(result["review_details"]["sections"]), 3)

    async def test_unchecks_hidden_checkbox_via_label_and_sibling_text_selector(self):
        await self.page.set_content('''
            <div role="dialog">
              <div>
                <div>
                  <div>
                    <input id="follow-hidden" style="display:none" type="checkbox" checked>
                    <label style="display:block;width:20px;height:20px" for="follow-hidden"></label>
                  </div>
                </div>
                <div><p>Follow Acme Corp to stay up to date with their page</p></div>
              </div>
              <footer><button type="button">Submit application</button></footer>
            </div>
        ''')
        await self._attach_submit_tracker()
        result = await review_application_node({})
        self.assertEqual(result["action_status"], "application_submitted")
        self.assertFalse(result["review_details"]["follow_company"])
        self.assertFalse(await self.page.locator("#follow-hidden").is_checked())
        self.assertTrue(await self.page.evaluate("() => window.__submitted"))

    async def test_missing_follow_company_checkbox_still_submits(self):
        await self.page.set_content('''
            <div role="dialog">
              <h4>Contact info</h4>
              <button type="button" aria-label="Edit Contact info">Edit</button>
              <footer><button type="button">Submit application</button></footer>
            </div>
        ''')
        await self._attach_submit_tracker()
        result = await review_application_node({})
        self.assertEqual(result["action_status"], "application_submitted")
        self.assertFalse(result["review_details"]["follow_company"])
        self.assertTrue(result["review_details"]["submit_enabled"])
        self.assertTrue(await self.page.evaluate("() => window.__submitted"))

    async def test_uncheckable_follow_company_checkbox_still_submits(self):
        await self.page.set_content('''
            <div role="dialog">
              <div>
                <input id="follow-locked" type="checkbox" aria-label="Follow Locked Co" checked disabled>
                <label for="follow-locked">Follow Locked Co</label>
              </div>
              <footer><button type="button">Submit application</button></footer>
            </div>
        ''')
        await self._attach_submit_tracker()
        result = await review_application_node({})
        self.assertEqual(result["action_status"], "application_submitted")
        self.assertTrue(result["review_details"]["follow_company"])
        self.assertTrue(await self.page.locator("#follow-locked").is_checked())
        self.assertTrue(await self.page.evaluate("() => window.__submitted"))

    async def test_click_not_now_node_waits_for_delayed_modal_and_clicks_not_now(self):
        html = (
            Path(__file__).resolve().parent.parent
            / "data"
            / "click_not_now_after_application.html"
        ).read_text(encoding="utf-8")
        await self.page.set_content('<div id="host"></div>')
        await self.page.evaluate(
            """modalHtml => {
                window.__notNowClicked = false;
                setTimeout(() => {
                    const dialog = document.createElement('div');
                    dialog.className = 'artdeco-modal';
                    dialog.setAttribute('role', 'dialog');
                    dialog.innerHTML = modalHtml;
                    document.getElementById('host').appendChild(dialog);
                    const notNowBtn = document.getElementById('ember337');
                    notNowBtn.addEventListener('click', () => {
                        window.__notNowClicked = true;
                        dialog.remove();
                    });
                }, 400);
            }""",
            html,
        )
        result = await click_not_now_node({})
        self.assertEqual(result["action_status"], "not_now_clicked")
        self.assertIsNone(result["current_form_step"])
        self.assertIsNone(result["error"])
        self.assertTrue(await self.page.evaluate("() => window.__notNowClicked"))

    async def test_click_not_now_node_continues_if_modal_never_appears(self):
        await self.page.set_content("<div>No modal</div>")
        with patch.object(not_now_module, "NOT_NOW_WAIT_TIMEOUT", 250):
            result = await click_not_now_node({})
        self.assertEqual(result["action_status"], "not_now_not_found")
        self.assertIsNone(result["error"])

    async def test_graph_routes_review_to_not_now_to_advance_job(self):
        from app.agent.graph import graph

        edges = {(edge.source, edge.target) for edge in graph.get_graph().edges}
        self.assertIn(("review_application_node", "click_not_now_node"), edges)
        self.assertIn(("click_not_now_node", "advance_job_node"), edges)


if __name__ == "__main__":
    unittest.main()

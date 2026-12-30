import unittest
from pathlib import Path
from unittest.mock import patch

from playwright.async_api import async_playwright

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

    async def test_unchecks_follow_company_on_review_html_snapshot(self):
        html = (Path(__file__).resolve().parent.parent / "data" / "review_application.html").read_text(encoding="utf-8")
        await self.page.set_content(f'<div role="dialog">{html}</div>')
        result = await review_application_node({})
        self.assertEqual(result["action_status"], "application_submitted")
        self.assertTrue(result["review_details"]["submitted"])
        self.assertFalse(result["review_details"]["follow_company"])
        self.assertFalse(await self.page.locator("#_r_dr_").is_checked())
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
        result = await review_application_node({})
        self.assertEqual(result["action_status"], "application_submitted")
        self.assertTrue(result["review_details"]["submitted"])
        self.assertFalse(result["review_details"]["follow_company"])
        self.assertFalse(await self.page.locator("#follow-hidden").is_checked())

    async def test_missing_follow_company_checkbox_does_not_fail(self):
        await self.page.set_content('''
            <div role="dialog">
              <h4>Contact info</h4>
              <button type="button" aria-label="Edit Contact info">Edit</button>
              <footer><button type="button">Submit application</button></footer>
            </div>
        ''')
        result = await review_application_node({})
        self.assertEqual(result["action_status"], "application_submitted")
        self.assertTrue(result["review_details"]["submitted"])
        self.assertFalse(result["review_details"]["follow_company"])
        self.assertTrue(result["review_details"]["submit_enabled"])

    async def test_uncheckable_follow_company_checkbox_does_not_fail(self):
        await self.page.set_content('''
            <div role="dialog">
              <div>
                <input id="follow-locked" type="checkbox" aria-label="Follow Locked Co" checked disabled>
                <label for="follow-locked">Follow Locked Co</label>
              </div>
              <footer><button type="button">Submit application</button></footer>
            </div>
        ''')
        result = await review_application_node({})
        self.assertEqual(result["action_status"], "application_submitted")
        self.assertTrue(result["review_details"]["submitted"])
        self.assertTrue(result["review_details"]["follow_company"])
        self.assertTrue(await self.page.locator("#follow-locked").is_checked())


if __name__ == "__main__":
    unittest.main()

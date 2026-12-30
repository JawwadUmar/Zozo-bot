import unittest
from pathlib import Path
from unittest.mock import patch

from playwright.async_api import async_playwright

from app.agent.node.should_apply_node import (
    evaluate_job,
    extract_job_details,
    should_apply_node,
)

JOB_PAGE_HTML = (Path(__file__).resolve().parents[1] / "data" / "job_page.html").read_text(
    encoding="utf-8"
)


class ShouldApplyNodeTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.playwright = await async_playwright().start()
        self.browser = await self.playwright.chromium.launch()
        self.page = await self.browser.new_page()
        self.page_patch = patch(
            "app.config.session_manager.browser_manager.get_page",
            return_value=self.page,
        )
        self.page_patch.start()

    async def asyncTearDown(self):
        self.page_patch.stop()
        await self.browser.close()
        await self.playwright.stop()

    async def test_extract_job_details_from_saved_job_page(self):
        await self.page.set_content(JOB_PAGE_HTML)

        details = await extract_job_details(self.page)

        self.assertEqual(details["company_name"], "CS FOR ALL")
        self.assertEqual(details["title"], "Product Engineer 2 (SDE II) (4)")
        self.assertTrue(details["description"].startswith("Experience: 3+ years"))
        self.assertIn("About InterviewCall", details["description"])
        self.assertIn(
            "If you enjoy solving difficult problems, building impactful products",
            details["description"],
        )
        # Must not pick up the "About the company" section or the "... more" button.
        self.assertNotIn("At CS FOR ALL", details["description"])
        self.assertFalse(details["description"].endswith("more"))
        self.assertNotIn("\u2028", details["description"])

    async def test_should_apply_accepts_non_excluded_company_and_preserves_fields(self):
        await self.page.set_content(JOB_PAGE_HTML)
        state = {
            "session_id": "s1",
            "current_card_index": 0,
            "current_page_jobs": [
                {
                    "title": "Product Engineer 2 (SDE II) (4)",
                    "location": "Bengaluru, Karnataka, India",
                    "posting_time": "4 minutes ago",
                    "selector": 'div[role="button"][componentkey="missing-in-snapshot"]',
                }
            ],
        }

        result = await should_apply_node(state)

        self.assertTrue(result["should_apply"])
        self.assertEqual(result["action_status"], "job_accepted")
        self.assertEqual(result["current_company"], "CS FOR ALL")
        job = result["current_job"]
        self.assertEqual(job["title"], "Product Engineer 2 (SDE II) (4)")
        self.assertEqual(job["location"], "Bengaluru, Karnataka, India")
        self.assertEqual(job["posting_time"], "4 minutes ago")
        self.assertEqual(job["company_name"], "CS FOR ALL")
        self.assertIn("About InterviewCall", job["description"])
        self.assertTrue(job["accepted"])

    async def test_should_apply_skips_excluded_company(self):
        excluded_html = JOB_PAGE_HTML.replace(
            "CS FOR ALL",
            "Tata Consultancy Services Limited",
        )
        await self.page.set_content(excluded_html)
        state = {
            "session_id": "s1",
            "current_card_index": 0,
            "current_page_jobs": [
                {
                    "title": "Backend Engineer",
                    "location": "Bengaluru, Karnataka, India",
                    "posting_time": "1 hour ago",
                    "selector": 'div[role="button"][componentkey="missing"]',
                }
            ],
        }

        result = await should_apply_node(state)

        self.assertFalse(result["should_apply"])
        self.assertEqual(result["action_status"], "job_skipped")
        self.assertEqual(result["current_company"], "Tata Consultancy Services Limited")
        self.assertEqual(result["current_job"]["title"], "Backend Engineer")
        self.assertEqual(result["current_job"]["company_name"], "Tata Consultancy Services Limited")
        self.assertIn("About InterviewCall", result["current_job"]["description"])
        self.assertFalse(result["current_job"]["accepted"])

    async def test_evaluate_job_filters_by_company_only_case_insensitively(self):
        self.assertFalse(
            evaluate_job(
                title="Senior Java Engineer",
                location="Remote",
                posting_time="now",
                company_name="people prime worldwide",
            )
        )
        # Excluded title keyword is intentionally NOT filtered when company is allowed.
        self.assertTrue(
            evaluate_job(
                title="Frontend Intern",
                location="Remote",
                posting_time="now",
                company_name="CS FOR ALL",
            )
        )

    async def test_should_apply_clicks_card_and_waits_for_updated_details(self):
        await self.page.set_content(
            '''
            <div role="button" componentkey="job-card-component-ref-2" id="card-2">
              Backend Engineer
            </div>
            <div data-testid="lazy-column" id="details">
              <a href="https://www.linkedin.com/company/old/" aria-label="Company, Old Corp.">
                <p><span>Old Corp</span></p>
              </a>
              <p><a href="https://www.linkedin.com/jobs/view/111/">Old Job</a></p>
              <div>
                <h2>About the job</h2>
                <div>
                  <span data-testid="expandable-text-box"><p>Old description</p></span>
                </div>
              </div>
            </div>
            <script>
              document.getElementById('card-2').addEventListener('click', () => {
                setTimeout(() => {
                  document.getElementById('details').innerHTML = `
                    <a href="https://www.linkedin.com/company/tcs/" aria-label="Company, Tata Consultancy Services.">
                      <p><span>Tata Consultancy Services</span></p>
                    </a>
                    <p><a href="https://www.linkedin.com/jobs/view/222/">Backend Engineer</a></p>
                    <div>
                      <h2>About the job</h2>
                      <div>
                        <span data-testid="expandable-text-box">
                          <p>Build Java microservices.</p>
                          <button data-testid="expandable-text-button">… more</button>
                        </span>
                      </div>
                    </div>
                  `;
                }, 120);
              });
            </script>
            '''
        )
        state = {
            "session_id": "s1",
            "current_card_index": 0,
            "current_page_jobs": [
                {
                    "title": "Backend Engineer",
                    "location": "Bengaluru",
                    "posting_time": "2 minutes ago",
                    "selector": 'div[role="button"][componentkey="job-card-component-ref-2"]',
                }
            ],
        }

        result = await should_apply_node(state)

        self.assertFalse(result["should_apply"])
        self.assertEqual(result["action_status"], "job_skipped")
        self.assertEqual(result["current_job"]["company_name"], "Tata Consultancy Services")
        self.assertEqual(result["current_job"]["description"], "Build Java microservices.")


if __name__ == "__main__":
    unittest.main()

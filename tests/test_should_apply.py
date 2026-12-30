import json
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, Mock, patch

from playwright.async_api import async_playwright

from app.agent.node.should_apply_node import (
    JobSuitabilityDecision,
    evaluate_job,
    extract_job_details,
    should_apply_node,
)

JOB_PAGE_HTML = (Path(__file__).resolve().parents[1] / "data" / "job_page.html").read_text(
    encoding="utf-8"
)


def _mock_llm(is_suitable: bool, reason: str = "Matches profile"):
    structured = Mock()
    structured.ainvoke = AsyncMock(
        return_value=JobSuitabilityDecision(is_suitable=is_suitable, reason=reason)
    )
    fake_llm = Mock()
    fake_llm.with_structured_output = Mock(return_value=structured)
    return fake_llm, structured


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
        fake_llm, structured = _mock_llm(True, "Strong backend match")
        candidate_profile = {
            "full_name": "Alex Candidate",
            "headline": "Backend Engineer",
            "total_years_exp": 2.0,
            "preferred_roles_json": ["Backend Engineer", "SDE II"],
            "skills": [
                {"name": "Python", "category": "Backend", "years_exp": 2.0, "proficiency": "Advanced"},
                {"name": "PostgreSQL", "category": "Database", "years_exp": 2.0, "proficiency": "Intermediate"},
            ],
            "projects": [
                {
                    "name": "API Gateway",
                    "description": "Built a high-throughput FastAPI gateway.",
                    "tech_stack": ["Python", "FastAPI", "Redis"],
                }
            ],
            "experiences": [],
            "educations": [],
        }
        state = {
            "session_id": "s1",
            "resume_context": "RAW RESUME TEXT THAT SHOULD NOT BE SENT",
            "candidate_profile": candidate_profile,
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

        with (
            patch("app.agent.node.should_apply_node.ENABLE_LLM_JOB_EVALUATION", True),
            patch("app.agent.node.should_apply_node.llm", fake_llm),
        ):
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
        structured.ainvoke.assert_awaited_once()
        sent_messages = structured.ainvoke.await_args.args[0]
        system_prompt = sent_messages[0].content
        self.assertIn("candidate_profile", system_prompt)
        self.assertIn("skills", system_prompt)
        self.assertIn("projects", system_prompt)
        self.assertIn("lenient on years of experience", system_prompt.lower())
        payload = json.loads(sent_messages[1].content)
        self.assertEqual(payload["title"], "Product Engineer 2 (SDE II) (4)")
        self.assertIn("About InterviewCall", payload["description"])
        self.assertNotIn("resume", payload)
        self.assertEqual(payload["candidate_profile"], candidate_profile)
        self.assertEqual(payload["candidate_profile"]["skills"], candidate_profile["skills"])
        self.assertEqual(payload["candidate_profile"]["projects"], candidate_profile["projects"])

    async def test_should_apply_fetches_candidate_profile_from_hooks_when_missing_in_state(self):
        await self.page.set_content(JOB_PAGE_HTML)
        fake_llm, structured = _mock_llm(True, "Good fit")
        hook_profile = {
            "total_years_exp": 2.0,
            "skills": [{"name": "Python", "years_exp": 2.0}],
            "projects": [{"name": "Job Bot", "tech_stack": ["Python", "LangGraph"]}],
        }
        fake_hooks = Mock()
        fake_hooks.is_job_already_applied = AsyncMock(return_value=False)
        fake_hooks.evaluate_filters = AsyncMock(return_value=None)
        fake_hooks.get_candidate_profile_dict = AsyncMock(return_value=hook_profile)
        fake_hooks.record_job_evaluated = AsyncMock(return_value=None)
        state = {
            "session_id": "s1",
            "resume_context": "RAW RESUME TEXT THAT SHOULD NOT BE SENT",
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

        with (
            patch("app.agent.node.should_apply_node.get_hooks", return_value=fake_hooks),
            patch("app.agent.node.should_apply_node.ENABLE_LLM_JOB_EVALUATION", True),
            patch("app.agent.node.should_apply_node.llm", fake_llm),
        ):
            result = await should_apply_node(state)

        self.assertTrue(result["should_apply"])
        fake_hooks.get_candidate_profile_dict.assert_awaited_once()
        payload = json.loads(structured.ainvoke.await_args.args[0][1].content)
        self.assertNotIn("resume", payload)
        self.assertEqual(payload["candidate_profile"], hook_profile)

    async def test_should_apply_skips_when_llm_marks_unsuitable(self):
        await self.page.set_content(JOB_PAGE_HTML)
        fake_llm, structured = _mock_llm(False, "Core stack mismatch")
        state = {
            "session_id": "s1",
            "candidate_profile": {"headline": "Java backend engineer."},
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

        with (
            patch("app.agent.node.should_apply_node.ENABLE_LLM_JOB_EVALUATION", True),
            patch("app.agent.node.should_apply_node.llm", fake_llm),
        ):
            result = await should_apply_node(state)

        self.assertFalse(result["should_apply"])
        self.assertEqual(result["action_status"], "job_skipped")
        self.assertFalse(result["current_job"]["accepted"])
        structured.ainvoke.assert_awaited_once()

    async def test_should_apply_skips_excluded_company(self):
        excluded_html = JOB_PAGE_HTML.replace(
            "CS FOR ALL",
            "Tata Consultancy Services Limited",
        )
        await self.page.set_content(excluded_html)
        fake_llm, structured = _mock_llm(True)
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

        with (
            patch("app.agent.node.should_apply_node.ENABLE_LLM_JOB_EVALUATION", True),
            patch("app.agent.node.should_apply_node.llm", fake_llm),
        ):
            result = await should_apply_node(state)

        self.assertFalse(result["should_apply"])
        self.assertEqual(result["action_status"], "job_skipped")
        self.assertEqual(result["current_company"], "Tata Consultancy Services Limited")
        self.assertEqual(result["current_job"]["title"], "Backend Engineer")
        self.assertEqual(result["current_job"]["company_name"], "Tata Consultancy Services Limited")
        self.assertIn("About InterviewCall", result["current_job"]["description"])
        self.assertFalse(result["current_job"]["accepted"])
        structured.ainvoke.assert_not_awaited()

    async def test_evaluate_job_skips_excluded_company_and_title_without_llm(self):
        fake_llm, structured = _mock_llm(True)
        with patch("app.agent.node.should_apply_node.llm", fake_llm):
            self.assertFalse(
                await evaluate_job(
                    title="Senior Java Engineer",
                    location="Remote",
                    posting_time="now",
                    company_name="people prime worldwide",
                )
            )
            self.assertFalse(
                await evaluate_job(
                    title="Frontend Intern",
                    location="Remote",
                    posting_time="now",
                    company_name="CS FOR ALL",
                )
            )
        structured.ainvoke.assert_not_awaited()

    async def test_evaluate_job_uses_llm_decision_for_non_excluded_job(self):
        profile = {
            "total_years_exp": 4.0,
            "skills": [{"name": "Python", "years_exp": 4.0}],
            "projects": [{"name": "API Service", "tech_stack": ["Python", "FastAPI"]}],
        }
        true_llm, true_structured = _mock_llm(True, "Good fit")
        with (
            patch("app.agent.node.should_apply_node.ENABLE_LLM_JOB_EVALUATION", True),
            patch("app.agent.node.should_apply_node.llm", true_llm),
        ):
            self.assertTrue(
                await evaluate_job(
                    title="Backend Engineer",
                    location="Remote",
                    posting_time="now",
                    company_name="CS FOR ALL",
                    description="Build scalable Python APIs.",
                    candidate_profile=profile,
                )
            )
        true_structured.ainvoke.assert_awaited_once()

        false_llm, false_structured = _mock_llm(False, "Requires iOS Swift experience")
        with (
            patch("app.agent.node.should_apply_node.ENABLE_LLM_JOB_EVALUATION", True),
            patch("app.agent.node.should_apply_node.llm", false_llm),
        ):
            self.assertFalse(
                await evaluate_job(
                    title="iOS Engineer",
                    location="Remote",
                    posting_time="now",
                    company_name="CS FOR ALL",
                    description="Build native SwiftUI apps.",
                    candidate_profile=profile,
                )
            )
        false_structured.ainvoke.assert_awaited_once()

    async def test_evaluate_job_skips_llm_when_disabled_by_config(self):
        fake_llm, structured = _mock_llm(False, "Should not be called")
        with (
            patch("app.agent.node.should_apply_node.ENABLE_LLM_JOB_EVALUATION", False),
            patch("app.agent.node.should_apply_node.llm", fake_llm),
        ):
            self.assertTrue(
                await evaluate_job(
                    title="Backend Engineer",
                    location="Remote",
                    posting_time="now",
                    company_name="CS FOR ALL",
                    description="Build scalable Python APIs.",
                )
            )
            self.assertFalse(
                await evaluate_job(
                    title="Frontend Intern",
                    location="Remote",
                    posting_time="now",
                    company_name="CS FOR ALL",
                )
            )
        structured.ainvoke.assert_not_awaited()

    async def test_evaluate_job_raises_when_llm_missing(self):
        with (
            patch("app.agent.node.should_apply_node.ENABLE_LLM_JOB_EVALUATION", True),
            patch("app.agent.node.should_apply_node.llm", None),
        ):
            with self.assertRaises(RuntimeError):
                await evaluate_job(
                    title="Backend Engineer",
                    location="Remote",
                    posting_time="now",
                    company_name="CS FOR ALL",
                    description="Build scalable Python APIs.",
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

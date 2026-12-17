import importlib
import sys
import types
import unittest
from unittest.mock import patch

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


class WorkExperienceFlowTests(unittest.IsolatedAsyncioTestCase):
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

    async def test_work_experience_advances_directly_when_no_delete_experience_appears(self):
        graph_module = _import_graph_with_stub_llm()
        await self.page.set_content('''
            <div role="dialog" id="easy-apply-dialog">
              <div id="step-content">
                <p>Work experience</p>
                <div class="exp-card">Senior Engineer at Acme</div>
              </div>
              <footer>
                <button type="button" id="next-btn">Next</button>
              </footer>
            </div>
            <script>
              document.getElementById('next-btn').addEventListener('click', () => {
                document.getElementById('step-content').innerHTML = '<p>Review your application</p>';
                document.querySelector('footer').innerHTML = '<button type="button">Submit application</button>';
              });
            </script>
        ''')

        initial_state = {
            "session_id": "s1",
            "resume_from_checkpoint": True,
            "work_experience_attempted": False,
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
                "handle_work_experience_node",
                "click_next_node",
                "detect_application_section_node",
            ],
        )
        self.assertFalse(latest_values["work_experience_attempted"])

    async def test_work_experience_deletes_stuck_entry_and_confirms_remove_then_advances(self):
        graph_module = _import_graph_with_stub_llm()
        await self.page.set_content('''
            <div role="dialog" id="easy-apply-dialog">
              <div id="step-content">
                <p>Work experience</p>
                <div id="exp-1">
                  <span>Software Engineer</span>
                  <div id="exp-1-details" style="display:none">
                    <span>This field is required</span>
                    <button type="button" id="delete-exp-1">Delete experience</button>
                  </div>
                </div>
              </div>
              <footer>
                <button type="button" id="next-btn">Next</button>
              </footer>
            </div>
            <script>
              let deleted = false;
              document.getElementById('next-btn').addEventListener('click', () => {
                if (!deleted) {
                  document.getElementById('exp-1-details').style.display = 'block';
                  return;
                }
                document.getElementById('step-content').innerHTML = '<p>Review your application</p>';
                document.querySelector('footer').innerHTML = '<button type="button">Submit application</button>';
              });
              document.getElementById('delete-exp-1').addEventListener('click', () => {
                const modal = document.createElement('div');
                modal.setAttribute('role', 'dialog');
                modal.id = 'confirm-remove-modal';
                modal.innerHTML = '<h4>Remove from your application?</h4><button type="button" id="confirm-remove">Remove</button><button type="button">Cancel</button>';
                document.body.appendChild(modal);
                document.getElementById('confirm-remove').addEventListener('click', () => {
                  deleted = true;
                  document.getElementById('exp-1').remove();
                  modal.remove();
                });
              });
            </script>
        ''')

        initial_state = {
            "session_id": "s1",
            "resume_from_checkpoint": True,
            "work_experience_attempted": False,
        }

        visited_nodes = []
        node_outputs = []
        latest_values = {}
        async for chunk in graph_module.graph.astream(initial_state, stream_mode="updates"):
            for node_name, update in chunk.items():
                visited_nodes.append(node_name)
                node_outputs.append((node_name, update))
                if isinstance(update, dict):
                    latest_values.update(update)
            if visited_nodes[-1] == "detect_application_section_node" and latest_values.get("current_form_step") == "review_application":
                break

        self.assertEqual(
            visited_nodes,
            [
                "detect_application_section_node",
                "handle_work_experience_node",
                "click_next_node",
                "detect_application_section_node",
                "handle_work_experience_node",
                "click_next_node",
                "detect_application_section_node",
            ],
        )
        work_exp_statuses = [
            update["action_status"]
            for name, update in node_outputs
            if name == "handle_work_experience_node"
        ]
        self.assertEqual(work_exp_statuses, ["work_experience_verified", "work_experience_deleted"])
        self.assertEqual(await self.page.locator("#exp-1").count(), 0)
        self.assertEqual(await self.page.locator("#confirm-remove-modal").count(), 0)
        self.assertFalse(latest_values["work_experience_attempted"])

    async def test_work_experience_stuck_without_delete_button_pauses_for_human_input(self):
        graph_module = _import_graph_with_stub_llm()
        await self.page.set_content('''
            <div role="dialog" id="easy-apply-dialog">
              <div id="step-content">
                <p>Work experience</p>
              </div>
              <footer>
                <button type="button" id="next-btn">Next</button>
              </footer>
            </div>
        ''')

        initial_state = {
            "session_id": "s1",
            "resume_from_checkpoint": True,
            "work_experience_attempted": False,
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
                "handle_work_experience_node",
                "click_next_node",
                "detect_application_section_node",
                "handle_work_experience_node",
                "wait_for_human_input_node",
            ],
        )


if __name__ == "__main__":
    unittest.main()

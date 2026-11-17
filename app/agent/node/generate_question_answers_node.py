import json
from pydantic import BaseModel, Field
from langchain_core.messages import SystemMessage, HumanMessage
from app.agent.llm import llm


class QuestionAnswer(BaseModel):
    text: str = Field(default="", description="Text answer for a free text input")
    selected_option_ids: list[str] = Field(default_factory=list, description="Exact IDs of selected options")
    unresolved: bool = Field(default=False, description="True when no honest answer can be inferred")


async def generate_question_answers_node(state):
    if llm is None:
        raise RuntimeError("LLM is not configured.")
    model = llm.with_structured_output(QuestionAnswer)
    generated = []
    history = dict(state.get("application_answers", {}))
    for question in state.get("additional_questions", []):
        controls = question["controls"]
        if all(c["disabled"] for c in controls):
            generated.append(None); continue
        if any(c["checked"] for c in controls) or all(c["value"].strip() for c in controls if c["type"] not in ("radio", "checkbox")) and all(c["type"] not in ("radio", "checkbox") for c in controls):
            generated.append(None); continue
        options = []
        for c in controls:
            if c["type"] in ("radio", "checkbox") and not c["disabled"]:
                options.append({"id": c["id"], "label": c["label"]})
            options.extend({"id": o["id"], "label": o["label"]} for o in c["options"] if not o["disabled"])
        payload = {"resume": state.get("resume_context", ""), "question": question["question"], "controls": controls, "available_options": options, "previous_answers": history}
        response = await model.ainvoke([SystemMessage(content=state["answer_system_prompt"]), HumanMessage(content=json.dumps(payload, ensure_ascii=False))])
        if response.unresolved:
            raise RuntimeError(f"Cannot determine an accurate answer for: {question['question']}")
        valid = {o["id"] for o in options}
        if any(option not in valid for option in response.selected_option_ids):
            raise RuntimeError(f"LLM returned an invalid option for: {question['question']}")
        generated.append(response.model_dump())
        history[question["question"]] = {"text": response.text, "options": [o["label"] for o in options if o["id"] in response.selected_option_ids]}
    return {"generated_answers": generated, "application_answers": history, "action_status": "answers_generated", "error": None}

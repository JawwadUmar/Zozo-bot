from typing import TypedDict, Optional, Any

class ApplicationState(TypedDict):
    # Browser reference
    session_id: str

    # Pagination & Page State
    job_link: str
    start: int
    current_page: int
    is_search_page: bool
    total_cards_on_page: int
    current_card_index: int
    current_page_jobs: list[dict[str, Any]]
    processed_jobs: list[dict[str, Any]]
    should_apply: bool
    has_next_page: bool

    # Current Job Context
    current_job_title: Optional[str]
    current_company: Optional[str]
    applied_count: int

    # Control Flags
    daily_limit_reached: bool

    # Application data
    user_profile: dict
    resume_path: str
    is_logged_in: bool
    search_query: str
    jobs: list
    current_job: dict

    # Form data
    current_form_step: Optional[str]
    form_fields: list
    contact_info_fields: list[dict[str, Any]]
    additional_questions: list[dict[str, Any]]
    resume_context: str
    answer_system_prompt: str
    generated_answers: list[dict[str, Any]]
    review_details: dict[str, Any]
    application_answers: dict
    rejected_question_answers: dict[str, list[str]]

    # Recovery
    recovery_request: Optional[dict]
    recovery_result: Optional[dict]

    # Execution tracking
    action_status: str
    application_status: str
    error: Optional[str]
    failed_node: Optional[str]
    human_action: str
    resume_from_checkpoint: bool

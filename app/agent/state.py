from typing import Any, Optional, TypedDict


class ApplicationState(TypedDict, total=False):
    # Browser reference
    session_id: str

    # Run control & DB context
    bot_run_id: Optional[int]
    is_dry_run: bool
    max_applications: Optional[int]
    stop_requested: bool
    active_application_id: Optional[int]
    candidate_profile: dict[str, Any]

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
    current_company: Optional[str]
    applied_count: int

    # Application data
    resume_path: str
    is_logged_in: bool
    jobs: list
    current_job: dict

    # Form data
    current_form_step: Optional[str]
    contact_info_fields: list[dict[str, Any]]
    additional_questions: list[dict[str, Any]]
    resume_context: str
    answer_system_prompt: str
    generated_answers: list[dict[str, Any]]
    review_details: dict[str, Any]
    application_answers: dict
    work_experience_attempted: bool
    work_experience_questions_signature: Optional[str]

    # Execution tracking
    action_status: str
    application_status: str
    error: Optional[str]
    failed_node: Optional[str]
    human_action: str
    resume_from_checkpoint: bool

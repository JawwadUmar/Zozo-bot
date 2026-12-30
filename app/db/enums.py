from enum import Enum


class RunStatus(str, Enum):
    QUEUED = "queued"
    RUNNING = "running"
    PAUSED_HITL = "paused_hitl"
    STOPPING = "stopping"
    COMPLETED = "completed"
    FAILED = "failed"
    STOPPED = "stopped"


class ApplicationSource(str, Enum):
    BOT = "bot"
    MANUAL = "manual"


class ApplicationStatus(str, Enum):
    DISCOVERED = "discovered"
    SKIPPED = "skipped"
    IN_PROGRESS = "in_progress"
    SUBMITTED = "submitted"
    FAILED = "failed"
    MANUAL_REVIEW = "manual_review"
    INTERVIEW = "interview"
    REJECTED = "rejected"
    OFFER = "offer"
    WITHDRAWN = "withdrawn"


class ConnectionStatus(str, Enum):
    NONE = "none"
    PENDING = "pending"
    CONNECTED = "connected"
    IGNORED = "ignored"


class AnswerSource(str, Enum):
    LLM = "llm"
    CONSENT_AUTO = "consent_auto"
    MANUAL = "manual"
    PROFILE_DEFAULT = "profile_default"


class FilterRuleType(str, Enum):
    EXCLUDED_COMPANY = "excluded_company"
    EXCLUDED_TITLE_KEYWORD = "excluded_title_keyword"
    EXCLUDED_DESCRIPTION_KEYWORD = "excluded_description_keyword"
    REQUIRED_KEYWORD = "required_keyword"
    PREFERRED_KEYWORD = "preferred_keyword"


class FilterMatchMode(str, Enum):
    CONTAINS = "contains"
    EXACT = "exact"
    REGEX = "regex"


class ParseStatus(str, Enum):
    PENDING = "pending"
    PARSING = "parsing"
    PARSED = "parsed"
    FAILED = "failed"


class CheckpointStatus(str, Enum):
    PENDING = "pending"
    RESOLVED = "resolved"
    EXPIRED = "expired"


class CheckpointAction(str, Enum):
    RESUME = "resume"
    SKIP_JOB = "skip_job"
    EXIT = "exit"

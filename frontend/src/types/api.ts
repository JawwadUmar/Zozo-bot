export interface HealthStatus {
  status: string;
  db_connected: boolean;
  db_error: string | null;
  has_linkedin_credentials: boolean;
  llm_provider?: "groq" | "gemini" | string;
  has_groq_api_key: boolean;
  has_gemini_api_key?: boolean;
  has_llm_api_key?: boolean;
  missing_credentials: string[];
  has_profile: boolean;
  has_active_resume: boolean;
  active_run_id: number | null;
  active_run_status: string | null;
}

export interface DashboardSummary {
  total_discovered: number;
  total_submitted: number;
  applied_today: number;
  avg_daily_7d: number;
  skipped_total: number;
  failed_total: number;
  interviews_total: number;
  offers_total: number;
  acceptance_rate_pct: number;
  response_rate_pct: number;
  daily_goal: number;
  daily_goal_progress_pct: number;
  window_days: number;
  window_submitted: number;
  window_skipped: number;
  active_run_id: number | null;
  active_run_status: string | null;
}

export interface DailyTrendPoint {
  date: string;
  submitted: number;
  manual: number;
  skipped: number;
  failed: number;
  discovered: number;
}

export interface DashboardBreakdowns {
  status_breakdown: { status: string; count: number }[];
  skip_reasons: { reason: string; count: number }[];
  top_companies: { company: string; count: number }[];
  recent_applications: {
    id: number;
    job_title: string;
    company_name_raw: string;
    status: string;
    source: string;
    discovered_at: string;
    applied_at: string | null;
  }[];
}

export interface ApplicationListItem {
  id: number;
  bot_run_id: number | null;
  company_id: number | null;
  linkedin_job_id: string | null;
  job_title: string;
  company_name_raw: string;
  job_url: string | null;
  location: string | null;
  posting_time_raw: string | null;
  source: string;
  status: string;
  skip_reason: string | null;
  llm_is_suitable: boolean | null;
  recruiter_name: string | null;
  connection_status: string;
  discovered_at: string;
  applied_at: string | null;
  applied_date: string | null;
  updated_at: string;
}

export interface ApplicationAnswer {
  id: number;
  question_text: string;
  field_type: string;
  expected_type: string | null;
  required: boolean;
  answer_text: string | null;
  selected_options_json: string[] | null;
  source: string;
  created_at: string;
}

export interface ApplicationStatusHistory {
  id: number;
  from_status: string | null;
  to_status: string;
  changed_by: string;
  note: string | null;
  changed_at: string;
}

export interface ApplicationDetail extends ApplicationListItem {
  job_description: string | null;
  skip_detail: string | null;
  llm_reason: string | null;
  follow_company: boolean | null;
  recruiter_profile_url: string | null;
  connection_note: string | null;
  notes: string | null;
  answers: ApplicationAnswer[];
  status_history: ApplicationStatusHistory[];
}

export interface PaginatedApplications {
  items: ApplicationListItem[];
  total: number;
  page: number;
  page_size: number;
}

export interface BotRun {
  id: number;
  status: string;
  search_url: string;
  is_dry_run: boolean;
  max_applications: number | null;
  pid: number | null;
  pages_scanned: number;
  jobs_discovered: number;
  jobs_submitted: number;
  jobs_skipped: number;
  jobs_failed: number;
  config_snapshot_json: Record<string, unknown> | null;
  exit_reason: string | null;
  started_at: string;
  ended_at: string | null;
  heartbeat_at: string | null;
}

export interface HumanCheckpoint {
  id: number;
  bot_run_id: number;
  application_id: number | null;
  failed_node: string | null;
  checkpoint_type: string;
  reason: string;
  status: string;
  resolution_action: string | null;
  created_at: string;
  resolved_at: string | null;
}

export interface ActiveRunState {
  active_run: BotRun | null;
  pending_checkpoint: HumanCheckpoint | null;
}

export interface RunLogEntry {
  id?: number;
  bot_run_id: number | null;
  application_id?: number | null;
  timestamp: string;
  level: string;
  logger_name: string;
  node_name: string | null;
  message: string;
}

export interface FilterRule {
  id: number;
  rule_type: string;
  pattern: string;
  match_mode: string;
  is_active: boolean;
  notes: string | null;
}

export interface SettingItem {
  key: string;
  value: string | null;
  is_set: boolean;
  masked_hint: string | null;
  value_type: string;
  category: string;
  is_secret: boolean;
  sync_to_env: boolean;
  env_var_name: string | null;
  description: string;
  requires_restart: boolean;
  updated_at: string;
}

export interface CandidateSkill {
  id?: number;
  name: string;
  category?: string | null;
  years_exp?: number | null;
  proficiency?: string | null;
  source?: string;
}

export interface CandidateExperience {
  id?: number;
  company: string;
  title: string;
  location?: string | null;
  start_date: string;
  end_date?: string | null;
  is_current: boolean;
  description: string;
  highlights_json?: string[] | null;
  sort_order?: number;
  source?: string;
}

export interface CandidateProject {
  id?: number;
  name: string;
  description: string;
  tech_stack_json?: string[] | null;
  project_url?: string | null;
  repo_url?: string | null;
  sort_order?: number;
  source?: string;
}

export interface CandidateEducation {
  id?: number;
  institution: string;
  degree: string;
  field_of_study?: string | null;
  start_year?: number | null;
  end_year?: number | null;
  grade?: string | null;
  source?: string;
}

export interface CandidateProfile {
  id: number;
  label: string;
  is_active: boolean;
  full_name: string;
  email: string;
  phone: string;
  location: string;
  headline: string;
  summary: string;
  linkedin_url: string;
  github_url: string;
  portfolio_url: string;
  total_years_exp: number | null;
  current_ctc: number | null;
  expected_ctc: number | null;
  ctc_currency: string;
  ctc_period: string;
  notice_period_days: number | null;
  notice_period_label: string | null;
  serving_notice: boolean;
  willing_to_relocate: boolean;
  open_to_shifts: boolean;
  work_authorization: string | null;
  preferred_work_modes_json: string[] | null;
  preferred_locations_json: string[] | null;
  preferred_tech_stack_json: string[] | null;
  preferred_roles_json: string[] | null;
  skill_self_rating_default: number | null;
  custom_qa_rules: string | null;
  use_custom_prompt_override: boolean;
  custom_prompt_override: string | null;
  field_sources_json: Record<string, string> | null;
  updated_at: string;
  skills: CandidateSkill[];
  experiences: CandidateExperience[];
  projects: CandidateProject[];
  educations: CandidateEducation[];
}

export interface ResumeItem {
  id: number;
  profile_id: number;
  original_filename: string;
  sha256_hash: string;
  mime_type: string;
  file_size_bytes: number;
  parse_status: string;
  parse_error: string | null;
  llm_model_used: string | null;
  is_active: boolean;
  uploaded_at: string;
  has_extracted_text: boolean;
}

export interface ResumeParseDiffField {
  field: string;
  label: string;
  current_value: unknown;
  extracted_value: unknown;
  current_source: string | null;
  recommended_apply: boolean;
}

export interface ResumeParsePreview {
  resume_id: number;
  parse_status: string;
  llm_model_used: string | null;
  warning: string | null;
  scalar_diffs: ResumeParseDiffField[];
  extracted_skills_count: number;
  extracted_experiences_count: number;
  extracted_projects_count: number;
  extracted_educations_count: number;
  parsed_data: Record<string, unknown>;
}

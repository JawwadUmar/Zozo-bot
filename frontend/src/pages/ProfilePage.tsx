import { useEffect, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  CheckCircle2,
  Download,
  FileText,
  Plus,
  Save,
  Sparkles,
  Trash2,
  Upload,
  X,
} from "lucide-react";
import { apiFetch } from "@/api/client";
import type {
  CandidateProfile,
  ResumeItem,
  ResumeParsePreview,
} from "@/types/api";
import { EmptyState, PageHeader, SectionLabel, TerminalDots } from "@/components/ui";

type ProfileTab = "basics" | "experience" | "preferences" | "prompt";

export function ProfilePage() {
  const queryClient = useQueryClient();
  const [tab, setTab] = useState<ProfileTab>("basics");
  const [form, setForm] = useState<Partial<CandidateProfile>>({});
  const [skillInput, setSkillInput] = useState("");
  const [stackInput, setStackInput] = useState("");
  const [roleInput, setRoleInput] = useState("");
  const [savedMsg, setSavedMsg] = useState<string | null>(null);

  const [mergePreview, setMergePreview] = useState<ResumeParsePreview | null>(null);
  const [selectedFields, setSelectedFields] = useState<string[]>([]);
  const [applyCollections, setApplyCollections] = useState({
    apply_skills: true,
    apply_experiences: true,
    apply_projects: true,
    apply_educations: true,
  });

  const { data: profile } = useQuery({
    queryKey: ["profile"],
    queryFn: () => apiFetch<CandidateProfile>("/profile"),
  });

  const { data: resumes = [] } = useQuery({
    queryKey: ["resumes"],
    queryFn: () => apiFetch<ResumeItem[]>("/resumes"),
  });

  const { data: promptPreview, refetch: refetchPrompt } = useQuery({
    queryKey: ["profile", "prompt-preview"],
    queryFn: () => apiFetch<{ prompt: string; is_override: boolean }>("/profile/prompt-preview"),
  });

  useEffect(() => {
    if (profile) {
      setForm(profile);
    }
  }, [profile]);

  const saveMut = useMutation({
    mutationFn: () =>
      apiFetch<CandidateProfile>("/profile", {
        method: "PUT",
        body: JSON.stringify({
          full_name: form.full_name,
          email: form.email,
          phone: form.phone,
          location: form.location,
          headline: form.headline,
          summary: form.summary,
          linkedin_url: form.linkedin_url,
          github_url: form.github_url,
          portfolio_url: form.portfolio_url,
          total_years_exp: form.total_years_exp,
          current_ctc: form.current_ctc,
          expected_ctc: form.expected_ctc,
          ctc_currency: form.ctc_currency,
          ctc_period: form.ctc_period,
          notice_period_days: form.notice_period_days,
          notice_period_label: form.notice_period_label,
          serving_notice: form.serving_notice,
          willing_to_relocate: form.willing_to_relocate,
          open_to_shifts: form.open_to_shifts,
          work_authorization: form.work_authorization,
          preferred_tech_stack_json: form.preferred_tech_stack_json,
          preferred_roles_json: form.preferred_roles_json,
          preferred_work_modes_json: form.preferred_work_modes_json,
          skill_self_rating_default: form.skill_self_rating_default,
          custom_qa_rules: form.custom_qa_rules,
          use_custom_prompt_override: form.use_custom_prompt_override,
          custom_prompt_override: form.custom_prompt_override,
          skills: form.skills,
          experiences: form.experiences,
          projects: form.projects,
          educations: form.educations,
        }),
      }),
    onSuccess: () => {
      setSavedMsg("Profile saved & system prompt updated.");
      setTimeout(() => setSavedMsg(null), 3500);
      queryClient.invalidateQueries({ queryKey: ["profile"] });
      refetchPrompt();
    },
  });

  const uploadMut = useMutation({
    mutationFn: (file: File) => {
      const fd = new FormData();
      fd.append("file", file);
      return apiFetch<ResumeItem>("/resumes?activate=true", { method: "POST", body: fd });
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["resumes"] });
      queryClient.invalidateQueries({ queryKey: ["health"] });
    },
  });

  const parseMut = useMutation({
    mutationFn: (resumeId: number) =>
      apiFetch<ResumeParsePreview>(`/resumes/${resumeId}/parse`, { method: "POST" }),
    onSuccess: (preview) => {
      setMergePreview(preview);
      setSelectedFields(
        preview.scalar_diffs.filter((d) => d.recommended_apply).map((d) => d.field)
      );
    },
  });

  const applyParseMut = useMutation({
    mutationFn: () => {
      if (!mergePreview) throw new Error("No preview");
      return apiFetch<CandidateProfile>(`/resumes/${mergePreview.resume_id}/apply-parse`, {
        method: "POST",
        body: JSON.stringify({
          selected_fields: selectedFields,
          ...applyCollections,
        }),
      });
    },
    onSuccess: () => {
      setMergePreview(null);
      queryClient.invalidateQueries({ queryKey: ["profile"] });
      refetchPrompt();
    },
  });

  const activateMut = useMutation({
    mutationFn: (id: number) => apiFetch(`/resumes/${id}/activate`, { method: "POST" }),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["resumes"] }),
  });

  const deleteResumeMut = useMutation({
    mutationFn: (id: number) => apiFetch(`/resumes/${id}`, { method: "DELETE" }),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["resumes"] }),
  });

  const sourceBadge = (field: string) => {
    const src = profile?.field_sources_json?.[field];
    if (!src) return null;
    const isManual = src === "manual";
    return (
      <span
        className="font-mono-ui ml-2 rounded-[2px] border px-1.5 py-[1px] text-[9.5px] font-medium uppercase tracking-[0.08em]"
        style={
          isManual
            ? {
                backgroundColor: "var(--violet-soft)",
                color: "var(--violet)",
                borderColor: "rgba(139,108,255,0.3)",
              }
            : {
                backgroundColor: "var(--ok-bg)",
                color: "var(--ok)",
                borderColor: "var(--ok-line)",
              }
        }
      >
        {src}
      </span>
    );
  };

  return (
    <div className="space-y-6">
      <PageHeader
        tag="Candidate"
        title="Candidate Profile & Resume"
        description="Upload your resume for AI extraction, review non-destructive merges, and manage manual preferences."
        actions={
          <button
            type="button"
            disabled={saveMut.isPending}
            onClick={() => saveMut.mutate()}
            className="btn-solid"
          >
            <Save className="h-3.5 w-3.5" />
            {saveMut.isPending ? "Saving..." : "Save Profile"}
          </button>
        }
      />

      {savedMsg && (
        <div
          className="flex items-center gap-2 rounded-[4px] border px-4 py-2.5 text-[12.5px] font-medium"
          style={{
            backgroundColor: "var(--ok-bg)",
            borderColor: "var(--ok-line)",
            color: "var(--ok)",
          }}
        >
          <CheckCircle2 className="h-4 w-4 shrink-0" />
          {savedMsg}
        </div>
      )}

      {/* Resume Upload & Versions Card */}
      <div className="panel overflow-hidden">
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-[var(--line)] bg-[var(--surface-2)]/50 px-5 py-4">
          <div className="min-w-0">
            <h2 className="text-[14px] font-medium text-[var(--ink-strong)]">
              Resumes (PDF / DOCX)
            </h2>
            <p className="mt-0.5 text-[12.5px] text-[var(--ink-muted)]">
              Active resume text is used automatically during job evaluation and question answering.
            </p>
          </div>
          <label className="btn-ghost cursor-pointer">
            <Upload className="h-3.5 w-3.5 text-[var(--coral)]" />
            {uploadMut.isPending ? "Uploading..." : "Upload Resume"}
            <input
              type="file"
              accept=".pdf,.docx"
              className="hidden"
              onChange={(e) => {
                const file = e.target.files?.[0];
                if (file) uploadMut.mutate(file);
                e.target.value = "";
              }}
            />
          </label>
        </div>

        {uploadMut.isError && (
          <p className="border-b border-[var(--bad-line)] bg-[var(--bad-bg)] px-5 py-2 text-[12px] text-[var(--bad)]">
            {uploadMut.error.message}
          </p>
        )}

        <div className="divide-y divide-[var(--line)] px-5">
          {resumes.length === 0 ? (
            <EmptyState
              icon={<FileText className="h-6 w-6" />}
              message="No resume uploaded yet."
              hint="Upload a PDF or DOCX to extract skills, roles, and projects with AI."
            />
          ) : (
            resumes.map((r) => (
              <div
                key={r.id}
                className="flex flex-wrap items-center justify-between gap-3 py-3.5"
              >
                <div className="flex min-w-0 items-center gap-3">
                  <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-[4px] border border-[var(--line-strong)] bg-[var(--surface-2)] text-[var(--coral)]">
                    <FileText className="h-4 w-4" />
                  </div>
                  <div className="min-w-0">
                    <div className="flex flex-wrap items-center gap-2 text-[13.5px] font-medium text-[var(--ink-strong)]">
                      <span className="truncate">{r.original_filename}</span>
                      {r.is_active && (
                        <span
                          className="font-mono-ui rounded-[2px] border px-1.5 py-[1px] text-[9.5px] font-semibold uppercase tracking-[0.08em]"
                          style={{
                            backgroundColor: "var(--ok-bg)",
                            color: "var(--ok)",
                            borderColor: "var(--ok-line)",
                          }}
                        >
                          Active
                        </span>
                      )}
                    </div>
                    <div className="font-mono-ui mt-0.5 text-[11px] text-[var(--ink-subtle)] tabular-nums">
                      {(r.file_size_bytes / 1024).toFixed(1)} KB · Parse: {r.parse_status}
                    </div>
                  </div>
                </div>
                <div className="flex flex-wrap items-center gap-2">
                  <button
                    type="button"
                    disabled={parseMut.isPending}
                    onClick={() => parseMut.mutate(r.id)}
                    className="btn-solid btn-sm"
                  >
                    <Sparkles className="h-3 w-3" />
                    {parseMut.isPending ? "Parsing..." : "Parse with AI"}
                  </button>
                  {!r.is_active && (
                    <button
                      type="button"
                      onClick={() => activateMut.mutate(r.id)}
                      className="btn-ghost btn-sm"
                    >
                      Set Active
                    </button>
                  )}
                  <a
                    href={`/api/resumes/${r.id}/download`}
                    className="inline-flex h-[30px] w-[30px] items-center justify-center rounded-[4px] border border-[var(--line-strong)] bg-[var(--surface)] text-[var(--ink-muted)] transition-colors hover:border-[var(--line-hover)] hover:text-[var(--ink-strong)]"
                    title="Download"
                    aria-label={`Download ${r.original_filename}`}
                  >
                    <Download className="h-3.5 w-3.5" />
                  </a>
                  <button
                    type="button"
                    onClick={() => deleteResumeMut.mutate(r.id)}
                    className="inline-flex h-[30px] w-[30px] items-center justify-center rounded-[4px] border border-[var(--bad-line)] bg-[var(--bad-bg)] text-[var(--bad)] transition-colors hover:bg-[var(--bad)] hover:text-white"
                    title="Delete"
                    aria-label={`Delete ${r.original_filename}`}
                  >
                    <Trash2 className="h-3.5 w-3.5" />
                  </button>
                </div>
              </div>
            ))
          )}
        </div>
      </div>

      {/* Tabbed Profile Editor */}
      <div className="panel overflow-hidden">
        <div className="flex overflow-x-auto border-b border-[var(--line-strong)] bg-[var(--surface-2)]/40 px-4">
          {(
            [
              ["basics", "Basics & Links"],
              ["experience", "Skills, Experience & Projects"],
              ["preferences", "Manual Preferences & Rules"],
              ["prompt", "LLM Prompt Preview"],
            ] as [ProfileTab, string][]
          ).map(([id, label]) => {
            const active = tab === id;
            return (
              <button
                key={id}
                type="button"
                onClick={() => setTab(id)}
                className={`relative shrink-0 whitespace-nowrap px-4 py-3 text-[13px] transition-colors ${
                  active
                    ? "font-medium text-[var(--ink-strong)]"
                    : "text-[var(--ink-subtle)] hover:text-[var(--ink-strong)]"
                }`}
              >
                {label}
                {active && (
                  <span
                    aria-hidden="true"
                    className="absolute bottom-0 left-3 right-3 h-[2px] bg-[var(--coral)]"
                  />
                )}
              </button>
            );
          })}
        </div>

        <div className="p-5 sm:p-6">
          {tab === "basics" && (
            <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
              {[
                ["full_name", "Full Name"],
                ["email", "Email"],
                ["phone", "Phone Number"],
                ["location", "City / Location"],
                ["headline", "Professional Headline"],
                ["linkedin_url", "LinkedIn Profile URL"],
                ["github_url", "GitHub Profile URL"],
                ["portfolio_url", "Portfolio / Website"],
              ].map(([key, label]) => (
                <div key={key} className="space-y-1.5">
                  <label className="font-mono-ui flex items-center text-[10.5px] font-medium uppercase tracking-[0.09em] text-[var(--ink-subtle)]">
                    {label}
                    {sourceBadge(key)}
                  </label>
                  <input
                    type="text"
                    value={String((form as Record<string, unknown>)[key] ?? "")}
                    onChange={(e) => setForm({ ...form, [key]: e.target.value })}
                    className="input-ui"
                  />
                </div>
              ))}
              <div className="space-y-1.5">
                <label className="font-mono-ui flex items-center text-[10.5px] font-medium uppercase tracking-[0.09em] text-[var(--ink-subtle)]">
                  Total Years of Experience
                  {sourceBadge("total_years_exp")}
                </label>
                <input
                  type="number"
                  step="0.5"
                  value={form.total_years_exp ?? ""}
                  onChange={(e) =>
                    setForm({
                      ...form,
                      total_years_exp: e.target.value ? Number(e.target.value) : null,
                    })
                  }
                  className="input-ui tabular-nums"
                />
              </div>
              <div className="space-y-1.5 md:col-span-2">
                <label className="font-mono-ui flex items-center text-[10.5px] font-medium uppercase tracking-[0.09em] text-[var(--ink-subtle)]">
                  Summary
                  {sourceBadge("summary")}
                </label>
                <textarea
                  rows={3}
                  value={form.summary ?? ""}
                  onChange={(e) => setForm({ ...form, summary: e.target.value })}
                  className="textarea-ui"
                />
              </div>
            </div>
          )}

          {tab === "experience" && (
            <div className="space-y-7">
              {/* Skills */}
              <div className="space-y-3">
                <div className="flex items-center justify-between border-b border-[var(--line)] pb-2">
                  <h3 className="text-[14px] font-medium text-[var(--ink-strong)]">Skills</h3>
                  <SectionLabel>{(form.skills ?? []).length} total</SectionLabel>
                </div>
                <div className="flex flex-wrap gap-1.5">
                  {(form.skills ?? []).map((s, idx) => (
                    <span
                      key={`${s.name}-${idx}`}
                      className="font-mono-ui inline-flex items-center gap-1.5 rounded-[3px] border border-[var(--line-strong)] bg-[var(--surface-2)] px-2.5 py-1 text-[11.5px] text-[var(--ink)]"
                    >
                      {s.name}
                      <button
                        type="button"
                        onClick={() =>
                          setForm({
                            ...form,
                            skills: (form.skills ?? []).filter((_, i) => i !== idx),
                          })
                        }
                        className="text-[var(--ink-faint)] transition-colors hover:text-[var(--bad)]"
                        aria-label={`Remove ${s.name}`}
                      >
                        <X className="h-3 w-3" />
                      </button>
                    </span>
                  ))}
                </div>
                <div className="flex flex-wrap gap-2">
                  <input
                    value={skillInput}
                    onChange={(e) => setSkillInput(e.target.value)}
                    placeholder="Add skill (e.g. FastAPI)"
                    className="input-ui max-w-xs"
                  />
                  <button
                    type="button"
                    onClick={() => {
                      if (!skillInput.trim()) return;
                      setForm({
                        ...form,
                        skills: [
                          ...(form.skills ?? []),
                          { name: skillInput.trim(), source: "manual" },
                        ],
                      });
                      setSkillInput("");
                    }}
                    className="btn-ghost"
                  >
                    <Plus className="h-3.5 w-3.5" /> Add
                  </button>
                </div>
              </div>

              {/* Work Experience */}
              <div className="space-y-3">
                <div className="flex items-center justify-between border-b border-[var(--line)] pb-2">
                  <h3 className="text-[14px] font-medium text-[var(--ink-strong)]">
                    Work Experience
                  </h3>
                  <button
                    type="button"
                    onClick={() =>
                      setForm({
                        ...form,
                        experiences: [
                          ...(form.experiences ?? []),
                          {
                            company: "",
                            title: "",
                            start_date: "",
                            end_date: "",
                            is_current: false,
                            description: "",
                            source: "manual",
                          },
                        ],
                      })
                    }
                    className="btn-ghost btn-sm"
                  >
                    <Plus className="h-3 w-3" /> Add Role
                  </button>
                </div>
                <div className="space-y-3">
                  {(form.experiences ?? []).map((exp, idx) => (
                    <div
                      key={idx}
                      className="grid grid-cols-1 gap-2.5 rounded-[4px] border border-[var(--line-strong)] bg-[var(--surface-2)]/40 p-3.5 md:grid-cols-2"
                    >
                      <input
                        placeholder="Title"
                        value={exp.title}
                        onChange={(e) => {
                          const next = [...(form.experiences ?? [])];
                          next[idx] = { ...exp, title: e.target.value };
                          setForm({ ...form, experiences: next });
                        }}
                        className="input-ui"
                      />
                      <input
                        placeholder="Company"
                        value={exp.company}
                        onChange={(e) => {
                          const next = [...(form.experiences ?? [])];
                          next[idx] = { ...exp, company: e.target.value };
                          setForm({ ...form, experiences: next });
                        }}
                        className="input-ui"
                      />
                      <input
                        placeholder="Start Date (e.g. 2022-01)"
                        value={exp.start_date}
                        onChange={(e) => {
                          const next = [...(form.experiences ?? [])];
                          next[idx] = { ...exp, start_date: e.target.value };
                          setForm({ ...form, experiences: next });
                        }}
                        className="input-ui"
                      />
                      <div className="flex items-center gap-2">
                        <input
                          placeholder="End Date"
                          value={exp.end_date ?? ""}
                          onChange={(e) => {
                            const next = [...(form.experiences ?? [])];
                            next[idx] = { ...exp, end_date: e.target.value };
                            setForm({ ...form, experiences: next });
                          }}
                          className="input-ui flex-1"
                        />
                        <button
                          type="button"
                          onClick={() =>
                            setForm({
                              ...form,
                              experiences: (form.experiences ?? []).filter((_, i) => i !== idx),
                            })
                          }
                          className="inline-flex h-9 w-9 shrink-0 items-center justify-center rounded-[4px] border border-[var(--bad-line)] bg-[var(--bad-bg)] text-[var(--bad)] hover:bg-[var(--bad)] hover:text-white"
                          aria-label="Remove role"
                        >
                          <Trash2 className="h-3.5 w-3.5" />
                        </button>
                      </div>
                    </div>
                  ))}
                </div>
              </div>

              {/* Projects */}
              <div className="space-y-3">
                <div className="flex items-center justify-between border-b border-[var(--line)] pb-2">
                  <h3 className="text-[14px] font-medium text-[var(--ink-strong)]">Projects</h3>
                  <button
                    type="button"
                    onClick={() =>
                      setForm({
                        ...form,
                        projects: [
                          ...(form.projects ?? []),
                          { name: "", description: "", source: "manual" },
                        ],
                      })
                    }
                    className="btn-ghost btn-sm"
                  >
                    <Plus className="h-3 w-3" /> Add Project
                  </button>
                </div>
                <div className="space-y-3">
                  {(form.projects ?? []).map((proj, idx) => (
                    <div
                      key={idx}
                      className="space-y-2.5 rounded-[4px] border border-[var(--line-strong)] bg-[var(--surface-2)]/40 p-3.5"
                    >
                      <div className="flex items-center gap-2">
                        <input
                          placeholder="Project Name"
                          value={proj.name}
                          onChange={(e) => {
                            const next = [...(form.projects ?? [])];
                            next[idx] = { ...proj, name: e.target.value };
                            setForm({ ...form, projects: next });
                          }}
                          className="input-ui flex-1"
                        />
                        <button
                          type="button"
                          onClick={() =>
                            setForm({
                              ...form,
                              projects: (form.projects ?? []).filter((_, i) => i !== idx),
                            })
                          }
                          className="inline-flex h-9 w-9 shrink-0 items-center justify-center rounded-[4px] border border-[var(--bad-line)] bg-[var(--bad-bg)] text-[var(--bad)] hover:bg-[var(--bad)] hover:text-white"
                          aria-label="Remove project"
                        >
                          <Trash2 className="h-3.5 w-3.5" />
                        </button>
                      </div>
                      <textarea
                        rows={2}
                        placeholder="Project description"
                        value={proj.description}
                        onChange={(e) => {
                          const next = [...(form.projects ?? [])];
                          next[idx] = { ...proj, description: e.target.value };
                          setForm({ ...form, projects: next });
                        }}
                        className="textarea-ui text-[12.5px]"
                      />
                    </div>
                  ))}
                </div>
              </div>
            </div>
          )}

          {tab === "preferences" && (
            <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
              <div className="space-y-1.5">
                <label className="font-mono-ui block text-[10.5px] font-medium uppercase tracking-[0.09em] text-[var(--ink-subtle)]">
                  Notice Period (Days)
                </label>
                <input
                  type="number"
                  value={form.notice_period_days ?? ""}
                  onChange={(e) =>
                    setForm({
                      ...form,
                      notice_period_days: e.target.value ? Number(e.target.value) : null,
                    })
                  }
                  className="input-ui tabular-nums"
                />
              </div>
              <div className="space-y-1.5">
                <label className="font-mono-ui block text-[10.5px] font-medium uppercase tracking-[0.09em] text-[var(--ink-subtle)]">
                  Notice Period Label
                </label>
                <input
                  placeholder="e.g. Serving notice period / 30 days"
                  value={form.notice_period_label ?? ""}
                  onChange={(e) => setForm({ ...form, notice_period_label: e.target.value })}
                  className="input-ui"
                />
              </div>
              <div className="space-y-1.5">
                <label className="font-mono-ui block text-[10.5px] font-medium uppercase tracking-[0.09em] text-[var(--ink-subtle)]">
                  Current CTC
                </label>
                <input
                  type="number"
                  step="0.5"
                  value={form.current_ctc ?? ""}
                  onChange={(e) =>
                    setForm({
                      ...form,
                      current_ctc: e.target.value ? Number(e.target.value) : null,
                    })
                  }
                  className="input-ui tabular-nums"
                />
              </div>
              <div className="space-y-1.5">
                <label className="font-mono-ui block text-[10.5px] font-medium uppercase tracking-[0.09em] text-[var(--ink-subtle)]">
                  Expected CTC
                </label>
                <input
                  type="number"
                  step="0.5"
                  value={form.expected_ctc ?? ""}
                  onChange={(e) =>
                    setForm({
                      ...form,
                      expected_ctc: e.target.value ? Number(e.target.value) : null,
                    })
                  }
                  className="input-ui tabular-nums"
                />
              </div>
              <div className="space-y-1.5">
                <label className="font-mono-ui block text-[10.5px] font-medium uppercase tracking-[0.09em] text-[var(--ink-subtle)]">
                  Currency
                </label>
                <input
                  value={form.ctc_currency ?? "INR"}
                  onChange={(e) => setForm({ ...form, ctc_currency: e.target.value })}
                  className="input-ui"
                />
              </div>
              <div className="space-y-1.5">
                <label className="font-mono-ui block text-[10.5px] font-medium uppercase tracking-[0.09em] text-[var(--ink-subtle)]">
                  Default Skill Self-Rating (1–10)
                </label>
                <input
                  type="number"
                  min={1}
                  max={10}
                  value={form.skill_self_rating_default ?? 9}
                  onChange={(e) =>
                    setForm({
                      ...form,
                      skill_self_rating_default: e.target.value ? Number(e.target.value) : 9,
                    })
                  }
                  className="input-ui tabular-nums"
                />
              </div>
              <div className="space-y-1.5 md:col-span-2">
                <label className="font-mono-ui block text-[10.5px] font-medium uppercase tracking-[0.09em] text-[var(--ink-subtle)]">
                  Work Authorization
                </label>
                <input
                  placeholder="e.g. Authorized to work in India / US Citizen"
                  value={form.work_authorization ?? ""}
                  onChange={(e) => setForm({ ...form, work_authorization: e.target.value })}
                  className="input-ui"
                />
              </div>

              <div className="flex flex-wrap gap-6 rounded-[4px] border border-[var(--line)] bg-[var(--surface-2)]/50 px-4 py-3 md:col-span-2">
                {[
                  ["serving_notice", "Currently serving notice"],
                  ["willing_to_relocate", "Willing to relocate"],
                  ["open_to_shifts", "Open to shifts"],
                ].map(([key, label]) => (
                  <label
                    key={key}
                    className="flex cursor-pointer items-center gap-2 text-[13px] text-[var(--ink)]"
                  >
                    <input
                      type="checkbox"
                      checked={Boolean((form as Record<string, unknown>)[key])}
                      onChange={(e) => setForm({ ...form, [key]: e.target.checked })}
                      className="h-4 w-4 rounded accent-[var(--coral)]"
                    />
                    {label}
                  </label>
                ))}
              </div>

              <div className="space-y-2">
                <label className="font-mono-ui block text-[10.5px] font-medium uppercase tracking-[0.09em] text-[var(--ink-subtle)]">
                  Preferred Tech Stack
                </label>
                <div className="flex min-h-[28px] flex-wrap gap-1.5">
                  {(form.preferred_tech_stack_json ?? []).map((t, i) => (
                    <span
                      key={i}
                      className="font-mono-ui inline-flex items-center gap-1 rounded-[3px] border border-[var(--violet)]/30 bg-[var(--violet-soft)] px-2 py-0.5 text-[11px] text-[var(--violet)]"
                    >
                      {t}
                      <button
                        type="button"
                        onClick={() =>
                          setForm({
                            ...form,
                            preferred_tech_stack_json: (form.preferred_tech_stack_json ?? []).filter(
                              (_, idx) => idx !== i
                            ),
                          })
                        }
                        aria-label={`Remove ${t}`}
                      >
                        <X className="h-3 w-3" />
                      </button>
                    </span>
                  ))}
                </div>
                <div className="flex gap-2">
                  <input
                    value={stackInput}
                    onChange={(e) => setStackInput(e.target.value)}
                    placeholder="Add stack (e.g. Python)"
                    className="input-ui flex-1"
                  />
                  <button
                    type="button"
                    onClick={() => {
                      if (!stackInput.trim()) return;
                      setForm({
                        ...form,
                        preferred_tech_stack_json: [
                          ...(form.preferred_tech_stack_json ?? []),
                          stackInput.trim(),
                        ],
                      });
                      setStackInput("");
                    }}
                    className="btn-ghost"
                  >
                    Add
                  </button>
                </div>
              </div>

              <div className="space-y-2">
                <label className="font-mono-ui block text-[10.5px] font-medium uppercase tracking-[0.09em] text-[var(--ink-subtle)]">
                  Target Job Roles
                </label>
                <div className="flex min-h-[28px] flex-wrap gap-1.5">
                  {(form.preferred_roles_json ?? []).map((r, i) => (
                    <span
                      key={i}
                      className="font-mono-ui inline-flex items-center gap-1 rounded-[3px] border border-[var(--line-strong)] bg-[var(--surface-2)] px-2 py-0.5 text-[11px] text-[var(--ink)]"
                    >
                      {r}
                      <button
                        type="button"
                        onClick={() =>
                          setForm({
                            ...form,
                            preferred_roles_json: (form.preferred_roles_json ?? []).filter(
                              (_, idx) => idx !== i
                            ),
                          })
                        }
                        aria-label={`Remove ${r}`}
                      >
                        <X className="h-3 w-3" />
                      </button>
                    </span>
                  ))}
                </div>
                <div className="flex gap-2">
                  <input
                    value={roleInput}
                    onChange={(e) => setRoleInput(e.target.value)}
                    placeholder="Add role (e.g. Backend Engineer)"
                    className="input-ui flex-1"
                  />
                  <button
                    type="button"
                    onClick={() => {
                      if (!roleInput.trim()) return;
                      setForm({
                        ...form,
                        preferred_roles_json: [
                          ...(form.preferred_roles_json ?? []),
                          roleInput.trim(),
                        ],
                      });
                      setRoleInput("");
                    }}
                    className="btn-ghost"
                  >
                    Add
                  </button>
                </div>
              </div>

              <div className="space-y-1.5 md:col-span-2">
                <label className="font-mono-ui block text-[10.5px] font-medium uppercase tracking-[0.09em] text-[var(--ink-subtle)]">
                  Additional Custom Q&amp;A Rules
                </label>
                <textarea
                  rows={3}
                  value={form.custom_qa_rules ?? ""}
                  onChange={(e) => setForm({ ...form, custom_qa_rules: e.target.value })}
                  placeholder="Optional custom instructions appended to system_prompt.md..."
                  className="textarea-ui"
                />
              </div>
            </div>
          )}

          {tab === "prompt" && (
            <div className="space-y-4">
              <label className="flex cursor-pointer items-center gap-2.5 rounded-[4px] border border-[var(--line)] bg-[var(--surface-2)]/50 px-3.5 py-2.5 text-[13px] font-medium text-[var(--ink)]">
                <input
                  type="checkbox"
                  checked={Boolean(form.use_custom_prompt_override)}
                  onChange={(e) =>
                    setForm({ ...form, use_custom_prompt_override: e.target.checked })
                  }
                  className="h-4 w-4 rounded accent-[var(--coral)]"
                />
                Override compiled prompt with custom prompt text
              </label>

              {form.use_custom_prompt_override ? (
                <textarea
                  rows={14}
                  value={form.custom_prompt_override ?? promptPreview?.prompt ?? ""}
                  onChange={(e) =>
                    setForm({ ...form, custom_prompt_override: e.target.value })
                  }
                  className="textarea-ui font-mono-ui text-[12px] leading-relaxed"
                />
              ) : (
                <div className="console-window">
                  <div className="console-bar flex items-center gap-2.5 px-4 py-2.5">
                    <TerminalDots />
                    <span className="font-mono-ui ml-1 text-[11px] text-white/60">
                      system_prompt.md (compiled preview)
                    </span>
                  </div>
                  <pre className="console-scroll font-mono-ui max-h-[420px] overflow-y-auto whitespace-pre-wrap p-4 text-[12px] leading-relaxed text-white/85">
                    {promptPreview?.prompt ?? "Loading prompt preview..."}
                  </pre>
                </div>
              )}
            </div>
          )}
        </div>
      </div>

      {/* Non-Destructive Resume Merge Dialog */}
      {mergePreview && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center bg-black/65 p-4 backdrop-blur-[2px]"
          onClick={() => setMergePreview(null)}
        >
          <div
            className="panel-featured flex max-h-[85vh] w-full max-w-2xl flex-col overflow-hidden"
            onClick={(e) => e.stopPropagation()}
          >
            <div className="flex items-start justify-between gap-4 border-b border-[var(--line)] px-5 py-4">
              <div>
                <SectionLabel>Non-Destructive Merge</SectionLabel>
                <h2 className="font-serif-display mt-0.5 text-[24px] leading-tight text-[var(--ink-strong)]">
                  Review Extracted Resume Data
                </h2>
                <p className="mt-0.5 text-[12px] text-[var(--ink-muted)]">
                  Manually edited fields are unchecked by default so they are never overwritten.
                </p>
              </div>
              <button
                type="button"
                onClick={() => setMergePreview(null)}
                className="inline-flex h-8 w-8 shrink-0 items-center justify-center rounded-[4px] border border-[var(--line-strong)] text-[var(--ink-muted)] hover:text-[var(--ink-strong)]"
                aria-label="Close merge dialog"
              >
                <X className="h-4 w-4" />
              </button>
            </div>

            {mergePreview.warning && (
              <div
                className="mx-5 mt-4 rounded-[4px] border px-3 py-2 text-[12px]"
                style={{
                  backgroundColor: "var(--warn-bg)",
                  borderColor: "var(--warn-line)",
                  color: "var(--warn)",
                }}
              >
                {mergePreview.warning}
              </div>
            )}

            <div className="flex-1 space-y-2 overflow-y-auto px-5 py-4 text-[12.5px]">
              {mergePreview.scalar_diffs.map((d) => {
                const checked = selectedFields.includes(d.field);
                return (
                  <label
                    key={d.field}
                    className="flex cursor-pointer items-start gap-3 rounded-[4px] border border-[var(--line-strong)] bg-[var(--surface-2)]/40 p-3 transition-colors hover:border-[var(--line-hover)]"
                  >
                    <input
                      type="checkbox"
                      checked={checked}
                      onChange={(e) => {
                        setSelectedFields((prev) =>
                          e.target.checked
                            ? [...prev, d.field]
                            : prev.filter((f) => f !== d.field)
                        );
                      }}
                      className="mt-0.5 h-4 w-4 rounded accent-[var(--coral)]"
                    />
                    <div className="min-w-0 flex-1">
                      <div className="flex flex-wrap items-center gap-2 font-medium text-[var(--ink-strong)]">
                        {d.label}
                        {d.current_source === "manual" && (
                          <span
                            className="font-mono-ui rounded-[2px] border px-1.5 py-[1px] text-[9.5px] font-medium uppercase tracking-[0.06em]"
                            style={{
                              backgroundColor: "var(--warn-bg)",
                              borderColor: "var(--warn-line)",
                              color: "var(--warn)",
                            }}
                          >
                            Manual value kept by default
                          </span>
                        )}
                      </div>
                      <div className="font-mono-ui mt-1.5 grid grid-cols-1 gap-1.5 text-[11px] sm:grid-cols-2">
                        <div className="truncate text-[var(--ink-subtle)]">
                          Current: {String(d.current_value ?? "—")}
                        </div>
                        <div className="truncate text-[var(--ok)]">
                          Parsed: {String(d.extracted_value)}
                        </div>
                      </div>
                    </div>
                  </label>
                );
              })}

              <div className="grid grid-cols-1 gap-2 pt-2 sm:grid-cols-2">
                {(
                  [
                    ["apply_skills", `Skills (${mergePreview.extracted_skills_count})`],
                    ["apply_experiences", `Experiences (${mergePreview.extracted_experiences_count})`],
                    ["apply_projects", `Projects (${mergePreview.extracted_projects_count})`],
                    ["apply_educations", `Educations (${mergePreview.extracted_educations_count})`],
                  ] as const
                ).map(([key, label]) => (
                  <label
                    key={key}
                    className="flex cursor-pointer items-center gap-2 rounded-[4px] border border-[var(--line-strong)] bg-[var(--surface-2)]/40 px-3 py-2 text-[12.5px]"
                  >
                    <input
                      type="checkbox"
                      checked={applyCollections[key]}
                      onChange={(e) =>
                        setApplyCollections({ ...applyCollections, [key]: e.target.checked })
                      }
                      className="h-4 w-4 rounded accent-[var(--coral)]"
                    />
                    {label}
                  </label>
                ))}
              </div>
            </div>

            <div className="flex justify-end gap-2 border-t border-[var(--line)] bg-[var(--surface-2)]/50 px-5 py-3.5">
              <button
                type="button"
                onClick={() => setMergePreview(null)}
                className="btn-ghost btn-sm"
              >
                Cancel
              </button>
              <button
                type="button"
                disabled={applyParseMut.isPending}
                onClick={() => applyParseMut.mutate()}
                className="btn-solid btn-sm"
              >
                {applyParseMut.isPending ? "Applying..." : "Apply Selected"}
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

export type Role = "recruiter" | "hiring_manager" | "viewer";
export type Stage = "applied" | "screening" | "interview" | "offer" | "hired" | "rejected";

export interface User {
  id: number;
  username: string;
  display_name: string;
  role: Role;
}

export interface Job {
  id: number;
  title: string;
  team: string;
  location: string;
  description: string;
  status: "open" | "closed";
  recruiter: number | null;
  recruiter_name: string | null;
  hiring_manager: number | null;
  hiring_manager_name: string | null;
  stage_counts: Record<Stage, number>;
}

export interface Candidate {
  id: number;
  full_name: string;
  email: string;
  phone: string;
  location: string;
  current_company: string;
  skills: string;
  experience_years: string | null;
  job: number;
  job_title: string;
  stage: Stage;
  stage_label: string;
  notice_period_days: number | null;
  available_from: string | null;
  earliest_join_date: string | null;
  expected_ctc_lpa: string | null;
  source: string;
  notes: string;
  version: number;
  updated_at: string;
}

export interface Page<T> {
  count: number;
  next: string | null;
  previous: string | null;
  results: T[];
}

export interface StageEvent {
  id: number;
  from_stage: Stage | "";
  to_stage: Stage;
  actor_name: string | null;
  via: string;
  created_at: string;
}

export interface AuditEntry {
  id: number;
  action: string;
  action_label: string;
  via: "ui" | "agent" | "import" | "system";
  via_label: string;
  actor_name: string | null;
  entity_type: string;
  entity_id: number | null;
  entity_label: string;
  before: Record<string, unknown> | null;
  after: Record<string, unknown> | null;
  pending_action: number | null;
  undo_of: number | null;
  undone: boolean;
  can_undo: boolean;
  created_at: string;
}

export interface ImportRow {
  row: number;
  status: "ok" | "fixed" | "merged" | "rejected" | "skipped";
  label: string;
  fixes: string[];
  errors: string[];
}

export interface ImportReport {
  id: number;
  filename: string;
  committed: boolean;
  summary: Record<string, number>;
  rows: ImportRow[];
  created_at: string;
}

export interface PolicyDoc {
  id: number;
  title: string;
  filename: string;
  chunk_count: number;
  uploaded_by_name: string | null;
  created_at: string;
  chunks?: { id: number; ordinal: number; section: string; text: string }[];
}

export interface Source {
  id: string; // C12 / J3 / P41
  type: "candidate" | "job" | "policy";
  object_id: number;
  label: string;
  document_id?: number;
}

export interface Proposal {
  id: number;
  kind: "move_stage" | "update" | "add_note";
  status: "proposed" | "executed" | "rejected" | "stale" | "expired" | "failed" | "undone";
  status_label: string;
  candidate: number;
  candidate_name: string;
  candidate_job: string;
  before: Record<string, unknown>;
  changes: Record<string, unknown>;
  reason: string;
  summary: string;
  expires_at: string;
  error: string;
  approval_token?: string;
}

export interface ChatStep {
  id: string;
  tool: string;
  label: string;
  status: "running" | "done";
}

export interface ChatMessage {
  role: "user" | "assistant";
  content: string;
  sources?: Source[];
  steps?: ChatStep[];
  proposals?: Proposal[];
  error?: string;
  pending?: boolean;
}

import type { Role, Stage } from "@/lib/types";

export const STAGES: Stage[] = ["applied", "screening", "interview", "offer", "hired", "rejected"];

export const STAGE_LABEL: Record<Stage, string> = {
  applied: "Applied",
  screening: "Screening",
  interview: "Interview",
  offer: "Offer",
  hired: "Hired",
  rejected: "Rejected",
};

export const NEXT_STAGES: Record<Stage, Stage[]> = {
  applied: ["screening", "rejected"],
  screening: ["interview", "rejected"],
  interview: ["offer", "rejected"],
  offer: ["hired", "rejected"],
  rejected: ["applied"],
  hired: [],
};

export const ROLE_LABEL: Record<Role, string> = {
  recruiter: "Recruiter",
  hiring_manager: "Hiring manager",
  viewer: "Viewer",
};

export const FIELD_LABEL: Record<string, string> = {
  stage: "Stage",
  notes: "Notes",
  notice_period_days: "Notice period",
  available_from: "Available from",
  expected_ctc_lpa: "Expected CTC",
  experience_years: "Experience",
  email: "Email",
  phone: "Phone",
  location: "Location",
  current_company: "Company",
  skills: "Skills",
  full_name: "Name",
  source: "Source",
  job_id: "Job",
  version: "Version",
};

const dateFmt = new Intl.DateTimeFormat("en-IN", { day: "numeric", month: "short", year: "numeric" });
const timeFmt = new Intl.DateTimeFormat("en-IN", { day: "numeric", month: "short", hour: "numeric", minute: "2-digit" });

export const fmtDate = (iso: string | null | undefined) => (iso ? dateFmt.format(new Date(iso)) : "—");
export const fmtDateTime = (iso: string) => timeFmt.format(new Date(iso));

export function daysFromToday(iso: string | null): number | null {
  if (!iso) return null;
  const today = new Date();
  today.setHours(0, 0, 0, 0);
  const d = new Date(iso + "T00:00:00");
  return Math.round((d.getTime() - today.getTime()) / 86_400_000);
}

export function joinLabel(iso: string | null): string {
  const d = daysFromToday(iso);
  if (d === null) return "Unknown";
  if (d <= 0) return "Now";
  if (d === 1) return "Tomorrow";
  if (d < 60) return `In ${d} days`;
  return fmtDate(iso);
}

export function fmtValue(field: string, value: unknown): string {
  if (value === null || value === undefined || value === "") return "—";
  if (field === "stage") return STAGE_LABEL[value as Stage] ?? String(value);
  if (field === "notice_period_days") return Number(value) === 0 ? "Immediate" : `${value} days`;
  if (field === "expected_ctc_lpa") return `${Number(value)} LPA`;
  if (field === "experience_years") return `${Number(value)} yrs`;
  if (field === "available_from") return fmtDate(String(value));
  return String(value);
}

export function relativeTime(iso: string): string {
  const s = Math.round((Date.now() - new Date(iso).getTime()) / 1000);
  if (s < 60) return "just now";
  if (s < 3600) return `${Math.floor(s / 60)}m ago`;
  if (s < 86400) return `${Math.floor(s / 3600)}h ago`;
  return fmtDateTime(iso);
}

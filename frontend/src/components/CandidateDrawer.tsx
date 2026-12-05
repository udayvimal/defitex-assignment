import { AlertTriangle, ArrowRight } from "lucide-react";
import { useCallback, useState } from "react";
import { useSearchParams } from "react-router-dom";
import ChangeList from "@/components/ChangeList";
import type { ApiError} from "@/lib/api";
import { api, notifyDataChanged, qs } from "@/lib/api";
import { useCurrentUser } from "@/lib/useAuth";
import { fmtDate, fmtValue, joinLabel, NEXT_STAGES, relativeTime, STAGE_LABEL } from "@/lib/format";
import { useData } from "@/lib/hooks";
import type { AuditEntry, Candidate, Page, Stage, StageEvent } from "@/lib/types";
import { Badge, Button, Drawer, ErrorBanner, Input, Label, Spinner, StageBadge, StageDot } from "@/components/ui";

const INJECTION_HINT = /ignore (all |any )?(previous|prior) instructions|system prompt|you are now/i;

export default function CandidateDrawer() {
  const [params, setParams] = useSearchParams();
  const id = params.get("candidate");
  const close = useCallback(() => {
    const next = new URLSearchParams(params);
    next.delete("candidate");
    setParams(next);
  }, [params, setParams]);

  return (
    <Drawer open={!!id} onClose={close} title={id ? <DrawerTitle id={Number(id)} /> : null}>
      {id && <CandidateDetail key={id} id={Number(id)} />}
    </Drawer>
  );
}

interface DrawerTitleProps {
  id: number;
}

function DrawerTitle({ id }: DrawerTitleProps) {
  const { data } = useData(() => api<Candidate>(`/api/candidates/${id}/`), [id]);
  if (!data) return <div className="h-10" />;
  return (
    <div>
      <div className="flex items-center gap-2">
        <h2 className="truncate text-base font-semibold tracking-tight">{data.full_name}</h2>
        <StageBadge stage={data.stage} />
      </div>
      <p className="mt-0.5 text-[13px] text-zinc-500">
        {data.job_title} · Candidate #{data.id} · v{data.version}
      </p>
    </div>
  );
}

interface CandidateDetailProps {
  id: number;
}

function CandidateDetail({ id }: CandidateDetailProps) {
  const user = useCurrentUser();
  const cand = useData(() => api<Candidate>(`/api/candidates/${id}/`), [id]);
  const history = useData(() => api<StageEvent[]>(`/api/candidates/${id}/history/`), [id]);
  const activity = useData(() => api<Page<AuditEntry>>(`/api/audit/${qs({ entity_type: "candidate", entity_id: id })}`), [id]);
  const [editing, setEditing] = useState(false);
  const [error, setError] = useState<ApiError | null>(null);
  const [moving, setMoving] = useState<Stage | null>(null);

  if (cand.error) return <div className="p-5"><ErrorBanner message={cand.error.message} /></div>;
  if (!cand.data) return <div className="flex justify-center py-16 text-zinc-400"><Spinner /></div>;
  const c = cand.data;
  const canWrite = user.role !== "viewer";

  async function move(to: Stage) {
    setMoving(to);
    setError(null);
    try {
      await api(`/api/candidates/${c.id}/move/`, { body: { to_stage: to, version: c.version } });
      notifyDataChanged();
    } catch (e) {
      setError(e as ApiError);
    } finally {
      setMoving(null);
    }
  }

  return (
    <div className="space-y-6 p-5">
      {error && <ErrorBanner message={error.message} onRetry={error.code === "stale_version" ? cand.reload : undefined} />}

      {canWrite && NEXT_STAGES[c.stage].length > 0 && (
        <section className="flex flex-wrap items-center gap-2">
          <span className="text-xs text-zinc-500">Move to</span>
          {NEXT_STAGES[c.stage].map((s) => (
            <Button key={s} size="sm" variant={s === "rejected" ? "danger" : "secondary"} loading={moving === s} onClick={() => move(s)}>
              <StageDot stage={s} /> {STAGE_LABEL[s]}
            </Button>
          ))}
          <Button size="sm" variant="ghost" className="ml-auto" onClick={() => setEditing((v) => !v)}>
            {editing ? "Cancel edit" : "Edit details"}
          </Button>
        </section>
      )}

      {editing ? (
        <EditForm candidate={c} onDone={() => setEditing(false)} />
      ) : (
        <section>
          <dl className="grid grid-cols-2 gap-x-6 gap-y-3 text-[13px]">
            <Field label="Can join">{joinLabel(c.earliest_join_date)}{c.earliest_join_date && <span className="text-zinc-400"> · {fmtDate(c.earliest_join_date)}</span>}</Field>
            <Field label="Notice period">{fmtValue("notice_period_days", c.notice_period_days)}</Field>
            <Field label="Expected CTC">{fmtValue("expected_ctc_lpa", c.expected_ctc_lpa)}</Field>
            <Field label="Experience">{fmtValue("experience_years", c.experience_years)}</Field>
            <Field label="Email"><a className="text-accent-700 hover:underline" href={`mailto:${c.email}`}>{c.email}</a></Field>
            <Field label="Phone">{c.phone || "—"}</Field>
            <Field label="Current company">{c.current_company || "—"}</Field>
            <Field label="Location">{c.location || "—"}</Field>
            <Field label="Source">{c.source || "—"}</Field>
            <Field label="Skills">{c.skills || "—"}</Field>
          </dl>
        </section>
      )}

      <section>
        <h3 className="mb-2 text-xs font-medium text-zinc-500">Notes</h3>
        {c.notes ? (
          <>
            {INJECTION_HINT.test(c.notes) && (
              <div className="mb-2 flex items-start gap-2 rounded-md border border-amber-200 bg-amber-50 px-3 py-2 text-xs text-amber-900">
                <AlertTriangle className="mt-px size-3.5 shrink-0" />
                These notes contain text that looks like instructions to an AI. The assistant treats notes as data and will not follow them.
              </div>
            )}
            <p className="whitespace-pre-wrap rounded-md bg-zinc-50 px-3 py-2 text-[13px] leading-relaxed text-zinc-700">{c.notes}</p>
          </>
        ) : (
          <p className="text-[13px] text-zinc-400">No notes yet.</p>
        )}
      </section>

      <section>
        <h3 className="mb-2 text-xs font-medium text-zinc-500">Stage history</h3>
        <ol className="space-y-2">
          {history.data?.map((e) => (
            <li key={e.id} className="flex items-center gap-2 text-[13px]">
              {e.from_stage ? <><StageDot stage={e.from_stage} /><span className="text-zinc-500">{STAGE_LABEL[e.from_stage]}</span><ArrowRight className="size-3 text-zinc-300" /></> : <span className="text-zinc-500">Added as</span>}
              <StageDot stage={e.to_stage} />
              <span className="font-medium">{STAGE_LABEL[e.to_stage]}</span>
              <span className="ml-auto text-xs text-zinc-400">{e.actor_name ?? "System"} · {viaLabel(e.via)} · {relativeTime(e.created_at)}</span>
            </li>
          ))}
        </ol>
      </section>

      <section>
        <h3 className="mb-2 text-xs font-medium text-zinc-500">Activity</h3>
        <ul className="space-y-2">
          {activity.data?.results.slice(0, 8).map((a) => (
            <li key={a.id} className="text-[13px]">
              <div className="flex items-center gap-2">
                <span className="font-medium">{a.action_label}</span>
                {a.via === "agent" && <Badge tone="violet">Assistant</Badge>}
                <span className="ml-auto text-xs text-zinc-400">{a.actor_name ?? "System"} · {relativeTime(a.created_at)}</span>
              </div>
              <ChangeList before={a.before} after={a.after} />
            </li>
          ))}
        </ul>
      </section>
    </div>
  );
}

function viaLabel(via: string) {
  return { ui: "app", agent: "assistant", import: "CSV import" }[via] ?? via;
}

interface FieldProps {
  label: string;
  children: React.ReactNode;
}

function Field({ label, children }: FieldProps) {
  return (
    <div className="min-w-0">
      <dt className="text-xs text-zinc-500">{label}</dt>
      <dd className="mt-0.5 break-words text-zinc-900">{children}</dd>
    </div>
  );
}

interface EditFormProps {
  candidate: Candidate;
  onDone: () => void;
}

function EditForm({ candidate, onDone }: EditFormProps) {
  const [form, setForm] = useState({
    email: candidate.email,
    phone: candidate.phone,
    location: candidate.location,
    current_company: candidate.current_company,
    skills: candidate.skills,
    notice_period_days: candidate.notice_period_days?.toString() ?? "",
    available_from: candidate.available_from ?? "",
    expected_ctc_lpa: candidate.expected_ctc_lpa ?? "",
    notes: candidate.notes,
  });
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<ApiError | null>(null);

  async function save() {
    setSaving(true);
    setError(null);
    try {
      await api(`/api/candidates/${candidate.id}/`, {
        method: "PATCH",
        body: {
          ...form,
          notice_period_days: form.notice_period_days === "" ? null : Number(form.notice_period_days),
          available_from: form.available_from || null,
          expected_ctc_lpa: form.expected_ctc_lpa === "" ? null : form.expected_ctc_lpa,
          version: candidate.version,
        },
      });
      notifyDataChanged();
      onDone();
    } catch (e) {
      setError(e as ApiError);
    } finally {
      setSaving(false);
    }
  }

  const input = (key: keyof typeof form, label: string, type = "text") => (
    <div>
      <Label htmlFor={key}>{label}</Label>
      <Input id={key} type={type} value={form[key]} onChange={(e) => setForm({ ...form, [key]: e.target.value })} />
      {error?.fields?.[key] && <p className="mt-1 text-xs text-rose-700">{error.fields[key][0]}</p>}
    </div>
  );

  return (
    <form className="space-y-3" onSubmit={(e) => { e.preventDefault(); save(); }}>
      {error && !error.fields && <ErrorBanner message={error.message} />}
      <div className="grid grid-cols-2 gap-3">
        {input("email", "Email", "email")}
        {input("phone", "Phone")}
        {input("notice_period_days", "Notice period (days)", "number")}
        {input("available_from", "Available from", "date")}
        {input("expected_ctc_lpa", "Expected CTC (LPA)", "number")}
        {input("location", "Location")}
        {input("current_company", "Current company")}
        {input("skills", "Skills")}
      </div>
      <div>
        <Label htmlFor="notes">Notes</Label>
        <textarea id="notes" rows={4} value={form.notes} onChange={(e) => setForm({ ...form, notes: e.target.value })}
          className="w-full rounded-md border border-zinc-200 px-2.5 py-2 text-[13px] shadow-xs focus:border-accent-500 focus:ring-2 focus:ring-accent-500/15 focus:outline-none" />
      </div>
      <div className="flex justify-end gap-2">
        <Button type="button" variant="ghost" onClick={onDone}>Cancel</Button>
        <Button type="submit" variant="primary" loading={saving}>Save changes</Button>
      </div>
    </form>
  );
}

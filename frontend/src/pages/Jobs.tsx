import { Plus } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { Badge, Button, Drawer, ErrorBanner, Input, Label, PageHeader, Spinner } from "@/components/ui";
import { cx } from "@/lib/cx";
import type { ApiError} from "@/lib/api";
import { api, notifyDataChanged } from "@/lib/api";
import { useCurrentUser } from "@/lib/useAuth";
import { STAGE_LABEL, STAGES } from "@/lib/format";
import { useData } from "@/lib/hooks";
import type { Job, Stage } from "@/lib/types";

const BAR: Record<Stage, string> = {
  applied: "bg-zinc-300", screening: "bg-sky-400", interview: "bg-violet-400",
  offer: "bg-amber-400", hired: "bg-emerald-500", rejected: "bg-rose-300",
};

export default function Jobs() {
  const user = useCurrentUser();
  const [params] = useSearchParams();
  const highlight = Number(params.get("job"));
  const jobs = useData(() => api<Job[]>("/api/jobs/"), []);
  const [creating, setCreating] = useState(false);
  const rowRef = useRef<HTMLTableRowElement>(null);

  useEffect(() => {
    rowRef.current?.scrollIntoView({ block: "center" });
  }, [jobs.data, highlight]);

  return (
    <div>
      <PageHeader
        title="Jobs"
        description="Open roles, who owns them and where candidates are."
        actions={user.role !== "viewer" && <Button variant="primary" onClick={() => setCreating(true)}><Plus className="size-3.5" /> New job</Button>}
      />
      {jobs.error && <div className="p-6"><ErrorBanner message={jobs.error.message} onRetry={jobs.reload} /></div>}
      {!jobs.data ? (
        <div className="flex justify-center py-16 text-zinc-400"><Spinner /></div>
      ) : (
        <div className="overflow-x-auto">
          <table className="w-full min-w-[820px] text-[13px]">
            <thead>
              <tr className="border-b border-zinc-200 text-left text-xs text-zinc-500">
                <th className="py-2 pr-3 pl-6 font-medium">Job</th>
                <th className="px-3 py-2 font-medium">Recruiter</th>
                <th className="px-3 py-2 font-medium">Hiring manager</th>
                <th className="px-3 py-2 font-medium">Pipeline</th>
                <th className="py-2 pr-6 pl-3 text-right font-medium">Candidates</th>
              </tr>
            </thead>
            <tbody>
              {jobs.data.map((j) => {
                const total = STAGES.reduce((n, s) => n + j.stage_counts[s], 0);
                return (
                  <tr key={j.id} ref={j.id === highlight ? rowRef : undefined}
                    className={cx("border-b border-zinc-100", j.id === highlight && "bg-accent-50/60")}>
                    <td className="py-2.5 pr-3 pl-6">
                      <div className="flex items-center gap-2">
                        <Link to={`/pipeline?job=${j.id}`} className="font-medium text-zinc-900 hover:underline">{j.title}</Link>
                        {j.status === "closed" && <Badge>Closed</Badge>}
                      </div>
                      <div className="text-xs text-zinc-500">{[j.team, j.location].filter(Boolean).join(" · ")}</div>
                    </td>
                    <td className="px-3 py-2.5 text-zinc-700">{j.recruiter_name ?? "—"}</td>
                    <td className="px-3 py-2.5 text-zinc-700">{j.hiring_manager_name ?? "—"}</td>
                    <td className="px-3 py-2.5">
                      <div className="flex h-1.5 w-48 overflow-hidden rounded-full bg-zinc-100" role="img"
                        aria-label={STAGES.map((s) => `${STAGE_LABEL[s]} ${j.stage_counts[s]}`).join(", ")}>
                        {total > 0 && STAGES.map((s) => j.stage_counts[s] > 0 && (
                          <div key={s} className={BAR[s]} style={{ width: `${(100 * j.stage_counts[s]) / total}%` }} title={`${STAGE_LABEL[s]}: ${j.stage_counts[s]}`} />
                        ))}
                      </div>
                      <div className="mt-1 text-[11px] text-zinc-500">
                        {STAGES.filter((s) => j.stage_counts[s]).map((s) => `${j.stage_counts[s]} ${STAGE_LABEL[s].toLowerCase()}`).join(" · ") || "No candidates"}
                      </div>
                    </td>
                    <td className="py-2.5 pr-6 pl-3 text-right tabular-nums text-zinc-700">
                      <Link to={`/candidates?job=${j.id}`} className="hover:underline">{total}</Link>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      )}
      {creating && <NewJob onClose={() => setCreating(false)} />}
    </div>
  );
}

interface NewJobProps {
  onClose: () => void;
}

function NewJob({ onClose }: NewJobProps) {
  const [form, setForm] = useState({ title: "", team: "", location: "" });
  const [error, setError] = useState<ApiError | null>(null);
  const [saving, setSaving] = useState(false);

  async function save() {
    setSaving(true);
    try {
      await api("/api/jobs/", { body: form });
      notifyDataChanged();
      onClose();
    } catch (e) {
      setError(e as ApiError);
    } finally {
      setSaving(false);
    }
  }

  return (
    <Drawer open onClose={onClose} width="max-w-md" title={<h2 className="text-base font-semibold">New job</h2>}
      footer={<div className="flex justify-end gap-2"><Button variant="ghost" onClick={onClose}>Cancel</Button><Button variant="primary" type="submit" form="new-job" loading={saving}>Create job</Button></div>}>
      <form id="new-job" className="space-y-3 p-5" onSubmit={(e) => { e.preventDefault(); save(); }}>
        {error && <ErrorBanner message={error.message} />}
        {(["title", "team", "location"] as const).map((k) => (
          <div key={k}>
            <Label htmlFor={`job-${k}`}>{k[0].toUpperCase() + k.slice(1)}</Label>
            <Input id={`job-${k}`} required={k === "title"} value={form[k]} onChange={(e) => setForm({ ...form, [k]: e.target.value })} />
          </div>
        ))}
        <p className="text-xs text-zinc-500">You become this job's recruiter or hiring manager, depending on your role.</p>
      </form>
    </Drawer>
  );
}

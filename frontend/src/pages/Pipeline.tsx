import { useState } from "react";
import { useSearchParams } from "react-router-dom";
import { useOpenCandidate } from "@/lib/useOpenCandidate";
import { ErrorBanner, PageHeader, Select, Spinner, StageDot } from "@/components/ui";
import { cx } from "@/lib/cx";
import type { ApiError} from "@/lib/api";
import { api, notifyDataChanged, qs } from "@/lib/api";
import { useCurrentUser } from "@/lib/useAuth";
import { fmtValue, joinLabel, NEXT_STAGES, STAGE_LABEL, STAGES } from "@/lib/format";
import { useData } from "@/lib/hooks";
import type { Candidate, Job, Page, Stage } from "@/lib/types";

export default function Pipeline() {
  const user = useCurrentUser();
  const [params, setParams] = useSearchParams();
  const openCandidate = useOpenCandidate();
  const jobs = useData(() => api<Job[]>("/api/jobs/?status=open"), []);
  const jobId = params.get("job") ?? "";
  const board = useData(
    () => api<Page<Candidate>>(`/api/candidates/${qs({ job: jobId, page_size: 200, ordering: "-updated" })}`),
    [jobId],
  );
  const [error, setError] = useState("");
  const [moving, setMoving] = useState<number | null>(null);

  const byStage = (s: Stage) => board.data?.results.filter((c) => c.stage === s) ?? [];
  const job = jobs.data?.find((j) => String(j.id) === jobId);
  const canMove = (c: Candidate) =>
    user.role !== "viewer" && !!jobs.data?.find((j) => j.id === c.job && (j.recruiter === user.id || j.hiring_manager === user.id));

  async function move(c: Candidate, to: Stage) {
    setMoving(c.id);
    setError("");
    try {
      await api(`/api/candidates/${c.id}/move/`, { body: { to_stage: to, version: c.version } });
      notifyDataChanged();
    } catch (e) {
      setError((e as ApiError).message);
    } finally {
      setMoving(null);
    }
  }

  return (
    <div className="flex h-full flex-col">
      <PageHeader
        title="Pipeline"
        description={job ? `${job.title} · recruiter ${job.recruiter_name ?? "—"} · hiring manager ${job.hiring_manager_name ?? "—"}` : "All open jobs"}
        actions={
          <Select aria-label="Job" className="w-56" value={jobId} onChange={(e) => setParams(e.target.value ? { job: e.target.value } : {})}>
            <option value="">All open jobs</option>
            {jobs.data?.map((j) => <option key={j.id} value={j.id}>{j.title}</option>)}
          </Select>
        }
      />
      {error && <div className="px-6 pt-4"><ErrorBanner message={error} /></div>}
      {board.loading && !board.data ? (
        <div className="flex justify-center py-16 text-zinc-400"><Spinner /></div>
      ) : (
        <div className="scroll-thin flex min-h-0 flex-1 gap-3 overflow-x-auto p-4">
          {STAGES.map((s) => (
            <section key={s} className="flex w-64 shrink-0 flex-col rounded-lg bg-zinc-50" aria-label={STAGE_LABEL[s]}>
              <header className="flex items-center gap-2 px-3 py-2.5 text-xs font-medium text-zinc-600">
                <StageDot stage={s} /> {STAGE_LABEL[s]}
                <span className="ml-auto tabular-nums text-zinc-400">{byStage(s).length}</span>
              </header>
              <div className="scroll-thin min-h-0 flex-1 space-y-1.5 overflow-y-auto px-2 pb-2">
                {byStage(s).map((c) => (
                  <article key={c.id} className={cx("group rounded-md border border-zinc-200 bg-white p-2.5 shadow-xs transition-shadow hover:shadow-sm", moving === c.id && "opacity-50")}>
                    <button onClick={() => openCandidate(c.id)} className="block w-full text-left">
                      <div className="truncate text-[13px] font-medium text-zinc-900">{c.full_name}</div>
                      {!jobId && <div className="truncate text-xs text-zinc-500">{c.job_title}</div>}
                      <div className="mt-1.5 flex items-center gap-2 text-[11px] text-zinc-500">
                        <span>{joinLabel(c.earliest_join_date)}</span>
                        <span className="text-zinc-300">·</span>
                        <span>{fmtValue("expected_ctc_lpa", c.expected_ctc_lpa)}</span>
                      </div>
                    </button>
                    {canMove(c) && NEXT_STAGES[c.stage].length > 0 && (
                      <div className="mt-2 flex gap-1 border-t border-zinc-100 pt-2 opacity-100 transition-opacity md:opacity-0 md:group-hover:opacity-100 md:focus-within:opacity-100">
                        {NEXT_STAGES[c.stage].map((to) => (
                          <button
                            key={to}
                            onClick={() => move(c, to)}
                            disabled={moving === c.id}
                            className="rounded px-1.5 py-0.5 text-[11px] text-zinc-600 hover:bg-zinc-100 hover:text-zinc-900"
                          >
                            → {STAGE_LABEL[to]}
                          </button>
                        ))}
                      </div>
                    )}
                  </article>
                ))}
                {byStage(s).length === 0 && <p className="px-1 py-3 text-center text-[11px] text-zinc-400">Empty</p>}
              </div>
            </section>
          ))}
        </div>
      )}
    </div>
  );
}

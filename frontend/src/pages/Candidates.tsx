import { ChevronLeft, ChevronRight, Plus, Search } from "lucide-react";
import { useState } from "react";
import { useSearchParams } from "react-router-dom";
import { useOpenCandidate } from "@/lib/useOpenCandidate";
import NewCandidate from "@/components/NewCandidate";
import { Button, EmptyState, ErrorBanner, Input, PageHeader, Select, Spinner, StageBadge } from "@/components/ui";
import { cx } from "@/lib/cx";
import { api, qs } from "@/lib/api";
import { useCurrentUser } from "@/lib/useAuth";
import { fmtValue, joinLabel, daysFromToday, STAGE_LABEL, STAGES } from "@/lib/format";
import { useData, useDebounced } from "@/lib/hooks";
import type { Candidate, Job, Page } from "@/lib/types";

const JOIN_OPTIONS = [
  { value: "", label: "Any joining date" },
  { value: "0", label: "Can join now" },
  { value: "15", label: "Within 15 days" },
  { value: "30", label: "Within 30 days" },
  { value: "60", label: "Within 60 days" },
];

const SORTS = [
  { value: "name", label: "Name" },
  { value: "notice", label: "Notice period" },
  { value: "-updated", label: "Recently updated" },
  { value: "ctc", label: "Expected CTC" },
  { value: "-experience", label: "Experience" },
];

export default function Candidates() {
  const user = useCurrentUser();
  const [params, setParams] = useSearchParams();
  const openCandidate = useOpenCandidate();
  const [search, setSearch] = useState(params.get("q") ?? "");
  const q = useDebounced(search);
  const job = params.get("job") ?? "";
  const stage = params.get("stage") ?? "";
  const within = params.get("join") ?? "";
  const ordering = params.get("sort") ?? "name";
  const page = Number(params.get("page") ?? 1);
  const [creating, setCreating] = useState(false);

  const set = (key: string, value: string) => {
    const next = new URLSearchParams(params);
    if (value) next.set(key, value);
    else next.delete(key);
    if (key !== "page") next.delete("page");
    setParams(next, { replace: true });
  };

  const jobs = useData(() => api<Job[]>("/api/jobs/"), []);
  const list = useData(
    () => api<Page<Candidate>>(`/api/candidates/${qs({ q, job, stage, join_within_days: within, ordering, page })}`),
    [q, job, stage, within, ordering, page],
  );
  const pages = list.data ? Math.max(1, Math.ceil(list.data.count / 25)) : 1;

  return (
    <div>
      <PageHeader
        title="Candidates"
        description={list.data ? `${list.data.count} candidate${list.data.count === 1 ? "" : "s"}` : " "}
        actions={user.role !== "viewer" && (
          <Button variant="primary" onClick={() => setCreating(true)}>
            <Plus className="size-3.5" /> New candidate
          </Button>
        )}
      />

      <div className="flex flex-wrap items-center gap-2 border-b border-zinc-200 px-6 py-3">
        <div className="relative w-full sm:w-64">
          <Search className="pointer-events-none absolute top-2 left-2.5 size-4 text-zinc-400" />
          <Input
            aria-label="Search candidates"
            placeholder="Search name, skill, company…"
            className="pl-8"
            value={search}
            onChange={(e) => {
              setSearch(e.target.value);
              set("q", e.target.value);
            }}
          />
        </div>
        <Select aria-label="Job" className="w-auto" value={job} onChange={(e) => set("job", e.target.value)}>
          <option value="">All jobs</option>
          {jobs.data?.map((j) => <option key={j.id} value={j.id}>{j.title}</option>)}
        </Select>
        <Select aria-label="Stage" className="w-auto" value={stage} onChange={(e) => set("stage", e.target.value)}>
          <option value="">All stages</option>
          {STAGES.map((s) => <option key={s} value={s}>{STAGE_LABEL[s]}</option>)}
        </Select>
        <Select aria-label="Joining" className="w-auto" value={within} onChange={(e) => set("join", e.target.value)}>
          {JOIN_OPTIONS.map((o) => <option key={o.value} value={o.value}>{o.label}</option>)}
        </Select>
        <div className="ml-auto flex items-center gap-2 text-xs text-zinc-500">
          Sort
          <Select aria-label="Sort" className="w-auto" value={ordering} onChange={(e) => set("sort", e.target.value)}>
            {SORTS.map((s) => <option key={s.value} value={s.value}>{s.label}</option>)}
          </Select>
        </div>
      </div>

      {list.error && <div className="p-6"><ErrorBanner message={list.error.message} onRetry={list.reload} /></div>}

      <div className="overflow-x-auto">
        <table className="w-full min-w-[860px] text-[13px]">
          <thead>
            <tr className="border-b border-zinc-200 text-left text-xs text-zinc-500">
              <th className="py-2 pr-3 pl-6 font-medium">Name</th>
              <th className="px-3 py-2 font-medium">Job</th>
              <th className="px-3 py-2 font-medium">Stage</th>
              <th className="px-3 py-2 font-medium">Can join</th>
              <th className="px-3 py-2 text-right font-medium">Notice</th>
              <th className="px-3 py-2 text-right font-medium">Expected CTC</th>
              <th className="px-3 py-2 text-right font-medium">Experience</th>
              <th className="py-2 pr-6 pl-3 font-medium">Location</th>
            </tr>
          </thead>
          <tbody className={cx(list.loading && list.data && "opacity-60 transition-opacity")}>
            {list.data?.results.map((c) => {
              const d = daysFromToday(c.earliest_join_date);
              return (
                <tr
                  key={c.id}
                  onClick={() => openCandidate(c.id)}
                  className="cursor-pointer border-b border-zinc-100 transition-colors hover:bg-zinc-50"
                >
                  <td className="py-2 pr-3 pl-6">
                    <button className="text-left font-medium text-zinc-900 hover:underline" onClick={(e) => { e.stopPropagation(); openCandidate(c.id); }}>
                      {c.full_name}
                    </button>
                    <div className="text-xs text-zinc-500">{c.current_company || c.email}</div>
                  </td>
                  <td className="px-3 py-2 text-zinc-700">{c.job_title}</td>
                  <td className="px-3 py-2"><StageBadge stage={c.stage} /></td>
                  <td className={cx("px-3 py-2", d !== null && d <= 30 ? "text-emerald-700" : "text-zinc-600")}>{joinLabel(c.earliest_join_date)}</td>
                  <td className="px-3 py-2 text-right tabular-nums text-zinc-600">{fmtValue("notice_period_days", c.notice_period_days)}</td>
                  <td className="px-3 py-2 text-right tabular-nums text-zinc-600">{fmtValue("expected_ctc_lpa", c.expected_ctc_lpa)}</td>
                  <td className="px-3 py-2 text-right tabular-nums text-zinc-600">{fmtValue("experience_years", c.experience_years)}</td>
                  <td className="py-2 pr-6 pl-3 text-zinc-600">{c.location || "—"}</td>
                </tr>
              );
            })}
          </tbody>
        </table>
        {list.loading && !list.data && <div className="flex justify-center py-16 text-zinc-400"><Spinner /></div>}
        {list.data?.count === 0 && (
          <EmptyState title="No candidates match">Try clearing a filter, or import a CSV.</EmptyState>
        )}
      </div>

      {list.data && pages > 1 && (
        <div className="flex items-center justify-end gap-2 px-6 py-3 text-xs text-zinc-500">
          Page {page} of {pages}
          <Button size="sm" variant="secondary" disabled={page <= 1} onClick={() => set("page", String(page - 1))} aria-label="Previous page">
            <ChevronLeft className="size-3.5" />
          </Button>
          <Button size="sm" variant="secondary" disabled={page >= pages} onClick={() => set("page", String(page + 1))} aria-label="Next page">
            <ChevronRight className="size-3.5" />
          </Button>
        </div>
      )}

      {creating && jobs.data && <NewCandidate jobs={jobs.data} onClose={() => setCreating(false)} />}
    </div>
  );
}

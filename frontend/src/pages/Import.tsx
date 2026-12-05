import { FileUp } from "lucide-react";
import { useRef, useState } from "react";
import { Badge, Button, ErrorBanner, PageHeader, Stat } from "@/components/ui";
import { cx } from "@/lib/cx";
import type { ApiError} from "@/lib/api";
import { api, notifyDataChanged } from "@/lib/api";
import { useCurrentUser } from "@/lib/useAuth";
import type { ImportReport, ImportRow } from "@/lib/types";

const STATUS: Record<ImportRow["status"], { label: string; tone: "neutral" | "green" | "amber" | "red" | "blue" }> = {
  ok: { label: "Clean", tone: "green" },
  fixed: { label: "Fixed", tone: "blue" },
  merged: { label: "Merged", tone: "blue" },
  rejected: { label: "Rejected", tone: "red" },
  skipped: { label: "Skipped", tone: "neutral" },
};

type Filter = "all" | "changed" | "rejected";

export default function Import() {
  const user = useCurrentUser();
  const fileRef = useRef<HTMLInputElement>(null);
  const [report, setReport] = useState<ImportReport | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState<"upload" | "commit" | null>(null);
  const [filter, setFilter] = useState<Filter>("all");
  const [dragging, setDragging] = useState(false);

  async function upload(file: File) {
    setBusy("upload");
    setError("");
    setReport(null);
    const form = new FormData();
    form.append("file", file);
    try {
      setReport(await api<ImportReport>("/api/imports/", { form }));
      setFilter("all");
    } catch (e) {
      setError((e as ApiError).message);
    } finally {
      setBusy(null);
    }
  }

  async function commit() {
    if (!report) return;
    setBusy("commit");
    try {
      setReport(await api<ImportReport>(`/api/imports/${report.id}/commit/`, { method: "POST" }));
      notifyDataChanged();
    } catch (e) {
      setError((e as ApiError).message);
    } finally {
      setBusy(null);
    }
  }

  const s = report?.summary;
  const rows = report?.rows.filter((r) =>
    filter === "all" ? true : filter === "rejected" ? r.status === "rejected" : ["fixed", "merged", "skipped"].includes(r.status),
  );

  return (
    <div>
      <PageHeader
        title="Import CSV"
        description="Load a recruiter spreadsheet. You see every fix and rejection before anything is saved."
        actions={
          <Button variant="ghost" onClick={downloadSample}>Download a messy sample</Button>
        }
      />
      <div className="space-y-5 p-6">
        {user.role === "viewer" && <ErrorBanner message="Viewers cannot import data. Sign in as a recruiter or hiring manager." />}

        {!report && (
          <label
            onDragOver={(e) => { e.preventDefault(); setDragging(true); }}
            onDragLeave={() => setDragging(false)}
            onDrop={(e) => { e.preventDefault(); setDragging(false); const f = e.dataTransfer.files[0]; if (f) upload(f); }}
            className={cx(
              "flex cursor-pointer flex-col items-center justify-center rounded-lg border border-dashed px-6 py-12 text-center transition-colors",
              dragging ? "border-accent-500 bg-accent-50" : "border-zinc-300 hover:border-zinc-400 hover:bg-zinc-50",
            )}
          >
            <FileUp className="size-5 text-zinc-400" strokeWidth={1.75} />
            <p className="mt-2 text-[13px] font-medium text-zinc-800">{busy === "upload" ? "Reading file…" : "Drop a CSV here, or click to choose"}</p>
            <p className="mt-1 text-xs text-zinc-500">Header names, notice periods, salaries, phones and stages are cleaned. Up to 2 MB.</p>
            <input ref={fileRef} type="file" accept=".csv,text/csv" className="sr-only" disabled={!!busy || user.role === "viewer"}
              onChange={(e) => { const f = e.target.files?.[0]; if (f) upload(f); e.target.value = ""; }} />
          </label>
        )}

        {error && <ErrorBanner message={error} />}

        {report && s && (
          <>
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div>
                <p className="text-[13px] font-medium">{report.filename}</p>
                <p className="text-xs text-zinc-500">
                  {report.committed ? `Imported ${s.imported} candidates.` : "Preview only. Nothing has been saved yet."}
                </p>
              </div>
              <div className="flex gap-2">
                <Button variant="ghost" onClick={() => { setReport(null); setError(""); }}>{report.committed ? "Import another file" : "Cancel"}</Button>
                {!report.committed && (
                  <Button variant="primary" onClick={commit} loading={busy === "commit"} disabled={!s.importable}>
                    Import {s.importable} candidate{s.importable === 1 ? "" : "s"}
                  </Button>
                )}
              </div>
            </div>

            <div className="grid grid-cols-2 divide-x divide-y divide-zinc-200 overflow-hidden rounded-lg border border-zinc-200 sm:grid-cols-5 sm:divide-y-0">
              <Stat label="Rows read" value={s.total_rows} />
              <Stat label="Ready to import" value={s.importable} />
              <Stat label="Cleaned up" value={s.fixed + s.merged} hint={`${s.merged} merged duplicates`} />
              <Stat label="Rejected" value={s.rejected} hint="with a reason each" />
              <Stat label="Skipped" value={s.skipped} hint="blank or duplicate lines" />
            </div>

            <div className="flex gap-1" role="tablist">
              {([["all", "All rows"], ["changed", "Changed"], ["rejected", "Rejected"]] as const).map(([k, label]) => (
                <button key={k} role="tab" aria-selected={filter === k} onClick={() => setFilter(k)}
                  className={cx("rounded-md px-2.5 py-1 text-[13px]", filter === k ? "bg-zinc-100 font-medium text-zinc-900" : "text-zinc-500 hover:text-zinc-800")}>
                  {label}
                </button>
              ))}
            </div>

            <div className="overflow-hidden rounded-lg border border-zinc-200">
              <table className="w-full text-[13px]">
                <thead className="bg-zinc-50 text-left text-xs text-zinc-500">
                  <tr>
                    <th className="w-16 px-3 py-2 font-medium">Line</th>
                    <th className="w-48 px-3 py-2 font-medium">Candidate</th>
                    <th className="w-24 px-3 py-2 font-medium">Result</th>
                    <th className="px-3 py-2 font-medium">What happened</th>
                  </tr>
                </thead>
                <tbody>
                  {rows?.map((r) => (
                    <tr key={r.row} className="border-t border-zinc-100 align-top">
                      <td className="px-3 py-2 tabular-nums text-zinc-400">{r.row}</td>
                      <td className="px-3 py-2 font-medium text-zinc-800">{r.label || "—"}</td>
                      <td className="px-3 py-2"><Badge tone={STATUS[r.status].tone}>{STATUS[r.status].label}</Badge></td>
                      <td className="px-3 py-2 text-xs leading-relaxed">
                        {r.errors.map((e, i) => <div key={i} className="text-rose-700">{e}</div>)}
                        {r.fixes.map((f, i) => <div key={i} className="text-zinc-600">{f}</div>)}
                        {!r.errors.length && !r.fixes.length && <span className="text-zinc-400">No changes needed</span>}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </>
        )}
      </div>
    </div>
  );
}

const SAMPLE = `Candidate Name,Email ID,Mobile,Applied For,Current Status,Notice Period,LWD,Expected CTC,Total Exp,City,Key Skills,Source
ANJALI RAO, Anjali.Rao@Example.com ,098765-11111,Sr. Backend Engg,shortlisted,2,,"24,00,000",5 yrs,bangalore,Python; Django; Python,linked in
Dev Malik,dev.malik@example.com,+91 99999 22222,Frontend Dev,L1,serving notice,20/12/2026,85k per month,3,Gurgaon,React | TypeScript,referral
No Email Person,,9876500000,Data Analyst,Applied,30 days,,8 LPA,1,Delhi,SQL,Naukri
Ravi Teja,ravi.teja@example,9876511111,DevOps Engineer,Applied,60-90 days,,1.2 Cr,12 years,hyd,Kubernetes,Agency
`;

function downloadSample() {
  const url = URL.createObjectURL(new Blob([SAMPLE], { type: "text/csv" }));
  const a = document.createElement("a");
  a.href = url;
  a.download = "messy_sample.csv";
  a.click();
  URL.revokeObjectURL(url);
}

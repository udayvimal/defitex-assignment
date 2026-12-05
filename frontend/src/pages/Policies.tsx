import { Search, Upload } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { Button, EmptyState, ErrorBanner, Input, PageHeader, Spinner } from "@/components/ui";
import { cx } from "@/lib/cx";
import type { ApiError} from "@/lib/api";
import { api, notifyDataChanged, qs } from "@/lib/api";
import { useCurrentUser } from "@/lib/useAuth";
import { fmtDate } from "@/lib/format";
import { useData, useDebounced } from "@/lib/hooks";
import type { PolicyDoc } from "@/lib/types";

interface Hit { chunk_id: number; section: string; text: string; score: number; matched: string[] }

export default function Policies() {
  const user = useCurrentUser();
  const [params, setParams] = useSearchParams();
  const docs = useData(() => api<PolicyDoc[]>("/api/policies/").then((d) => (Array.isArray(d) ? d : (d as { results: PolicyDoc[] }).results)), []);
  const docId = Number(params.get("doc")) || docs.data?.[0]?.id;
  const clauseId = Number(params.get("clause"));
  const doc = useData(() => (docId ? api<PolicyDoc>(`/api/policies/${docId}/`) : Promise.resolve(null)), [docId]);
  const [uploading, setUploading] = useState(false);
  const [error, setError] = useState("");
  const [query, setQuery] = useState("");
  const q = useDebounced(query, 300);
  const [result, setResult] = useState<{ q: string; hits: Hit[] } | null>(null);
  const hits = q.trim() && result?.q === q ? result.hits : null;
  const clauseRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!q.trim()) return;
    api<Hit[]>(`/api/policies/search/${qs({ q })}`)
      .then((found) => setResult({ q, hits: found }))
      .catch(() => setResult({ q, hits: [] }));
  }, [q]);

  useEffect(() => {
    clauseRef.current?.scrollIntoView({ behavior: "smooth", block: "center" });
  }, [doc.data, clauseId]);

  async function upload(file: File) {
    setUploading(true);
    setError("");
    const form = new FormData();
    form.append("file", file);
    try {
      const created = await api<PolicyDoc>("/api/policies/", { form });
      notifyDataChanged();
      setParams({ doc: String(created.id) });
    } catch (e) {
      setError((e as ApiError).message);
    } finally {
      setUploading(false);
    }
  }

  const highlight = new Set(hits?.map((h) => h.chunk_id) ?? []);

  return (
    <div>
      <PageHeader
        title="Policies"
        description="The assistant answers policy questions only from these documents, and cites the clause."
        actions={user.role !== "viewer" && (
          <label className="inline-flex h-8 cursor-pointer items-center gap-1.5 rounded-md border border-zinc-200 bg-white px-3 text-[13px] font-medium shadow-xs hover:bg-zinc-50">
            {uploading ? <Spinner className="size-3.5" /> : <Upload className="size-3.5" />} Upload .md, .txt or .pdf
            <input type="file" accept=".md,.txt,.pdf" className="sr-only" disabled={uploading}
              onChange={(e) => { const f = e.target.files?.[0]; if (f) upload(f); e.target.value = ""; }} />
          </label>
        )}
      />
      {error && <div className="px-6 pt-4"><ErrorBanner message={error} /></div>}

      <div className="grid gap-6 p-6 lg:grid-cols-[220px_1fr]">
        <nav aria-label="Documents" className="space-y-1">
          {docs.data?.map((d) => (
            <button key={d.id} onClick={() => setParams({ doc: String(d.id) })}
              className={cx("block w-full rounded-md px-2.5 py-2 text-left", d.id === docId ? "bg-zinc-100" : "hover:bg-zinc-50")}>
              <div className="truncate text-[13px] font-medium">{d.title}</div>
              <div className="text-[11px] text-zinc-500">{d.chunk_count} clauses · {fmtDate(d.created_at)}</div>
            </button>
          ))}
          {docs.data?.length === 0 && <p className="px-2.5 text-[13px] text-zinc-500">No documents yet.</p>}
        </nav>

        <div className="min-w-0">
          <div className="relative mb-4 max-w-md">
            <Search className="pointer-events-none absolute top-2 left-2.5 size-4 text-zinc-400" />
            <Input className="pl-8" placeholder="Test a question: what would the assistant find?" value={query} onChange={(e) => setQuery(e.target.value)} aria-label="Search policy" />
          </div>
          {hits && (
            <p className="mb-4 text-xs text-zinc-500">
              {hits.length ? `${hits.length} matching clause${hits.length > 1 ? "s" : ""} highlighted below (keyword match: ${[...new Set(hits.flatMap((h) => h.matched))].join(", ")}).` : "Nothing matches. The assistant would say it doesn't know."}
            </p>
          )}
          {doc.loading && !doc.data ? <div className="flex justify-center py-16 text-zinc-400"><Spinner /></div> : doc.data ? (
            <div className="max-w-3xl space-y-1">
              {doc.data.chunks?.map((c) => {
                const active = c.id === clauseId || highlight.has(c.id);
                return (
                  <div key={c.id} id={`clause-${c.id}`} ref={c.id === clauseId ? clauseRef : undefined}
                    className={cx("rounded-md px-3 py-2 transition-colors", active ? "bg-amber-50 ring-1 ring-amber-200" : "hover:bg-zinc-50")}>
                    <div className="text-xs font-medium text-zinc-500">{c.section}</div>
                    <p className="mt-0.5 text-[13px] leading-relaxed text-zinc-800">{c.text}</p>
                  </div>
                );
              })}
            </div>
          ) : (
            <EmptyState title="No policy uploaded">Upload a hiring policy so the assistant can answer rule questions.</EmptyState>
          )}
          {doc.data && user.role !== "viewer" && (
            <Button variant="ghost" size="sm" className="mt-6 text-rose-700" onClick={async () => {
              const current = doc.data;
              if (!current || !confirm(`Delete "${current.title}"? The assistant will no longer use it.`)) return;
              await api(`/api/policies/${current.id}/`, { method: "DELETE" });
              setParams({});
              notifyDataChanged();
            }}>Delete this document</Button>
          )}
        </div>
      </div>
    </div>
  );
}

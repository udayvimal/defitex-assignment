import { Undo2 } from "lucide-react";
import { useState } from "react";
import { useSearchParams } from "react-router-dom";
import { useOpenCandidate } from "@/lib/useOpenCandidate";
import ChangeList from "@/components/ChangeList";
import { Badge, Button, EmptyState, ErrorBanner, PageHeader, Spinner } from "@/components/ui";
import { cx } from "@/lib/cx";
import type { ApiError} from "@/lib/api";
import { api, notifyDataChanged, qs } from "@/lib/api";
import { useCurrentUser } from "@/lib/useAuth";
import { fmtDateTime } from "@/lib/format";
import { useData } from "@/lib/hooks";
import type { AuditEntry, Page } from "@/lib/types";

const FILTERS = [
  { key: "", label: "Everything" },
  { key: "agent", label: "Assistant" },
  { key: "ui", label: "App" },
  { key: "import", label: "Imports" },
];

const ACTION_TONE: Record<string, "neutral" | "green" | "amber" | "red" | "blue" | "violet"> = {
  propose: "violet", reject: "neutral", update: "blue", create: "green", delete: "red", undo: "amber", import: "neutral",
};

export default function Activity() {
  const user = useCurrentUser();
  const openCandidate = useOpenCandidate();
  const [params, setParams] = useSearchParams();
  const via = params.get("via") ?? "";
  const page = Number(params.get("page") ?? 1);
  const log = useData(() => api<Page<AuditEntry>>(`/api/audit/${qs({ via, page })}`), [via, page]);
  const [undoing, setUndoing] = useState<number | null>(null);
  const [error, setError] = useState("");

  async function undo(entry: AuditEntry) {
    setUndoing(entry.id);
    setError("");
    try {
      await api(`/api/audit/${entry.id}/undo/`, { method: "POST" });
      notifyDataChanged();
    } catch (e) {
      setError((e as ApiError).message);
    } finally {
      setUndoing(null);
    }
  }

  return (
    <div>
      <PageHeader title="Activity" description="Every change and every assistant proposal: who, when, before and after." />
      <div className="flex gap-1 border-b border-zinc-200 px-6 py-2.5" role="tablist">
        {FILTERS.map((f) => (
          <button key={f.key} role="tab" aria-selected={via === f.key} onClick={() => setParams(f.key ? { via: f.key } : {})}
            className={cx("rounded-md px-2.5 py-1 text-[13px]", via === f.key ? "bg-zinc-100 font-medium text-zinc-900" : "text-zinc-500 hover:text-zinc-800")}>
            {f.label}
          </button>
        ))}
      </div>
      {(error || log.error) && <div className="px-6 pt-4"><ErrorBanner message={error || (log.error?.message ?? "")} /></div>}
      {!log.data ? (
        <div className="flex justify-center py-16 text-zinc-400"><Spinner /></div>
      ) : log.data.results.length === 0 ? (
        <EmptyState title="Nothing here yet">Changes made in the app, by import or through the assistant appear here.</EmptyState>
      ) : (
        <ul className="divide-y divide-zinc-100">
          {log.data.results.map((e) => (
            <li key={e.id} className="flex gap-4 px-6 py-3">
              <div className="w-32 shrink-0 pt-0.5 text-xs text-zinc-400 tabular-nums">{fmtDateTime(e.created_at)}</div>
              <div className="min-w-0 flex-1">
                <div className="flex flex-wrap items-center gap-2 text-[13px]">
                  <Badge tone={ACTION_TONE[e.action] ?? "neutral"}>{e.action_label}</Badge>
                  {e.entity_type === "candidate" && e.entity_id ? (
                    <button className="font-medium text-zinc-900 hover:underline" onClick={() => e.entity_id && openCandidate(e.entity_id)}>{e.entity_label}</button>
                  ) : (
                    <span className="font-medium text-zinc-900">{e.entity_label}</span>
                  )}
                  <span className="text-xs text-zinc-500">by {e.actor_name ?? "System"} · {e.via_label}</span>
                  {e.undone && <Badge>Undone</Badge>}
                </div>
                {e.action !== "create" && e.action !== "import" && <ChangeList before={e.before} after={e.after} />}
                {e.action === "import" && e.after && <p className="mt-1 text-xs text-zinc-500">{String(e.after.imported)} candidates imported</p>}
              </div>
              {e.can_undo && user.role !== "viewer" && (
                <Button size="sm" variant="ghost" loading={undoing === e.id} onClick={() => undo(e)} className="self-start">
                  <Undo2 className="size-3.5" /> Undo
                </Button>
              )}
            </li>
          ))}
        </ul>
      )}
      {log.data && log.data.count > 25 && (
        <div className="flex items-center justify-end gap-2 px-6 py-3 text-xs text-zinc-500">
          <Button size="sm" disabled={!log.data.previous} onClick={() => setParams({ ...(via && { via }), page: String(page - 1) })}>Newer</Button>
          <Button size="sm" disabled={!log.data.next} onClick={() => setParams({ ...(via && { via }), page: String(page + 1) })}>Older</Button>
        </div>
      )}
    </div>
  );
}

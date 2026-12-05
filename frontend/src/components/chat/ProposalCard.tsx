import { ArrowRight, Check, ShieldCheck } from "lucide-react";
import { useState } from "react";
import type { ApiError} from "@/lib/api";
import { api, notifyDataChanged } from "@/lib/api";
import { FIELD_LABEL, fmtValue } from "@/lib/format";
import type { Proposal } from "@/lib/types";
import { useOpenCandidate } from "@/lib/useOpenCandidate";
import { Badge, Button } from "@/components/ui";
import { cx } from "@/lib/cx";

const STATUS_TONE: Record<Proposal["status"], "neutral" | "green" | "amber" | "red" | "violet"> = {
  proposed: "violet",
  executed: "green",
  rejected: "neutral",
  stale: "amber",
  expired: "neutral",
  failed: "red",
  undone: "neutral",
};

const KIND_TITLE: Record<Proposal["kind"], string> = {
  move_stage: "Move stage",
  update: "Update details",
  add_note: "Add note",
};

interface ProposalCardProps {
  proposal: Proposal;
  onChange: (p: Proposal) => void;
}

export default function ProposalCard({ proposal, onChange }: ProposalCardProps) {
  const openCandidate = useOpenCandidate();
  const [busy, setBusy] = useState<"approve" | "reject" | null>(null);
  const [error, setError] = useState("");
  const open = proposal.status === "proposed";

  async function decide(kind: "approve" | "reject") {
    setBusy(kind);
    setError("");
    try {
      const updated = await api<Proposal>(`/api/actions/${proposal.id}/${kind}/`, { body: { token: proposal.approval_token } });
      onChange({ ...proposal, ...updated });
      if (kind === "approve") notifyDataChanged();
    } catch (e) {
      const err = e as ApiError;
      setError(err.message);
      const status = err.body.status as Proposal["status"] | undefined;
      if (status) onChange({ ...proposal, status, status_label: status[0].toUpperCase() + status.slice(1) });
    } finally {
      setBusy(null);
    }
  }

  const fields = Object.keys(proposal.changes);

  return (
    <div className={cx("animate-in overflow-hidden rounded-lg border bg-white", open ? "border-zinc-300 shadow-sm" : "border-zinc-200")}>
      <div className="flex items-center gap-2 border-b border-zinc-100 px-3 py-2">
        <ShieldCheck className="size-3.5 text-zinc-400" />
        <span className="text-xs font-medium text-zinc-700">{KIND_TITLE[proposal.kind]}</span>
        <span className="text-xs text-zinc-400">·</span>
        <button className="truncate text-xs font-medium text-zinc-900 hover:underline" onClick={() => openCandidate(proposal.candidate)}>
          {proposal.candidate_name}
        </button>
        <Badge tone={STATUS_TONE[proposal.status]} className="ml-auto">
          {open ? "Needs your approval" : proposal.status_label}
        </Badge>
      </div>

      <div className="space-y-1.5 px-3 py-2.5">
        {fields.map((f) =>
          f === "notes" ? (
            <div key={f} className="text-xs">
              <div className="mb-1 text-zinc-500">New note</div>
              <p className="rounded bg-emerald-50/60 px-2 py-1.5 whitespace-pre-wrap text-zinc-800">
                {String(proposal.changes[f]).slice(String(proposal.before[f] ?? "").length).trim()}
              </p>
            </div>
          ) : (
            <div key={f} className="grid grid-cols-[88px_1fr] items-baseline gap-2 text-xs">
              <span className="text-zinc-500">{FIELD_LABEL[f] ?? f}</span>
              <span className="flex flex-wrap items-center gap-1.5">
                <span className="text-zinc-400 line-through decoration-zinc-300">{fmtValue(f, proposal.before[f])}</span>
                <ArrowRight className="size-3 text-zinc-300" />
                <span className="font-medium text-zinc-900">{fmtValue(f, proposal.changes[f])}</span>
              </span>
            </div>
          ),
        )}
        {proposal.reason && <p className="pt-0.5 text-xs text-zinc-500">Reason: {proposal.reason}</p>}
      </div>

      {error && <p className="border-t border-zinc-100 bg-amber-50 px-3 py-2 text-xs text-amber-900">{error}</p>}

      {open && (
        <div className="flex items-center justify-end gap-2 border-t border-zinc-100 bg-zinc-50/60 px-3 py-2">
          <span className="mr-auto text-[11px] text-zinc-400">Nothing changes until you approve.</span>
          <Button size="sm" variant="ghost" loading={busy === "reject"} disabled={!!busy} onClick={() => decide("reject")}>Reject</Button>
          <Button size="sm" variant="primary" loading={busy === "approve"} disabled={!!busy} onClick={() => decide("approve")}>
            <Check className="size-3.5" /> Approve
          </Button>
        </div>
      )}
      {proposal.status === "executed" && (
        <p className="border-t border-zinc-100 px-3 py-2 text-[11px] text-zinc-500">Applied and logged. You can undo it from Activity.</p>
      )}
    </div>
  );
}

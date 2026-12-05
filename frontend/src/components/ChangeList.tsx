import { ArrowRight } from "lucide-react";
import { fmtValue } from "@/lib/format";

interface ChangeListProps {
  before: Record<string, unknown> | null;
  after: Record<string, unknown> | null;
}

export default function ChangeList({ before, after }: ChangeListProps) {
  if (!before || !after) return null;
  const keys = Object.keys(after).filter((k) => k !== "version");
  return (
    <ul className="mt-1 space-y-0.5">
      {keys.map((k) => (
        <li key={k} className="flex flex-wrap items-baseline gap-1.5 text-xs text-zinc-600">
          <span className="text-zinc-400">{labelFor(k)}</span>
          <span className="line-through decoration-zinc-300">{short(k, before[k])}</span>
          <ArrowRight className="size-3 self-center text-zinc-300" />
          <span className="text-zinc-900">{short(k, after[k])}</span>
        </li>
      ))}
    </ul>
  );
}

function labelFor(k: string) {
  return k.replace(/_/g, " ").replace(/ lpa$/, "").replace(/^./, (s) => s.toUpperCase());
}

function short(k: string, v: unknown) {
  const s = fmtValue(k, v);
  return s.length > 80 ? "…" + s.slice(-80) : s;
}


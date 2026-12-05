import { Briefcase, FileText, User } from "lucide-react";
import type { ReactNode } from "react";
import { useNavigate } from "react-router-dom";
import type { Source } from "@/lib/types";
import { useOpenCandidate } from "@/lib/useOpenCandidate";

interface SourceChipProps {
  source: Source;
}

export function SourceChip({ source }: SourceChipProps) {
  const openCandidate = useOpenCandidate();
  const navigate = useNavigate();
  const Icon = source.type === "candidate" ? User : source.type === "job" ? Briefcase : FileText;
  const open = () => {
    if (source.type === "candidate") openCandidate(source.object_id);
    else if (source.type === "job") navigate(`/jobs?job=${source.object_id}`);
    else navigate(`/policies?doc=${source.document_id}&clause=${source.object_id}`);
  };
  return (
    <button
      onClick={open}
      title={`Open ${source.type}: ${source.label}`}
      className="mx-0.5 inline-flex max-w-[220px] translate-y-[-1px] items-center gap-1 rounded border border-zinc-200 bg-white px-1.5 py-px align-middle text-[11px] font-medium text-zinc-700 transition-colors hover:border-accent-500/40 hover:bg-accent-50 hover:text-accent-700"
    >
      <Icon className="size-3 shrink-0 text-zinc-400" strokeWidth={2} />
      <span className="truncate">{source.label}</span>
    </button>
  );
}

const TOKEN_RE = /(\*\*[^*]+\*\*|`[^`]+`|\[(?:[CJP]\d+)(?:\s*,\s*[CJP]\d+)*\])/g;

function inline(text: string, sources: Map<string, Source>, keyBase: string): ReactNode[] {
  return text.split(TOKEN_RE).map((part, i) => {
    const key = `${keyBase}-${i}`;
    if (!part) return null;
    if (part.startsWith("**") && part.endsWith("**")) return <strong key={key} className="font-semibold">{part.slice(2, -2)}</strong>;
    if (part.startsWith("`") && part.endsWith("`")) return <code key={key} className="rounded bg-zinc-100 px-1 text-[12px]">{part.slice(1, -1)}</code>;
    if (/^\[[CJP]\d+/.test(part)) {
      const ids = part.slice(1, -1).split(",").map((s) => s.trim());
      return ids.map((id) => {
        const s = sources.get(id);
        return s ? <SourceChip key={`${key}-${id}`} source={s} /> : null;
      });
    }
    return <span key={key}>{part}</span>;
  });
}

interface AnswerProps {
  text: string;
  sources: Source[];
}

export function Answer({ text, sources }: AnswerProps) {
  const map = new Map(sources.map((s) => [s.id, s]));
  const lines = text.replace(/\r/g, "").split("\n");
  const blocks: ReactNode[] = [];
  let i = 0;
  while (i < lines.length) {
    const line = lines[i];
    if (!line.trim()) { i++; continue; }
    if (/^\s*([-*•]|\d+[.)])\s+/.test(line)) {
      const ordered = /^\s*\d/.test(line);
      const items: string[] = [];
      while (i < lines.length && /^\s*([-*•]|\d+[.)])\s+/.test(lines[i])) {
        items.push(lines[i].replace(/^\s*([-*•]|\d+[.)])\s+/, ""));
        i++;
      }
      const List = ordered ? "ol" : "ul";
      blocks.push(
        <List key={i} className={ordered ? "list-decimal space-y-1 pl-5" : "list-disc space-y-1 pl-4 marker:text-zinc-300"}>
          {items.map((it, j) => <li key={j}>{inline(it, map, `${i}-${j}`)}</li>)}
        </List>,
      );
      continue;
    }
    if (line.trim().startsWith("|")) {
      const rows: string[][] = [];
      while (i < lines.length && lines[i].trim().startsWith("|")) {
        const cells = lines[i].trim().replace(/^\||\|$/g, "").split("|").map((c) => c.trim());
        if (!cells.every((c) => /^:?-{2,}:?$/.test(c))) rows.push(cells);
        i++;
      }
      const [head, ...body] = rows;
      blocks.push(
        <div key={i} className="overflow-x-auto rounded-md border border-zinc-200">
          <table className="w-full text-xs">
            <thead className="bg-zinc-50 text-left text-zinc-500">
              <tr>{head?.map((h, j) => <th key={j} className="px-2 py-1.5 font-medium">{inline(h, map, `h${i}-${j}`)}</th>)}</tr>
            </thead>
            <tbody>
              {body.map((r, k) => (
                <tr key={k} className="border-t border-zinc-100">
                  {r.map((c, j) => <td key={j} className="px-2 py-1.5 align-top">{inline(c, map, `${i}-${k}-${j}`)}</td>)}
                </tr>
              ))}
            </tbody>
          </table>
        </div>,
      );
      continue;
    }
    const heading = line.match(/^#{1,4}\s+(.*)/);
    blocks.push(
      heading
        ? <p key={i} className="font-semibold">{inline(heading[1], map, `p${i}`)}</p>
        : <p key={i}>{inline(line, map, `p${i}`)}</p>,
    );
    i++;
  }
  return <div className="space-y-2 text-[13px] leading-relaxed text-zinc-800">{blocks}</div>;
}

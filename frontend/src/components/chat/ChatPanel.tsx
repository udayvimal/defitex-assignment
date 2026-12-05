import { ArrowUp, Check, CircleAlert, RotateCcw, Sparkles, X } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { stream } from "@/lib/api";
import { useCurrentUser } from "@/lib/useAuth";
import type { ChatMessage, ChatStep, Proposal, Source } from "@/lib/types";
import { Spinner } from "@/components/ui";
import { cx } from "@/lib/cx";
import { Answer } from "@/components/chat/Answer";
import ProposalCard from "@/components/chat/ProposalCard";

const SUGGESTIONS = [
  "Who can join soon?",
  "Who has to approve a notice period buyout?",
  "Move Bhavna Sood to the Interview stage",
  "Summarise Kabir Malhotra's profile",
  "What is the relocation allowance?",
];

const storeKey = (userId: number) => `hd.chat.${userId}`;

interface ChatPanelProps {
  onClose: () => void;
}

export default function ChatPanel({ onClose }: ChatPanelProps) {
  const user = useCurrentUser();
  const [messages, setMessages] = useState<ChatMessage[]>(() => {
    try {
      return JSON.parse(sessionStorage.getItem(storeKey(user.id)) ?? "[]");
    } catch {
      return [];
    }
  });
  const [input, setInput] = useState("");
  const [busy, setBusy] = useState(false);
  const endRef = useRef<HTMLDivElement>(null);
  const abortRef = useRef<AbortController | null>(null);
  const inputRef = useRef<HTMLTextAreaElement>(null);

  useEffect(() => {
    sessionStorage.setItem(storeKey(user.id), JSON.stringify(messages.filter((m) => !m.pending)));
    endRef.current?.scrollIntoView({ behavior: "smooth", block: "end" });
  }, [messages, user.id]);

  useEffect(() => () => abortRef.current?.abort(), []);

  const updateLast = (fn: (m: ChatMessage) => ChatMessage) =>
    setMessages((all) => [...all.slice(0, -1), fn(all[all.length - 1])]);

  async function send(text: string) {
    const content = text.trim();
    if (!content || busy) return;
    const history = [...messages.filter((m) => !m.error && m.content), { role: "user" as const, content }]
      .map(({ role, content }) => ({ role, content }));
    setMessages((all) => [...all, { role: "user", content }, { role: "assistant", content: "", steps: [], proposals: [], pending: true }]);
    setInput("");
    setBusy(true);
    const controller = new AbortController();
    abortRef.current = controller;

    try {
      await stream("/api/agent/chat/stream/", { messages: history }, (event) => {
        if (event.type === "step") {
          const step = event as unknown as ChatStep;
          updateLast((m) => {
            const steps = [...(m.steps ?? [])];
            const idx = steps.findIndex((s) => s.id === step.id);
            const next: ChatStep = { id: step.id, tool: step.tool, label: step.label, status: step.status };
            if (idx >= 0) steps[idx] = next;
            else steps.push(next);
            return { ...m, steps };
          });
        } else if (event.type === "proposal") {
          updateLast((m) => ({ ...m, proposals: [...(m.proposals ?? []), event.proposal as Proposal] }));
        } else if (event.type === "answer") {
          updateLast((m) => ({ ...m, content: event.content as string, sources: event.sources as Source[] }));
        } else if (event.type === "error") {
          updateLast((m) => ({ ...m, error: event.message as string }));
        }
      }, controller.signal);
    } catch (e) {
      if ((e as Error).name !== "AbortError") updateLast((m) => ({ ...m, error: (e as Error).message || "Could not reach the assistant." }));
    } finally {
      updateLast((m) => ({ ...m, pending: false }));
      setBusy(false);
      inputRef.current?.focus();
    }
  }

  function updateProposal(msgIndex: number, p: Proposal) {
    setMessages((all) => all.map((m, i) => (i === msgIndex ? { ...m, proposals: m.proposals?.map((x) => (x.id === p.id ? p : x)) } : m)));
  }

  return (
    <div className="flex h-full min-h-0 flex-col">
      <div className="flex h-14 shrink-0 items-center gap-2.5 border-b border-zinc-200 bg-white px-4">
        <div className="flex size-8 shrink-0 items-center justify-center rounded-lg bg-accent-600 text-white">
          <Sparkles className="size-4" strokeWidth={2} />
        </div>
        <div className="min-w-0 leading-tight">
          <div className="text-sm font-semibold text-zinc-900">Assistant</div>
          <div className="truncate text-xs text-zinc-500">Cites sources · asks before changing anything</div>
        </div>
        <div className="ml-auto flex items-center gap-1">
          {messages.length > 0 && (
            <button onClick={() => setMessages([])} disabled={busy} className="rounded p-1.5 text-zinc-400 hover:bg-zinc-100 hover:text-zinc-700" title="New conversation" aria-label="New conversation">
              <RotateCcw className="size-3.5" />
            </button>
          )}
          <button onClick={onClose} className="rounded p-1.5 text-zinc-400 hover:bg-zinc-100 hover:text-zinc-700" aria-label="Close assistant">
            <X className="size-4" />
          </button>
        </div>
      </div>

      <div className="scroll-thin min-h-0 flex-1 overflow-y-auto px-4 py-4">
        {messages.length === 0 ? (
          <div className="pt-6">
            <p className="text-[13px] font-medium text-zinc-900">Ask about candidates, jobs or the hiring policy.</p>
            <p className="mt-1 text-[13px] leading-relaxed text-zinc-500">
              Every answer links to the records it came from. If something isn't in the data, the assistant says so.
              It can suggest changes, but nothing is saved until you approve it.
            </p>
            <div className="mt-5 space-y-1.5">
              {SUGGESTIONS.map((s) => (
                <button key={s} onClick={() => send(s)} className="block w-full rounded-md border border-zinc-200 bg-white px-3 py-2 text-left text-[13px] text-zinc-700 shadow-xs transition-colors hover:border-accent-500/40 hover:bg-accent-50 hover:text-accent-700">
                  {s}
                </button>
              ))}
            </div>
          </div>
        ) : (
          <div className="space-y-5">
            {messages.map((m, i) =>
              m.role === "user" ? (
                <div key={i} className="flex justify-end">
                  <div className="max-w-[85%] rounded-lg bg-accent-600 px-3 py-2 text-[13px] whitespace-pre-wrap text-white">{m.content}</div>
                </div>
              ) : (
                <div key={i} className="space-y-2.5">
                  {!!m.steps?.length && (
                    <ul className="space-y-1">
                      {m.steps.map((s) => (
                        <li key={s.id} className="flex items-center gap-2 text-xs text-zinc-500">
                          {s.status === "running" ? <Spinner className="size-3 text-zinc-400" /> : s.label.startsWith("Error") ? <CircleAlert className="size-3 text-amber-500" /> : <Check className="size-3 text-zinc-400" />}
                          <span className={cx(s.status === "running" && "text-zinc-700")}>{s.label}</span>
                        </li>
                      ))}
                    </ul>
                  )}
                  {m.pending && !m.steps?.length && !m.content && (
                    <div className="flex items-center gap-2 text-xs text-zinc-500"><Spinner className="size-3" /> Thinking…</div>
                  )}
                  {m.content && (
                    <div className="rounded-lg border border-zinc-200 bg-white px-3.5 py-3 shadow-xs">
                      <Answer text={m.content} sources={m.sources ?? []} />
                    </div>
                  )}
                  {m.proposals?.map((p) => <ProposalCard key={p.id} proposal={p} onChange={(np) => updateProposal(i, np)} />)}
                  {m.error && (
                    <div role="alert" className="rounded-md border border-amber-200 bg-amber-50 px-3 py-2 text-xs text-amber-900">{m.error}</div>
                  )}
                </div>
              ),
            )}
            <div ref={endRef} />
          </div>
        )}
      </div>

      <form
        className="shrink-0 border-t border-zinc-200 bg-white p-3"
        onSubmit={(e) => {
          e.preventDefault();
          send(input);
        }}
      >
        <div className="flex items-end gap-2 rounded-lg border border-zinc-200 bg-white px-2.5 py-2 shadow-xs focus-within:border-accent-500 focus-within:ring-2 focus-within:ring-accent-500/15">
          <textarea
            ref={inputRef}
            rows={1}
            value={input}
            maxLength={4000}
            onChange={(e) => setInput(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === "Enter" && !e.shiftKey) {
                e.preventDefault();
                send(input);
              }
            }}
            placeholder={user.role === "viewer" ? "Ask a question (viewers can't change data)" : "Ask, or ask for a change…"}
            aria-label="Message the assistant"
            className="max-h-32 min-h-[22px] flex-1 resize-none bg-transparent text-[13px] placeholder:text-zinc-400 focus:outline-none"
          />
          <button
            type="submit"
            disabled={busy || !input.trim()}
            aria-label="Send"
            className="flex size-7 shrink-0 items-center justify-center rounded-md bg-zinc-900 text-white transition-colors hover:bg-zinc-800 disabled:bg-zinc-200 disabled:text-zinc-400"
          >
            {busy ? <Spinner className="size-3.5" /> : <ArrowUp className="size-3.5" />}
          </button>
        </div>
      </form>
    </div>
  );
}

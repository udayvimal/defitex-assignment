import { Briefcase, Columns3, FileText, History, Menu, Sparkles, Upload, Users } from "lucide-react";
import { useEffect, useState } from "react";
import { NavLink, Outlet } from "react-router-dom";
import { useAuth, useCurrentUser } from "@/lib/useAuth";
import { ROLE_LABEL } from "@/lib/format";
import CandidateDrawer from "@/components/CandidateDrawer";
import ChatPanel from "@/components/chat/ChatPanel";
import { Kbd } from "@/components/ui";
import { cx } from "@/lib/cx";

const NAV = [
  { to: "/candidates", label: "Candidates", icon: Users },
  { to: "/pipeline", label: "Pipeline", icon: Columns3 },
  { to: "/jobs", label: "Jobs", icon: Briefcase },
  { to: "/import", label: "Import CSV", icon: Upload },
  { to: "/policies", label: "Policies", icon: FileText },
  { to: "/activity", label: "Activity", icon: History },
];

const CHAT_KEY = "hd.chatOpen";

export default function Layout() {
  const user = useCurrentUser();
  const { logout } = useAuth();
  const [chatOpen, setChatOpen] = useState(() => localStorage.getItem(CHAT_KEY) !== "0");
  const [navOpen, setNavOpen] = useState(false);

  useEffect(() => localStorage.setItem(CHAT_KEY, chatOpen ? "1" : "0"), [chatOpen]);
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "j") {
        e.preventDefault();
        setChatOpen((o) => !o);
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, []);

  return (
    <div className="flex h-dvh overflow-hidden bg-white">
      <aside
        className={cx(
          "fixed inset-y-0 left-0 z-30 flex w-56 shrink-0 flex-col border-r border-zinc-200 bg-zinc-50 transition-transform md:static md:translate-x-0",
          navOpen ? "translate-x-0" : "-translate-x-full",
        )}
      >
        <div className="flex h-12 items-center gap-2 px-4">
          <img src="/favicon.svg" alt="" className="size-5" />
          <span className="text-[13px] font-semibold tracking-tight">Hiring Desk</span>
        </div>
        <nav className="flex-1 space-y-0.5 px-2 py-2" aria-label="Main">
          {NAV.map(({ to, label, icon: Icon }) => (
            <NavLink
              key={to}
              to={to}
              onClick={() => setNavOpen(false)}
              className={({ isActive }) =>
                cx(
                  "flex items-center gap-2.5 rounded-md px-2.5 py-1.5 text-[13px] transition-colors",
                  isActive ? "bg-white font-medium text-zinc-900 shadow-xs ring-1 ring-zinc-200" : "text-zinc-600 hover:bg-zinc-100 hover:text-zinc-900",
                )
              }
            >
              <Icon className="size-4 text-zinc-400" strokeWidth={1.75} />
              {label}
            </NavLink>
          ))}
        </nav>
        <div className="px-2 pb-2">
          <button
            onClick={() => setChatOpen((o) => !o)}
            aria-pressed={chatOpen}
            className={cx(
              "flex w-full items-center gap-2.5 rounded-md px-2.5 py-2 text-[13px] font-medium ring-1 transition-colors",
              chatOpen ? "bg-accent-600 text-white ring-accent-600 hover:bg-accent-700" : "bg-accent-50 text-accent-700 ring-accent-100 hover:bg-accent-100",
            )}
          >
            <Sparkles className={cx("size-4", chatOpen ? "text-white" : "text-accent-600")} strokeWidth={1.75} />
            Assistant
            <span className="ml-auto"><Kbd>Ctrl J</Kbd></span>
          </button>
        </div>
        <div className="border-t border-zinc-200 p-3">
          <div className="flex items-center gap-2.5">
            <div className="flex size-7 items-center justify-center rounded-full bg-zinc-200 text-xs font-semibold text-zinc-700">
              {user.display_name[0]}
            </div>
            <div className="min-w-0 flex-1">
              <div className="truncate text-[13px] font-medium">{user.display_name}</div>
              <div className="text-[11px] text-zinc-500">{ROLE_LABEL[user.role]}</div>
            </div>
            <button onClick={logout} className="rounded px-1.5 py-1 text-[11px] text-zinc-500 hover:bg-zinc-200/60 hover:text-zinc-800">
              Switch
            </button>
          </div>
        </div>
      </aside>
      {navOpen && <div className="fixed inset-0 z-20 bg-zinc-900/20 md:hidden" onClick={() => setNavOpen(false)} />}

      <main className="flex min-w-0 flex-1 flex-col">
        <div className="flex h-12 items-center justify-between border-b border-zinc-200 px-3 md:hidden">
          <button onClick={() => setNavOpen(true)} className="rounded p-1.5 hover:bg-zinc-100" aria-label="Open menu">
            <Menu className="size-4" />
          </button>
          <span className="text-[13px] font-semibold">Hiring Desk</span>
          <button onClick={() => setChatOpen(true)} className="rounded p-1.5 text-accent-600 hover:bg-accent-50" aria-label="Open assistant">
            <Sparkles className="size-4" />
          </button>
        </div>
        <div className="scroll-thin min-h-0 flex-1 overflow-y-auto">
          <Outlet />
        </div>
      </main>

      {chatOpen && (
        <aside aria-label="Assistant" className="fixed inset-0 z-30 flex flex-col bg-zinc-50 lg:static lg:z-auto lg:w-[420px] lg:shrink-0 lg:border-l lg:border-zinc-200 lg:shadow-[-8px_0_24px_-16px_rgba(24,24,27,0.18)]">
          <ChatPanel onClose={() => setChatOpen(false)} />
        </aside>
      )}

      <CandidateDrawer />
    </div>
  );
}

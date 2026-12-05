import { ArrowRight } from "lucide-react";
import { useEffect, useState } from "react";
import { Button, ErrorBanner, Input, Label, Spinner } from "@/components/ui";
import { api, ApiError } from "@/lib/api";
import { useAuth } from "@/lib/useAuth";
import { ROLE_LABEL } from "@/lib/format";
import type { User } from "@/lib/types";

const DEMO_PASSWORD = "demo1234";

const ROLE_HINT: Record<string, string> = {
  riya: "Owns Backend, Frontend and Data Analyst jobs",
  meera: "Owns Product Designer and DevOps jobs",
  arjun: "Hiring manager on every job; the only one who can hire",
  guest: "Read-only: can look and ask, cannot change anything",
};

export default function Login() {
  const { login } = useAuth();
  const [users, setUsers] = useState<User[] | null>(null);
  const [waking, setWaking] = useState(false);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState("");
  const [form, setForm] = useState({ username: "", password: "" });

  useEffect(() => {
    const slow = setTimeout(() => setWaking(true), 2500);
    api<User[]>("/api/auth/demo-users/")
      .then(setUsers)
      .catch(() => setError("Could not reach the server. It may still be starting; retry in a few seconds."))
      .finally(() => {
        clearTimeout(slow);
        setWaking(false);
      });
    return () => clearTimeout(slow);
  }, []);

  async function signIn(username: string, password: string) {
    setBusy(username);
    setError("");
    try {
      await login(username, password);
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "Sign-in failed.");
    } finally {
      setBusy("");
    }
  }

  return (
    <div className="flex min-h-dvh items-center justify-center bg-zinc-50 px-4 py-10">
      <div className="w-full max-w-[400px]">
        <div className="mb-6 flex items-center gap-2">
          <img src="/favicon.svg" alt="" className="size-6" />
          <span className="text-[15px] font-semibold tracking-tight">Hiring Desk</span>
        </div>
        <h1 className="text-xl font-semibold tracking-tight">Sign in to the demo</h1>
        <p className="mt-1 text-[13px] text-zinc-500">
          Pick a role. Each one can change different things, and the assistant follows the same rules.
        </p>

        <div className="mt-6 overflow-hidden rounded-lg border border-zinc-200 bg-white shadow-xs">
          {users === null && !error && (
            <div className="flex items-center gap-2 px-4 py-6 text-[13px] text-zinc-500">
              <Spinner className="size-4" />
              {waking ? "Waking up the server (free hosting sleeps when idle, about 30 seconds)…" : "Loading…"}
            </div>
          )}
          {users?.map((u) => (
            <button
              key={u.id}
              onClick={() => signIn(u.username, DEMO_PASSWORD)}
              disabled={!!busy}
              className="group flex w-full items-center gap-3 border-b border-zinc-100 px-4 py-3 text-left transition-colors last:border-0 hover:bg-zinc-50 disabled:opacity-60"
            >
              <div className="flex size-8 items-center justify-center rounded-full bg-zinc-100 text-xs font-semibold text-zinc-700">
                {u.display_name[0]}
              </div>
              <div className="min-w-0 flex-1">
                <div className="flex items-center gap-2 text-[13px] font-medium">
                  {u.display_name}
                  <span className="text-xs font-normal text-zinc-500">{ROLE_LABEL[u.role]}</span>
                </div>
                <div className="truncate text-xs text-zinc-500">{ROLE_HINT[u.username]}</div>
              </div>
              {busy === u.username ? <Spinner className="size-4 text-zinc-400" /> : (
                <ArrowRight className="size-4 text-zinc-300 transition-colors group-hover:text-zinc-600" />
              )}
            </button>
          ))}
        </div>

        <details className="mt-4 text-[13px]">
          <summary className="cursor-pointer text-zinc-500 hover:text-zinc-800">Sign in with a username</summary>
          <form
            className="mt-3 space-y-3"
            onSubmit={(e) => {
              e.preventDefault();
              signIn(form.username, form.password);
            }}
          >
            <div>
              <Label htmlFor="u">Username</Label>
              <Input id="u" autoComplete="username" value={form.username} onChange={(e) => setForm({ ...form, username: e.target.value })} />
            </div>
            <div>
              <Label htmlFor="p">Password</Label>
              <Input id="p" type="password" autoComplete="current-password" value={form.password} onChange={(e) => setForm({ ...form, password: e.target.value })} />
            </div>
            <Button type="submit" variant="primary" className="w-full" loading={!!busy}>Sign in</Button>
          </form>
        </details>

        {error && <div className="mt-4"><ErrorBanner message={error} onRetry={() => location.reload()} /></div>}
      </div>
    </div>
  );
}

import { useEffect, useState } from "react";
import "./App.css";

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || "http://127.0.0.1:8000";

function App() {
  const [health, setHealth] = useState({ state: "checking", label: "Checking backend…" });

  useEffect(() => {
    fetch(`${API_BASE_URL}/api/health`)
      .then((response) => {
        if (!response.ok) throw new Error("Health check failed");
        return response.json();
      })
      .then(() => setHealth({ state: "online", label: "Backend connected" }))
      .catch(() => setHealth({ state: "offline", label: "Backend unavailable" }));
  }, []);

  const dotColor = health.state === "online" ? "bg-emerald-500" : health.state === "offline" ? "bg-rose-500" : "bg-amber-400";

  return (
    <main className="min-h-screen overflow-hidden bg-mist">
      <div className="mx-auto flex min-h-screen max-w-7xl flex-col px-6 py-6 lg:px-10">
        <nav className="flex items-center justify-between">
          <div className="flex items-center gap-3">
            <div className="grid h-10 w-10 place-items-center rounded-2xl bg-ink text-lg font-bold text-white shadow-lg shadow-slate-300">R</div>
            <div><p className="text-base font-bold tracking-tight text-ink">ResolveAI</p><p className="text-xs text-slate-500">IT support, resolved</p></div>
          </div>
          <div className="hidden items-center gap-2 rounded-full border border-slate-200 bg-white px-3 py-2 text-xs font-medium text-slate-600 shadow-sm sm:flex"><span className={`h-2 w-2 rounded-full ${dotColor}`} />{health.label}</div>
        </nav>

        <section className="grid flex-1 items-center gap-12 py-16 lg:grid-cols-[1.05fr_0.95fr] lg:py-20">
          <div>
            <p className="mb-5 inline-flex rounded-full bg-teal/10 px-3 py-1 text-sm font-semibold text-teal">Your calm in the IT storm</p>
            <h1 className="max-w-2xl text-5xl font-bold leading-[1.08] tracking-[-0.04em] text-ink sm:text-6xl">Solve the issue.<br /><span className="text-teal">Keep moving.</span></h1>
            <p className="mt-6 max-w-xl text-lg leading-8 text-slate-600">ResolveAI gives every employee a clear next step for common IT problems, grounded in your team’s knowledge and ready to escalate when needed.</p>
            <div className="mt-9 flex flex-wrap gap-3"><button className="rounded-xl bg-ink px-5 py-3 text-sm font-semibold text-white shadow-lg shadow-slate-300 transition hover:-translate-y-0.5 hover:bg-slate-800">Start a conversation</button><button className="rounded-xl border border-slate-300 bg-white px-5 py-3 text-sm font-semibold text-ink transition hover:border-teal hover:text-teal">View support tickets</button></div>
          </div>

          <div className="relative"><div className="absolute -right-6 -top-8 h-40 w-40 rounded-full bg-teal/10 blur-3xl" /><div className="relative rounded-[2rem] border border-white bg-white p-5 shadow-xl shadow-slate-200/70">
            <div className="flex items-center justify-between border-b border-slate-100 pb-4"><div><p className="text-sm font-bold text-ink">New support conversation</p><p className="mt-1 text-xs text-slate-400">AI-assisted · Knowledge grounded</p></div><div className="rounded-lg bg-mist px-2 py-1 text-xs font-semibold text-teal">Ready</div></div>
            <div className="space-y-4 py-5"><div className="max-w-[85%] rounded-2xl rounded-tl-sm bg-mist p-4 text-sm leading-6 text-slate-600">Hi! I’m ResolveAI. Tell me what’s getting in your way and I’ll help you work through it.</div><div className="ml-auto max-w-[78%] rounded-2xl rounded-tr-sm bg-ink p-4 text-sm leading-6 text-white">My VPN keeps disconnecting after I join a call.</div><div className="max-w-[85%] rounded-2xl rounded-tl-sm border border-slate-100 bg-white p-4 text-sm leading-6 text-slate-600 shadow-sm">I found a likely fix in the VPN guide. Let’s check your split-tunneling setting first.</div></div>
            <div className="flex items-center gap-2 rounded-xl bg-mist p-2"><div className="flex-1 px-2 text-sm text-slate-400">Describe an IT issue…</div><button aria-label="Send message" className="grid h-9 w-9 place-items-center rounded-lg bg-teal text-white">↗</button></div>
          </div></div>
        </section>

        <footer className="flex flex-col gap-2 border-t border-slate-200 py-5 text-xs text-slate-400 sm:flex-row sm:items-center sm:justify-between"><span>ResolveAI · Phase 1 foundation</span><span>FastAPI + React + Tailwind</span></footer>
      </div>
    </main>
  );
}

export default App;


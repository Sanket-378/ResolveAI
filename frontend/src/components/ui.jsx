import { AlertCircle, CheckCircle2, Loader2 } from "lucide-react";

export function Button({ children, variant = "primary", className = "", ...props }) {
  const styles = { primary: "bg-indigo-600 text-white shadow-sm hover:bg-indigo-700", secondary: "border border-slate-200 bg-white text-slate-700 hover:border-indigo-300 hover:text-indigo-700", ghost: "text-slate-600 hover:bg-slate-100 hover:text-slate-900", success: "bg-green-700 text-white shadow-sm hover:bg-green-800", danger: "border border-rose-200 bg-white text-rose-700 hover:bg-rose-50" };
  return <button className={`inline-flex items-center justify-center gap-2 rounded-xl px-4 py-2.5 text-sm font-semibold transition focus:outline-none focus:ring-2 focus:ring-indigo-500 focus:ring-offset-2 disabled:cursor-not-allowed disabled:opacity-50 ${styles[variant]} ${className}`} {...props}>{children}</button>;
}

export function PageHeader({ eyebrow, title, description, actions }) {
  return <header className="mb-8 flex flex-col justify-between gap-5 lg:flex-row lg:items-end"><div><p className="mb-2 text-xs font-bold uppercase tracking-[0.18em] text-indigo-600">{eyebrow}</p><h1 className="text-3xl font-bold tracking-tight text-slate-950 sm:text-4xl">{title}</h1><p className="mt-3 max-w-2xl text-base leading-7 text-slate-500">{description}</p></div>{actions && <div className="flex flex-wrap gap-3">{actions}</div>}</header>;
}

export function StatusMessage({ type = "error", children }) {
  const error = type === "error";
  return <div role={error ? "alert" : "status"} className={`flex items-start gap-3 rounded-xl border px-4 py-3 text-sm ${error ? "border-rose-200 bg-rose-50 text-rose-700" : "border-emerald-200 bg-emerald-50 text-emerald-700"}`}>{error ? <AlertCircle size={18} className="mt-0.5 shrink-0" /> : <CheckCircle2 size={18} className="mt-0.5 shrink-0" />}<span>{children}</span></div>;
}

export function LoadingState({ label = "Loading" }) { return <div className="flex items-center justify-center gap-2 py-14 text-sm text-slate-500"><Loader2 className="animate-spin" size={18} />{label}</div>; }

export function priorityClasses(priority) { return { Critical: "border-rose-200 bg-rose-50 text-rose-700", High: "border-orange-200 bg-orange-50 text-orange-700", Medium: "border-amber-200 bg-amber-50 text-amber-700", Low: "border-emerald-200 bg-emerald-50 text-emerald-700" }[priority] || "border-slate-200 bg-slate-50 text-slate-600"; }
export function statusClasses(status) { return { Open: "border-blue-200 bg-blue-50 text-blue-700", "In Progress": "border-indigo-200 bg-indigo-50 text-indigo-700", Pending: "border-amber-200 bg-amber-50 text-amber-700", Resolved: "border-emerald-200 bg-emerald-50 text-emerald-700", Closed: "border-slate-200 bg-slate-100 text-slate-600" }[status] || "border-slate-200 bg-slate-50 text-slate-600"; }
export function Badge({ children, className = "" }) { return <span className={`inline-flex items-center rounded-full border px-2.5 py-1 text-xs font-semibold ${className}`}>{children}</span>; }

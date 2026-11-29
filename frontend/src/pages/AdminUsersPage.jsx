import { useEffect, useState } from "react";
import { ArrowLeft, Users } from "lucide-react";
import { Link, Navigate } from "react-router-dom";
import { api } from "../services/api";
import { useAuth } from "../context/AuthContext";
import { Badge, Button, LoadingState, PageHeader, StatusMessage } from "../components/ui";

export default function AdminUsersPage() {
  const { user } = useAuth();
  const [users, setUsers] = useState([]); const [loading, setLoading] = useState(true); const [error, setError] = useState("");
  useEffect(() => { if (!user?.role || user.role !== "ADMIN") return; api.adminUsers().then(setUsers).catch((requestError) => setError(requestError.message || "User information is unavailable.")).finally(() => setLoading(false)); }, [user]);
  if (user?.role !== "ADMIN") return <Navigate to="/unauthorized" replace />;
  return <div><PageHeader eyebrow="Administration" title="User management" description="Basic account visibility for administrators. Password hashes and session secrets are never exposed." actions={<Link to="/"><Button variant="secondary"><ArrowLeft size={16} />Back to Assistant</Button></Link>} />{error && <StatusMessage>{error}</StatusMessage>}{loading ? <LoadingState label="Loading users" /> : <div className="overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-sm"><div className="overflow-x-auto"><table className="w-full min-w-[700px] text-left"><thead className="border-b border-slate-200 bg-slate-50"><tr className="text-xs font-bold uppercase tracking-wider text-slate-400"><th className="px-6 py-4">User</th><th className="px-5 py-4">Role</th><th className="px-5 py-4">Account</th><th className="px-5 py-4">Status</th><th className="px-5 py-4">Created</th></tr></thead><tbody className="divide-y divide-slate-100">{users.map((item) => <tr key={item.id}><td className="px-6 py-5"><p className="font-semibold text-slate-900">{item.full_name}</p><p className="mt-1 text-sm text-slate-500">{item.email}</p></td><td className="px-5 py-5"><Badge>{item.role}</Badge></td><td className="px-5 py-5 text-sm text-slate-600">{item.account_type}</td><td className="px-5 py-5 text-sm text-slate-600">{item.account_status}</td><td className="px-5 py-5 text-sm text-slate-500">{new Date(item.created_at).toLocaleDateString()}</td></tr>)}</tbody></table></div>{!users.length && <div className="p-12 text-center text-sm text-slate-500"><Users className="mx-auto mb-3 text-slate-400" />No users found.</div>}</div>}</div>;
}

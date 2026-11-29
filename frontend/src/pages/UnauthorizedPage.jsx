import { Link } from "react-router-dom";
import { Button } from "../components/ui";

export default function UnauthorizedPage() { return <div className="grid min-h-screen place-items-center bg-slate-50 px-6"><div className="max-w-md text-center"><p className="text-sm font-bold uppercase tracking-widest text-indigo-600">403</p><h1 className="mt-3 text-4xl font-bold text-slate-950">Access restricted</h1><p className="mt-3 text-slate-500">Your account does not have permission to view this area.</p><Link to="/" className="mt-6 inline-block"><Button>Return to assistant</Button></Link></div></div>; }

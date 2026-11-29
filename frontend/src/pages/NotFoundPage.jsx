import { Link } from "react-router-dom";
import { Button } from "../components/ui";
export default function NotFoundPage() { return <div className="mx-auto max-w-lg py-24 text-center"><p className="text-sm font-bold uppercase tracking-wider text-indigo-600">404</p><h1 className="mt-3 text-3xl font-bold text-slate-950">That page does not exist</h1><p className="mt-3 text-slate-500">Use the navigation to return to your ResolveAI workspace.</p><Link to="/" className="mt-7 inline-block"><Button>Back to Assistant</Button></Link></div>; }

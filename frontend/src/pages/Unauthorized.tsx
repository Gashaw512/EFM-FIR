import { ShieldAlert } from "lucide-react";
import { Link } from "react-router-dom";

export default function Unauthorized() {
  return (
    <div className="mx-auto max-w-md rounded-lg border border-line bg-white p-8 text-center">
      <ShieldAlert size={32} className="mx-auto text-warning" aria-hidden />
      <h1 className="mt-3 text-lg font-semibold text-ink-strong">Access denied</h1>
      <p className="mt-2 text-sm text-ink-muted">Your account does not have permission to view this page. Contact a System Administrator if you need access.</p>
      <Link to="/" className="mt-4 inline-block text-sm font-medium text-ink-strong underline">
        Return to the start page
      </Link>
    </div>
  );
}

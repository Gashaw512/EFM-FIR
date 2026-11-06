import { useLocation } from "react-router-dom";

import { NAV_ITEMS } from "../components/navigation";
import { PageHeader } from "../components/ui";

export default function Placeholder() {
  const { pathname } = useLocation();
  const item = NAV_ITEMS.find((n) => n.path !== "/" && pathname.startsWith(n.path));
  return (
    <div>
      <PageHeader title={item?.label ?? "Page not found"} />
      <div className="rounded-lg border border-line bg-white p-8">
        <h2 className="text-base font-semibold text-ink-strong">{item ? "Not yet available" : "This page does not exist"}</h2>
        <p className="mt-2 text-sm text-ink-muted">
          {item ? "This module is scheduled for a later development phase and has no functionality yet." : "Check the address or use the navigation menu."}
        </p>
      </div>
    </div>
  );
}

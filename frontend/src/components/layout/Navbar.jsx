import { useLocation, useNavigate } from "react-router-dom";
import { Activity, CheckCircle, XCircle, Loader2 } from "lucide-react";
import { MobileMenuButton } from "./Sidebar";

const PAGE_TITLES = {
  "/":         "Dashboard",
  "/new":      "New Research Paper",
  "/projects": "Projects",
  "/papers":   "Generated Papers",
  "/status":   "System Status",
  "/settings": "Settings",
};

function getTitle(pathname) {
  if (PAGE_TITLES[pathname]) return PAGE_TITLES[pathname];
  if (pathname.startsWith("/papers/")) return "Paper Results";
  return "AutoResearch AI";
}

export function Navbar({ onMenuClick, systemStatus }) {
  const location = useLocation();
  const navigate  = useNavigate();
  const title = getTitle(location.pathname);

  const configured = systemStatus?.configured_count ?? null;
  const running = systemStatus?.job_stats?.running ?? 0;

  return (
    <header className="h-14 border-b border-surface-4 bg-surface-1/80 backdrop-blur-sm flex items-center px-4 gap-4 shrink-0 sticky top-0 z-20">
      <MobileMenuButton onClick={onMenuClick} />

      <h1 className="text-sm font-semibold text-text-primary truncate flex-1">
        {title}
      </h1>

      <div className="flex items-center gap-3">
        {/* Active jobs indicator */}
        {running > 0 && (
          <div className="hidden sm:flex items-center gap-1.5 text-xs text-info">
            <Loader2 size={13} className="animate-spin" />
            <span>{running} running</span>
          </div>
        )}

        {/* Provider status pill */}
        {configured !== null && (
          <div
            className={`
              hidden sm:flex items-center gap-1.5 px-2.5 py-1 rounded-full
              text-xs font-medium border
              ${configured > 0
                ? "bg-success/10 text-success border-success/30"
                : "bg-danger/10  text-danger  border-danger/30"
              }
            `}
          >
            {configured > 0
              ? <CheckCircle size={12} />
              : <XCircle size={12} />
            }
            {configured > 0
              ? `${configured} provider${configured > 1 ? "s" : ""}`
              : "No providers"
            }
          </div>
        )}

        {/* System status link */}
        <a
          onClick={(e) => { e.preventDefault(); navigate("/status"); }}
          href="/status"
          className="p-1.5 rounded-lg text-text-muted hover:text-text-primary hover:bg-surface-3 transition-colors"
          title="System Status"
          aria-label="System Status"
        >
          <Activity size={16} />
        </a>
      </div>
    </header>
  );
}

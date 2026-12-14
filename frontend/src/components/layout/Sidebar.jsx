import { useState } from "react";
import { NavLink, useLocation } from "react-router-dom";
import {
  LayoutDashboard, FilePlus, FolderOpen, FileText,
  Settings, Activity, ChevronLeft, ChevronRight,
  Zap, Menu, X,
} from "lucide-react";

const NAV = [
  { to: "/",          icon: LayoutDashboard, label: "Dashboard" },
  { to: "/new",       icon: FilePlus,        label: "New Paper",    accent: true },
  { to: "/projects",  icon: FolderOpen,      label: "Projects" },
  { to: "/papers",    icon: FileText,        label: "Generated Papers" },
  { divider: true },
  { to: "/status",    icon: Activity,        label: "System Status" },
  { to: "/settings",  icon: Settings,        label: "Settings" },
];

export function Sidebar({ collapsed, onToggle }) {
  const location = useLocation();

  return (
    <>
      {/* Mobile overlay */}
      {!collapsed && (
        <div
          className="fixed inset-0 bg-black/50 z-30 lg:hidden"
          onClick={onToggle}
          aria-hidden
        />
      )}

      <aside
        className={`
          fixed top-0 left-0 h-screen z-40
          bg-surface-1 border-r border-surface-4
          flex flex-col
          transition-all duration-300 ease-in-out
          ${collapsed ? "w-[60px]" : "w-[220px]"}
          lg:relative lg:z-auto
        `}
      >
        {/* Logo */}
        <div className={`flex items-center h-14 px-3 border-b border-surface-4 shrink-0 ${collapsed ? "justify-center" : "gap-3"}`}>
          <div className="shrink-0 w-7 h-7 bg-accent/20 rounded-lg flex items-center justify-center">
            <Zap size={14} className="text-accent" />
          </div>
          {!collapsed && (
            <div className="min-w-0">
              <p className="text-sm font-semibold text-text-primary truncate">AutoResearch</p>
              <p className="text-[10px] text-text-muted -mt-0.5 truncate">AI Paper Generator</p>
            </div>
          )}
        </div>

        {/* Nav */}
        <nav className="flex-1 overflow-y-auto py-3 px-1.5 space-y-0.5">
          {NAV.map((item, i) => {
            if (item.divider) {
              return <hr key={i} className="border-surface-4 my-2 mx-2" />;
            }
            const { to, icon: Icon, label, accent } = item;
            const active = to === "/" ? location.pathname === "/" : location.pathname.startsWith(to);

            return (
              <NavLink
                key={to}
                to={to}
                className={`
                  flex items-center rounded-lg px-2.5 py-2 text-sm font-medium
                  transition-colors duration-150 group
                  ${active
                    ? "bg-accent/15 text-accent"
                    : "text-text-secondary hover:bg-surface-3 hover:text-text-primary"
                  }
                  ${collapsed ? "justify-center" : "gap-3"}
                `}
                title={collapsed ? label : undefined}
              >
                <Icon
                  size={16}
                  className={`shrink-0 ${active ? "text-accent" : "group-hover:text-text-primary"} ${accent && !active ? "text-accent/70" : ""}`}
                />
                {!collapsed && <span className="truncate">{label}</span>}
                {!collapsed && accent && !active && (
                  <span className="ml-auto w-1.5 h-1.5 rounded-full bg-accent/60 shrink-0" />
                )}
              </NavLink>
            );
          })}
        </nav>

        {/* Collapse toggle — desktop only */}
        <div className="hidden lg:flex border-t border-surface-4 p-2">
          <button
            onClick={onToggle}
            className="w-full flex items-center justify-center p-1.5 rounded-lg text-text-muted hover:text-text-primary hover:bg-surface-3 transition-colors"
            aria-label={collapsed ? "Expand sidebar" : "Collapse sidebar"}
          >
            {collapsed ? <ChevronRight size={15} /> : <ChevronLeft size={15} />}
          </button>
        </div>
      </aside>
    </>
  );
}

/** Mobile hamburger button — rendered in Navbar */
export function MobileMenuButton({ onClick }) {
  return (
    <button
      onClick={onClick}
      className="lg:hidden p-2 rounded-lg text-text-secondary hover:text-text-primary hover:bg-surface-3 transition-colors"
      aria-label="Open menu"
    >
      <Menu size={18} />
    </button>
  );
}

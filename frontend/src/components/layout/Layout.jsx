import { useState, useEffect } from "react";
import { Outlet } from "react-router-dom";
import { Sidebar } from "./Sidebar";
import { Navbar } from "./Navbar";
import api from "../../api/client";

export function Layout() {
  const [sidebarCollapsed, setSidebarCollapsed] = useState(false);
  const [systemStatus, setSystemStatus] = useState(null);

  // Poll system status every 10 s for the navbar indicator
  useEffect(() => {
    let mounted = true;
    const load = async () => {
      try {
        const data = await api.systemStatus();
        if (mounted) setSystemStatus(data);
      } catch {}
    };
    load();
    const interval = setInterval(load, 10_000);
    return () => { mounted = false; clearInterval(interval); };
  }, []);

  return (
    <div className="flex h-screen overflow-hidden bg-surface">
      <Sidebar
        collapsed={sidebarCollapsed}
        onToggle={() => setSidebarCollapsed((c) => !c)}
      />

      <div className="flex flex-col flex-1 min-w-0 overflow-hidden">
        <Navbar
          onMenuClick={() => setSidebarCollapsed((c) => !c)}
          systemStatus={systemStatus}
        />

        <main className="flex-1 overflow-y-auto p-6">
          <div className="max-w-6xl mx-auto w-full">
            <Outlet context={{ systemStatus }} />
          </div>
        </main>
      </div>
    </div>
  );
}

import { useEffect, useState } from "react";
import {
  Activity, CheckCircle, XCircle, RefreshCw,
  Zap, Server, Database, AlertTriangle, Clock,
} from "lucide-react";
import api from "../api/client";
import { Button } from "../components/ui/Button";
import { Card, CardHeader, Skeleton } from "../components/ui/Card";
import { Badge } from "../components/ui/Badge";
import { useToast } from "../context/ToastContext";

const TASK_LABELS = {
  repo_analysis: "Repository Analysis",
  content:       "Paper Writing",
  diagram:       "Diagram Labels",
};

const PROVIDER_DOCS = {
  groq:        "https://console.groq.com/",
  openrouter:  "https://openrouter.ai/keys",
  huggingface: "https://huggingface.co/settings/tokens",
  nvidia:      "https://build.nvidia.com",
  gemini:      "https://aistudio.google.com/apikey",
};

function ProviderCard({ provider }) {
  const { name, configured, model, role, tasks } = provider;
  return (
    <div className={`
      p-4 rounded-xl border transition-colors
      ${configured
        ? "bg-success/5 border-success/20"
        : "bg-surface-2 border-surface-4"}
    `}>
      <div className="flex items-start justify-between mb-3">
        <div className="flex items-center gap-2">
          {configured
            ? <CheckCircle size={14} className="text-success shrink-0" />
            : <XCircle    size={14} className="text-text-muted shrink-0" />
          }
          <span className="text-sm font-semibold capitalize text-text-primary">{name}</span>
        </div>
        <Badge
          label={configured ? "Active" : "Not configured"}
          variant={configured ? "green" : "default"}
        />
      </div>

      <div className="space-y-1.5 text-xs">
        <div className="flex justify-between">
          <span className="text-text-muted">Model</span>
          <span className="mono text-text-secondary truncate max-w-[160px]">{model || "—"}</span>
        </div>
        <div className="flex justify-between">
          <span className="text-text-muted">Role</span>
          <span className="text-text-secondary capitalize">{role}</span>
        </div>
        {tasks.length > 0 && (
          <div className="flex justify-between">
            <span className="text-text-muted">Primary task</span>
            <span className="text-text-secondary">{TASK_LABELS[tasks[0]] || tasks[0]}</span>
          </div>
        )}
      </div>

      {!configured && (
        <a
          href={PROVIDER_DOCS[name]}
          target="_blank"
          rel="noreferrer"
          className="mt-3 block text-xs text-accent hover:underline"
        >
          Get API key ↗
        </a>
      )}
    </div>
  );
}

export default function SystemStatus() {
  const toast = useToast();
  const [data, setData]       = useState(null);
  const [loading, setLoading] = useState(true);
  const [lastRefresh, setLastRefresh] = useState(null);

  const load = async () => {
    setLoading(true);
    try {
      const res = await api.systemStatus();
      setData(res);
      setLastRefresh(new Date());
    } catch (e) {
      toast(e.message || "Failed to load system status.", "error");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
    const iv = setInterval(load, 15_000);
    return () => clearInterval(iv);
  }, []);

  const configuredCount = data?.configured_count ?? 0;
  const totalProviders  = data?.providers?.length ?? 0;
  const jobStats        = data?.job_stats || {};

  return (
    <div className="space-y-5 animate-fade-in">
      <div className="flex items-center justify-between flex-wrap gap-3">
        <div>
          <h2 className="text-xl font-semibold text-text-primary">System Status</h2>
          <p className="text-sm text-text-secondary mt-0.5">
            Provider configuration and job statistics
          </p>
        </div>
        <div className="flex items-center gap-3">
          {lastRefresh && (
            <span className="text-xs text-text-muted flex items-center gap-1">
              <Clock size={11} />
              Updated {lastRefresh.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit", second: "2-digit" })}
            </span>
          )}
          <Button size="sm" variant="ghost" icon={RefreshCw} loading={loading} onClick={load}>
            Refresh
          </Button>
        </div>
      </div>

      {/* Overall health */}
      <div className={`
        p-4 rounded-xl border flex items-center gap-4
        ${configuredCount > 0
          ? "bg-success/5 border-success/20"
          : "bg-danger/5 border-danger/20"}
      `}>
        <div className={`p-2.5 rounded-lg ${configuredCount > 0 ? "bg-success/10" : "bg-danger/10"}`}>
          <Activity size={18} className={configuredCount > 0 ? "text-success" : "text-danger"} />
        </div>
        <div>
          <p className={`text-sm font-semibold ${configuredCount > 0 ? "text-success" : "text-danger"}`}>
            {configuredCount > 0 ? "System Operational" : "No Providers Configured"}
          </p>
          <p className="text-xs text-text-secondary mt-0.5">
            {configuredCount > 0
              ? `${configuredCount} of ${totalProviders} providers active. Paper generation is available.`
              : "Add at least one API key to your .env file to enable paper generation."
            }
          </p>
        </div>
        {data?.llm_provider_mode && (
          <div className="ml-auto hidden sm:block">
            <span className="text-xs px-2.5 py-1 bg-surface-3 rounded-full text-text-secondary mono border border-surface-4">
              mode: {data.llm_provider_mode}
            </span>
          </div>
        )}
      </div>

      {/* Job stats */}
      <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
        {[
          { label: "Total Jobs",  value: jobStats.total   ?? 0, icon: Database },
          { label: "Completed",   value: jobStats.done    ?? 0, icon: CheckCircle },
          { label: "Running",     value: jobStats.running ?? 0, icon: Zap },
          { label: "Failed",      value: jobStats.failed  ?? 0, icon: AlertTriangle },
        ].map(({ label, value, icon: Icon }) => (
          <div key={label} className="glass p-4">
            <div className="flex items-center justify-between mb-2">
              <span className="text-xs text-text-muted">{label}</span>
              <Icon size={13} className="text-text-muted" />
            </div>
            {loading
              ? <div className="h-7 bg-surface-3 rounded animate-pulse" />
              : <p className="text-2xl font-semibold text-text-primary">{value}</p>
            }
          </div>
        ))}
      </div>

      {/* Providers */}
      <Card>
        <CardHeader title="LLM Providers" subtitle="API keys detected from .env" icon={Server} />
        {loading ? (
          <div className="grid sm:grid-cols-2 lg:grid-cols-3 gap-3">
            {Array.from({ length: 5 }).map((_, i) => (
              <Skeleton key={i} className="h-40 rounded-xl" />
            ))}
          </div>
        ) : (
          <div className="grid sm:grid-cols-2 lg:grid-cols-3 gap-3">
            {(data?.providers || []).map(p => (
              <ProviderCard key={p.name} provider={p} />
            ))}
          </div>
        )}
      </Card>

      {/* Task routing */}
      {data?.task_providers && (
        <Card>
          <CardHeader title="Task Routing" subtitle="Which provider handles which task" icon={Zap} />
          <div className="space-y-2">
            {Object.entries(data.task_providers).map(([task, provider]) => (
              <div key={task} className="flex items-center justify-between py-2.5 border-b border-surface-4 last:border-0">
                <div>
                  <p className="text-sm text-text-primary">{TASK_LABELS[task] || task}</p>
                  <p className="text-xs text-text-muted mono">{task}</p>
                </div>
                <div className="flex items-center gap-2">
                  <span className={`
                    text-xs px-2.5 py-1 rounded-full font-medium border capitalize
                    ${(data.providers || []).find(p => p.name === provider)?.configured
                      ? "bg-success/10 text-success border-success/20"
                      : "bg-surface-3 text-text-muted border-surface-4"}
                  `}>
                    {provider}
                  </span>
                  <span className="text-xs text-text-muted">primary</span>
                </div>
              </div>
            ))}
            <div className="pt-2">
              <p className="text-xs text-text-muted">
                Fallback pool: <span className="mono text-text-secondary">
                  {data.fallback_providers?.join(" → ") || "none"}
                </span>
              </p>
            </div>
          </div>
        </Card>
      )}

      {/* System paths */}
      {data && (
        <Card>
          <CardHeader title="System Configuration" icon={Server} />
          <div className="space-y-2 text-xs">
            <div className="flex justify-between py-2 border-b border-surface-4">
              <span className="text-text-muted">Output directory</span>
              <span className="mono text-text-secondary">{data.output_dir}</span>
            </div>
            <div className="flex justify-between py-2 border-b border-surface-4">
              <span className="text-text-muted">GitHub token</span>
              <span className={data.github_token_set ? "text-success" : "text-text-muted"}>
                {data.github_token_set ? "Configured" : "Not set (public repos only)"}
              </span>
            </div>
            <div className="flex justify-between py-2">
              <span className="text-text-muted">Provider mode</span>
              <span className="mono text-text-secondary">{data.llm_provider_mode}</span>
            </div>
          </div>
        </Card>
      )}
    </div>
  );
}

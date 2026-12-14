import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import {
  FileText, FilePlus, CheckCircle, Clock, AlertCircle,
  Loader2, GitBranch, ArrowRight, BookOpen, Zap, TrendingUp,
} from "lucide-react";
import api from "../api/client";
import { Badge } from "../components/ui/Badge";
import { Button } from "../components/ui/Button";
import { Card, StatCard, EmptyState, Skeleton } from "../components/ui/Card";
import { useToast } from "../context/ToastContext";

function timeAgo(ts) {
  if (!ts) return "—";
  const diff = Math.floor((Date.now() / 1000) - ts);
  if (diff < 60)  return "just now";
  if (diff < 3600) return `${Math.floor(diff / 60)}m ago`;
  if (diff < 86400) return `${Math.floor(diff / 3600)}h ago`;
  return `${Math.floor(diff / 86400)}d ago`;
}

function JobRow({ job, onView }) {
  const repoName = job.repo_url?.split("/").slice(-2).join("/") || "—";
  return (
    <tr className="border-b border-surface-4 last:border-0 hover:bg-surface-2 transition-colors">
      <td className="py-3 pr-4">
        <div className="flex items-center gap-2">
          <GitBranch size={13} className="text-text-muted shrink-0" />
          <span className="text-sm text-text-primary font-medium truncate max-w-[200px]">{repoName}</span>
        </div>
      </td>
      <td className="py-3 pr-4 hidden sm:table-cell">
        <span className="text-xs mono text-text-secondary">{job.journal}</span>
      </td>
      <td className="py-3 pr-4 hidden md:table-cell">
        <span className="text-xs text-text-secondary">{job.page_length}p</span>
      </td>
      <td className="py-3 pr-4">
        <Badge label={job.status_label} variant={job.status} dot />
      </td>
      <td className="py-3 pr-4 hidden sm:table-cell">
        <span className="text-xs text-text-muted">{timeAgo(job.created_at)}</span>
      </td>
      <td className="py-3 text-right">
        <Button
          size="xs"
          variant="ghost"
          onClick={() => onView(job.job_id)}
          iconRight={ArrowRight}
        >
          {job.status === "done" ? "View" : "Track"}
        </Button>
      </td>
    </tr>
  );
}

export default function Dashboard() {
  const navigate = useNavigate();
  const toast = useToast();
  const [jobs, setJobs] = useState([]);
  const [stats, setStats] = useState(null);
  const [loading, setLoading] = useState(true);

  const load = async () => {
    try {
      const [jobsRes, statusRes] = await Promise.all([
        api.listJobs(),
        api.systemStatus(),
      ]);
      setJobs(jobsRes.jobs || []);
      setStats(statusRes);
    } catch (e) {
      toast(e.message || "Failed to load dashboard data", "error");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
    const iv = setInterval(load, 5000);
    return () => clearInterval(iv);
  }, []);

  const total  = jobs.length;
  const done   = jobs.filter(j => j.status === "done").length;
  const failed = jobs.filter(j => j.status === "failed").length;
  const running = jobs.filter(j => !["done","failed","pending"].includes(j.status)).length;
  const configured = stats?.configured_count ?? 0;

  return (
    <div className="space-y-6 animate-fade-in">

      {/* Hero */}
      <div className="glass card-accent-top p-6 flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h2 className="text-xl font-semibold text-text-primary flex items-center gap-2">
            <Zap size={18} className="text-accent" />
            Transform Code into Research
          </h2>
          <p className="text-sm text-text-secondary mt-1 max-w-lg">
            Analyze any public GitHub repository and generate a structured academic research paper using AI — all in one workflow.
          </p>
        </div>
        <div className="flex gap-2 shrink-0">
          <Button icon={FilePlus} onClick={() => navigate("/new")}>
            New Paper
          </Button>
          <Button variant="secondary" onClick={() => navigate("/projects")}>
            View Projects
          </Button>
        </div>
      </div>

      {/* Stat cards */}
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
        {loading ? (
          Array.from({ length: 4 }).map((_, i) => (
            <Skeleton key={i} className="h-24 rounded-xl" />
          ))
        ) : (
          <>
            <StatCard label="Total Papers"   value={total}      icon={FileText}      accent />
            <StatCard label="Completed"       value={done}       icon={CheckCircle} />
            <StatCard label="In Progress"     value={running}    icon={Loader2} />
            <StatCard label="LLM Providers"   value={configured} icon={Zap} />
          </>
        )}
      </div>

      {/* Quick actions */}
      <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
        {[
          {
            icon: FilePlus,
            title: "Generate Paper",
            desc: "Start from a GitHub URL",
            action: () => navigate("/new"),
            accent: "blue",
          },
          {
            icon: BookOpen,
            title: "Browse Papers",
            desc: "View and download outputs",
            action: () => navigate("/papers"),
            accent: "gold",
          },
          {
            icon: TrendingUp,
            title: "System Status",
            desc: "Check provider health",
            action: () => navigate("/status"),
            accent: "blue",
          },
        ].map(({ icon: Icon, title, desc, action, accent }) => (
          <Card
            key={title}
            className="cursor-pointer hover:bg-surface-2 transition-colors duration-150"
            accent={accent}
            onClick={action}
          >
            <div className="flex items-start gap-3">
              <div className="p-2 bg-accent/10 rounded-lg shrink-0">
                <Icon size={16} className="text-accent" />
              </div>
              <div>
                <p className="text-sm font-semibold text-text-primary">{title}</p>
                <p className="text-xs text-text-secondary mt-0.5">{desc}</p>
              </div>
              <ArrowRight size={14} className="ml-auto text-text-muted shrink-0 mt-1" />
            </div>
          </Card>
        ))}
      </div>

      {/* Recent projects table */}
      <Card>
        <div className="flex items-center justify-between mb-4">
          <div>
            <h3 className="text-sm font-semibold text-text-primary">Recent Projects</h3>
            <p className="text-xs text-text-secondary mt-0.5">Latest paper generation jobs</p>
          </div>
          {jobs.length > 0 && (
            <Button size="xs" variant="ghost" onClick={() => navigate("/projects")}>
              View all
            </Button>
          )}
        </div>

        {loading ? (
          <div className="space-y-3">
            {Array.from({ length: 3 }).map((_, i) => <Skeleton key={i} className="h-10" />)}
          </div>
        ) : jobs.length === 0 ? (
          <EmptyState
            icon={FileText}
            title="No projects yet"
            description="Create your first research paper by clicking Generate Paper above."
            action={<Button icon={FilePlus} onClick={() => navigate("/new")}>New Paper</Button>}
          />
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full">
              <thead>
                <tr className="border-b border-surface-4">
                  <th className="text-left text-xs text-text-muted font-medium pb-2 pr-4">Repository</th>
                  <th className="text-left text-xs text-text-muted font-medium pb-2 pr-4 hidden sm:table-cell">Journal</th>
                  <th className="text-left text-xs text-text-muted font-medium pb-2 pr-4 hidden md:table-cell">Pages</th>
                  <th className="text-left text-xs text-text-muted font-medium pb-2 pr-4">Status</th>
                  <th className="text-left text-xs text-text-muted font-medium pb-2 pr-4 hidden sm:table-cell">Created</th>
                  <th className="pb-2" />
                </tr>
              </thead>
              <tbody>
                {jobs.slice(0, 8).map(job => (
                  <JobRow
                    key={job.job_id}
                    job={job}
                    onView={id =>
                      job.status === "done"
                        ? navigate(`/papers/${id}`)
                        : navigate(`/projects/${id}`)
                    }
                  />
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>

      {/* Provider status strip */}
      {stats && (
        <Card>
          <div className="flex items-center justify-between mb-3">
            <h3 className="text-sm font-semibold text-text-primary">Provider Status</h3>
            <Button size="xs" variant="ghost" onClick={() => navigate("/status")}>
              Details
            </Button>
          </div>
          <div className="flex flex-wrap gap-2">
            {stats.providers.map(p => (
              <div
                key={p.name}
                className={`flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs border ${
                  p.configured
                    ? "bg-success/5 border-success/20 text-success"
                    : "bg-surface-3 border-surface-4 text-text-muted"
                }`}
              >
                <span className={`w-1.5 h-1.5 rounded-full ${p.configured ? "bg-success" : "bg-text-muted"}`} />
                <span className="font-medium capitalize">{p.name}</span>
                {p.tasks.length > 0 && (
                  <span className="text-text-muted">· {p.tasks[0]}</span>
                )}
              </div>
            ))}
          </div>
        </Card>
      )}
    </div>
  );
}

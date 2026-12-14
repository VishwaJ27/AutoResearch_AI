import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import {
  FolderOpen, FilePlus, GitBranch, Trash2, ArrowRight,
  RefreshCw, Clock, CheckCircle, Loader2, AlertCircle,
} from "lucide-react";
import api from "../api/client";
import { Button } from "../components/ui/Button";
import { Badge } from "../components/ui/Badge";
import { Card, EmptyState, Skeleton } from "../components/ui/Card";
import { ProgressBar } from "../components/ui/ProgressBar";
import { useToast } from "../context/ToastContext";

function fmt(ts) {
  if (!ts) return "—";
  return new Date(ts * 1000).toLocaleString([], {
    month: "short", day: "numeric",
    hour: "2-digit", minute: "2-digit",
  });
}

function JobCard({ job, onView, onDelete }) {
  const repoName = job.repo_url?.split("/").slice(-2).join("/") || "—";
  const running  = !["done","failed","pending"].includes(job.status);

  return (
    <div className="glass p-4 hover:bg-surface-2 transition-colors duration-150">
      <div className="flex items-start justify-between gap-3">
        <div className="flex items-start gap-3 min-w-0">
          <div className="p-2 bg-surface-3 rounded-lg shrink-0 mt-0.5">
            <GitBranch size={14} className="text-text-secondary" />
          </div>
          <div className="min-w-0">
            <p className="text-sm font-semibold text-text-primary truncate">{repoName}</p>
            <div className="flex items-center gap-2 mt-1 flex-wrap">
              <span className="text-xs mono text-text-muted">{job.journal}</span>
              <span className="text-text-muted text-xs">·</span>
              <span className="text-xs text-text-muted">{job.page_length}p</span>
            </div>
          </div>
        </div>
        <div className="flex items-center gap-2 shrink-0">
          <Badge label={job.status_label} variant={job.status} dot />
        </div>
      </div>

      {/* Progress bar for active jobs */}
      {running && (
        <div className="mt-3">
          <ProgressBar value={job.progress} showValue />
          {job.current_step && (
            <p className="text-xs text-text-muted mt-1 truncate">{job.current_step}</p>
          )}
        </div>
      )}

      <div className="flex items-center justify-between mt-3 pt-3 border-t border-surface-4">
        <span className="text-xs text-text-muted flex items-center gap-1">
          <Clock size={11} /> {fmt(job.created_at)}
        </span>
        <div className="flex items-center gap-1">
          <Button
            size="xs"
            variant="ghost"
            icon={Trash2}
            onClick={() => onDelete(job.job_id)}
            className="text-text-muted hover:text-danger"
            title="Delete job"
          />
          <Button
            size="xs"
            variant={job.status === "done" ? "outline" : "ghost"}
            iconRight={ArrowRight}
            onClick={() => onView(job)}
          >
            {job.status === "done" ? "View" : "Track"}
          </Button>
        </div>
      </div>
    </div>
  );
}

export default function Projects() {
  const navigate = useNavigate();
  const toast    = useToast();
  const [jobs, setJobs]       = useState([]);
  const [loading, setLoading] = useState(true);
  const [filter, setFilter]   = useState("all");

  const load = async () => {
    try {
      const res = await api.listJobs();
      setJobs(res.jobs || []);
    } catch (e) {
      toast(e.message || "Failed to load jobs.", "error");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
    const iv = setInterval(load, 4000);
    return () => clearInterval(iv);
  }, []);

  const handleDelete = async (jobId) => {
    if (!window.confirm("Remove this job record? This cannot be undone.")) return;
    try {
      await api.deleteJob(jobId);
      setJobs(j => j.filter(x => x.job_id !== jobId));
      toast("Job removed.", "success");
    } catch (e) {
      toast(e.message || "Failed to delete job.", "error");
    }
  };

  const handleView = (job) => {
    if (job.status === "done") navigate(`/papers/${job.job_id}`);
    else navigate(`/papers/${job.job_id}`);
  };

  const FILTERS = [
    { key: "all",       label: "All" },
    { key: "running",   label: "Running" },
    { key: "done",      label: "Done" },
    { key: "failed",    label: "Failed" },
  ];

  const filtered = jobs.filter(j => {
    if (filter === "all")     return true;
    if (filter === "running") return !["done","failed","pending"].includes(j.status);
    return j.status === filter;
  });

  return (
    <div className="space-y-5 animate-fade-in">
      <div className="flex items-center justify-between flex-wrap gap-3">
        <div>
          <h2 className="text-xl font-semibold text-text-primary">Projects</h2>
          <p className="text-sm text-text-secondary mt-0.5">
            All paper generation jobs — {jobs.length} total
          </p>
        </div>
        <div className="flex items-center gap-2">
          <Button size="sm" variant="ghost" icon={RefreshCw} onClick={load}>
            Refresh
          </Button>
          <Button size="sm" icon={FilePlus} onClick={() => navigate("/new")}>
            New Paper
          </Button>
        </div>
      </div>

      {/* Filter tabs */}
      <div className="flex gap-1 p-1 bg-surface-2 rounded-lg w-fit">
        {FILTERS.map(f => (
          <button
            key={f.key}
            onClick={() => setFilter(f.key)}
            className={`px-3 py-1.5 rounded-md text-xs font-medium transition-colors ${
              filter === f.key
                ? "bg-surface-1 text-text-primary shadow-card"
                : "text-text-secondary hover:text-text-primary"
            }`}
          >
            {f.label}
            {f.key !== "all" && (
              <span className="ml-1.5 text-text-muted">
                {jobs.filter(j => {
                  if (f.key === "running") return !["done","failed","pending"].includes(j.status);
                  return j.status === f.key;
                }).length}
              </span>
            )}
          </button>
        ))}
      </div>

      {loading ? (
        <div className="grid sm:grid-cols-2 lg:grid-cols-3 gap-4">
          {Array.from({ length: 6 }).map((_, i) => (
            <Skeleton key={i} className="h-36 rounded-xl" />
          ))}
        </div>
      ) : filtered.length === 0 ? (
        <EmptyState
          icon={FolderOpen}
          title={filter === "all" ? "No projects yet" : `No ${filter} jobs`}
          description={
            filter === "all"
              ? "Start by generating a research paper from a GitHub repository."
              : `No jobs with status "${filter}".`
          }
          action={
            filter === "all"
              ? <Button icon={FilePlus} onClick={() => navigate("/new")}>New Paper</Button>
              : <Button variant="ghost" onClick={() => setFilter("all")}>Show all</Button>
          }
        />
      ) : (
        <div className="grid sm:grid-cols-2 lg:grid-cols-3 gap-4">
          {filtered.map(job => (
            <JobCard
              key={job.job_id}
              job={job}
              onView={handleView}
              onDelete={handleDelete}
            />
          ))}
        </div>
      )}
    </div>
  );
}

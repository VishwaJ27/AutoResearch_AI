import { useEffect, useState } from "react";
import { useParams, useNavigate } from "react-router-dom";
import {
  FileText, Download, GitBranch, Star, GitFork, Calendar,
  Clock, CheckCircle, AlertTriangle, FilePlus, ArrowLeft,
  FileCode, Layers, BookOpen, Users, ChevronDown, ChevronUp,
  Zap, Globe, Hash,
} from "lucide-react";
import api from "../api/client";
import { Button } from "../components/ui/Button";
import { Badge } from "../components/ui/Badge";
import { Card, CardHeader, EmptyState } from "../components/ui/Card";
import { ProgressBar } from "../components/ui/ProgressBar";
import { useToast } from "../context/ToastContext";

function fmt(ts) {
  if (!ts) return "—";
  return new Date(ts * 1000).toLocaleString([], {
    month: "short", day: "numeric", year: "numeric",
    hour: "2-digit", minute: "2-digit",
  });
}

function DownloadButton({ jobId, fmt: fileFmt, label, icon: Icon, disabled }) {
  const toast = useToast();
  const handleDownload = () => {
    if (disabled) return;
    try {
      const url = api.downloadUrl(jobId, fileFmt);
      const a = document.createElement("a");
      a.href = url;
      a.download = "";
      a.click();
    } catch {
      toast(`Could not start ${label} download.`, "error");
    }
  };

  return (
    <button
      onClick={handleDownload}
      disabled={disabled}
      className={`
        flex flex-col items-center gap-2 p-5 rounded-xl border-2 transition-all duration-150 group
        ${disabled
          ? "border-surface-4 bg-surface-3 opacity-40 cursor-not-allowed"
          : "border-surface-4 bg-surface-2 hover:border-accent hover:bg-accent/5 cursor-pointer hover:shadow-glow"
        }
      `}
    >
      <div className={`p-3 rounded-xl ${disabled ? "bg-surface-3" : "bg-accent/10 group-hover:bg-accent/20"} transition-colors`}>
        <Icon size={22} className={disabled ? "text-text-muted" : "text-accent"} />
      </div>
      <div className="text-center">
        <p className={`text-sm font-semibold ${disabled ? "text-text-muted" : "text-text-primary"}`}>{label}</p>
        <p className={`text-xs mt-0.5 ${disabled ? "text-text-muted" : "text-text-secondary"}`}>
          {disabled ? "Not available" : "Click to download"}
        </p>
      </div>
      {!disabled && (
        <div className="flex items-center gap-1 text-xs text-accent font-medium">
          <Download size={11} /> Download
        </div>
      )}
    </button>
  );
}

function MetaRow({ label, value }) {
  if (!value && value !== 0) return null;
  return (
    <div className="flex justify-between items-center py-2.5 border-b border-surface-4 last:border-0">
      <span className="text-xs text-text-muted">{label}</span>
      <span className="text-xs text-text-primary font-medium text-right max-w-[60%] truncate">{value}</span>
    </div>
  );
}

function EventLog({ events }) {
  const [open, setOpen] = useState(false);
  if (!events?.length) return null;
  return (
    <div className="mt-2">
      <button
        onClick={() => setOpen(o => !o)}
        className="flex items-center gap-2 text-xs text-text-muted hover:text-text-secondary transition-colors py-1"
      >
        {open ? <ChevronUp size={13} /> : <ChevronDown size={13} />}
        Generation log ({events.length} events)
      </button>
      {open && (
        <div className="mt-2 max-h-64 overflow-y-auto space-y-1 bg-surface-3/50 rounded-lg p-3 animate-fade-in">
          {[...events].reverse().map((e, i) => (
            <div key={i} className="flex items-start gap-2 text-xs">
              <span className="text-text-muted mono shrink-0">
                {new Date(e.timestamp * 1000).toLocaleTimeString([], {
                  hour: "2-digit", minute: "2-digit", second: "2-digit",
                })}
              </span>
              <span className={`leading-relaxed ${
                e.message?.startsWith("✗") ? "text-danger" :
                e.message?.startsWith("⚠") ? "text-warning" :
                e.message?.startsWith("✓") ? "text-success" :
                "text-text-secondary"
              }`}>{e.message}</span>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}

export default function PaperResult() {
  const { jobId }  = useParams();
  const navigate   = useNavigate();
  const toast      = useToast();
  const [job, setJob] = useState(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let mounted = true;
    const load = async () => {
      try {
        const data = await api.getJob(jobId);
        if (mounted) { setJob(data); setLoading(false); }
        // If still running, keep polling
        if (!["done","failed"].includes(data.status)) {
          setTimeout(load, 3000);
        }
      } catch (e) {
        if (mounted) {
          toast(e.message || "Could not load job.", "error");
          setLoading(false);
        }
      }
    };
    load();
    return () => { mounted = false; };
  }, [jobId]);

  if (loading) {
    return (
      <div className="flex items-center justify-center py-24">
        <div className="text-center space-y-3">
          <div className="w-10 h-10 border-2 border-accent border-t-transparent rounded-full animate-spin mx-auto" />
          <p className="text-sm text-text-secondary">Loading results…</p>
        </div>
      </div>
    );
  }

  if (!job) {
    return (
      <EmptyState
        icon={FileText}
        title="Job not found"
        description="This paper generation job no longer exists."
        action={<Button icon={ArrowLeft} onClick={() => navigate("/papers")}>Back to Papers</Button>}
      />
    );
  }

  const { status, repo_info: ri, journal, page_length, has_pdf, has_tex, duration_seconds, events } = job;
  const m  = ri?.metadata || {};
  const ca = ri?.code_analysis || {};
  const repoName = job.repo_url?.split("/").slice(-2).join("/") || "—";
  const isRunning = !["done", "failed"].includes(status);

  return (
    <div className="max-w-4xl mx-auto space-y-5 animate-fade-in">

      {/* Back + title bar */}
      <div className="flex items-center gap-3">
        <Button variant="ghost" size="sm" icon={ArrowLeft} onClick={() => navigate("/papers")}>
          Papers
        </Button>
        <span className="text-text-muted">/</span>
        <span className="text-sm text-text-primary font-medium truncate">{repoName}</span>
        <Badge label={job.status_label} variant={status} dot />
      </div>

      {/* Still running — show progress */}
      {isRunning && (
        <Card accent="blue">
          <CardHeader title="Generation in Progress" icon={Zap} />
          <div className="space-y-3">
            <ProgressBar value={job.progress} />
            <p className="text-xs text-text-secondary">{job.current_step || "Processing…"}</p>
            <EventLog events={events} />
          </div>
        </Card>
      )}

      {/* Failed */}
      {status === "failed" && (
        <div className="flex items-start gap-3 p-4 bg-danger/5 border border-danger/20 rounded-xl">
          <AlertTriangle size={15} className="text-danger shrink-0 mt-0.5" />
          <div>
            <p className="text-sm font-semibold text-danger mb-1">Generation Failed</p>
            <p className="text-xs text-text-secondary">{job.error || "An unknown error occurred."}</p>
            <Button
              size="sm" variant="danger" className="mt-3"
              icon={FilePlus}
              onClick={() => navigate("/new")}
            >
              Try Again
            </Button>
          </div>
        </div>
      )}

      {/* Done */}
      {status === "done" && (
        <>
          {/* Header card */}
          <Card accent="blue">
            <div className="flex flex-col sm:flex-row sm:items-start justify-between gap-4">
              <div className="flex items-start gap-4">
                <div className="p-3 bg-accent/10 rounded-xl shrink-0">
                  <FileText size={22} className="text-accent" />
                </div>
                <div>
                  <h2 className="text-lg font-semibold text-text-primary">
                    {m.repo?.replace(/-/g, " ").replace(/_/g, " ") || repoName}
                  </h2>
                  <div className="flex items-center gap-2 flex-wrap mt-1">
                    <GitBranch size={12} className="text-text-muted" />
                    <span className="text-xs text-text-secondary">{repoName}</span>
                    <span className="text-text-muted">·</span>
                    <Badge label={journal} variant="blue" />
                    <Badge label={`${page_length} pages`} variant="default" />
                  </div>
                  {m.description && (
                    <p className="text-xs text-text-secondary mt-2 max-w-md">{m.description}</p>
                  )}
                </div>
              </div>
              <div className="flex items-center gap-2 shrink-0">
                <CheckCircle size={16} className="text-success" />
                <span className="text-xs text-success font-medium">Complete</span>
              </div>
            </div>
          </Card>

          {/* Downloads */}
          <Card>
            <CardHeader
              title="Download Paper"
              subtitle="Generated files ready for download"
              icon={Download}
            />
            <div className="grid grid-cols-2 sm:grid-cols-3 gap-3">
              <DownloadButton jobId={jobId} fmt="pdf" label="PDF"    icon={FileText}    disabled={!has_pdf} />
              <DownloadButton jobId={jobId} fmt="tex" label="LaTeX"  icon={FileCode}    disabled={!has_tex} />
              {/* DOCX is not yet implemented in the backend */}
              <div className="flex flex-col items-center gap-2 p-5 rounded-xl border-2 border-dashed border-surface-4 opacity-30 cursor-not-allowed">
                <div className="p-3 bg-surface-3 rounded-xl">
                  <FileText size={22} className="text-text-muted" />
                </div>
                <div className="text-center">
                  <p className="text-sm font-semibold text-text-muted">DOCX</p>
                  <p className="text-xs text-text-muted mt-0.5">Coming soon</p>
                </div>
              </div>
            </div>

            {!has_pdf && !has_tex && (
              <div className="mt-3 flex items-start gap-2 p-3 bg-warning/5 border border-warning/20 rounded-lg">
                <AlertTriangle size={13} className="text-warning shrink-0 mt-0.5" />
                <p className="text-xs text-text-secondary">
                  No output files were produced. Check the generation log for details.
                </p>
              </div>
            )}
          </Card>

          {/* Two-column: metadata + repo info */}
          <div className="grid md:grid-cols-2 gap-4">
            {/* Generation metadata */}
            <Card>
              <CardHeader title="Generation Details" icon={Hash} />
              <div>
                <MetaRow label="Journal template"  value={journal} />
                <MetaRow label="Page length"        value={`${page_length} pages`} />
                <MetaRow label="Column layout"      value={job.layout || "double"} />
                <MetaRow label="Started"            value={fmt(job.started_at)} />
                <MetaRow label="Completed"          value={fmt(job.finished_at)} />
                <MetaRow label="Duration"           value={duration_seconds ? `${duration_seconds}s` : null} />
              </div>
            </Card>

            {/* Repository info */}
            {ri && (
              <Card>
                <CardHeader title="Repository" icon={GitBranch} />
                <div>
                  <MetaRow label="Full name"       value={m.full_name} />
                  <MetaRow label="Stars"           value={m.stars?.toLocaleString()} />
                  <MetaRow label="Forks"           value={m.forks?.toLocaleString()} />
                  <MetaRow label="Language"        value={m.primary_language} />
                  <MetaRow label="Architecture"    value={ca.architecture_pattern} />
                  <MetaRow label="Lines of code"   value={ca.total_lines_of_code?.toLocaleString()} />
                </div>
              </Card>
            )}
          </div>

          {/* Frameworks detected */}
          {ca.frameworks?.length > 0 && (
            <Card>
              <CardHeader title="Detected Technologies" icon={Layers} />
              <div className="flex flex-wrap gap-2">
                {ca.frameworks.map(f => (
                  <div key={f.name} className="px-3 py-1.5 bg-surface-3 rounded-lg border border-surface-4">
                    <p className="text-xs font-medium text-text-primary">{f.name}</p>
                    <p className="text-[10px] text-text-muted">{f.category}</p>
                  </div>
                ))}
              </div>
            </Card>
          )}

          {/* LLM summary */}
          {ri?.llm_summary && (
            <Card>
              <CardHeader title="AI Project Summary" icon={BookOpen} />
              <p className="text-sm text-text-secondary leading-relaxed">{ri.llm_summary}</p>
            </Card>
          )}
        </>
      )}

      {/* Event log for all terminal states */}
      {!isRunning && events?.length > 0 && (
        <Card>
          <CardHeader title="Generation Log" icon={FileText} />
          <EventLog events={events} />
        </Card>
      )}

      {/* Footer actions */}
      <div className="flex items-center gap-2 pt-2">
        <Button variant="secondary" icon={ArrowLeft} onClick={() => navigate("/papers")}>
          All Papers
        </Button>
        <Button variant="ghost" icon={FilePlus} onClick={() => navigate("/new")}>
          New Paper
        </Button>
      </div>
    </div>
  );
}

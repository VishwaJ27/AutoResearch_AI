import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import {
  FileText, Download, FilePlus, GitBranch, Calendar,
  FileCode, Clock, RefreshCw,
} from "lucide-react";
import api from "../api/client";
import { Button } from "../components/ui/Button";
import { Badge } from "../components/ui/Badge";
import { Card, EmptyState, Skeleton } from "../components/ui/Card";
import { useToast } from "../context/ToastContext";

function fmt(ts) {
  if (!ts) return "—";
  return new Date(ts * 1000).toLocaleString([], {
    month: "short", day: "numeric", year: "numeric",
    hour: "2-digit", minute: "2-digit",
  });
}

export default function Papers() {
  const navigate = useNavigate();
  const toast    = useToast();
  const [papers, setPapers] = useState([]);
  const [loading, setLoading] = useState(true);

  const load = async () => {
    try {
      const res = await api.listJobs();
      setPapers((res.jobs || []).filter(j => j.status === "done"));
    } catch (e) {
      toast(e.message || "Failed to load papers.", "error");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => { load(); }, []);

  return (
    <div className="space-y-5 animate-fade-in">
      <div className="flex items-center justify-between flex-wrap gap-3">
        <div>
          <h2 className="text-xl font-semibold text-text-primary">Generated Papers</h2>
          <p className="text-sm text-text-secondary mt-0.5">
            {papers.length} completed paper{papers.length !== 1 ? "s" : ""}
          </p>
        </div>
        <div className="flex items-center gap-2">
          <Button size="sm" variant="ghost" icon={RefreshCw} onClick={load} />
          <Button size="sm" icon={FilePlus} onClick={() => navigate("/new")}>
            New Paper
          </Button>
        </div>
      </div>

      {loading ? (
        <div className="grid sm:grid-cols-2 gap-4">
          {Array.from({ length: 4 }).map((_, i) => (
            <Skeleton key={i} className="h-44 rounded-xl" />
          ))}
        </div>
      ) : papers.length === 0 ? (
        <EmptyState
          icon={FileText}
          title="No completed papers"
          description="Successfully generated papers appear here. Start by creating a new paper."
          action={<Button icon={FilePlus} onClick={() => navigate("/new")}>Generate Paper</Button>}
        />
      ) : (
        <div className="grid sm:grid-cols-2 gap-4">
          {papers.map(job => {
            const repoName = job.repo_url?.split("/").slice(-2).join("/") || "—";
            return (
              <Card key={job.job_id} className="hover:bg-surface-2 transition-colors duration-150">
                {/* Header */}
                <div className="flex items-start gap-3 mb-4">
                  <div className="p-2.5 bg-accent/10 rounded-lg shrink-0">
                    <FileText size={16} className="text-accent" />
                  </div>
                  <div className="min-w-0 flex-1">
                    <p className="text-sm font-semibold text-text-primary truncate">
                      {repoName}
                    </p>
                    <div className="flex items-center gap-2 mt-1 flex-wrap">
                      <Badge label={job.journal} variant="blue" />
                      <Badge label={`${job.page_length}p`} variant="default" />
                      {job.duration_seconds && (
                        <span className="text-xs text-text-muted flex items-center gap-1">
                          <Clock size={10} /> {job.duration_seconds}s
                        </span>
                      )}
                    </div>
                  </div>
                </div>

                {/* Meta */}
                <div className="flex items-center gap-1 text-xs text-text-muted mb-4">
                  <Calendar size={11} />
                  <span>Generated {fmt(job.finished_at)}</span>
                </div>

                {/* Download badges */}
                <div className="flex items-center gap-2 mb-4">
                  {job.has_pdf && (
                    <span className="flex items-center gap-1 px-2 py-1 bg-accent/10 text-accent rounded text-xs border border-accent/20">
                      <FileText size={10} /> PDF ready
                    </span>
                  )}
                  {job.has_tex && (
                    <span className="flex items-center gap-1 px-2 py-1 bg-gold/10 text-gold rounded text-xs border border-gold/20">
                      <FileCode size={10} /> LaTeX ready
                    </span>
                  )}
                </div>

                {/* Actions */}
                <div className="flex items-center gap-2 pt-3 border-t border-surface-4">
                  <Button
                    size="sm"
                    variant="outline"
                    icon={FileText}
                    onClick={() => navigate(`/papers/${job.job_id}`)}
                    className="flex-1"
                  >
                    View & Download
                  </Button>
                  {job.has_pdf && (
                    <a href={api.downloadUrl(job.job_id, "pdf")} download>
                      <Button size="sm" variant="ghost" icon={Download} title="Download PDF" />
                    </a>
                  )}
                </div>
              </Card>
            );
          })}
        </div>
      )}
    </div>
  );
}

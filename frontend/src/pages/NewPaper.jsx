import { useState, useCallback } from "react";
import { useNavigate } from "react-router-dom";
import {
  GitBranch, Search, ChevronRight, ChevronLeft, Loader2,
  Star, GitFork, FileCode, Globe, BookOpen, Users,
  Plus, Trash2, AlertTriangle, CheckCircle, Zap,
  FileText, Settings, Play, RefreshCw,
} from "lucide-react";
import api, { ApiError } from "../api/client";
import { Button } from "../components/ui/Button";
import { Input, Select, Textarea, Toggle } from "../components/ui/Input";
import { Card, CardHeader } from "../components/ui/Card";
import { Badge } from "../components/ui/Badge";
import { ProgressBar } from "../components/ui/ProgressBar";
import { useToast } from "../context/ToastContext";

// ── Step indicator ────────────────────────────────────────────────────────────

const STEPS = [
  { n: 1, label: "Repository",  icon: GitBranch },
  { n: 2, label: "Analysis",    icon: Search   },
  { n: 3, label: "Configure",   icon: Settings },
  { n: 4, label: "Generate",    icon: Play     },
];

function StepIndicator({ current }) {
  return (
    <div className="flex items-center gap-0 mb-8 overflow-x-auto pb-1">
      {STEPS.map((s, i) => {
        const done    = current > s.n;
        const active  = current === s.n;
        const Icon    = s.icon;
        return (
          <div key={s.n} className="flex items-center shrink-0">
            <div className="flex items-center gap-2">
              <div className={`
                w-8 h-8 rounded-full flex items-center justify-center text-xs font-bold border-2 transition-all
                ${done   ? "bg-success/20 border-success text-success"
                  : active ? "bg-accent/20 border-accent text-accent"
                  : "bg-surface-3 border-surface-4 text-text-muted"}
              `}>
                {done ? <CheckCircle size={14} /> : <Icon size={13} />}
              </div>
              <span className={`text-sm font-medium hidden sm:block
                ${active ? "text-text-primary" : done ? "text-success" : "text-text-muted"}`}>
                {s.label}
              </span>
            </div>
            {i < STEPS.length - 1 && (
              <div className={`w-10 sm:w-16 h-px mx-2 transition-colors
                ${current > s.n ? "bg-success/40" : "bg-surface-4"}`}
              />
            )}
          </div>
        );
      })}
    </div>
  );
}

// ── Step 1 — Repository input ─────────────────────────────────────────────────

function Step1({ url, setUrl, branch, setBranch, onAnalyze, loading, error }) {
  const handleKey = (e) => { if (e.key === "Enter") onAnalyze(); };
  return (
    <Card>
      <CardHeader
        title="Enter GitHub Repository"
        subtitle="Provide the URL of any public GitHub repository"
        icon={GitBranch}
      />

      <div className="space-y-4">
        <Input
          label="Repository URL"
          placeholder="https://github.com/owner/repository"
          value={url}
          onChange={e => setUrl(e.target.value)}
          onKeyDown={handleKey}
          icon={GitBranch}
          error={error}
          hint="Must be a public GitHub repository"
          autoFocus
        />
        <Input
          label="Branch (optional)"
          placeholder="main"
          value={branch}
          onChange={e => setBranch(e.target.value)}
          hint="Leave blank to use the repository's default branch"
        />

        {/* Example repos */}
        <div>
          <p className="text-xs text-text-muted mb-2">Try an example:</p>
          <div className="flex flex-wrap gap-2">
            {[
              "https://github.com/pallets/flask",
              "https://github.com/fastapi/fastapi",
              "https://github.com/pytorch/pytorch",
            ].map(u => (
              <button
                key={u}
                onClick={() => setUrl(u)}
                className="text-xs px-2.5 py-1 rounded-full bg-surface-3 hover:bg-surface-4 text-text-secondary hover:text-text-primary border border-surface-4 transition-colors mono"
              >
                {u.replace("https://github.com/", "")}
              </button>
            ))}
          </div>
        </div>

        <div className="pt-1">
          <Button
            icon={loading ? null : Search}
            loading={loading}
            onClick={onAnalyze}
            disabled={!url.trim()}
            size="md"
          >
            {loading ? "Analysing Repository…" : "Analyse Repository"}
          </Button>
        </div>
      </div>
    </Card>
  );
}

// ── Step 2 — Analysis results ─────────────────────────────────────────────────

function LangBar({ languages }) {
  const total = Object.values(languages).reduce((a, b) => a + b, 0);
  if (!total) return null;
  const COLORS = ["bg-accent","bg-gold","bg-success","bg-warning","bg-info","bg-text-muted"];
  const sorted = Object.entries(languages)
    .sort(([,a],[,b]) => b - a)
    .slice(0, 6);

  return (
    <div>
      <div className="flex h-2 rounded-full overflow-hidden mb-2 gap-px">
        {sorted.map(([lang, bytes], i) => (
          <div
            key={lang}
            className={`${COLORS[i % COLORS.length]} transition-all`}
            style={{ width: `${(bytes / total * 100).toFixed(1)}%` }}
            title={`${lang}: ${(bytes / total * 100).toFixed(1)}%`}
          />
        ))}
      </div>
      <div className="flex flex-wrap gap-x-4 gap-y-1">
        {sorted.map(([lang, bytes], i) => (
          <div key={lang} className="flex items-center gap-1.5 text-xs text-text-secondary">
            <span className={`w-2 h-2 rounded-full ${COLORS[i % COLORS.length]}`} />
            {lang} {(bytes / total * 100).toFixed(0)}%
          </div>
        ))}
      </div>
    </div>
  );
}

function Step2({ repoData, onBack, onNext }) {
  if (!repoData) return null;
  const { metadata: m, code_analysis: ca, readme: r, languages, total_files } = repoData;

  return (
    <div className="space-y-4 animate-fade-in">
      {/* Repo header */}
      <Card accent="blue">
        <div className="flex flex-col sm:flex-row sm:items-start justify-between gap-4">
          <div className="flex items-start gap-3">
            <div className="p-2.5 bg-accent/10 rounded-lg shrink-0">
              <GitBranch size={20} className="text-accent" />
            </div>
            <div>
              <div className="flex items-center gap-2 flex-wrap">
                <h3 className="text-base font-semibold text-text-primary">{m.full_name}</h3>
                {m.is_fork && <Badge label="Fork" variant="yellow" />}
                {m.license_name && <Badge label={m.license_name} variant="default" />}
              </div>
              {m.description && (
                <p className="text-sm text-text-secondary mt-1 max-w-lg">{m.description}</p>
              )}
              <div className="flex items-center gap-4 mt-2 flex-wrap">
                <span className="flex items-center gap-1 text-xs text-text-muted">
                  <Star size={12} /> {m.stars.toLocaleString()}
                </span>
                <span className="flex items-center gap-1 text-xs text-text-muted">
                  <GitFork size={12} /> {m.forks.toLocaleString()}
                </span>
                <span className="flex items-center gap-1 text-xs text-text-muted">
                  <FileCode size={12} /> {total_files} files
                </span>
                {m.primary_language && (
                  <span className="flex items-center gap-1 text-xs text-text-muted">
                    <Globe size={12} /> {m.primary_language}
                  </span>
                )}
              </div>
            </div>
          </div>
          <a
            href={m.html_url}
            target="_blank"
            rel="noreferrer"
            className="text-xs text-accent hover:underline shrink-0"
          >
            View on GitHub ↗
          </a>
        </div>
      </Card>

      <div className="grid md:grid-cols-2 gap-4">
        {/* Languages */}
        <Card>
          <CardHeader title="Languages" icon={Globe} />
          {Object.keys(languages).length > 0
            ? <LangBar languages={languages} />
            : <p className="text-xs text-text-muted">No language data available.</p>
          }
        </Card>

        {/* Architecture */}
        <Card>
          <CardHeader title="Code Analysis" icon={FileCode} />
          <div className="space-y-2">
            <div className="flex items-center justify-between">
              <span className="text-xs text-text-muted">Architecture</span>
              <Badge label={ca.architecture_pattern} variant="blue" />
            </div>
            <div className="flex items-center justify-between">
              <span className="text-xs text-text-muted">Lines of code</span>
              <span className="text-xs text-text-primary mono">{ca.total_lines_of_code.toLocaleString()}</span>
            </div>
            {ca.entry_points.length > 0 && (
              <div className="flex items-center justify-between">
                <span className="text-xs text-text-muted">Entry point</span>
                <span className="text-xs mono text-accent">{ca.entry_points[0]}</span>
              </div>
            )}
          </div>
        </Card>

        {/* Frameworks */}
        {ca.frameworks.length > 0 && (
          <Card>
            <CardHeader title="Detected Frameworks" icon={Zap} />
            <div className="flex flex-wrap gap-1.5">
              {ca.frameworks.map(f => (
                <div key={f.name} className="flex flex-col items-start px-2.5 py-1.5 bg-surface-3 rounded-lg">
                  <span className="text-xs font-medium text-text-primary">{f.name}</span>
                  <span className="text-[10px] text-text-muted">{f.category}</span>
                </div>
              ))}
            </div>
          </Card>
        )}

        {/* README */}
        {r.has_readme && (
          <Card>
            <CardHeader title="README" icon={BookOpen} />
            {r.title && <p className="text-sm font-medium text-text-primary mb-1">{r.title}</p>}
            {r.description && (
              <p className="text-xs text-text-secondary line-clamp-4">{r.description}</p>
            )}
            {r.features.length > 0 && (
              <ul className="mt-2 space-y-0.5">
                {r.features.slice(0, 4).map((f, i) => (
                  <li key={i} className="text-xs text-text-secondary flex items-start gap-1.5">
                    <span className="text-accent mt-0.5 shrink-0">•</span> {f}
                  </li>
                ))}
              </ul>
            )}
          </Card>
        )}
      </div>

      <div className="flex justify-between pt-2">
        <Button variant="secondary" icon={ChevronLeft} onClick={onBack}>Back</Button>
        <Button icon={Settings} iconRight={ChevronRight} onClick={onNext}>
          Configure Paper
        </Button>
      </div>
    </div>
  );
}

// ── Step 3 — Paper configuration ──────────────────────────────────────────────

const JOURNAL_DESC = {
  IEEE:      "Double-column, Roman numeral sections. Standard for CS and EE.",
  Springer:  "Springer LNCS style. Common for conference proceedings.",
  Elsevier:  "APA-style references. Used in Elsevier journals.",
  ACM:       "ACM SIGCONF style. For ACM conference submissions.",
};

function AuthorFields({ authors, onChange }) {
  const update = (i, field, val) => {
    const next = authors.map((a, idx) => idx === i ? { ...a, [field]: val } : a);
    onChange(next);
  };
  const add = () => onChange([...authors, { name: "", department: "", institution: "", email: "" }]);
  const remove = (i) => onChange(authors.filter((_, idx) => idx !== i));

  return (
    <div className="space-y-3">
      {authors.map((author, i) => (
        <div key={i} className="p-4 bg-surface-3 rounded-xl border border-surface-4">
          <div className="flex items-center justify-between mb-3">
            <span className="text-xs font-semibold text-text-secondary uppercase tracking-wider">
              Author {i + 1}
            </span>
            {authors.length > 1 && (
              <button onClick={() => remove(i)} className="text-danger/60 hover:text-danger transition-colors">
                <Trash2 size={13} />
              </button>
            )}
          </div>
          <div className="grid sm:grid-cols-2 gap-3">
            <Input
              label="Full Name *"
              placeholder="Dr. Jane Smith"
              value={author.name}
              onChange={e => update(i, "name", e.target.value)}
            />
            <Input
              label="Email"
              type="email"
              placeholder="jane@university.edu"
              value={author.email}
              onChange={e => update(i, "email", e.target.value)}
            />
            <Input
              label="Department"
              placeholder="Computer Science"
              value={author.department}
              onChange={e => update(i, "department", e.target.value)}
            />
            <Input
              label="Institution"
              placeholder="MIT"
              value={author.institution}
              onChange={e => update(i, "institution", e.target.value)}
            />
          </div>
        </div>
      ))}
      {authors.length < 8 && (
        <button
          onClick={add}
          className="w-full py-2.5 border border-dashed border-surface-4 rounded-xl text-xs text-text-muted hover:text-accent hover:border-accent/40 transition-colors flex items-center justify-center gap-1.5"
        >
          <Plus size={13} /> Add Author
        </button>
      )}
    </div>
  );
}

function Step3({ config, setConfig, options, onBack, onGenerate, loading }) {
  const set = (key, val) => setConfig(c => ({ ...c, [key]: val }));

  const validAuthors = config.authors.filter(a => a.name.trim());
  const canGenerate = validAuthors.length > 0;

  return (
    <div className="space-y-5 animate-fade-in">

      {/* Publication settings */}
      <Card>
        <CardHeader title="Publication Settings" icon={BookOpen} />
        <div className="grid sm:grid-cols-2 gap-4">
          <div>
            <Select
              label="Journal / Template"
              value={config.journal}
              onChange={e => set("journal", e.target.value)}
            >
              {(options?.journals || ["IEEE","Springer","Elsevier","ACM"]).map(j => (
                <option key={j} value={j}>{j}</option>
              ))}
            </Select>
            {JOURNAL_DESC[config.journal] && (
              <p className="text-xs text-text-muted mt-1.5">{JOURNAL_DESC[config.journal]}</p>
            )}
          </div>
          <Select
            label="Target Page Length"
            value={config.page_length}
            onChange={e => set("page_length", Number(e.target.value))}
          >
            {(options?.page_lengths || [4,6,8,10,12,15]).map(p => (
              <option key={p} value={p}>{p} pages</option>
            ))}
          </Select>
          <Select
            label="Column Layout"
            value={config.layout}
            onChange={e => set("layout", e.target.value)}
          >
            <option value="double">Double column (recommended)</option>
            <option value="single">Single column</option>
          </Select>
          <Select
            label="Number of Diagrams"
            value={config.num_figures}
            onChange={e => set("num_figures", Number(e.target.value))}
          >
            {[1,2,3,4].map(n => (
              <option key={n} value={n}>{n} diagram{n > 1 ? "s" : ""}</option>
            ))}
          </Select>
        </div>
      </Card>

      {/* Authors */}
      <Card>
        <CardHeader title="Authors" icon={Users} subtitle="At least one name required" />
        <AuthorFields authors={config.authors} onChange={val => set("authors", val)} />
      </Card>

      {/* Generation options */}
      <Card>
        <CardHeader title="Generation Options" icon={Settings} />
        <div className="space-y-4">
          <Toggle
            label="Review & Improvement Pass"
            description="After generating each section, an LLM reviewer scores it and rewrites any section scoring below 6/10. Roughly doubles generation time but significantly improves quality."
            checked={config.run_review}
            onChange={e => set("run_review", e.target.checked)}
          />
          <Toggle
            label="Viva / Presentation Package"
            description="Generate 20 viva Q&As (Easy / Medium / Advanced), a 2-minute elevator pitch, and a 5-minute presentation script. Adds ~3–5 minutes to generation time."
            checked={config.include_viva}
            onChange={e => set("include_viva", e.target.checked)}
          />
        </div>
      </Card>

      {/* Optional real results */}
      <Card>
        <CardHeader
          title="Real Results (Optional)"
          subtitle="Provide your own test output or benchmarks to use in the Results section"
          icon={FileText}
        />
        <Textarea
          placeholder="Paste any real outputs, metrics, or observations you recorded while running this project. The paper's Results & Discussion section will use these details specifically instead of generated estimates."
          value={config.user_provided_results}
          onChange={e => set("user_provided_results", e.target.value)}
          className="min-h-[100px]"
        />
      </Card>

      {/* Warning if no providers */}
      {!loading && (
        <div className="flex items-start gap-3 p-4 bg-warning/5 border border-warning/20 rounded-xl">
          <AlertTriangle size={15} className="text-warning shrink-0 mt-0.5" />
          <p className="text-xs text-text-secondary">
            <span className="text-warning font-medium">Heads up:</span> Paper generation
            makes multiple LLM calls and typically takes <strong className="text-text-primary">3–15 minutes</strong> depending
            on page length and whether the review pass is enabled.
            Keep this tab open while it runs.
          </p>
        </div>
      )}

      <div className="flex justify-between pt-1">
        <Button variant="secondary" icon={ChevronLeft} onClick={onBack}>Back</Button>
        <Button
          icon={Play}
          onClick={onGenerate}
          loading={loading}
          disabled={!canGenerate}
        >
          {loading ? "Starting…" : "Generate Paper"}
        </Button>
      </div>
    </div>
  );
}

// ── Step 4 — Live generation progress ─────────────────────────────────────────

function EventLog({ events }) {
  if (!events?.length) return null;
  return (
    <div className="mt-4 max-h-64 overflow-y-auto space-y-1 bg-surface-3/50 rounded-lg p-3">
      {[...events].reverse().map((e, i) => (
        <div key={i} className="flex items-start gap-2 text-xs">
          <span className="text-text-muted mono shrink-0">
            {new Date(e.timestamp * 1000).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit", second: "2-digit" })}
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
  );
}

function Step4({ job, onViewResult, onNewPaper }) {
  if (!job) return null;
  const { status, progress, current_step, events, error, status_label } = job;
  const done   = status === "done";
  const failed = status === "failed";

  return (
    <Card>
      <CardHeader title="Generating Research Paper" icon={Zap} />

      <div className="space-y-5">
        {/* Progress */}
        <div>
          <div className="flex items-center justify-between mb-2">
            <span className="text-sm font-medium text-text-primary">
              {done ? "Complete!" : failed ? "Generation failed" : current_step || status_label}
            </span>
            <Badge
              label={status_label}
              variant={status}
              dot
            />
          </div>
          <ProgressBar
            value={progress}
            color={done ? "success" : failed ? "danger" : "accent"}
          />
        </div>

        {/* Phase breakdown */}
        <div className="grid grid-cols-2 sm:grid-cols-5 gap-2">
          {[
            { key: "analyzing",  label: "Analyse"  },
            { key: "generating", label: "Generate" },
            { key: "reviewing",  label: "Review"   },
            { key: "exporting",  label: "Export"   },
            { key: "done",       label: "Done"     },
          ].map(({ key, label }) => {
            const statusOrder = ["pending","analyzing","generating","reviewing","exporting","done"];
            const currentIdx  = statusOrder.indexOf(status);
            const phaseIdx    = statusOrder.indexOf(key);
            const isActive    = status === key;
            const isDone      = currentIdx > phaseIdx || (done && key === "done");

            return (
              <div key={key} className={`
                flex flex-col items-center gap-1.5 p-2.5 rounded-lg border text-center
                ${isActive  ? "bg-accent/10 border-accent/30" :
                  isDone    ? "bg-success/5 border-success/20" :
                              "bg-surface-3 border-surface-4"}
              `}>
                <div className={`w-6 h-6 rounded-full flex items-center justify-center text-xs
                  ${isActive ? "bg-accent text-white animate-pulse" :
                    isDone   ? "bg-success/20 text-success" :
                               "bg-surface-4 text-text-muted"}`}>
                  {isDone ? <CheckCircle size={12} /> : isActive ? <Loader2 size={12} className="animate-spin" /> : phaseIdx + 1}
                </div>
                <span className={`text-[11px] font-medium
                  ${isActive ? "text-accent" : isDone ? "text-success" : "text-text-muted"}`}>
                  {label}
                </span>
              </div>
            );
          })}
        </div>

        {/* Error */}
        {failed && error && (
          <div className="flex items-start gap-3 p-4 bg-danger/5 border border-danger/20 rounded-xl">
            <AlertTriangle size={15} className="text-danger shrink-0 mt-0.5" />
            <div>
              <p className="text-sm font-medium text-danger mb-1">Generation Failed</p>
              <p className="text-xs text-text-secondary">{error}</p>
            </div>
          </div>
        )}

        {/* Done */}
        {done && (
          <div className="flex items-start gap-3 p-4 bg-success/5 border border-success/20 rounded-xl">
            <CheckCircle size={15} className="text-success shrink-0 mt-0.5" />
            <div>
              <p className="text-sm font-medium text-success">Paper generated successfully!</p>
              <p className="text-xs text-text-secondary mt-0.5">
                PDF and LaTeX files are ready to download.
                {job.duration_seconds ? ` Completed in ${job.duration_seconds}s.` : ""}
              </p>
            </div>
          </div>
        )}

        {/* Actions */}
        <div className="flex gap-2 pt-1">
          {done && (
            <Button icon={FileText} onClick={onViewResult}>
              View Results & Download
            </Button>
          )}
          <Button
            variant={done ? "secondary" : "ghost"}
            icon={RefreshCw}
            onClick={onNewPaper}
          >
            {failed ? "Try Again" : "New Paper"}
          </Button>
        </div>

        {/* Event log */}
        <details className="group">
          <summary className="text-xs text-text-muted cursor-pointer select-none hover:text-text-secondary transition-colors">
            Generation log ({events?.length ?? 0} events) ▸
          </summary>
          <EventLog events={events} />
        </details>
      </div>
    </Card>
  );
}

// ── Main page ─────────────────────────────────────────────────────────────────

const DEFAULT_CONFIG = {
  journal:              "IEEE",
  page_length:          6,
  layout:               "double",
  num_figures:          2,
  run_review:           true,
  include_viva:         false,
  user_provided_results:"",
  authors: [{ name: "", department: "", institution: "", email: "" }],
};

export default function NewPaper() {
  const navigate  = useNavigate();
  const toast     = useToast();

  const [step,      setStep]      = useState(1);
  const [url,       setUrl]       = useState("");
  const [branch,    setBranch]    = useState("");
  const [repoData,  setRepoData]  = useState(null);
  const [config,    setConfig]    = useState(DEFAULT_CONFIG);
  const [options,   setOptions]   = useState(null);
  const [job,       setJob]       = useState(null);

  const [analyzeLoading,  setAnalyzeLoading]  = useState(false);
  const [analyzeError,    setAnalyzeError]    = useState("");
  const [generateLoading, setGenerateLoading] = useState(false);

  // Load config options once
  const loadOptions = useCallback(async () => {
    if (options) return;
    try {
      const data = await api.configOptions();
      setOptions(data);
    } catch {}
  }, [options]);

  // Step 1 → 2
  const handleAnalyze = async () => {
    setAnalyzeError("");
    if (!url.trim()) { setAnalyzeError("Please enter a GitHub repository URL."); return; }
    setAnalyzeLoading(true);
    try {
      const data = await api.analyze(url.trim(), branch.trim() || null);
      setRepoData(data);
      await loadOptions();
      setStep(2);
    } catch (e) {
      setAnalyzeError(
        e instanceof ApiError
          ? e.message
          : "Failed to analyse repository. Check the URL and try again."
      );
      toast(e.message || "Analysis failed", "error");
    } finally {
      setAnalyzeLoading(false);
    }
  };

  // Step 3 → 4
  const handleGenerate = async () => {
    const validAuthors = config.authors.filter(a => a.name.trim());
    if (!validAuthors.length) { toast("Add at least one author name.", "error"); return; }

    setGenerateLoading(true);
    try {
      const res = await api.createJob({
        url:      url.trim(),
        branch:   branch.trim() || null,
        journal:  config.journal,
        page_length:          config.page_length,
        layout:               config.layout,
        num_figures:          config.num_figures,
        run_review:           config.run_review,
        include_viva:         config.include_viva,
        user_provided_results:config.user_provided_results,
        authors:              validAuthors,
      });

      // Immediately fetch the job and start polling
      const jobData = await api.getJob(res.job_id);
      setJob(jobData);
      setStep(4);

      // Poll until done / failed
      const poll = setInterval(async () => {
        try {
          const updated = await api.getJob(res.job_id);
          setJob(updated);
          if (["done","failed"].includes(updated.status)) {
            clearInterval(poll);
            if (updated.status === "done") {
              toast("Paper generated successfully!", "success");
            } else {
              toast(`Generation failed: ${updated.error}`, "error", 8000);
            }
          }
        } catch {
          clearInterval(poll);
        }
      }, 2500);

    } catch (e) {
      toast(e.message || "Failed to start generation job.", "error");
    } finally {
      setGenerateLoading(false);
    }
  };

  const handleNewPaper = () => {
    setStep(1);
    setUrl("");
    setBranch("");
    setRepoData(null);
    setJob(null);
    setConfig(DEFAULT_CONFIG);
    setAnalyzeError("");
  };

  return (
    <div className="max-w-3xl mx-auto animate-fade-in">
      <div className="mb-6">
        <h2 className="text-xl font-semibold text-text-primary">New Research Paper</h2>
        <p className="text-sm text-text-secondary mt-1">
          Follow the steps below to generate a complete academic paper from a GitHub repository.
        </p>
      </div>

      <StepIndicator current={step} />

      {step === 1 && (
        <Step1
          url={url} setUrl={setUrl}
          branch={branch} setBranch={setBranch}
          onAnalyze={handleAnalyze}
          loading={analyzeLoading}
          error={analyzeError}
        />
      )}
      {step === 2 && repoData && (
        <Step2
          repoData={repoData}
          onBack={() => setStep(1)}
          onNext={() => { loadOptions(); setStep(3); }}
        />
      )}
      {step === 3 && (
        <Step3
          config={config}
          setConfig={setConfig}
          options={options}
          onBack={() => setStep(2)}
          onGenerate={handleGenerate}
          loading={generateLoading}
        />
      )}
      {step === 4 && (
        <Step4
          job={job}
          onViewResult={() => navigate(`/papers/${job.job_id}`)}
          onNewPaper={handleNewPaper}
        />
      )}
    </div>
  );
}
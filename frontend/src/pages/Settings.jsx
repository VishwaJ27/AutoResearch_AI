import { useState, useEffect } from "react";
import {
  Settings as SettingsIcon, Server, BookOpen, GitBranch,
  Save, ExternalLink, AlertTriangle, Info,
} from "lucide-react";
import api from "../api/client";
import { Card, CardHeader } from "../components/ui/Card";
import { Button } from "../components/ui/Button";
import { useToast } from "../context/ToastContext";

function InfoBox({ children }) {
  return (
    <div className="flex items-start gap-2.5 p-3 bg-info/5 border border-info/20 rounded-lg">
      <Info size={13} className="text-info shrink-0 mt-0.5" />
      <p className="text-xs text-text-secondary leading-relaxed">{children}</p>
    </div>
  );
}

function EnvRow({ label, envKey, value, link, linkLabel }) {
  return (
    <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 py-3 border-b border-surface-4 last:border-0">
      <div>
        <p className="text-sm font-medium text-text-primary">{label}</p>
        <code className="text-xs text-text-muted">{envKey}</code>
      </div>
      <div className="flex items-center gap-2">
        <span className={`text-xs px-2.5 py-1 rounded-full border mono ${
          value
            ? "bg-success/10 text-success border-success/20"
            : "bg-surface-3 text-text-muted border-surface-4"
        }`}>
          {value ? "●  Set" : "○  Not set"}
        </span>
        {link && (
          <a
            href={link}
            target="_blank"
            rel="noreferrer"
            className="flex items-center gap-1 text-xs text-accent hover:underline"
          >
            {linkLabel || "Get key"} <ExternalLink size={10} />
          </a>
        )}
      </div>
    </div>
  );
}

export default function Settings() {
  const toast = useToast();
  const [status, setStatus] = useState(null);

  useEffect(() => {
    api.systemStatus().then(setStatus).catch(() => {});
  }, []);

  const providers = status?.providers || [];

  const configured = (name) =>
    providers.find(p => p.name === name)?.configured ?? false;

  return (
    <div className="max-w-2xl mx-auto space-y-5 animate-fade-in">
      <div>
        <h2 className="text-xl font-semibold text-text-primary">Settings</h2>
        <p className="text-sm text-text-secondary mt-1">
          Configuration is managed through the <code className="mono text-accent">.env</code> file
          in the project root. Restart the backend server after making changes.
        </p>
      </div>

      <InfoBox>
        AutoResearch AI does not store API keys in the browser or database.
        All keys are read from the server-side <strong>.env</strong> file and are never
        exposed to the frontend. This page shows only whether each key is currently set.
      </InfoBox>

      {/* LLM Providers */}
      <Card>
        <CardHeader title="LLM Provider Keys" icon={Server} />
        <div>
          <EnvRow label="Groq"         envKey="GROQ_API_KEY"        value={configured("groq")}        link="https://console.groq.com/"                linkLabel="Get key" />
          <EnvRow label="OpenRouter"   envKey="OPENROUTER_API_KEY"  value={configured("openrouter")}  link="https://openrouter.ai/keys"               linkLabel="Get key" />
          <EnvRow label="Hugging Face" envKey="HUGGINGFACE_API_KEY" value={configured("huggingface")} link="https://huggingface.co/settings/tokens"   linkLabel="Get token" />
          <EnvRow label="NVIDIA NIM"   envKey="NVIDIA_API_KEY"      value={configured("nvidia")}      link="https://build.nvidia.com"                 linkLabel="Get key" />
          <EnvRow label="Google Gemini" envKey="GEMINI_API_KEY"     value={configured("gemini")}      link="https://aistudio.google.com/apikey"       linkLabel="Get key" />
        </div>
        <div className="mt-4">
          <InfoBox>
            You only need one key to use the application. Set <code>LLM_PROVIDER=groq</code> (or
            any other provider name) in .env to route all tasks through a single provider.
            With multiple keys, tasks are automatically routed to the best provider for each step.
          </InfoBox>
        </div>
      </Card>

      {/* GitHub token */}
      <Card>
        <CardHeader title="GitHub Integration" icon={GitBranch} />
        <EnvRow
          label="GitHub Token"
          envKey="GITHUB_TOKEN"
          value={status?.github_token_set}
          link="https://github.com/settings/tokens"
          linkLabel="Create token"
        />
        <p className="text-xs text-text-muted mt-3">
          A token is optional for public repositories. Add one to access private repos,
          avoid rate limiting (60 req/hr → 5,000 req/hr), and clone large repositories faster.
          Required scopes: <code className="mono text-text-secondary">repo</code> (for private repos)
          or no scopes (for public repos with higher rate limits).
        </p>
      </Card>

      {/* Task routing */}
      <Card>
        <CardHeader title="Task Routing" icon={SettingsIcon} />
        <p className="text-sm text-text-secondary mb-4">
          Control which provider handles each pipeline task. Set these in your <code className="mono text-accent">.env</code> file.
        </p>
        <div className="space-y-3">
          {[
            { env: "TASK_PROVIDER_REPO_ANALYSIS", default: "groq",        label: "Repository Analysis", desc: "Fast summarisation of the cloned repo. Groq is ideal (fast, cheap)." },
            { env: "TASK_PROVIDER_CONTENT",       default: "openrouter",  label: "Paper Writing",       desc: "Generates all paper sections. Use a strong writing model (OpenRouter, Gemini)." },
            { env: "TASK_PROVIDER_DIAGRAM",       default: "huggingface", label: "Diagram Labels",      desc: "Picks labels for architecture diagrams. Any model works here." },
          ].map(({ env, default: def, label, desc }) => (
            <div key={env} className="p-3 bg-surface-3 rounded-lg">
              <div className="flex items-center justify-between mb-1">
                <span className="text-sm font-medium text-text-primary">{label}</span>
                <code className="text-xs mono text-accent px-1.5 py-0.5 bg-accent/10 rounded">{def}</code>
              </div>
              <code className="text-xs mono text-text-muted block mb-1">{env}={def}</code>
              <p className="text-xs text-text-muted">{desc}</p>
            </div>
          ))}
        </div>
        <div className="mt-4">
          <InfoBox>
            Set <code>LLM_PROVIDER=auto</code> (default) to use task routing.
            Set <code>LLM_PROVIDER=groq</code> (or any provider name) to force all tasks
            through a single provider — useful when you only have one API key.
          </InfoBox>
        </div>
      </Card>

      {/* Generation defaults */}
      <Card>
        <CardHeader title="Generation Defaults" icon={BookOpen} />
        <div className="space-y-2 text-xs">
          {[
            { env: "LLM_MAX_RETRIES",     default: "3",  desc: "Times to retry a provider before trying the next one" },
            { env: "LLM_TIMEOUT_SECONDS", default: "60", desc: "Seconds before a single API call is considered timed out" },
            { env: "OUTPUT_DIR",          default: "./outputs",   desc: "Where generated PDF, LaTeX, and diagram files are saved" },
            { env: "TEMP_DIR",            default: "./temp_repo", desc: "Where repositories are cloned during analysis" },
          ].map(({ env, default: def, desc }) => (
            <div key={env} className="flex flex-col sm:flex-row sm:items-start justify-between gap-1 py-2.5 border-b border-surface-4 last:border-0">
              <div>
                <code className="mono text-text-primary">{env}</code>
                <p className="text-text-muted mt-0.5">{desc}</p>
              </div>
              <code className="mono text-text-secondary shrink-0">default: {def}</code>
            </div>
          ))}
        </div>
      </Card>

      {/* Warning about restarting */}
      <div className="flex items-start gap-3 p-4 bg-warning/5 border border-warning/20 rounded-xl">
        <AlertTriangle size={15} className="text-warning shrink-0 mt-0.5" />
        <p className="text-xs text-text-secondary">
          <strong className="text-warning">Restart required.</strong> Changes to <code className="mono text-text-primary">.env</code> take
          effect only after restarting the backend server (<code className="mono text-text-primary">uvicorn api:app --reload --port 8000</code>).
          The frontend does not need to be restarted.
        </p>
      </div>
    </div>
  );
}

# AutoResearch AI

Transform any public GitHub repository into a structured academic research paper using AI — with a modern web dashboard or the original CLI.

---

## What it does

Point AutoResearch AI at a GitHub URL and it:

1. Clones the repository and analyses its code, frameworks, and README
2. Generates an LLM summary of the project
3. Produces architecture, flowchart, and data-flow diagrams
4. Writes every section of the paper (Abstract → Conclusion) using the content provider
5. Optionally reviews and rewrites weak sections (scores each 1–10, rewrites anything below 6)
6. Generates a properly formatted reference list
7. Optionally produces viva Q&As, an elevator pitch, and a presentation script
8. Exports a ready-to-read **PDF** and a compilable **LaTeX** `.tex` file

---

## Quick start

### 1. Clone and enter the project

```bash
git clone https://github.com/your-username/AutoResearch-AI.git
cd AutoResearch-AI
```

### 2. Create a virtual environment

```bash
python -m venv venv

# Windows
venv\Scripts\activate

# macOS / Linux
source venv/bin/activate
```

### 3. Install Python dependencies

```bash
pip install -r requirements.txt
```

### 4. Configure API keys

```bash
cp .env.example .env
```

Open `.env` and add at least one LLM provider key:

```env
# Minimum: one key — set LLM_PROVIDER to match
LLM_PROVIDER=groq
GROQ_API_KEY=gsk_...

# Or use auto-routing with multiple keys (recommended)
LLM_PROVIDER=auto
GROQ_API_KEY=gsk_...
OPENROUTER_API_KEY=sk-or-...
HUGGINGFACE_API_KEY=hf_...
GEMINI_API_KEY=AI...
```

### 5. Install frontend dependencies

```bash
cd frontend
npm install
cd ..
```

---

## Running the web dashboard

### Start the backend (terminal 1)

```bash
uvicorn api:app --reload --port 8000
```

The API is now available at `http://localhost:8000`.
Swagger docs: `http://localhost:8000/docs`

### Start the frontend dev server (terminal 2)

```bash
cd frontend
npm run dev
```

Open **`http://localhost:5173`** in your browser.

The Vite dev server proxies all `/api/*` requests to the FastAPI backend — no CORS issues during development.

### Production mode (single server)

Build the frontend once and serve everything from FastAPI:

```bash
cd frontend && npm run build && cd ..
uvicorn api:app --port 8000
```

Open `http://localhost:8000` — FastAPI serves the compiled React app directly.

---

## Running the CLI (original interface)

The terminal workflow still works exactly as before:

```bash
# Interactive — prompts for everything
python main.py

# Non-interactive
python main.py --url https://github.com/pallets/flask --journal IEEE --pages 8

# With all options
python main.py \
  --url https://github.com/owner/repo \
  --journal Springer \
  --pages 10 \
  --layout single \
  --figures 3 \
  --viva \
  --no-review \
  --branch develop \
  --output-dir ./my_papers
```

---

## API endpoints

| Method | Path | Description |
|--------|------|-------------|
| GET | `/api/health` | Liveness check |
| GET | `/api/config/options` | Journals, page lengths, layout choices |
| GET | `/api/system/status` | Provider config + job stats |
| POST | `/api/analyze` | Clone + analyse a repo (sync, ~5–30 s) |
| POST | `/api/jobs` | Start async paper generation job |
| GET | `/api/jobs` | List all jobs |
| GET | `/api/jobs/{id}` | Poll a job's status and progress |
| DELETE | `/api/jobs/{id}` | Remove a job record |
| GET | `/api/jobs/{id}/download/{fmt}` | Download `pdf` or `tex` |

Full interactive docs at `/docs` when the server is running.

---

## Dashboard pages

| Page | Path | Description |
|------|------|-------------|
| Dashboard | `/` | Stats, recent projects, provider status |
| New Paper | `/new` | 4-step wizard: URL → Analysis → Config → Generate |
| Projects | `/projects` | All jobs with live progress, filter by status, delete |
| Generated Papers | `/papers` | Completed papers grid with download buttons |
| Paper Results | `/papers/:id` | Full result view, downloads, metadata, event log |
| System Status | `/status` | Provider cards, task routing, job stats |
| Settings | `/settings` | Env key status, task routing reference |

---

## Supported providers

Each task routes to a different provider by default. Only **one key** is needed — set `LLM_PROVIDER=groq` (or any provider) to pin all tasks.

| Provider | Default task | Free tier | Key env var |
|----------|-------------|-----------|-------------|
| [Groq](https://console.groq.com/) | `repo_analysis` | ✓ | `GROQ_API_KEY` |
| [OpenRouter](https://openrouter.ai/keys) | `content` | ✓ (some models) | `OPENROUTER_API_KEY` |
| [Hugging Face](https://huggingface.co/settings/tokens) | `diagram` | ✓ | `HUGGINGFACE_API_KEY` |
| [NVIDIA NIM](https://build.nvidia.com) | fallback | ✓ (credits) | `NVIDIA_API_KEY` |
| [Google Gemini](https://aistudio.google.com/apikey) | fallback | ✓ | `GEMINI_API_KEY` |

---

## Supported journals / templates

| Style | PDF numbering | LaTeX class |
|-------|--------------|-------------|
| IEEE | Roman (I. II.) | `IEEEtran[conference]` |
| Springer | None | `llncs` |
| Elsevier | Arabic (1. 2.) | `elsarticle[review]` |
| ACM | Arabic (1. 2.) | `acmart[sigconf]` |

---

## Output files

All files are written to `./outputs/{job_id}/` (web) or `./outputs/` (CLI):

```
outputs/
├── {repo}_{journal}.pdf     ← ready-to-read paper
├── {repo}_{journal}.tex     ← LaTeX source (Overleaf-ready)
├── architecture.png          ← system architecture diagram
├── flowchart.png             ← workflow flowchart
├── dataflow.png              ← data flow diagram (figures ≥ 3)
└── modulemap.png             ← technology map (figures = 4)
```

---

## Graphviz (optional, better diagrams)

The Python `graphviz` package is installed with requirements, but the binary also needs to be on your PATH for the best diagram quality. Without it, the tool falls back to matplotlib automatically.

- **Windows:** [graphviz.org/download](https://graphviz.org/download/) — add `bin/` to PATH
- **macOS:** `brew install graphviz`
- **Linux:** `sudo apt install graphviz`

---

## Project structure

```
AutoResearch-AI/
├── api.py                      ← FastAPI server (new)
├── jobs.py                     ← async job store (new)
├── main.py                     ← CLI entry point
├── config.py                   ← env-based configuration
├── requirements.txt
├── .env.example
│
├── modules/
│   ├── github_analyzer.py      ← URL parsing, API metadata, git clone
│   ├── repo_parser.py          ← file tree, manifests, source collection
│   ├── code_analyzer.py        ← heuristic framework/architecture detection
│   ├── readme_analyzer.py      ← README parsing
│   ├── repo_summarizer.py      ← LLM qualitative summary
│   ├── diagram_generator.py    ← LLM labels + graphviz/matplotlib render
│   ├── paper_generator.py      ← section-by-section paper generation
│   ├── reference_generator.py  ← reference list
│   ├── review_engine.py        ← score + rewrite weak sections
│   └── viva_generator.py       ← viva Q&A + pitch + presentation script
│
├── exporters/
│   ├── pdf_exporter.py         ← ReportLab PDF builder
│   └── latex_exporter.py       ← Jinja2 LaTeX template builder
│
├── frontend/                   ← React + Vite + Tailwind (new)
│   ├── src/
│   │   ├── api/client.js       ← all API calls
│   │   ├── components/
│   │   │   ├── layout/         ← Sidebar, Navbar, Layout
│   │   │   └── ui/             ← Button, Input, Card, Badge, ProgressBar
│   │   ├── context/            ← ToastContext
│   │   └── pages/              ← Dashboard, NewPaper, Projects, Papers,
│   │                               PaperResult, SystemStatus, Settings
│   └── dist/                   ← production build (gitignored)
│
└── outputs/                    ← generated files (gitignored)
```

---

## Troubleshooting

**`No LLM provider is available`**
No API keys are set in `.env`. Add at least one and restart the backend.

**`Graphviz rendering unavailable`**
The binary is not on PATH. Diagrams fall back to matplotlib — everything still works.

**Groq `model_not_found` (404)**
Groq periodically retires models. Check [console.groq.com/docs/models](https://console.groq.com/docs/models) and update `GROQ_MODEL` in `.env`.

**`gemini-2.0-flash` / `meta/llama-3.3-70b-instruct` errors**
These models are EOL. The defaults in `.env.example` are already updated — re-copy it with `cp .env.example .env` and re-enter your keys.

**Paper sections show `[This section could not be generated…]`**
All configured providers failed for that section. Check API keys, quotas, and rate limits. Each section is independent — re-run or use the CLI's `regenerate_section()` for targeted fixes.

**Frontend shows blank page**
Ensure the backend is running on port 8000 before starting the Vite dev server. Check the browser console for API errors.

**Changes to `.env` not taking effect**
Restart the backend server (`Ctrl+C` then `uvicorn api:app --reload --port 8000`). The frontend does not need to restart.
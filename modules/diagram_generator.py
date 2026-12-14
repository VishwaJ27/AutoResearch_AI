"""
diagram_generator.py

Produces up to four PNG figures for the paper: architecture diagram,
workflow flowchart, data flow diagram, module/technology map - in that
priority order, so requesting fewer figures always keeps the most
informative ones.

New in this rebuild: the CONTENT of each diagram (which components,
what they're called) is decided by an LLM call to the "diagram" task
(Hugging Face by default, see config.py) rather than fixed heuristic
rules - it reads the real project context and picks labels that
actually fit this specific project, instead of always saying "Data
Storage" for every backend project regardless of what it actually uses.

The RENDERING itself (turning a label list into boxes and arrows) stays
heuristic and LLM-free - graphviz primary, matplotlib fallback if the
graphviz binary isn't installed on this machine - since that part
doesn't benefit from an LLM and doing it locally is faster and free.

Robustness: if the LLM call fails entirely, or returns something
malformed, each individual figure falls back independently to its own
heuristic label builder. A diagram problem should never be the reason
the whole pipeline fails - at worst you get the older, plainer diagrams.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import config
from modules.code_analyzer import CodeAnalysis
from modules.repo_summarizer import RepoSummary
from modules.llm_client import get_client, AllProvidersFailedError

MIN_FIGURES = 1
MAX_FIGURES = 4
DEFAULT_FIGURES = 2


@dataclass
class Figure:
    path: Path
    caption: str


@dataclass
class DiagramResult:
    figures: list[Figure]
    engine_used: str  # "graphviz", "matplotlib", or "none"
    labels_source: str  # "llm" or "heuristic" - which one ended up supplying the labels
    warnings: list[str]


@dataclass
class _FigureSpec:
    key: str
    caption: str
    labels: list[str]
    orientation: str  # "vertical" or "horizontal"


# ----------------------------------------------------------------------
# Heuristic fallback builders (no LLM - used if the diagram task fails,
# or per-figure if the LLM's JSON is missing/invalid for that key)
# ----------------------------------------------------------------------

def _heuristic_architecture_components(code_analysis: CodeAnalysis) -> list[str]:
    categories_present = {f.category for f in code_analysis.frameworks}
    components = []

    if "Frontend Framework" in categories_present:
        frontend = next(f.name for f in code_analysis.frameworks if f.category == "Frontend Framework")
        components.append(f"Client / {frontend} UI")
    else:
        components.append("Client Interface")

    backend_frameworks = [f.name for f in code_analysis.frameworks if f.category == "Web Framework"]
    components.append(f"Application Server ({', '.join(backend_frameworks)})" if backend_frameworks else "Application Logic")

    if "Machine Learning Framework" in categories_present:
        ml_frameworks = [f.name for f in code_analysis.frameworks if f.category == "Machine Learning Framework"]
        components.append(f"ML Processing ({', '.join(ml_frameworks)})")

    if "Database ORM" in categories_present:
        db = next(f.name for f in code_analysis.frameworks if f.category == "Database ORM")
        components.append(f"Database Layer ({db})")
    else:
        components.append("Data Storage")

    return components


def _heuristic_flowchart_steps(code_analysis: CodeAnalysis) -> list[str]:
    steps = ["User Input / Request"]
    if code_analysis.api_routes:
        steps.append("API Route Handling")
    if "Machine Learning Framework" in {f.category for f in code_analysis.frameworks}:
        steps += ["Data Preprocessing", "Model Inference"]
    else:
        steps.append("Business Logic Processing")
    steps += ["Data Persistence", "Response / Output"]
    return steps


def _heuristic_data_flow_steps(code_analysis: CodeAnalysis) -> list[str]:
    steps = ["Raw Input Data"]
    if "Machine Learning Framework" in {f.category for f in code_analysis.frameworks}:
        steps += ["Feature Extraction", "Model Prediction"]
    else:
        steps.append("Validation & Transformation")
    steps.append("Persisted Storage" if "Database ORM" in {f.category for f in code_analysis.frameworks} else "In-Memory / File Storage")
    steps.append("Formatted Output")
    return steps


def _heuristic_module_map(code_analysis: CodeAnalysis) -> list[str]:
    if code_analysis.frameworks:
        return [f.name for f in code_analysis.frameworks[:8]]
    return ["Core Application Module"]


HEURISTIC_BUILDERS = {
    "architecture": _heuristic_architecture_components,
    "flowchart": _heuristic_flowchart_steps,
    "dataflow": _heuristic_data_flow_steps,
    "modulemap": _heuristic_module_map,
}

FIGURE_META = {
    "architecture": {"caption": "System architecture diagram.", "orientation": "vertical"},
    "flowchart": {"caption": "Workflow flowchart.", "orientation": "horizontal"},
    "dataflow": {"caption": "Data flow diagram.", "orientation": "horizontal"},
    "modulemap": {"caption": "Detected modules and technologies.", "orientation": "vertical"},
}

FIGURE_KEY_ORDER = ["architecture", "flowchart", "dataflow", "modulemap"]


# ----------------------------------------------------------------------
# LLM-based label generation (diagram task -> Hugging Face)
# ----------------------------------------------------------------------

DIAGRAM_SYSTEM_PROMPT = (
    "You design simple box-and-arrow diagrams that summarise a software project's structure. "
    "You only ever respond with valid JSON. Keep every label short (2-6 words) since it needs to "
    "fit inside a small diagram box. Base every label strictly on the project context given - "
    "never invent a technology, component, or step that wasn't mentioned."
)


def _request_llm_labels(code_analysis: CodeAnalysis, repo_summary: RepoSummary | None, keys_needed: list[str]) -> dict[str, list[str]] | None:
    """Ask the diagram task for label lists for the requested figure keys.
    Returns None on total failure (caller falls back to heuristics for
    everything); returns a dict that may be missing some keys or have
    invalid values for others (caller falls back per-key in that case)."""
    from modules.code_analyzer import summarize_for_prompt as code_summary_text
    from modules.repo_summarizer import summarize_for_prompt as repo_summary_text_fn

    context_parts = [code_summary_text(code_analysis)]
    if repo_summary:
        summary_line = repo_summary_text_fn(repo_summary)
        if summary_line:
            context_parts.insert(0, summary_line)
    context = "\n\n".join(context_parts)

    key_descriptions = {
        "architecture": "layered system architecture, from client/input layer down to data storage (3-5 boxes)",
        "flowchart": "step-by-step request/workflow process, start to finish (4-6 boxes)",
        "dataflow": "how data specifically moves and transforms through the system (4-5 boxes)",
        "modulemap": "flat list of the main detected technologies/modules, no particular order (up to 8 boxes)",
    }
    requested = {k: key_descriptions[k] for k in keys_needed}

    prompt = f"""Project context:
{context}

Generate box labels for these diagrams: {requested}

Return a JSON object with exactly this shape (only include the keys requested above):
{{"architecture": ["...", "..."], "flowchart": ["...", "..."], "dataflow": ["...", "..."], "modulemap": ["...", "..."]}}
Return ONLY the JSON object, nothing else."""

    try:
        client = get_client("diagram")
        data = client.generate_json(prompt=prompt, system=DIAGRAM_SYSTEM_PROMPT, max_tokens=1500)
        return data
    except (AllProvidersFailedError, RuntimeError):
        return None


def _valid_label_list(value) -> bool:
    return isinstance(value, list) and len(value) >= 2 and all(isinstance(v, str) and v.strip() for v in value)


def _build_figure_specs(code_analysis: CodeAnalysis, repo_summary: RepoSummary | None, num_figures: int) -> tuple[list[_FigureSpec], str]:
    """
    Returns (specs, labels_source) where labels_source is "llm" if every
    requested figure got its labels from the LLM, "heuristic" if the LLM
    call failed entirely, or "mixed" if some figures got LLM labels and
    others fell back individually.
    """
    num_figures = max(MIN_FIGURES, min(MAX_FIGURES, num_figures))
    keys_needed = FIGURE_KEY_ORDER[:num_figures]

    llm_data = _request_llm_labels(code_analysis, repo_summary, keys_needed)

    specs = []
    used_llm_count = 0
    for key in keys_needed:
        meta = FIGURE_META[key]
        llm_labels = llm_data.get(key) if llm_data else None

        if _valid_label_list(llm_labels):
            labels = [str(label).strip() for label in llm_labels][:8]
            used_llm_count += 1
        else:
            labels = HEURISTIC_BUILDERS[key](code_analysis)

        specs.append(_FigureSpec(key=key, caption=meta["caption"], labels=labels, orientation=meta["orientation"]))

    if used_llm_count == 0:
        source = "heuristic"
    elif used_llm_count == len(keys_needed):
        source = "llm"
    else:
        source = "mixed"

    return specs, source


# ----------------------------------------------------------------------
# Rendering (graphviz primary, matplotlib fallback) - unchanged from the
# original design, since this part never needed an LLM
# ----------------------------------------------------------------------

def _render_all_with_graphviz(specs: list[_FigureSpec], output_dir: Path) -> list[Figure]:
    import graphviz

    figures = []
    for spec in specs:
        graph = graphviz.Digraph(spec.key, format="png")
        rankdir = "TB" if spec.orientation == "vertical" else "LR"
        fill = "#e8eef7" if spec.orientation == "vertical" else "#eef7ea"
        shape_style = "filled" if spec.orientation == "vertical" else "rounded,filled"
        graph.attr(rankdir=rankdir, bgcolor="white", fontname="Helvetica")
        graph.attr("node", shape="box", style=shape_style, fillcolor=fill, fontname="Helvetica", fontsize="11")

        for i, label in enumerate(spec.labels):
            graph.node(f"n{i}", label)
        if spec.key != "modulemap":
            for i in range(len(spec.labels) - 1):
                graph.edge(f"n{i}", f"n{i+1}")

        out_path = output_dir / spec.key
        graph.render(out_path, cleanup=True)
        figures.append(Figure(path=Path(f"{out_path}.png"), caption=spec.caption))

    return figures


def _render_all_with_matplotlib(specs: list[_FigureSpec], output_dir: Path) -> list[Figure]:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.patches import FancyBboxPatch, FancyArrowPatch

    def _draw_boxes(labels: list[str], vertical: bool, connect: bool, filename: Path) -> Path:
        box_w, box_h, gap = 3.2, 0.9, 0.6
        n = len(labels)
        fig_w, fig_h = (box_w + 1, n * (box_h + gap) + 1) if vertical else (n * (box_w + gap) + 1, box_h + 1)

        fig, ax = plt.subplots(figsize=(fig_w, fig_h))
        ax.set_xlim(0, fig_w)
        ax.set_ylim(0, fig_h)
        ax.axis("off")

        centers = []
        for i, label in enumerate(labels):
            if vertical:
                x, y = (fig_w - box_w) / 2, fig_h - (i + 1) * (box_h + gap)
            else:
                x, y = i * (box_w + gap) + 0.5, (fig_h - box_h) / 2
            box = FancyBboxPatch((x, y), box_w, box_h, boxstyle="round,pad=0.05,rounding_size=0.08",
                                  linewidth=1.2, edgecolor="#33475b", facecolor="#e8eef7")
            ax.add_patch(box)
            ax.text(x + box_w / 2, y + box_h / 2, label, ha="center", va="center", fontsize=9, wrap=True)
            centers.append((x + box_w / 2, y + box_h / 2))

        if connect:
            for i in range(len(centers) - 1):
                x1, y1 = centers[i]
                x2, y2 = centers[i + 1]
                start, end = ((x1, y1 - box_h / 2), (x2, y2 + box_h / 2)) if vertical else ((x1 + box_w / 2, y1), (x2 - box_w / 2, y2))
                ax.add_patch(FancyArrowPatch(start, end, arrowstyle="-|>", mutation_scale=15, color="#33475b", linewidth=1.2))

        fig.tight_layout()
        fig.savefig(filename, dpi=150, bbox_inches="tight")
        plt.close(fig)
        return filename

    figures = []
    for spec in specs:
        out_path = output_dir / f"{spec.key}.png"
        _draw_boxes(spec.labels, vertical=(spec.orientation == "vertical"), connect=(spec.key != "modulemap"), filename=out_path)
        figures.append(Figure(path=out_path, caption=spec.caption))

    return figures


def generate_diagrams(
    code_analysis: CodeAnalysis,
    repo_summary: RepoSummary | None = None,
    num_figures: int = DEFAULT_FIGURES,
    output_dir: Path | None = None,
) -> DiagramResult:
    """
    Main entry point. Decides figure content via the diagram task
    (falling back to heuristics per-figure on any failure), then renders
    with graphviz (falling back to matplotlib if the binary is missing).
    """
    output_dir = Path(output_dir) if output_dir else config.OUTPUT_DIR
    output_dir.mkdir(parents=True, exist_ok=True)
    warnings: list[str] = []

    specs, labels_source = _build_figure_specs(code_analysis, repo_summary, num_figures)

    try:
        figures = _render_all_with_graphviz(specs, output_dir)
        return DiagramResult(figures=figures, engine_used="graphviz", labels_source=labels_source, warnings=warnings)
    except Exception as e:
        warnings.append(f"Graphviz rendering unavailable ({e}); used matplotlib fallback instead.")

    try:
        figures = _render_all_with_matplotlib(specs, output_dir)
        return DiagramResult(figures=figures, engine_used="matplotlib", labels_source=labels_source, warnings=warnings)
    except Exception as e:
        warnings.append(f"Matplotlib fallback also failed: {e}")
        return DiagramResult(figures=[], engine_used="none", labels_source=labels_source, warnings=warnings)

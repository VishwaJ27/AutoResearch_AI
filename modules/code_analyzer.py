"""
code_analyzer.py

Turns the raw output of repo_parser.py into structured signal: which
frameworks are in use, what API endpoints exist, what kind of
architecture this looks like, and rough size statistics. Everything
here is pattern/heuristic based - no LLM calls happen in this module,
so it is fast and free to run before the LLM-based repo_summarizer.py
enriches it with a qualitative summary.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from modules.repo_parser import ParsedRepo

FRAMEWORK_SIGNATURES = {
    "flask": ("Flask", "Web Framework"),
    "django": ("Django", "Web Framework"),
    "fastapi": ("FastAPI", "Web Framework"),
    "express": ("Express.js", "Web Framework"),
    "react": ("React", "Frontend Framework"),
    "vue": ("Vue.js", "Frontend Framework"),
    "angular": ("Angular", "Frontend Framework"),
    "next": ("Next.js", "Frontend Framework"),
    "svelte": ("Svelte", "Frontend Framework"),
    "streamlit": ("Streamlit", "Application Framework"),
    "tensorflow": ("TensorFlow", "Machine Learning Framework"),
    "torch": ("PyTorch", "Machine Learning Framework"),
    "scikit-learn": ("scikit-learn", "Machine Learning Framework"),
    "keras": ("Keras", "Machine Learning Framework"),
    "pandas": ("pandas", "Data Processing Library"),
    "numpy": ("NumPy", "Numerical Computing Library"),
    "opencv-python": ("OpenCV", "Computer Vision Library"),
    "transformers": ("Hugging Face Transformers", "Machine Learning Framework"),
    "sqlalchemy": ("SQLAlchemy", "Database ORM"),
    "mongoose": ("Mongoose", "Database ORM"),
    "prisma": ("Prisma", "Database ORM"),
    "pytest": ("pytest", "Testing Framework"),
    "jest": ("Jest", "Testing Framework"),
    "docker": ("Docker", "Containerisation"),
    "kubernetes": ("Kubernetes", "Container Orchestration"),
    "redis": ("Redis", "Caching / In-Memory Store"),
    "celery": ("Celery", "Task Queue"),
    "graphql": ("GraphQL", "API Query Language"),
}

API_ROUTE_PATTERNS = [
    (re.compile(r'@app\.route\(\s*["\']([^"\']+)["\'](?:.*methods\s*=\s*\[([^\]]*)\])?'), "Flask"),
    (re.compile(r'@app\.(get|post|put|delete|patch)\(\s*["\']([^"\']+)["\']'), "FastAPI"),
    (re.compile(r'app\.(get|post|put|delete|patch)\(\s*["\']([^"\']+)["\']'), "Express.js"),
    (re.compile(r'router\.(get|post|put|delete|patch)\(\s*["\']([^"\']+)["\']'), "Express.js (router)"),
]

ALGORITHM_KEYWORDS = {
    "model.fit(": "Model training (fit)",
    "model.predict(": "Model inference (predict)",
    "model.compile(": "Neural network compilation",
    "train_test_split": "Train/test data splitting",
    "cross_val_score": "Cross-validation",
    "GridSearchCV": "Hyperparameter tuning (grid search)",
    "def sort": "Custom sorting algorithm",
    "def search": "Custom search algorithm",
    "dijkstra": "Graph shortest-path algorithm (Dijkstra)",
    "breadth_first": "Breadth-first search",
    "depth_first": "Depth-first search",
    "gradient_descent": "Gradient descent optimisation",
    "backpropagation": "Neural network backpropagation",
    "convolution": "Convolutional operations",
    "kmeans": "K-Means clustering",
    "KMeans": "K-Means clustering",
}

ENTRY_POINT_NAMES = {
    "main.py", "app.py", "manage.py", "run.py", "server.py",
    "index.js", "index.ts", "server.js", "main.js", "app.js",
}


@dataclass
class DetectedFramework:
    name: str
    category: str
    ecosystem: str


@dataclass
class DetectedAPIRoute:
    method: str
    path: str
    framework: str
    source_file: str


@dataclass
class CodeAnalysis:
    frameworks: list[DetectedFramework] = field(default_factory=list)
    api_routes: list[DetectedAPIRoute] = field(default_factory=list)
    algorithm_signals: list[str] = field(default_factory=list)
    entry_points: list[str] = field(default_factory=list)
    architecture_pattern: str = "General Purpose Software Project"
    total_lines_of_code: int = 0
    lines_per_language: dict[str, int] = field(default_factory=dict)


def _detect_frameworks(parsed_repo: ParsedRepo) -> list[DetectedFramework]:
    found: dict[str, DetectedFramework] = {}
    for manifest_data in parsed_repo.manifests.values():
        ecosystem = manifest_data.get("ecosystem", "unknown")
        all_packages = list(manifest_data.get("packages", [])) + list(manifest_data.get("dev_packages", []))
        for package_name in all_packages:
            key = package_name.lower().strip()
            if key in FRAMEWORK_SIGNATURES:
                label, category = FRAMEWORK_SIGNATURES[key]
                found[label] = DetectedFramework(name=label, category=category, ecosystem=ecosystem)
    return sorted(found.values(), key=lambda f: (f.category, f.name))


def _detect_api_routes(parsed_repo: ParsedRepo) -> list[DetectedAPIRoute]:
    routes: list[DetectedAPIRoute] = []
    for source_file in parsed_repo.source_files:
        for pattern, framework in API_ROUTE_PATTERNS:
            for match in pattern.finditer(source_file.content):
                groups = match.groups()
                if framework == "Flask":
                    path = groups[0]
                    methods_raw = groups[1] or "GET"
                    method = methods_raw.replace("'", "").replace('"', "").split(",")[0].strip() or "GET"
                else:
                    method, path = groups[0], groups[1]
                routes.append(DetectedAPIRoute(method=method.upper(), path=path, framework=framework, source_file=source_file.relative_path))
    return routes


def _detect_algorithm_signals(parsed_repo: ParsedRepo) -> list[str]:
    found = set()
    for source_file in parsed_repo.source_files:
        for keyword, label in ALGORITHM_KEYWORDS.items():
            if keyword in source_file.content:
                found.add(label)
    return sorted(found)


def _detect_entry_points(parsed_repo: ParsedRepo) -> list[str]:
    entry_points = []
    for source_file in parsed_repo.source_files:
        filename = source_file.relative_path.split("/")[-1]
        if filename in ENTRY_POINT_NAMES:
            entry_points.append(source_file.relative_path)
    return entry_points


def _guess_architecture_pattern(frameworks: list[DetectedFramework], api_routes: list[DetectedAPIRoute], language_stats: dict[str, int]) -> str:
    framework_names = {f.name for f in frameworks}
    categories = {f.category for f in frameworks}

    has_backend = bool({"Flask", "Django", "FastAPI", "Express.js"} & framework_names)
    has_frontend = "Frontend Framework" in categories
    has_ml = "Machine Learning Framework" in categories

    if has_ml and not has_backend and not has_frontend:
        return "Machine Learning Pipeline / Data Science Project"
    if has_ml and has_backend:
        return "Machine Learning-Backed Web Service"
    if has_backend and has_frontend:
        return "Full-Stack Web Application"
    if has_backend and api_routes:
        return "REST API Service"
    if has_backend:
        return "Server-Side Web Application"
    if has_frontend:
        return "Frontend Single-Page Application"
    if language_stats.get("Python", 0) > 0 and len(language_stats) == 1:
        return "Python Command-Line Tool / Library"
    return "General Purpose Software Project"


def _estimate_lines_of_code(parsed_repo: ParsedRepo) -> tuple[int, dict[str, int]]:
    per_language: dict[str, int] = {}
    for source_file in parsed_repo.source_files:
        line_count = source_file.content.count("\n") + 1
        per_language[source_file.language] = per_language.get(source_file.language, 0) + line_count
    return sum(per_language.values()), per_language


def analyze_code(parsed_repo: ParsedRepo) -> CodeAnalysis:
    frameworks = _detect_frameworks(parsed_repo)
    api_routes = _detect_api_routes(parsed_repo)
    algorithm_signals = _detect_algorithm_signals(parsed_repo)
    entry_points = _detect_entry_points(parsed_repo)
    total_loc, per_language_loc = _estimate_lines_of_code(parsed_repo)
    architecture_pattern = _guess_architecture_pattern(frameworks, api_routes, parsed_repo.language_stats)

    return CodeAnalysis(
        frameworks=frameworks,
        api_routes=api_routes,
        algorithm_signals=algorithm_signals,
        entry_points=entry_points,
        architecture_pattern=architecture_pattern,
        total_lines_of_code=total_loc,
        lines_per_language=per_language_loc,
    )


def summarize_for_prompt(analysis: CodeAnalysis) -> str:
    lines = [f"Architecture pattern (heuristic guess): {analysis.architecture_pattern}"]

    if analysis.frameworks:
        fw_text = ", ".join(f"{f.name} ({f.category})" for f in analysis.frameworks)
        lines.append(f"Detected frameworks/libraries: {fw_text}")
    else:
        lines.append("Detected frameworks/libraries: none clearly identified from manifests")

    if analysis.api_routes:
        route_lines = [f"  {r.method} {r.path} [{r.framework}]" for r in analysis.api_routes[:15]]
        lines.append("Detected API routes:\n" + "\n".join(route_lines))

    if analysis.algorithm_signals:
        lines.append("Algorithmic patterns detected: " + ", ".join(analysis.algorithm_signals))

    if analysis.entry_points:
        lines.append("Entry point files: " + ", ".join(analysis.entry_points))

    lines.append(f"Approximate total lines of code: {analysis.total_lines_of_code}")
    if analysis.lines_per_language:
        breakdown = ", ".join(f"{lang}: {count}" for lang, count in analysis.lines_per_language.items())
        lines.append(f"Lines of code by language: {breakdown}")

    return "\n".join(lines)

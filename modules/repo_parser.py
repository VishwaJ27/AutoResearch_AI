"""
repo_parser.py

Everything in this module works on a local directory path - it has no
idea whether that directory came from GitHub, a zip upload, or a local
clone someone already had. That separation from github_analyzer.py
keeps this reusable if we ever add non-GitHub sources later.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from pathlib import Path

IGNORE_DIRS = {
    ".git", ".github", "node_modules", "venv", ".venv", "env",
    "__pycache__", ".pytest_cache", ".mypy_cache", "dist", "build",
    ".idea", ".vscode", "target", "vendor", ".next", ".nuxt",
    "coverage", ".tox", "site-packages", "egg-info",
}

SOURCE_EXTENSIONS = {
    ".py": "Python", ".js": "JavaScript", ".jsx": "JavaScript",
    ".ts": "TypeScript", ".tsx": "TypeScript", ".java": "Java",
    ".c": "C", ".h": "C", ".cpp": "C++", ".hpp": "C++", ".cs": "C#",
    ".go": "Go", ".rs": "Rust", ".rb": "Ruby", ".php": "PHP",
    ".swift": "Swift", ".kt": "Kotlin", ".scala": "Scala",
    ".sql": "SQL", ".sh": "Shell", ".r": "R", ".m": "Objective-C",
    ".html": "HTML", ".css": "CSS", ".scss": "SCSS", ".vue": "Vue",
}

MANIFEST_PARSERS = {
    "requirements.txt": "python",
    "pyproject.toml": "python",
    "Pipfile": "python",
    "package.json": "node",
    "Cargo.toml": "rust",
    "go.mod": "go",
    "pom.xml": "java_maven",
    "build.gradle": "java_gradle",
    "Gemfile": "ruby",
    "composer.json": "php",
}

DEFAULT_MAX_FILES = 200
DEFAULT_MAX_FILE_SIZE_BYTES = 200 * 1024
DEFAULT_MAX_TOTAL_CHARS = 400_000


@dataclass
class FileTreeNode:
    name: str
    path: str
    is_dir: bool
    children: list["FileTreeNode"] = field(default_factory=list)
    size_bytes: int = 0


@dataclass
class SourceFile:
    relative_path: str
    language: str
    content: str
    size_bytes: int


@dataclass
class ParsedRepo:
    root_path: Path
    file_tree: FileTreeNode
    manifests: dict[str, dict]
    source_files: list[SourceFile]
    language_stats: dict[str, int]
    total_files: int
    total_source_files_included: int
    truncated: bool


def _should_ignore_dir(dirname: str) -> bool:
    return dirname in IGNORE_DIRS or dirname.startswith(".")


def build_file_tree(root_path: Path) -> FileTreeNode:
    root_path = Path(root_path)

    def _walk(current_path: Path) -> FileTreeNode:
        node = FileTreeNode(
            name=current_path.name or str(current_path),
            path=str(current_path.relative_to(root_path)) if current_path != root_path else ".",
            is_dir=True,
        )
        try:
            entries = sorted(current_path.iterdir(), key=lambda p: (p.is_file(), p.name.lower()))
        except PermissionError:
            return node

        for entry in entries:
            if entry.is_dir():
                if _should_ignore_dir(entry.name):
                    continue
                node.children.append(_walk(entry))
            else:
                if entry.name.startswith("."):
                    continue
                try:
                    size = entry.stat().st_size
                except OSError:
                    size = 0
                node.children.append(
                    FileTreeNode(name=entry.name, path=str(entry.relative_to(root_path)), is_dir=False, size_bytes=size)
                )
        return node

    return _walk(root_path)


def _parse_requirements_txt(path: Path) -> dict:
    packages = []
    for line in path.read_text(errors="ignore").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or line.startswith("-"):
            continue
        name = re.split(r"[=<>!~\[]", line)[0].strip()
        if name:
            packages.append(name)
    return {"ecosystem": "python", "packages": packages}


def _parse_package_json(path: Path) -> dict:
    try:
        data = json.loads(path.read_text(errors="ignore"))
    except json.JSONDecodeError:
        return {"ecosystem": "node", "packages": [], "parse_error": True}

    deps = list((data.get("dependencies") or {}).keys())
    dev_deps = list((data.get("devDependencies") or {}).keys())
    return {
        "ecosystem": "node",
        "name": data.get("name"),
        "version": data.get("version"),
        "packages": deps,
        "dev_packages": dev_deps,
        "scripts": list((data.get("scripts") or {}).keys()),
    }


def _parse_generic_toml_or_text(path: Path, ecosystem: str) -> dict:
    packages = []
    text = path.read_text(errors="ignore")
    for line in text.splitlines():
        line = line.strip()
        match = re.match(r'^["\']?([A-Za-z0-9_.\-]+)["\']?\s*[=:]', line)
        if match and not line.startswith("["):
            packages.append(match.group(1))
    return {"ecosystem": ecosystem, "packages": packages[:100]}


def read_manifests(root_path: Path) -> dict[str, dict]:
    root_path = Path(root_path)
    found: dict[str, dict] = {}

    candidates = list(root_path.glob("*")) + list(root_path.glob("*/*"))
    for path in candidates:
        if not path.is_file() or path.name not in MANIFEST_PARSERS:
            continue
        if any(_should_ignore_dir(part) for part in path.relative_to(root_path).parts[:-1]):
            continue

        ecosystem = MANIFEST_PARSERS[path.name]
        key = str(path.relative_to(root_path))

        try:
            if path.name == "requirements.txt":
                found[key] = _parse_requirements_txt(path)
            elif path.name == "package.json":
                found[key] = _parse_package_json(path)
            else:
                found[key] = _parse_generic_toml_or_text(path, ecosystem)
        except OSError:
            continue

    return found


def collect_source_files(
    root_path: Path,
    max_files: int = DEFAULT_MAX_FILES,
    max_file_size_bytes: int = DEFAULT_MAX_FILE_SIZE_BYTES,
    max_total_chars: int = DEFAULT_MAX_TOTAL_CHARS,
) -> tuple[list[SourceFile], dict[str, int], bool]:
    root_path = Path(root_path)
    source_files: list[SourceFile] = []
    language_stats: dict[str, int] = {}
    total_chars = 0
    truncated = False

    all_paths = sorted(
        (p for p in root_path.rglob("*") if p.is_file()),
        key=lambda p: str(p.relative_to(root_path)),
    )

    for path in all_paths:
        rel_parts = path.relative_to(root_path).parts
        if any(_should_ignore_dir(part) for part in rel_parts[:-1]):
            continue

        suffix = path.suffix.lower()
        if suffix not in SOURCE_EXTENSIONS:
            continue

        language = SOURCE_EXTENSIONS[suffix]
        language_stats[language] = language_stats.get(language, 0) + 1

        if len(source_files) >= max_files:
            truncated = True
            continue

        try:
            size = path.stat().st_size
        except OSError:
            continue
        if size > max_file_size_bytes:
            truncated = True
            continue
        if total_chars + size > max_total_chars:
            truncated = True
            continue

        try:
            content = path.read_text(errors="ignore")
        except OSError:
            continue

        source_files.append(SourceFile(relative_path=str(path.relative_to(root_path)), language=language, content=content, size_bytes=size))
        total_chars += size

    return source_files, language_stats, truncated


def parse_repository(root_path: Path) -> ParsedRepo:
    root_path = Path(root_path)
    file_tree = build_file_tree(root_path)
    manifests = read_manifests(root_path)
    source_files, language_stats, truncated = collect_source_files(root_path)
    total_files = sum(1 for p in root_path.rglob("*") if p.is_file())

    return ParsedRepo(
        root_path=root_path,
        file_tree=file_tree,
        manifests=manifests,
        source_files=source_files,
        language_stats=language_stats,
        total_files=total_files,
        total_source_files_included=len(source_files),
        truncated=truncated,
    )


def render_file_tree_text(node: FileTreeNode, prefix: str = "") -> str:
    lines = []
    if node.path == ".":
        lines.append(node.name or "/")

    children = node.children
    for i, child in enumerate(children):
        is_last = i == len(children) - 1
        connector = "└── " if is_last else "├── "
        lines.append(f"{prefix}{connector}{child.name}")
        if child.is_dir:
            extension = "    " if is_last else "│   "
            lines.append(render_file_tree_text(child, prefix + extension))

    return "\n".join(line for line in lines if line)

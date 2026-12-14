"""
github_analyzer.py

Handles everything that touches GitHub directly:
  - parsing a GitHub URL into (owner, repo)
  - fetching repository metadata from the GitHub REST API
  - cloning the repository to a local temp folder for analysis
  - cleaning up the clone once we are done with it

This module does not look inside the cloned files - that is
repo_parser.py's job. Keeping the split this way means github_analyzer
would work unchanged even if we later added support for GitLab or
Bitbucket URLs, since repo_parser only ever deals with a local path.
"""

from __future__ import annotations

import re
import shutil
import stat
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

import requests
from git import Repo, GitCommandError

import config

GITHUB_API_BASE = "https://api.github.com"

GITHUB_URL_PATTERN = re.compile(
    r"^(?:https?://)?(?:www\.)?github\.com/([A-Za-z0-9_.-]+)/([A-Za-z0-9_.-]+?)(?:\.git)?/?(?:[/?#].*)?$"
)


class InvalidGitHubURLError(Exception):
    """Raised when the given string is not a recognisable GitHub repo URL."""


class RepositoryNotFoundError(Exception):
    """Raised when the GitHub API confirms the repo does not exist or is inaccessible."""


class CloneError(Exception):
    """Raised when git clone fails for a reason other than a bad URL."""


@dataclass
class RepoMetadata:
    owner: str
    repo: str
    full_name: str
    description: Optional[str]
    stars: int
    forks: int
    open_issues: int
    primary_language: Optional[str]
    languages_url: str
    topics: list[str]
    license_name: Optional[str]
    default_branch: str
    is_private: bool
    is_fork: bool
    created_at: Optional[str]
    updated_at: Optional[str]
    html_url: str
    size_kb: int


def parse_github_url(url: str) -> tuple[str, str]:
    url = url.strip()
    match = GITHUB_URL_PATTERN.match(url)
    if not match:
        raise InvalidGitHubURLError(
            f"'{url}' does not look like a GitHub repository URL. "
            "Expected something like https://github.com/owner/repo"
        )
    return match.group(1), match.group(2)


def _api_headers() -> dict:
    headers = {"Accept": "application/vnd.github+json"}
    if config.GITHUB_TOKEN:
        headers["Authorization"] = f"Bearer {config.GITHUB_TOKEN}"
    return headers


def fetch_repo_metadata(owner: str, repo: str) -> RepoMetadata:
    url = f"{GITHUB_API_BASE}/repos/{owner}/{repo}"
    response = requests.get(url, headers=_api_headers(), timeout=15)

    if response.status_code == 404:
        raise RepositoryNotFoundError(
            f"Repository '{owner}/{repo}' was not found. It may be private, deleted, or misspelled."
        )
    if response.status_code == 403:
        raise RepositoryNotFoundError(
            "GitHub API rate limit reached. Set GITHUB_TOKEN in your .env to raise the limit, "
            "or wait a while and try again."
        )
    response.raise_for_status()
    data = response.json()
    license_info = data.get("license") or {}

    return RepoMetadata(
        owner=owner,
        repo=repo,
        full_name=data.get("full_name", f"{owner}/{repo}"),
        description=data.get("description"),
        stars=data.get("stargazers_count", 0),
        forks=data.get("forks_count", 0),
        open_issues=data.get("open_issues_count", 0),
        primary_language=data.get("language"),
        languages_url=data.get("languages_url", ""),
        topics=data.get("topics", []) or [],
        license_name=license_info.get("name"),
        default_branch=data.get("default_branch", "main"),
        is_private=data.get("private", False),
        is_fork=data.get("fork", False),
        created_at=data.get("created_at"),
        updated_at=data.get("updated_at"),
        html_url=data.get("html_url", f"https://github.com/{owner}/{repo}"),
        size_kb=data.get("size", 0),
    )


def fetch_language_breakdown(metadata: RepoMetadata) -> dict[str, int]:
    if not metadata.languages_url:
        return {}
    response = requests.get(metadata.languages_url, headers=_api_headers(), timeout=15)
    if not response.ok:
        return {}
    return response.json()


def _handle_remove_readonly(func, path, exc_info):
    Path(path).chmod(stat.S_IWRITE)
    func(path)


def clone_repository(owner: str, repo: str, branch: Optional[str] = None) -> Path:
    dest = config.TEMP_DIR / f"{owner}_{repo}_{int(time.time())}"
    clone_url = f"https://github.com/{owner}/{repo}.git"
    if config.GITHUB_TOKEN:
        clone_url = f"https://{config.GITHUB_TOKEN}@github.com/{owner}/{repo}.git"

    clone_kwargs = {"depth": 1}
    if branch:
        clone_kwargs["branch"] = branch

    try:
        Repo.clone_from(clone_url, dest, **clone_kwargs)
    except GitCommandError as e:
        safe_message = str(e).replace(config.GITHUB_TOKEN, "***") if config.GITHUB_TOKEN else str(e)
        raise CloneError(f"Failed to clone {owner}/{repo}: {safe_message}") from None

    return dest


def cleanup_repository(local_path: Path) -> None:
    if local_path and Path(local_path).exists():
        shutil.rmtree(local_path, onerror=_handle_remove_readonly)


@dataclass
class GitHubAnalysisResult:
    metadata: RepoMetadata
    languages: dict[str, int]
    local_path: Path


def analyze_github_repo(url: str, branch: Optional[str] = None) -> GitHubAnalysisResult:
    owner, repo = parse_github_url(url)
    metadata = fetch_repo_metadata(owner, repo)
    languages = fetch_language_breakdown(metadata)
    local_path = clone_repository(owner, repo, branch=branch or metadata.default_branch)
    return GitHubAnalysisResult(metadata=metadata, languages=languages, local_path=local_path)

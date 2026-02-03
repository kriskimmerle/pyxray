#!/usr/bin/env python3
"""pyxray - Python Project X-Ray.

Zero-dependency tool that gives you a complete picture of any Python project
in one command. Structure, dependencies, frameworks, tests, CI, packaging,
code metrics — everything you need to understand a codebase at a glance.

Usage:
    pyxray .
    pyxray /path/to/project
    pyxray . --json
    pyxray . --section code
"""

from __future__ import annotations

import ast
import argparse
import json
import os
import re
import subprocess
import sys
from typing import Any

__version__ = "0.1.0"

# ── Language Extensions ───────────────────────────────────────────────────────

LANG_MAP = {
    ".py": "Python", ".pyx": "Cython", ".pyi": "Python Stub",
    ".js": "JavaScript", ".jsx": "JSX", ".ts": "TypeScript", ".tsx": "TSX",
    ".mjs": "JavaScript", ".cjs": "JavaScript",
    ".html": "HTML", ".htm": "HTML", ".css": "CSS", ".scss": "SCSS",
    ".json": "JSON", ".yaml": "YAML", ".yml": "YAML", ".toml": "TOML",
    ".xml": "XML", ".csv": "CSV",
    ".md": "Markdown", ".rst": "reStructuredText", ".txt": "Text",
    ".sh": "Shell", ".bash": "Shell", ".zsh": "Shell",
    ".sql": "SQL", ".graphql": "GraphQL",
    ".rs": "Rust", ".go": "Go", ".rb": "Ruby", ".java": "Java",
    ".c": "C", ".h": "C Header", ".cpp": "C++", ".hpp": "C++ Header",
    ".r": "R", ".jl": "Julia", ".swift": "Swift", ".kt": "Kotlin",
    ".dockerfile": "Dockerfile",
}

SKIP_DIRS = {
    ".git", ".hg", ".svn", "__pycache__", ".mypy_cache", ".pytest_cache",
    ".tox", ".nox", ".eggs", "node_modules", ".venv", "venv", "env",
    ".env", "dist", "build", ".cache", ".ruff_cache", "htmlcov",
    ".coverage", "*.egg-info",
}

# Framework detection patterns
FRAMEWORK_PATTERNS = {
    "Flask": [r"from flask import", r"import flask", r"Flask\(__name__\)"],
    "Django": [r"from django", r"import django", r"DJANGO_SETTINGS_MODULE"],
    "FastAPI": [r"from fastapi import", r"import fastapi", r"FastAPI\(\)"],
    "Starlette": [r"from starlette", r"import starlette"],
    "Click": [r"from click import", r"import click", r"@click\."],
    "Typer": [r"from typer import", r"import typer"],
    "argparse": [r"import argparse", r"argparse\.ArgumentParser"],
    "pytest": [r"import pytest", r"from pytest", r"@pytest\."],
    "unittest": [r"import unittest", r"unittest\.TestCase"],
    "SQLAlchemy": [r"from sqlalchemy", r"import sqlalchemy"],
    "Pydantic": [r"from pydantic", r"import pydantic", r"BaseModel"],
    "requests": [r"import requests", r"from requests"],
    "httpx": [r"import httpx", r"from httpx"],
    "aiohttp": [r"from aiohttp", r"import aiohttp"],
    "Celery": [r"from celery", r"import celery"],
    "asyncio": [r"import asyncio", r"from asyncio"],
    "numpy": [r"import numpy", r"from numpy"],
    "pandas": [r"import pandas", r"from pandas"],
    "torch": [r"import torch", r"from torch"],
    "tensorflow": [r"import tensorflow", r"from tensorflow"],
    "Rich": [r"from rich", r"import rich"],
    "Scrapy": [r"from scrapy", r"import scrapy"],
}

CI_FILES = {
    ".github/workflows": "GitHub Actions",
    ".gitlab-ci.yml": "GitLab CI",
    "Jenkinsfile": "Jenkins",
    ".circleci": "CircleCI",
    ".travis.yml": "Travis CI",
    "azure-pipelines.yml": "Azure Pipelines",
    "bitbucket-pipelines.yml": "Bitbucket Pipelines",
    ".drone.yml": "Drone CI",
    "Makefile": "Make",
    "Taskfile.yml": "Task",
    "justfile": "Just",
    "tox.ini": "Tox",
    "noxfile.py": "Nox",
}


# ── Analysis ──────────────────────────────────────────────────────────────────

def analyze_project(project_dir: str) -> dict[str, Any]:
    """Analyze a Python project and return structured data."""
    result: dict[str, Any] = {
        "name": os.path.basename(os.path.abspath(project_dir)),
        "path": os.path.abspath(project_dir),
    }

    # Collect all files
    all_files = _collect_files(project_dir)
    py_files = [f for f in all_files if f.endswith(".py")]

    # Structure
    result["structure"] = _analyze_structure(project_dir, all_files)

    # Code metrics
    result["code"] = _analyze_code(project_dir, py_files)

    # Dependencies
    result["dependencies"] = _analyze_dependencies(project_dir)

    # Frameworks
    result["frameworks"] = _detect_frameworks(project_dir, py_files)

    # Tests
    result["tests"] = _analyze_tests(project_dir, py_files)

    # CI/CD
    result["ci"] = _detect_ci(project_dir)

    # Packaging
    result["packaging"] = _analyze_packaging(project_dir)

    # Git info
    result["git"] = _analyze_git(project_dir)

    return result


def _collect_files(project_dir: str) -> list[str]:
    """Collect all files, respecting skip directories."""
    files = []
    for root, dirs, filenames in os.walk(project_dir):
        dirs[:] = [d for d in dirs if d not in SKIP_DIRS and not d.endswith(".egg-info")]
        for fn in filenames:
            files.append(os.path.join(root, fn))
    return files


def _analyze_structure(project_dir: str, all_files: list[str]) -> dict:
    """Analyze project file structure."""
    lang_counts: dict[str, int] = {}
    lang_lines: dict[str, int] = {}
    total_files = 0
    total_lines = 0
    dir_count = set()

    for fp in all_files:
        rel = os.path.relpath(fp, project_dir)
        dir_count.add(os.path.dirname(rel))
        total_files += 1

        _, ext = os.path.splitext(fp)
        ext = ext.lower()

        # Special case: Dockerfile
        if os.path.basename(fp).lower().startswith("dockerfile"):
            lang = "Dockerfile"
        else:
            lang = LANG_MAP.get(ext, "Other")

        lang_counts[lang] = lang_counts.get(lang, 0) + 1

        try:
            with open(fp, encoding="utf-8", errors="replace") as f:
                lines = sum(1 for _ in f)
            lang_lines[lang] = lang_lines.get(lang, 0) + lines
            total_lines += lines
        except (IOError, OSError):
            pass

    # Sort by line count
    languages = sorted(
        [(lang, lang_counts[lang], lang_lines.get(lang, 0))
         for lang in lang_counts],
        key=lambda x: x[2], reverse=True
    )

    return {
        "total_files": total_files,
        "total_lines": total_lines,
        "directories": len(dir_count),
        "languages": [{"name": l, "files": f, "lines": n} for l, f, n in languages],
    }


def _analyze_code(project_dir: str, py_files: list[str]) -> dict:
    """Analyze Python code with AST."""
    total_functions = 0
    total_classes = 0
    total_methods = 0
    total_py_lines = 0
    total_blank = 0
    total_comment = 0
    total_docstring = 0
    modules = []

    for fp in py_files:
        rel = os.path.relpath(fp, project_dir)
        try:
            with open(fp, encoding="utf-8", errors="replace") as f:
                source = f.read()
        except (IOError, OSError):
            continue

        lines = source.splitlines()
        py_lines = len(lines)
        blank = sum(1 for l in lines if not l.strip())
        comment = sum(1 for l in lines if l.strip().startswith("#"))
        total_py_lines += py_lines
        total_blank += blank
        total_comment += comment

        try:
            tree = ast.parse(source)
        except SyntaxError:
            continue

        funcs = 0
        classes = 0
        methods = 0

        for node in ast.walk(tree):
            if isinstance(node, ast.ClassDef):
                classes += 1
                total_classes += 1
            elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                # Check if it's a method (inside a class)
                # Simple heuristic: has 'self' or 'cls' as first arg
                args = node.args
                if args.args and args.args[0].arg in ("self", "cls"):
                    methods += 1
                    total_methods += 1
                else:
                    funcs += 1
                    total_functions += 1

            # Count docstrings
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef, ast.Module)):
                if (node.body and isinstance(node.body[0], ast.Expr)
                        and isinstance(node.body[0].value, ast.Constant)
                        and isinstance(node.body[0].value.value, str)):
                    # Count lines in docstring
                    ds_lines = node.body[0].value.value.count("\n") + 1
                    total_docstring += ds_lines

        if funcs or classes:
            modules.append({
                "file": rel,
                "functions": funcs,
                "classes": classes,
                "methods": methods,
                "lines": py_lines,
            })

    # Sort modules by size
    modules.sort(key=lambda m: m["lines"], reverse=True)

    return {
        "python_files": len(py_files),
        "total_lines": total_py_lines,
        "blank_lines": total_blank,
        "comment_lines": total_comment,
        "docstring_lines": total_docstring,
        "code_lines": total_py_lines - total_blank - total_comment,
        "functions": total_functions,
        "classes": total_classes,
        "methods": total_methods,
        "top_modules": modules[:10],
    }


def _analyze_dependencies(project_dir: str) -> dict:
    """Detect and parse dependency declarations."""
    deps: list[str] = []
    dev_deps: list[str] = []
    source = "none"

    # Try pyproject.toml
    pyproject = os.path.join(project_dir, "pyproject.toml")
    if os.path.isfile(pyproject):
        with open(pyproject, encoding="utf-8") as f:
            content = f.read()
        # Extract dependencies line
        m = re.search(r'dependencies\s*=\s*\[(.*?)\]', content, re.DOTALL)
        if m:
            source = "pyproject.toml"
            for dep in re.findall(r'"([^"]+)"', m.group(1)):
                name = re.split(r'[><=!~\[]', dep)[0].strip()
                if name:
                    deps.append(dep.strip())

        # Optional deps
        opt_match = re.findall(r'\[project\.optional-dependencies\.\w+\]\s*\n((?:.*\n)*?)(?=\n\[|\Z)', content)
        for block in opt_match:
            for dep in re.findall(r'"([^"]+)"', block):
                dev_deps.append(dep.strip())

    # Try requirements.txt
    req_txt = os.path.join(project_dir, "requirements.txt")
    if os.path.isfile(req_txt) and source == "none":
        source = "requirements.txt"
        with open(req_txt, encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith("#") and not line.startswith("-"):
                    deps.append(line)

    # Count
    return {
        "source": source,
        "count": len(deps),
        "dependencies": deps[:20],
        "dev_dependencies": dev_deps[:10],
    }


def _detect_frameworks(project_dir: str, py_files: list[str]) -> list[str]:
    """Detect frameworks/libraries used in Python files."""
    # Read all Python source
    all_source = ""
    for fp in py_files[:50]:  # Limit for performance
        try:
            with open(fp, encoding="utf-8", errors="replace") as f:
                all_source += f.read() + "\n"
        except (IOError, OSError):
            pass

    detected = []
    for framework, patterns in FRAMEWORK_PATTERNS.items():
        for pattern in patterns:
            if re.search(pattern, all_source):
                detected.append(framework)
                break

    return sorted(detected)


def _analyze_tests(project_dir: str, py_files: list[str]) -> dict:
    """Analyze test setup."""
    test_files = []
    test_funcs = 0
    test_classes = 0
    framework = "unknown"

    for fp in py_files:
        rel = os.path.relpath(fp, project_dir)
        basename = os.path.basename(fp)

        is_test = (
            basename.startswith("test_") or
            basename.endswith("_test.py") or
            "/tests/" in fp.replace("\\", "/") or
            "/test/" in fp.replace("\\", "/") or
            rel.startswith("tests/") or
            rel.startswith("test/")
        )

        if is_test:
            test_files.append(rel)
            try:
                with open(fp, encoding="utf-8", errors="replace") as f:
                    source = f.read()
                tree = ast.parse(source)
                for node in ast.walk(tree):
                    if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                        if node.name.startswith("test_"):
                            test_funcs += 1
                    elif isinstance(node, ast.ClassDef):
                        if node.name.startswith("Test") or any(
                            isinstance(base, ast.Attribute) and base.attr == "TestCase"
                            for base in node.bases
                        ):
                            test_classes += 1
            except (SyntaxError, IOError):
                pass

    # Detect test framework
    conftest = os.path.join(project_dir, "conftest.py")
    pytest_ini = os.path.join(project_dir, "pytest.ini")
    if os.path.isfile(conftest) or os.path.isfile(pytest_ini):
        framework = "pytest"
    elif any("import pytest" in open(os.path.join(project_dir, f), encoding="utf-8", errors="replace").read()
             for f in test_files[:5] if os.path.isfile(os.path.join(project_dir, f))):
        framework = "pytest"
    elif any("import unittest" in open(os.path.join(project_dir, f), encoding="utf-8", errors="replace").read()
             for f in test_files[:5] if os.path.isfile(os.path.join(project_dir, f))):
        framework = "unittest"

    # Check pyproject.toml for pytest config
    pyproject = os.path.join(project_dir, "pyproject.toml")
    if os.path.isfile(pyproject):
        with open(pyproject, encoding="utf-8") as f:
            if "[tool.pytest" in f.read():
                framework = "pytest"

    source_files = len(py_files) - len(test_files)

    return {
        "framework": framework if test_files else "none",
        "test_files": len(test_files),
        "test_functions": test_funcs,
        "test_classes": test_classes,
        "source_files": source_files,
        "test_ratio": f"{len(test_files) / max(source_files, 1) * 100:.0f}%" if source_files else "N/A",
    }


def _detect_ci(project_dir: str) -> list[str]:
    """Detect CI/CD systems."""
    detected = []
    for path, name in CI_FILES.items():
        full = os.path.join(project_dir, path)
        if os.path.exists(full):
            detected.append(name)
    return detected


def _analyze_packaging(project_dir: str) -> dict:
    """Analyze packaging setup."""
    has_pyproject = os.path.isfile(os.path.join(project_dir, "pyproject.toml"))
    has_setup_py = os.path.isfile(os.path.join(project_dir, "setup.py"))
    has_setup_cfg = os.path.isfile(os.path.join(project_dir, "setup.cfg"))
    has_poetry = False
    has_uv = os.path.isfile(os.path.join(project_dir, "uv.lock"))
    build_backend = "unknown"
    name = ""
    version = ""
    python_requires = ""

    if has_pyproject:
        with open(os.path.join(project_dir, "pyproject.toml"), encoding="utf-8") as f:
            content = f.read()

        # Build backend
        m = re.search(r'build-backend\s*=\s*"([^"]+)"', content)
        if m:
            build_backend = m.group(1)

        # Poetry check
        if "[tool.poetry]" in content:
            has_poetry = True

        # Name
        m = re.search(r'name\s*=\s*"([^"]+)"', content)
        if m:
            name = m.group(1)

        # Version
        m = re.search(r'version\s*=\s*"([^"]+)"', content)
        if m:
            version = m.group(1)

        # Python requires
        m = re.search(r'requires-python\s*=\s*"([^"]+)"', content)
        if m:
            python_requires = m.group(1)

    format_name = "none"
    if has_poetry:
        format_name = "Poetry"
    elif has_pyproject and "flit" in build_backend:
        format_name = "Flit"
    elif has_pyproject and "hatchling" in build_backend:
        format_name = "Hatch"
    elif has_pyproject and "setuptools" in build_backend:
        format_name = "setuptools (pyproject.toml)"
    elif has_pyproject:
        format_name = "pyproject.toml"
    elif has_setup_py:
        format_name = "setup.py (legacy)"

    # Entry points
    entry_points = []
    if has_pyproject:
        with open(os.path.join(project_dir, "pyproject.toml"), encoding="utf-8") as f:
            content = f.read()
        for m in re.finditer(r'(\w+)\s*=\s*"([^"]+)"', content):
            if ":" in m.group(2) and "=" not in m.group(2):
                entry_points.append(f"{m.group(1)} → {m.group(2)}")

    return {
        "format": format_name,
        "build_backend": build_backend if has_pyproject else "N/A",
        "name": name,
        "version": version,
        "python_requires": python_requires,
        "has_pyproject_toml": has_pyproject,
        "has_setup_py": has_setup_py,
        "has_setup_cfg": has_setup_cfg,
        "has_uv_lock": has_uv,
        "entry_points": entry_points[:5],
    }


def _analyze_git(project_dir: str) -> dict:
    """Analyze git information."""
    if not os.path.isdir(os.path.join(project_dir, ".git")):
        return {"initialized": False}

    result: dict[str, Any] = {"initialized": True}

    try:
        # Last commit
        out = subprocess.run(
            ["git", "log", "-1", "--format=%H|%ai|%an|%s"],
            cwd=project_dir, capture_output=True, text=True, timeout=5
        )
        if out.returncode == 0 and out.stdout.strip():
            parts = out.stdout.strip().split("|", 3)
            if len(parts) == 4:
                result["last_commit"] = {
                    "hash": parts[0][:8],
                    "date": parts[1],
                    "author": parts[2],
                    "message": parts[3][:80],
                }

        # Contributor count
        out = subprocess.run(
            ["git", "shortlog", "-sn", "--all"],
            cwd=project_dir, capture_output=True, text=True, timeout=5
        )
        if out.returncode == 0:
            contributors = [l.strip().split("\t", 1) for l in out.stdout.strip().splitlines() if l.strip()]
            result["contributors"] = len(contributors)
            result["top_contributors"] = [
                {"name": c[1], "commits": int(c[0])}
                for c in contributors[:5]
            ]

        # Total commits
        out = subprocess.run(
            ["git", "rev-list", "--count", "HEAD"],
            cwd=project_dir, capture_output=True, text=True, timeout=5
        )
        if out.returncode == 0:
            result["total_commits"] = int(out.stdout.strip())

        # First commit date (project age)
        out = subprocess.run(
            ["git", "log", "--reverse", "--format=%ai", "-1"],
            cwd=project_dir, capture_output=True, text=True, timeout=5
        )
        if out.returncode == 0 and out.stdout.strip():
            result["first_commit_date"] = out.stdout.strip()

        # Branch
        out = subprocess.run(
            ["git", "branch", "--show-current"],
            cwd=project_dir, capture_output=True, text=True, timeout=5
        )
        if out.returncode == 0:
            result["branch"] = out.stdout.strip()

    except (subprocess.TimeoutExpired, FileNotFoundError):
        pass

    return result


# ── Output Formatting ─────────────────────────────────────────────────────────

BOLD = "\033[1m"
DIM = "\033[2m"
RESET = "\033[0m"
CYAN = "\033[36m"
GREEN = "\033[32m"
YELLOW = "\033[33m"
BLUE = "\033[34m"
MAGENTA = "\033[35m"


def _bar(value: int, max_val: int, width: int = 20) -> str:
    """Create a simple bar chart."""
    if max_val == 0:
        return ""
    filled = int((value / max_val) * width)
    return "█" * filled + "░" * (width - filled)


def format_text(data: dict, sections: set[str] | None = None) -> str:
    lines = []
    show_all = sections is None

    header = f"\n{BOLD}{'═' * 60}{RESET}"
    lines.append(header)
    lines.append(f"  {BOLD}pyxray{RESET}  {CYAN}{data['name']}{RESET}")
    lines.append(f"  {DIM}{data['path']}{RESET}")
    lines.append(f"{BOLD}{'═' * 60}{RESET}")

    # ── Structure ──
    if show_all or "structure" in sections:
        s = data["structure"]
        lines.append(f"\n  {BOLD}{BLUE}📁 Structure{RESET}")
        lines.append(f"  {s['total_files']} files  {s['directories']} directories  {s['total_lines']:,} total lines")

        if s["languages"]:
            max_lines = max(l["lines"] for l in s["languages"])
            lines.append(f"\n  {DIM}Language          Files    Lines{RESET}")
            for lang in s["languages"][:8]:
                bar = _bar(lang["lines"], max_lines, 15)
                lines.append(f"  {lang['name']:17s} {lang['files']:4d}  {lang['lines']:7,d}  {DIM}{bar}{RESET}")

    # ── Code ──
    if show_all or "code" in sections:
        c = data["code"]
        if c["python_files"] > 0:
            lines.append(f"\n  {BOLD}{GREEN}🐍 Python Code{RESET}")
            lines.append(
                f"  {c['python_files']} files  "
                f"{c['code_lines']:,} code  "
                f"{c['blank_lines']:,} blank  "
                f"{c['comment_lines']:,} comment  "
                f"{c['docstring_lines']:,} docstring"
            )
            lines.append(
                f"  {c['functions']} functions  "
                f"{c['classes']} classes  "
                f"{c['methods']} methods"
            )

            if c["top_modules"]:
                lines.append(f"\n  {DIM}Largest modules:{RESET}")
                for m in c["top_modules"][:5]:
                    lines.append(
                        f"    {m['file']:40s}  {m['lines']:5d} lines  "
                        f"{m['functions']}f {m['classes']}c {m['methods']}m"
                    )

    # ── Dependencies ──
    if show_all or "deps" in sections:
        d = data["dependencies"]
        lines.append(f"\n  {BOLD}{YELLOW}📦 Dependencies{RESET}")
        if d["count"] > 0:
            lines.append(f"  {d['count']} dependencies  {DIM}(from {d['source']}){RESET}")
            for dep in d["dependencies"][:10]:
                lines.append(f"    {dep}")
            if d["count"] > 10:
                lines.append(f"    {DIM}... and {d['count'] - 10} more{RESET}")
        else:
            lines.append(f"  {DIM}No dependencies declared (zero-dep or undeclared){RESET}")

    # ── Frameworks ──
    if show_all or "frameworks" in sections:
        fw = data["frameworks"]
        if fw:
            lines.append(f"\n  {BOLD}{MAGENTA}🔧 Frameworks & Libraries{RESET}")
            lines.append(f"  {', '.join(fw)}")

    # ── Tests ──
    if show_all or "tests" in sections:
        t = data["tests"]
        lines.append(f"\n  {BOLD}{CYAN}🧪 Tests{RESET}")
        if t["test_files"] > 0:
            lines.append(
                f"  {t['framework']}  "
                f"{t['test_files']} test files  "
                f"{t['test_functions']} test functions  "
                f"{t['test_classes']} test classes"
            )
            lines.append(f"  Test ratio: {t['test_ratio']} (test files / source files)")
        else:
            lines.append(f"  {DIM}No tests found{RESET}")

    # ── CI/CD ──
    if show_all or "ci" in sections:
        ci = data["ci"]
        if ci:
            lines.append(f"\n  {BOLD}⚙️  CI/CD & Automation{RESET}")
            lines.append(f"  {', '.join(ci)}")

    # ── Packaging ──
    if show_all or "packaging" in sections:
        p = data["packaging"]
        lines.append(f"\n  {BOLD}📋 Packaging{RESET}")
        lines.append(f"  Format: {p['format']}")
        if p["name"]:
            lines.append(f"  Name: {p['name']}  Version: {p['version'] or '?'}")
        if p["python_requires"]:
            lines.append(f"  Python: {p['python_requires']}")
        if p["build_backend"] != "N/A":
            lines.append(f"  Build: {p['build_backend']}")
        if p["entry_points"]:
            lines.append(f"  Entry points: {', '.join(p['entry_points'])}")

    # ── Git ──
    if show_all or "git" in sections:
        g = data["git"]
        if g.get("initialized"):
            lines.append(f"\n  {BOLD}🔀 Git{RESET}")
            if "last_commit" in g:
                lc = g["last_commit"]
                lines.append(f"  Last: {lc['hash']} {lc['date'][:10]} {DIM}{lc['message']}{RESET}")
            if "total_commits" in g:
                lines.append(f"  {g['total_commits']} commits  {g.get('contributors', '?')} contributors")
            if "first_commit_date" in g:
                lines.append(f"  Age: since {g['first_commit_date'][:10]}")
            if "branch" in g:
                lines.append(f"  Branch: {g['branch']}")

    lines.append("")
    return "\n".join(lines)


def format_json_output(data: dict) -> str:
    return json.dumps(data, indent=2, default=str)


# ── CLI ───────────────────────────────────────────────────────────────────────

def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="pyxray",
        description="Python Project X-Ray — understand any project at a glance.",
    )
    p.add_argument("path", nargs="?", default=".",
                   help="Project directory (default: .)")
    p.add_argument("--json", dest="json_output", action="store_true",
                   help="JSON output")
    p.add_argument("--section", "-s", action="append", default=None,
                   choices=["structure", "code", "deps", "frameworks", "tests", "ci", "packaging", "git"],
                   help="Show only specific sections (repeatable)")
    p.add_argument("--version", action="version", version=f"pyxray {__version__}")
    return p


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if not os.path.isdir(args.path):
        print(f"Error: '{args.path}' is not a directory", file=sys.stderr)
        return 2

    data = analyze_project(args.path)

    if args.json_output:
        print(format_json_output(data))
    else:
        sections = set(args.section) if args.section else None
        print(format_text(data, sections))

    return 0


if __name__ == "__main__":
    sys.exit(main())

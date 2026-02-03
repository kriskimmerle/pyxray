# pyxray

**Python Project X-Ray — understand any project at a glance.**

One command gives you a complete picture of any Python project: structure, code metrics, dependencies, frameworks, tests, CI, packaging, and git history. Like a chest X-ray for codebases.

## Why?

You clone a repo. Now what? You need to understand:
- What language/framework is this?
- How big is it? How complex?
- Does it have tests? CI? Proper packaging?
- Who's working on it? How active is it?

Today that requires running 5-10 different commands (`cloc`, `tree`, reading configs, `git log`, etc.). pyxray gives you everything in one shot.

## Installation

```bash
curl -O https://raw.githubusercontent.com/kriskimmerle/pyxray/main/pyxray.py
chmod +x pyxray.py
```

No pip install. No dependencies. Just Python 3.9+.

## Usage

```bash
# Full project overview
pyxray .

# JSON output (for automation/AI agents)
pyxray . --json

# Show specific sections only
pyxray . --section code --section deps

# Analyze another project
pyxray /path/to/project
```

## What It Shows

### 📁 Structure
- Total files, directories, lines
- Language breakdown with visual bars (40+ languages recognized)

### 🐍 Python Code
- Code/blank/comment/docstring line counts
- Functions, classes, methods count
- Top 5 largest modules with per-file metrics

### 📦 Dependencies
- Dependency count and source (pyproject.toml, requirements.txt)
- Listed dependencies (first 10)

### 🔧 Frameworks & Libraries
- Auto-detects 20+ frameworks: Flask, Django, FastAPI, Click, pytest, SQLAlchemy, Pydantic, numpy, pandas, torch, and more

### 🧪 Tests
- Test framework detection (pytest/unittest)
- Test files, functions, classes count
- Test-to-source ratio

### ⚙️ CI/CD & Automation
- Detects: GitHub Actions, GitLab CI, Jenkins, CircleCI, Travis, Azure Pipelines, Make, Tox, Nox, and more

### 📋 Packaging
- Format detection: setuptools, Poetry, Flit, Hatch, legacy setup.py
- Build backend, name, version, Python version requirement
- Entry points

### 🔀 Git
- Last commit (hash, date, author, message)
- Total commits, contributor count
- Top contributors
- Project age, current branch

## Example Output

```
══════════════════════════════════════════════════════════
  pyxray  my-project
  /home/user/my-project
══════════════════════════════════════════════════════════

  📁 Structure
  42 files  8 directories  3,847 total lines

  Language          Files    Lines
  Python              28    3,201  ███████████████
  Markdown             3      312  █░░░░░░░░░░░░░░
  YAML                 4       89  ░░░░░░░░░░░░░░░

  🐍 Python Code
  28 files  2,401 code  512 blank  288 comment
  87 functions  12 classes  45 methods

  📦 Dependencies
  8 dependencies  (from pyproject.toml)
    fastapi>=0.100
    uvicorn>=0.23
    pydantic>=2.0
    ...

  🔧 Frameworks & Libraries
  FastAPI, Pydantic, asyncio, pytest, uvicorn

  🧪 Tests
  pytest  6 test files  24 test functions
  Test ratio: 27%

  ⚙️  CI/CD & Automation
  GitHub Actions, Make

  📋 Packaging
  Format: setuptools (pyproject.toml)
  Name: my-project  Version: 1.2.0
  Python: >=3.11

  🔀 Git
  Last: a1b2c3d4 2026-01-15 feat: add user auth
  142 commits  3 contributors
  Age: since 2025-06-01
```

## Sections

Use `--section` to show only what you need:

```bash
pyxray . -s code          # Just code metrics
pyxray . -s deps -s tests # Dependencies and tests
pyxray . -s git           # Just git info
```

Available sections: `structure`, `code`, `deps`, `frameworks`, `tests`, `ci`, `packaging`, `git`

## License

MIT

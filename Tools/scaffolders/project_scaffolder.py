#!/usr/bin/env python3
"""
Project Scaffolder

Creates a new project structure in the Projects/ directory.

Usage:
    python project_scaffolder.py --name <project-name> [--type python]

Example:
    python project_scaffolder.py --name dynakernel --type python
"""

import argparse
from datetime import datetime
from pathlib import Path


def create_python_project(base_path: Path, name: str):
    """Create a Python project structure."""

    project = base_path / name
    package = name.replace('-', '_')

    # Create directories
    dirs = [
        project / "docs" / "decisions",
        project / "src" / package,
        project / "tests" / "unit",
        project / "tests" / "integration",
    ]

    for d in dirs:
        d.mkdir(parents=True, exist_ok=True)

    # Create files
    files = {
        project / "README.md": f"""# {name}

## Overview

{{Project description}}

## Installation

```bash
pip install -e .
```

## Usage

```python
from {package} import ...
```

## Development

```bash
# Install dev dependencies
pip install -e ".[dev]"

# Run tests
pytest
```

## License

{{License}}
""",

        project / "docs" / "vision.md": f"""# Vision: {name}

## What We're Building

{{Description}}

## Why

{{Motivation}}

## Principles

1. {{Principle 1}}
2. {{Principle 2}}
3. {{Principle 3}}

## Success Criteria

- [ ] {{Criteria 1}}
- [ ] {{Criteria 2}}
- [ ] {{Criteria 3}}

## Non-Goals

- {{What we're NOT building}}

---

*Created: {datetime.now().strftime('%Y-%m-%d')}*
""",

        project / "docs" / "architecture.md": f"""# Architecture: {name}

## Overview

```
┌─────────────────────────────────────────────────────────────┐
│                     {name.upper()}                          │
├─────────────────────────────────────────────────────────────┤
│                                                             │
│  {{Architecture diagram}}                                   │
│                                                             │
└─────────────────────────────────────────────────────────────┘
```

## Layers

### Layer 1: {{Name}}

{{Description}}

### Layer 2: {{Name}}

{{Description}}

## Components

| Component | Purpose | Location |
|-----------|---------|----------|
| {{name}} | {{purpose}} | `src/{package}/{{path}}` |

## Data Flow

```
Input → {{Step 1}} → {{Step 2}} → {{Step 3}} → Output
```

## Key Decisions

See `decisions/` for Architecture Decision Records (ADRs).

---

*Last Updated: {datetime.now().strftime('%Y-%m-%d')}*
""",

        project / "docs" / "decisions" / "000-template.md": """# ADR-000: Template

## Status

Proposed | Accepted | Deprecated | Superseded

## Context

{What is the issue we're facing?}

## Decision

{What is the change we're proposing?}

## Consequences

### Positive

- {Benefit 1}

### Negative

- {Drawback 1}

### Neutral

- {Side effect 1}

## Alternatives Considered

### Alternative 1

{Description and why it was rejected}

---

*Date: YYYY-MM-DD*
*Deciders: {names}*
""",

        project / "src" / package / "__init__.py": f'''"""
{name}

{{Package description}}
"""

__version__ = "0.1.0"
''',

        project / "tests" / "__init__.py": "",

        project / "tests" / "unit" / "__init__.py": "",

        project / "tests" / "integration" / "__init__.py": "",

        project / "tests" / "unit" / f"test_{package}.py": f'''"""Unit tests for {name}."""

import pytest
from {package} import __version__


def test_version():
    """Test version is set."""
    assert __version__ == "0.1.0"
''',

        project / "pyproject.toml": f'''[build-system]
requires = ["setuptools>=61.0", "wheel"]
build-backend = "setuptools.build_meta"

[project]
name = "{name}"
version = "0.1.0"
description = "{{Description}}"
readme = "README.md"
requires-python = ">=3.10"
license = {{text = "MIT"}}
authors = [
    {{name = "{{Author}}", email = "{{email}}"}}
]
dependencies = []

[project.optional-dependencies]
dev = [
    "pytest>=7.0",
    "pytest-asyncio>=0.21",
    "pytest-cov>=4.0",
]

[tool.pytest.ini_options]
asyncio_mode = "auto"
testpaths = ["tests"]

[tool.setuptools.packages.find]
where = ["src"]
''',

        project / ".gitignore": """# Python
__pycache__/
*.py[cod]
*$py.class
*.so
.Python
build/
develop-eggs/
dist/
downloads/
eggs/
.eggs/
lib/
lib64/
parts/
sdist/
var/
wheels/
*.egg-info/
.installed.cfg
*.egg

# Virtual environments
venv/
.venv/
ENV/

# IDE
.idea/
.vscode/
*.swp
*.swo

# Testing
.pytest_cache/
.coverage
htmlcov/

# Misc
.DS_Store
*.log
""",
    }

    for path, content in files.items():
        path.write_text(content)

    return project


def main():
    parser = argparse.ArgumentParser(description="Scaffold a new project")
    parser.add_argument("--name", "-n", required=True, help="Project name")
    parser.add_argument("--type", "-t", default="python",
                       choices=["python"], help="Project type")
    parser.add_argument("--output", "-o", default=None,
                       help="Output directory (default: ../Projects/)")

    args = parser.parse_args()

    # Determine output path
    if args.output:
        base_path = Path(args.output).resolve()
    else:
        # Default to Projects/ relative to Tools/
        base_path = Path(__file__).parent.parent.parent / "Projects"

    base_path.mkdir(parents=True, exist_ok=True)

    print(f"Creating {args.type} project: {args.name}")

    if args.type == "python":
        project_path = create_python_project(base_path, args.name)

    print(f"Project created at: {project_path}")
    print("\nNext steps:")
    print(f"  1. cd {project_path}")
    print(f"  2. Edit docs/vision.md")
    print(f"  3. Edit docs/architecture.md")
    print(f"  4. Start building!")


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""
Dependency Analyzer

Analyzes Python imports and dependencies in a project.

Usage:
    python dependency_analyzer.py <project_path> [--output <file>]

Example:
    python dependency_analyzer.py ../Ship_Yard/_intake/semantic-kernel/python
"""

import argparse
import ast
import os
from collections import defaultdict
from pathlib import Path
from typing import Set, Dict, List


def extract_imports(file_path: Path) -> Dict[str, Set[str]]:
    """Extract imports from a Python file."""

    imports = {
        "standard": set(),
        "third_party": set(),
        "local": set(),
    }

    try:
        content = file_path.read_text(encoding='utf-8', errors='ignore')
        tree = ast.parse(content)
    except (SyntaxError, UnicodeDecodeError):
        return imports

    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                module = alias.name.split('.')[0]
                imports["third_party"].add(module)

        elif isinstance(node, ast.ImportFrom):
            if node.module:
                module = node.module.split('.')[0]
                if node.level > 0:
                    imports["local"].add(f".{node.module}" if node.module else ".")
                else:
                    imports["third_party"].add(module)

    return imports


def categorize_import(module: str, project_packages: Set[str]) -> str:
    """Categorize an import as standard, third_party, or local."""

    import sys
    stdlib_modules = set(sys.stdlib_module_names) if hasattr(sys, 'stdlib_module_names') else {
        'abc', 'argparse', 'ast', 'asyncio', 'collections', 'contextlib',
        'copy', 'dataclasses', 'datetime', 'enum', 'functools', 'hashlib',
        'io', 'itertools', 'json', 'logging', 'math', 'os', 'pathlib',
        'pickle', 're', 'shutil', 'socket', 'sqlite3', 'string', 'struct',
        'subprocess', 'sys', 'tempfile', 'threading', 'time', 'typing',
        'unittest', 'urllib', 'uuid', 'warnings', 'weakref', 'xml', 'zipfile'
    }

    if module in stdlib_modules:
        return "standard"
    elif module in project_packages:
        return "local"
    else:
        return "third_party"


def analyze_dependencies(project_path: str) -> dict:
    """Analyze dependencies in a Python project."""

    project = Path(project_path)
    if not project.exists():
        raise FileNotFoundError(f"Project path not found: {project_path}")

    stats = {
        "total_files": 0,
        "imports_by_file": {},
        "all_imports": {
            "standard": set(),
            "third_party": set(),
            "local": set(),
        },
        "import_graph": defaultdict(set),  # module -> modules it imports
        "imported_by": defaultdict(set),   # module -> modules that import it
        "most_imported": [],
        "most_importing": [],
    }

    # Find all Python packages in project
    project_packages = set()
    for path in project.rglob("__init__.py"):
        package = path.parent.name
        project_packages.add(package)

    # Analyze each Python file
    python_files = list(project.rglob("*.py"))

    for file_path in python_files:
        if any(skip in str(file_path) for skip in [
            '__pycache__', 'venv', '.venv', 'node_modules', '.git'
        ]):
            continue

        stats["total_files"] += 1
        rel_path = str(file_path.relative_to(project))

        imports = extract_imports(file_path)

        # Recategorize imports
        categorized = {"standard": set(), "third_party": set(), "local": set()}
        for imp in imports["third_party"]:
            category = categorize_import(imp, project_packages)
            categorized[category].add(imp)
        categorized["local"].update(imports["local"])

        stats["imports_by_file"][rel_path] = {
            k: list(v) for k, v in categorized.items()
        }

        # Aggregate
        for category in ["standard", "third_party", "local"]:
            stats["all_imports"][category].update(categorized[category])

        # Build import graph
        module_name = rel_path.replace('/', '.').replace('.py', '')
        for imp in categorized["third_party"] | categorized["local"]:
            stats["import_graph"][module_name].add(imp)
            stats["imported_by"][imp].add(module_name)

    # Find most imported/importing
    stats["most_imported"] = sorted(
        [(mod, len(importers)) for mod, importers in stats["imported_by"].items()],
        key=lambda x: x[1],
        reverse=True
    )[:20]

    stats["most_importing"] = sorted(
        [(mod, len(imports)) for mod, imports in stats["import_graph"].items()],
        key=lambda x: x[1],
        reverse=True
    )[:20]

    # Convert sets to lists for JSON serialization
    stats["all_imports"] = {k: sorted(v) for k, v in stats["all_imports"].items()}
    stats["import_graph"] = {k: sorted(v) for k, v in stats["import_graph"].items()}
    stats["imported_by"] = {k: sorted(v) for k, v in stats["imported_by"].items()}

    return stats


def generate_report(stats: dict, project_name: str) -> str:
    """Generate a markdown report from stats."""

    lines = [
        f"# Dependency Analysis: {project_name}",
        "",
        "## Summary",
        "",
        f"| Metric | Value |",
        f"|--------|-------|",
        f"| Python Files Analyzed | {stats['total_files']:,} |",
        f"| Standard Library Imports | {len(stats['all_imports']['standard'])} |",
        f"| Third-Party Imports | {len(stats['all_imports']['third_party'])} |",
        f"| Local Imports | {len(stats['all_imports']['local'])} |",
        "",
        "## Third-Party Dependencies",
        "",
    ]

    for imp in sorted(stats["all_imports"]["third_party"]):
        lines.append(f"- `{imp}`")

    lines.extend([
        "",
        "## Most Imported Modules",
        "",
        "| Module | Imported By (count) |",
        "|--------|---------------------|",
    ])

    for mod, count in stats["most_imported"][:15]:
        lines.append(f"| `{mod}` | {count} |")

    lines.extend([
        "",
        "## Files with Most Imports",
        "",
        "| File | Import Count |",
        "|------|--------------|",
    ])

    for mod, count in stats["most_importing"][:15]:
        lines.append(f"| `{mod}` | {count} |")

    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description="Analyze Python dependencies")
    parser.add_argument("project_path", help="Path to Python project")
    parser.add_argument("--output", "-o", help="Output file (default: stdout)")
    parser.add_argument("--json", action="store_true", help="Output as JSON")

    args = parser.parse_args()

    project_path = Path(args.project_path).resolve()
    project_name = project_path.name

    print(f"Analyzing: {project_path}")
    stats = analyze_dependencies(str(project_path))

    if args.json:
        import json
        output = json.dumps(stats, indent=2, default=list)
    else:
        output = generate_report(stats, project_name)

    if args.output:
        Path(args.output).write_text(output)
        print(f"Report written to: {args.output}")
    else:
        print(output)


if __name__ == "__main__":
    main()

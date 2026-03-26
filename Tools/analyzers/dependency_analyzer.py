#!/usr/bin/env python3
"""
Dependency Analyzer - Multi-language dependency detection.

Maps both internal and external dependencies for a project.
Answers: "What does this project depend on?" and "What depends on what internally?"

Supports: Python, JavaScript/TypeScript, Rust, Go, C#, Java

For internal import graphs and boundary detection, see boundary_detector.py.
This tool focuses on:
  - External/third-party dependency enumeration
  - Internal import graph (per-file)
  - Most imported/importing modules
  - Dependency counts by category (stdlib, third-party, local)

Output: JSON (default) or markdown (--markdown)

Usage:
    python dependency_analyzer.py <project_path>
    python dependency_analyzer.py <project_path> --output deps.json
    python dependency_analyzer.py <project_path> --markdown
"""

import argparse
import ast
import json
import os
import re
import sys
from collections import defaultdict
from pathlib import Path
from typing import Set, Dict, Optional


SKIP_DIRS = {
    '.git', 'node_modules', '__pycache__', 'venv', '.venv',
    'dist', 'build', 'target', '.next', 'vendor', '.tox',
    'coverage', '.eggs', '.cache',
}

# Python stdlib (fallback for older Python)
_STDLIB_FALLBACK = {
    'abc', 'argparse', 'ast', 'asyncio', 'base64', 'bisect',
    'collections', 'concurrent', 'configparser', 'contextlib',
    'copy', 'csv', 'ctypes', 'dataclasses', 'datetime', 'decimal',
    'difflib', 'email', 'enum', 'fileinput', 'fnmatch', 'fractions',
    'functools', 'glob', 'gzip', 'hashlib', 'heapq', 'hmac', 'html',
    'http', 'importlib', 'inspect', 'io', 'ipaddress', 'itertools',
    'json', 'keyword', 'linecache', 'locale', 'logging', 'lzma',
    'math', 'mimetypes', 'multiprocessing', 'numbers', 'operator',
    'os', 'pathlib', 'pickle', 'platform', 'pprint', 'profile',
    'queue', 'random', 're', 'readline', 'secrets', 'select',
    'shelve', 'shlex', 'shutil', 'signal', 'site', 'smtplib',
    'socket', 'sqlite3', 'ssl', 'stat', 'statistics', 'string',
    'struct', 'subprocess', 'sys', 'syslog', 'tempfile', 'textwrap',
    'threading', 'time', 'timeit', 'token', 'tokenize', 'tomllib',
    'trace', 'traceback', 'tracemalloc', 'typing', 'types',
    'unicodedata', 'unittest', 'urllib', 'uuid', 'venv', 'warnings',
    'weakref', 'webbrowser', 'xml', 'xmlrpc', 'zipfile', 'zipimport',
    'zlib', '_thread',
}


def get_stdlib_modules() -> set:
    """Get Python stdlib module names."""
    if hasattr(sys, 'stdlib_module_names'):
        return set(sys.stdlib_module_names)
    return _STDLIB_FALLBACK


def analyze_python_deps(project: Path) -> dict:
    """Analyze Python project dependencies."""
    stdlib = get_stdlib_modules()
    project_packages = set()
    for path in project.rglob("__init__.py"):
        if not any(skip in str(path) for skip in SKIP_DIRS):
            project_packages.add(path.parent.name)

    all_third_party = set()
    all_stdlib = set()
    all_local = set()
    file_imports = {}
    import_graph = defaultdict(set)
    imported_by = defaultdict(set)

    for filepath in project.rglob("*.py"):
        if any(skip in str(filepath) for skip in SKIP_DIRS):
            continue

        try:
            content = filepath.read_text(encoding='utf-8', errors='ignore')
            tree = ast.parse(content)
        except (SyntaxError, UnicodeDecodeError):
            continue

        rel_path = str(filepath.relative_to(project))
        file_third = set()
        file_local = set()
        file_stdlib = set()

        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    mod = alias.name.split('.')[0]
                    if mod in stdlib:
                        file_stdlib.add(mod)
                    elif mod in project_packages:
                        file_local.add(mod)
                    else:
                        file_third.add(mod)

            elif isinstance(node, ast.ImportFrom):
                if node.level > 0:
                    if node.module:
                        file_local.add(f".{node.module}")
                elif node.module:
                    mod = node.module.split('.')[0]
                    if mod in stdlib:
                        file_stdlib.add(mod)
                    elif mod in project_packages:
                        file_local.add(mod)
                    else:
                        file_third.add(mod)

        all_third_party.update(file_third)
        all_stdlib.update(file_stdlib)
        all_local.update(file_local)

        if file_third or file_local:
            file_imports[rel_path] = {
                "third_party": sorted(file_third),
                "local": sorted(file_local),
            }

        module_name = rel_path.replace('/', '.').replace('.py', '')
        for imp in file_third | file_local:
            import_graph[module_name].add(imp)
            imported_by[imp].add(module_name)

    return {
        "language": "python",
        "files_analyzed": len(file_imports),
        "third_party": sorted(all_third_party),
        "stdlib": sorted(all_stdlib),
        "local": sorted(all_local),
        "file_imports": file_imports,
        "most_imported": sorted(
            [(mod, len(deps)) for mod, deps in imported_by.items()],
            key=lambda x: x[1], reverse=True
        )[:20],
        "most_importing": sorted(
            [(mod, len(deps)) for mod, deps in import_graph.items()],
            key=lambda x: x[1], reverse=True
        )[:20],
    }


def analyze_node_deps(project: Path) -> dict:
    """Analyze Node.js/TypeScript project dependencies."""
    declared_deps = {}
    declared_dev_deps = {}

    # Read package.json
    pkg_json = project / "package.json"
    if pkg_json.exists():
        try:
            data = json.loads(pkg_json.read_text())
            declared_deps = data.get("dependencies", {})
            declared_dev_deps = data.get("devDependencies", {})
        except Exception:
            pass

    # Scan actual imports
    used_packages = set()
    file_imports = {}

    for ext in ['.js', '.jsx', '.mjs', '.ts', '.tsx']:
        for filepath in project.rglob(f"*{ext}"):
            if any(skip in str(filepath) for skip in SKIP_DIRS):
                continue

            try:
                content = filepath.read_text(encoding='utf-8', errors='ignore')
            except Exception:
                continue

            rel_path = str(filepath.relative_to(project))
            external = set()
            local = set()

            # import/export from and require()
            patterns = [
                r"(?:import|export)\s+.*?from\s+['\"]([^'\"]+)['\"]",
                r"require\s*\(\s*['\"]([^'\"]+)['\"]\s*\)",
            ]

            for pattern in patterns:
                for match in re.finditer(pattern, content):
                    dep = match.group(1)
                    if dep.startswith('.') or dep.startswith('/'):
                        local.add(dep)
                    else:
                        # Extract package name (handle scoped packages)
                        if dep.startswith('@'):
                            parts = dep.split('/')
                            pkg = '/'.join(parts[:2]) if len(parts) >= 2 else dep
                        else:
                            pkg = dep.split('/')[0]
                        external.add(pkg)
                        used_packages.add(pkg)

            if external or local:
                file_imports[rel_path] = {
                    "external": sorted(external),
                    "local_count": len(local),
                }

    # Find unused declared deps
    all_declared = set(declared_deps.keys()) | set(declared_dev_deps.keys())
    unused = sorted(all_declared - used_packages)
    undeclared = sorted(used_packages - all_declared)

    return {
        "language": "javascript/typescript",
        "files_analyzed": len(file_imports),
        "declared_deps": declared_deps,
        "declared_dev_deps": declared_dev_deps,
        "used_packages": sorted(used_packages),
        "unused_declared": unused,
        "undeclared_used": undeclared,
        "file_imports": file_imports,
    }


def analyze_rust_deps(project: Path) -> dict:
    """Analyze Rust project dependencies from Cargo.toml."""
    deps = {}
    dev_deps = {}
    build_deps = {}

    cargo = project / "Cargo.toml"
    if cargo.exists():
        try:
            content = cargo.read_text()

            # Parse [dependencies], [dev-dependencies], [build-dependencies]
            current_section = None
            for line in content.split('\n'):
                line = line.strip()
                m = re.match(r'^\[([^\]]+)\]', line)
                if m:
                    current_section = m.group(1)
                    continue

                if '=' in line and current_section:
                    parts = line.split('=', 1)
                    name = parts[0].strip()
                    val = parts[1].strip().strip('"\'')

                    if current_section == "dependencies":
                        deps[name] = val
                    elif current_section == "dev-dependencies":
                        dev_deps[name] = val
                    elif current_section == "build-dependencies":
                        build_deps[name] = val
        except Exception:
            pass

    # Scan for use statements
    used_crates = set()
    for filepath in project.rglob("*.rs"):
        if any(skip in str(filepath) for skip in SKIP_DIRS):
            continue
        try:
            content = filepath.read_text(encoding='utf-8', errors='ignore')
            for m in re.finditer(r'(?:use|extern crate)\s+(\w+)', content):
                crate = m.group(1)
                if crate not in ('crate', 'self', 'super', 'std', 'core', 'alloc'):
                    used_crates.add(crate)
        except Exception:
            pass

    return {
        "language": "rust",
        "dependencies": deps,
        "dev_dependencies": dev_deps,
        "build_dependencies": build_deps,
        "used_crates": sorted(used_crates),
    }


def analyze_go_deps(project: Path) -> dict:
    """Analyze Go project dependencies from go.mod."""
    module_name = ""
    go_version = ""
    requires = {}

    go_mod = project / "go.mod"
    if go_mod.exists():
        try:
            content = go_mod.read_text()
            m = re.search(r'^module\s+(\S+)', content, re.MULTILINE)
            if m:
                module_name = m.group(1)
            m = re.search(r'^go\s+(\S+)', content, re.MULTILINE)
            if m:
                go_version = m.group(1)

            in_require = False
            for line in content.split('\n'):
                line = line.strip()
                if line.startswith('require ('):
                    in_require = True
                    continue
                if in_require and line == ')':
                    in_require = False
                    continue
                if in_require:
                    parts = line.split()
                    if len(parts) >= 2:
                        requires[parts[0]] = parts[1]
                elif line.startswith('require '):
                    parts = line.split()
                    if len(parts) >= 3:
                        requires[parts[1]] = parts[2]
        except Exception:
            pass

    return {
        "language": "go",
        "module": module_name,
        "go_version": go_version,
        "requires": requires,
    }


def analyze_dependencies(project_path: str) -> dict:
    """Auto-detect language and analyze dependencies."""
    project = Path(project_path).resolve()

    results = {
        "project": project.name,
        "root": str(project),
        "analyses": [],
    }

    # Detect and run appropriate analyzers
    if list(project.rglob("*.py"))[:1]:
        results["analyses"].append(analyze_python_deps(project))

    if (project / "package.json").exists():
        results["analyses"].append(analyze_node_deps(project))

    if (project / "Cargo.toml").exists():
        results["analyses"].append(analyze_rust_deps(project))

    if (project / "go.mod").exists():
        results["analyses"].append(analyze_go_deps(project))

    # Summary
    all_third_party = set()
    for analysis in results["analyses"]:
        all_third_party.update(analysis.get("third_party", []))
        all_third_party.update(analysis.get("used_packages", []))
        all_third_party.update(analysis.get("dependencies", {}).keys())
        all_third_party.update(analysis.get("requires", {}).keys())

    results["summary"] = {
        "languages": [a["language"] for a in results["analyses"]],
        "total_external_deps": len(all_third_party),
    }

    return results


def generate_report(stats: dict) -> str:
    """Generate a markdown report."""
    lines = [
        f"# Dependency Analysis: {stats['project']}",
        "",
        f"**Languages:** {', '.join(stats['summary']['languages'])}",
        f"**Total External Dependencies:** {stats['summary']['total_external_deps']}",
        "",
    ]

    for analysis in stats["analyses"]:
        lang = analysis["language"]
        lines.extend([f"## {lang.title()}", ""])

        if "third_party" in analysis:
            lines.extend([
                "### Third-Party Dependencies", "",
                f"**Count:** {len(analysis['third_party'])}", "",
            ])
            for dep in analysis["third_party"]:
                lines.append(f"- `{dep}`")
            lines.append("")

        if "declared_deps" in analysis:
            lines.extend(["### Declared Dependencies", "",
                          "| Package | Version |", "|---------|---------|"])
            for pkg, ver in sorted(analysis["declared_deps"].items()):
                lines.append(f"| `{pkg}` | {ver} |")
            lines.append("")

            if analysis.get("unused_declared"):
                lines.extend(["### Unused Declared Deps", ""])
                for dep in analysis["unused_declared"]:
                    lines.append(f"- `{dep}`")
                lines.append("")

            if analysis.get("undeclared_used"):
                lines.extend(["### Used But Not Declared", ""])
                for dep in analysis["undeclared_used"]:
                    lines.append(f"- `{dep}`")
                lines.append("")

        if "dependencies" in analysis and lang == "rust":
            lines.extend(["### Cargo Dependencies", "",
                          "| Crate | Version |", "|-------|---------|"])
            for crate, ver in sorted(analysis["dependencies"].items()):
                lines.append(f"| `{crate}` | {ver} |")
            lines.append("")

        if "requires" in analysis:
            lines.extend(["### Go Module Requirements", "",
                          "| Module | Version |", "|--------|---------|"])
            for mod, ver in sorted(analysis["requires"].items()):
                lines.append(f"| `{mod}` | {ver} |")
            lines.append("")

        if "most_imported" in analysis:
            lines.extend(["### Most Imported", "",
                          "| Module | Count |", "|--------|-------|"])
            for mod, count in analysis["most_imported"][:15]:
                lines.append(f"| `{mod}` | {count} |")
            lines.append("")

    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(
        description="Analyze project dependencies (multi-language)"
    )
    parser.add_argument("project_path", help="Path to project")
    parser.add_argument("--output", "-o", help="Output file (default: stdout)")
    parser.add_argument("--json", action="store_true", help="Output as JSON")
    parser.add_argument("--markdown", "-m", action="store_true",
                       help="Output as markdown (default if not --json)")

    args = parser.parse_args()

    project_path = Path(args.project_path).resolve()
    print(f"Analyzing dependencies: {project_path}", flush=True)

    stats = analyze_dependencies(str(project_path))

    if args.json:
        output = json.dumps(stats, indent=2, default=list)
    else:
        output = generate_report(stats)

    if args.output:
        Path(args.output).write_text(output)
        print(f"Report written to: {args.output}")
    else:
        print(output)


if __name__ == "__main__":
    main()

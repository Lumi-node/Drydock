#!/usr/bin/env python3
"""
Code Map Generator - The most important AI agent accelerator.

Scans a codebase and produces a structured index of everything an AI agent
needs to understand the project without reading every file:
  - File roles (config, source, test, docs, build)
  - Classes with methods and inheritance
  - Functions with signatures
  - Exports and entry points
  - Key constants and type definitions

Supports: Python, JavaScript/TypeScript, Rust, Go, C#, Java

Output: JSON (default) or markdown (--markdown)

Usage:
    python codemap.py <project_path>
    python codemap.py <project_path> --output codemap.json
    python codemap.py <project_path> --markdown --output codemap.md
    python codemap.py <project_path> --depth 3 --max-files 500
"""

import argparse
import ast
import json
import os
import re
from collections import defaultdict
from pathlib import Path
from typing import Optional


# File role classification
ROLE_PATTERNS = {
    "config": [
        r"\.env", r"\.config\.", r"config\.", r"settings\.",
        r"pyproject\.toml", r"setup\.py", r"setup\.cfg",
        r"package\.json", r"tsconfig", r"\.eslint", r"\.prettier",
        r"Cargo\.toml", r"go\.mod", r"\.csproj", r"\.sln",
        r"Makefile", r"Dockerfile", r"docker-compose",
        r"\.yaml$", r"\.yml$", r"\.toml$", r"\.ini$",
    ],
    "test": [
        r"test_", r"_test\.", r"\.test\.", r"\.spec\.",
        r"tests/", r"__tests__/", r"test/",
    ],
    "docs": [
        r"\.md$", r"\.rst$", r"\.txt$", r"docs/", r"documentation/",
        r"README", r"CHANGELOG", r"LICENSE", r"CONTRIBUTING",
    ],
    "build": [
        r"build/", r"dist/", r"scripts/", r"ci/", r"\.github/",
        r"Makefile", r"Justfile", r"Taskfile",
    ],
    "generated": [
        r"\.min\.", r"\.bundle\.", r"\.lock$", r"lock\.",
        r"__pycache__", r"\.pyc$", r"node_modules/",
    ],
}

SKIP_DIRS = {
    '.git', '.hg', '.svn', 'node_modules', '__pycache__',
    'venv', '.venv', 'env', '.env', '.tox', '.nox',
    'dist', 'build', '.next', '.nuxt', 'target',
    '.idea', '.vscode', '.eggs', '*.egg-info',
    'vendor', 'third_party', '.cache', 'coverage',
}

SKIP_FILES = {
    '.DS_Store', 'Thumbs.db', '.gitignore', '.gitattributes',
}

# Language detection by extension
LANG_MAP = {
    '.py': 'python',
    '.js': 'javascript', '.jsx': 'javascript', '.mjs': 'javascript',
    '.ts': 'typescript', '.tsx': 'typescript',
    '.rs': 'rust',
    '.go': 'go',
    '.cs': 'csharp',
    '.java': 'java',
    '.rb': 'ruby',
    '.php': 'php',
    '.swift': 'swift',
    '.kt': 'kotlin', '.kts': 'kotlin',
    '.c': 'c', '.h': 'c',
    '.cpp': 'cpp', '.hpp': 'cpp', '.cc': 'cpp',
}


def classify_role(filepath: str) -> str:
    """Classify a file's role based on its path and name."""
    for role, patterns in ROLE_PATTERNS.items():
        for pattern in patterns:
            if re.search(pattern, filepath, re.IGNORECASE):
                return role
    return "source"


def parse_python(filepath: Path, content: str) -> dict:
    """Extract structure from a Python file."""
    result = {"classes": [], "functions": [], "constants": [], "imports": []}

    try:
        tree = ast.parse(content)
    except SyntaxError:
        return result

    for node in ast.iter_child_nodes(tree):
        if isinstance(node, ast.ClassDef):
            methods = []
            for item in node.body:
                if isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    args = []
                    for arg in item.args.args:
                        if arg.arg != 'self' and arg.arg != 'cls':
                            annotation = ""
                            if arg.annotation:
                                annotation = ast.unparse(arg.annotation)
                            args.append({"name": arg.arg, "type": annotation})

                    ret = ""
                    if item.returns:
                        ret = ast.unparse(item.returns)

                    methods.append({
                        "name": item.name,
                        "args": args,
                        "returns": ret,
                        "is_async": isinstance(item, ast.AsyncFunctionDef),
                        "line": item.lineno,
                    })

            bases = [ast.unparse(b) for b in node.bases]
            decorators = [ast.unparse(d) for d in node.decorator_list]

            result["classes"].append({
                "name": node.name,
                "bases": bases,
                "decorators": decorators,
                "methods": methods,
                "line": node.lineno,
            })

        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            args = []
            for arg in node.args.args:
                annotation = ""
                if arg.annotation:
                    annotation = ast.unparse(arg.annotation)
                args.append({"name": arg.arg, "type": annotation})

            ret = ""
            if node.returns:
                ret = ast.unparse(node.returns)

            decorators = [ast.unparse(d) for d in node.decorator_list]

            result["functions"].append({
                "name": node.name,
                "args": args,
                "returns": ret,
                "decorators": decorators,
                "is_async": isinstance(node, ast.AsyncFunctionDef),
                "line": node.lineno,
            })

        elif isinstance(node, ast.Assign):
            for target in node.targets:
                if isinstance(target, ast.Name) and target.id.isupper():
                    try:
                        val = ast.unparse(node.value)
                        if len(val) < 100:
                            result["constants"].append({
                                "name": target.id,
                                "value": val,
                                "line": node.lineno,
                            })
                    except Exception:
                        pass

        elif isinstance(node, (ast.Import, ast.ImportFrom)):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    result["imports"].append(alias.name)
            elif node.module:
                result["imports"].append(node.module)

    return result


def parse_js_ts(filepath: Path, content: str) -> dict:
    """Extract structure from JavaScript/TypeScript using regex."""
    result = {"classes": [], "functions": [], "constants": [], "exports": []}

    lines = content.split('\n')

    # Classes
    for i, line in enumerate(lines, 1):
        m = re.match(
            r'^(?:export\s+)?(?:default\s+)?(?:abstract\s+)?class\s+(\w+)'
            r'(?:\s+extends\s+([\w.]+))?'
            r'(?:\s+implements\s+([\w.,\s]+))?',
            line
        )
        if m:
            cls = {
                "name": m.group(1),
                "bases": [m.group(2)] if m.group(2) else [],
                "line": i,
                "methods": [],
            }
            # Scan for methods in the next ~200 lines
            brace_depth = 0
            started = False
            for j in range(i - 1, min(i + 300, len(lines))):
                mline = lines[j]
                brace_depth += mline.count('{') - mline.count('}')
                if '{' in mline and not started:
                    started = True
                if started and brace_depth <= 0:
                    break

                mm = re.match(
                    r'\s+(?:public|private|protected|static|async|readonly|\s)*'
                    r'(\w+)\s*\(([^)]*)\)',
                    mline
                )
                if mm and mm.group(1) not in ('if', 'for', 'while', 'switch', 'catch', 'constructor'):
                    cls["methods"].append({
                        "name": mm.group(1),
                        "args_raw": mm.group(2).strip()[:80],
                        "line": j + 1,
                    })
                # Also catch constructor
                mc = re.match(r'\s+constructor\s*\(([^)]*)\)', mline)
                if mc:
                    cls["methods"].append({
                        "name": "constructor",
                        "args_raw": mc.group(1).strip()[:80],
                        "line": j + 1,
                    })

            result["classes"].append(cls)

    # Top-level functions
    for i, line in enumerate(lines, 1):
        m = re.match(
            r'^(?:export\s+)?(?:default\s+)?(?:async\s+)?function\s+(\w+)\s*\(([^)]*)\)',
            line
        )
        if m:
            result["functions"].append({
                "name": m.group(1),
                "args_raw": m.group(2).strip()[:80],
                "line": i,
            })

        # Arrow functions assigned to const
        m = re.match(
            r'^(?:export\s+)?(?:const|let|var)\s+(\w+)\s*=\s*(?:async\s+)?'
            r'(?:\([^)]*\)|[a-zA-Z_]\w*)\s*(?::\s*[^=]+)?\s*=>',
            line
        )
        if m:
            result["functions"].append({
                "name": m.group(1),
                "line": i,
            })

    # Exports
    for i, line in enumerate(lines, 1):
        m = re.match(r'^export\s+(?:default\s+)?(?:const|let|var|function|class|interface|type|enum)\s+(\w+)', line)
        if m:
            result["exports"].append({"name": m.group(1), "line": i})

        m = re.match(r'^export\s*\{([^}]+)\}', line)
        if m:
            names = [n.strip().split(' as ')[0].strip() for n in m.group(1).split(',')]
            for name in names:
                if name:
                    result["exports"].append({"name": name, "line": i})

    # Constants
    for i, line in enumerate(lines, 1):
        m = re.match(r'^(?:export\s+)?const\s+([A-Z][A-Z_0-9]+)\s*=\s*(.+)', line)
        if m:
            val = m.group(2).strip()[:80]
            result["constants"].append({
                "name": m.group(1),
                "value": val,
                "line": i,
            })

    return result


def parse_rust(filepath: Path, content: str) -> dict:
    """Extract structure from Rust using regex."""
    result = {"structs": [], "functions": [], "enums": [], "traits": [], "impls": []}

    lines = content.split('\n')

    for i, line in enumerate(lines, 1):
        # Structs
        m = re.match(r'^(?:pub(?:\([^)]*\))?\s+)?struct\s+(\w+)', line)
        if m:
            result["structs"].append({"name": m.group(1), "line": i})

        # Enums
        m = re.match(r'^(?:pub(?:\([^)]*\))?\s+)?enum\s+(\w+)', line)
        if m:
            result["enums"].append({"name": m.group(1), "line": i})

        # Traits
        m = re.match(r'^(?:pub(?:\([^)]*\))?\s+)?trait\s+(\w+)', line)
        if m:
            result["traits"].append({"name": m.group(1), "line": i})

        # Impl blocks
        m = re.match(r'^impl(?:<[^>]*>)?\s+(?:(\w+)\s+for\s+)?(\w+)', line)
        if m:
            result["impls"].append({
                "trait": m.group(1),
                "type": m.group(2),
                "line": i,
            })

        # Functions
        m = re.match(
            r'^(?:pub(?:\([^)]*\))?\s+)?(?:async\s+)?(?:unsafe\s+)?fn\s+(\w+)\s*(?:<[^>]*>)?\s*\(([^)]*)\)',
            line
        )
        if m:
            result["functions"].append({
                "name": m.group(1),
                "args_raw": m.group(2).strip()[:80],
                "line": i,
            })

    return result


def parse_go(filepath: Path, content: str) -> dict:
    """Extract structure from Go using regex."""
    result = {"structs": [], "functions": [], "interfaces": [], "methods": []}

    lines = content.split('\n')

    for i, line in enumerate(lines, 1):
        # Structs
        m = re.match(r'^type\s+(\w+)\s+struct\b', line)
        if m:
            result["structs"].append({"name": m.group(1), "line": i})

        # Interfaces
        m = re.match(r'^type\s+(\w+)\s+interface\b', line)
        if m:
            result["interfaces"].append({"name": m.group(1), "line": i})

        # Functions
        m = re.match(r'^func\s+(\w+)\s*\(([^)]*)\)', line)
        if m:
            result["functions"].append({
                "name": m.group(1),
                "args_raw": m.group(2).strip()[:80],
                "line": i,
            })

        # Methods (func (receiver) Name(...))
        m = re.match(r'^func\s+\((\w+)\s+\*?(\w+)\)\s+(\w+)\s*\(([^)]*)\)', line)
        if m:
            result["methods"].append({
                "receiver": m.group(2),
                "name": m.group(3),
                "args_raw": m.group(4).strip()[:80],
                "line": i,
            })

    return result


def parse_csharp(filepath: Path, content: str) -> dict:
    """Extract structure from C# using regex."""
    result = {"classes": [], "interfaces": [], "methods": [], "enums": []}

    lines = content.split('\n')

    for i, line in enumerate(lines, 1):
        # Classes
        m = re.match(
            r'\s*(?:public|internal|private|protected|static|abstract|sealed|\s)*'
            r'class\s+(\w+)(?:\s*:\s*([\w.,\s<>]+))?',
            line
        )
        if m:
            bases = [b.strip() for b in m.group(2).split(',')] if m.group(2) else []
            result["classes"].append({
                "name": m.group(1),
                "bases": bases,
                "line": i,
            })

        # Interfaces
        m = re.match(
            r'\s*(?:public|internal|private|protected|\s)*interface\s+(\w+)',
            line
        )
        if m:
            result["interfaces"].append({"name": m.group(1), "line": i})

        # Enums
        m = re.match(
            r'\s*(?:public|internal|private|protected|\s)*enum\s+(\w+)',
            line
        )
        if m:
            result["enums"].append({"name": m.group(1), "line": i})

    return result


def parse_java(filepath: Path, content: str) -> dict:
    """Extract structure from Java using regex."""
    result = {"classes": [], "interfaces": [], "enums": []}

    lines = content.split('\n')

    for i, line in enumerate(lines, 1):
        m = re.match(
            r'\s*(?:public|private|protected|static|abstract|final|\s)*'
            r'class\s+(\w+)(?:\s+extends\s+(\w+))?'
            r'(?:\s+implements\s+([\w,\s]+))?',
            line
        )
        if m:
            result["classes"].append({
                "name": m.group(1),
                "extends": m.group(2),
                "implements": [x.strip() for x in m.group(3).split(',')] if m.group(3) else [],
                "line": i,
            })

        m = re.match(
            r'\s*(?:public|private|protected|\s)*interface\s+(\w+)',
            line
        )
        if m:
            result["interfaces"].append({"name": m.group(1), "line": i})

        m = re.match(
            r'\s*(?:public|private|protected|\s)*enum\s+(\w+)',
            line
        )
        if m:
            result["enums"].append({"name": m.group(1), "line": i})

    return result


PARSERS = {
    'python': parse_python,
    'javascript': parse_js_ts,
    'typescript': parse_js_ts,
    'rust': parse_rust,
    'go': parse_go,
    'csharp': parse_csharp,
    'java': parse_java,
}


def scan_file(filepath: Path, project_root: Path) -> Optional[dict]:
    """Scan a single file and return its map entry."""
    rel_path = str(filepath.relative_to(project_root))
    ext = filepath.suffix.lower()
    lang = LANG_MAP.get(ext)
    role = classify_role(rel_path)

    try:
        stat = filepath.stat()
        size = stat.st_size
    except OSError:
        return None

    # Skip very large files (likely generated)
    if size > 500_000:
        return {
            "path": rel_path,
            "lang": lang,
            "role": role,
            "size": size,
            "skipped": "too_large",
        }

    entry = {
        "path": rel_path,
        "lang": lang,
        "role": role,
        "size": size,
        "line_count": 0,
    }

    # Only parse source files with known languages
    if lang and role == "source" and lang in PARSERS:
        try:
            content = filepath.read_text(encoding='utf-8', errors='ignore')
            entry["line_count"] = content.count('\n') + 1
            parsed = PARSERS[lang](filepath, content)
            # Only include non-empty sections
            for key, value in parsed.items():
                if value:
                    entry[key] = value
        except Exception:
            pass
    elif lang:
        try:
            content = filepath.read_text(encoding='utf-8', errors='ignore')
            entry["line_count"] = content.count('\n') + 1
        except Exception:
            pass

    return entry


def find_entry_points(project_root: Path, file_entries: list[dict]) -> list[dict]:
    """Detect likely entry points for the project."""
    entry_points = []

    indicators = [
        ("main.py", "python"),
        ("app.py", "python"),
        ("server.py", "python"),
        ("__main__.py", "python"),
        ("manage.py", "python (django)"),
        ("wsgi.py", "python (wsgi)"),
        ("asgi.py", "python (asgi)"),
        ("index.js", "javascript"),
        ("index.ts", "typescript"),
        ("server.js", "javascript"),
        ("server.ts", "typescript"),
        ("app.js", "javascript"),
        ("app.ts", "typescript"),
        ("main.rs", "rust"),
        ("lib.rs", "rust (library)"),
        ("main.go", "go"),
        ("Program.cs", "csharp"),
        ("Main.java", "java"),
    ]

    paths_set = {e["path"] for e in file_entries}

    for filename, lang in indicators:
        for path in paths_set:
            if path.endswith(filename):
                entry_points.append({"path": path, "type": lang})

    # Check package.json for scripts
    pkg_json = project_root / "package.json"
    if pkg_json.exists():
        try:
            data = json.loads(pkg_json.read_text())
            if "main" in data:
                entry_points.append({"path": data["main"], "type": "package.json main"})
            if "scripts" in data:
                for key in ("start", "dev", "serve"):
                    if key in data["scripts"]:
                        entry_points.append({
                            "path": f"package.json scripts.{key}",
                            "type": data["scripts"][key][:60],
                        })
        except Exception:
            pass

    # Check pyproject.toml for entry points
    pyproject = project_root / "pyproject.toml"
    if pyproject.exists():
        try:
            content = pyproject.read_text()
            # Simple regex for [project.scripts]
            m = re.search(r'\[project\.scripts\]\s*\n((?:\w+\s*=.*\n?)+)', content)
            if m:
                for line in m.group(1).strip().split('\n'):
                    parts = line.split('=', 1)
                    if len(parts) == 2:
                        entry_points.append({
                            "path": f"pyproject.toml scripts.{parts[0].strip()}",
                            "type": parts[1].strip().strip('"\''),
                        })
        except Exception:
            pass

    return entry_points


def generate_codemap(project_path: str, max_files: int = 2000) -> dict:
    """Generate a complete code map for a project."""

    project = Path(project_path).resolve()
    if not project.exists():
        raise FileNotFoundError(f"Project path not found: {project_path}")

    file_entries = []
    lang_stats = defaultdict(lambda: {"files": 0, "lines": 0})
    role_stats = defaultdict(int)
    file_count = 0

    for root, dirs, files in os.walk(project):
        # Skip ignored directories
        dirs[:] = [d for d in dirs if d not in SKIP_DIRS and not d.startswith('.')]

        for filename in sorted(files):
            if filename in SKIP_FILES or filename.startswith('.'):
                continue

            file_count += 1
            if file_count > max_files:
                break

            filepath = Path(root) / filename
            entry = scan_file(filepath, project)

            if entry:
                file_entries.append(entry)
                role_stats[entry.get("role", "unknown")] += 1
                if entry.get("lang"):
                    lang_stats[entry["lang"]]["files"] += 1
                    lang_stats[entry["lang"]]["lines"] += entry.get("line_count", 0)

        if file_count > max_files:
            break

    # Detect entry points
    entry_points = find_entry_points(project, file_entries)

    # Build summary
    codemap = {
        "project": project.name,
        "root": str(project),
        "summary": {
            "total_files": len(file_entries),
            "languages": dict(lang_stats),
            "roles": dict(role_stats),
            "truncated": file_count > max_files,
        },
        "entry_points": entry_points,
        "files": file_entries,
    }

    return codemap


def format_markdown(codemap: dict) -> str:
    """Format codemap as concise markdown for human review."""
    lines = [
        f"# Code Map: {codemap['project']}",
        "",
        "## Summary",
        "",
        f"**Files:** {codemap['summary']['total_files']}",
        "",
        "### Languages",
        "",
        "| Language | Files | Lines |",
        "|----------|-------|-------|",
    ]

    for lang, stats in sorted(codemap['summary']['languages'].items(),
                               key=lambda x: x[1]['lines'], reverse=True):
        lines.append(f"| {lang} | {stats['files']} | {stats['lines']:,} |")

    if codemap['entry_points']:
        lines.extend(["", "### Entry Points", ""])
        for ep in codemap['entry_points']:
            lines.append(f"- `{ep['path']}` ({ep['type']})")

    # Group source files by directory
    lines.extend(["", "## Source Files", ""])

    source_files = [f for f in codemap['files']
                    if f.get('role') == 'source' and f.get('lang')]

    # Group by top-level directory
    by_dir = defaultdict(list)
    for f in source_files:
        parts = f['path'].split('/')
        dir_key = parts[0] if len(parts) > 1 else '.'
        by_dir[dir_key].append(f)

    for dir_name, dir_files in sorted(by_dir.items()):
        lines.append(f"### {dir_name}/")
        lines.append("")

        for f in dir_files:
            markers = []
            for cls in f.get('classes', []) + f.get('structs', []):
                name = cls['name']
                bases = cls.get('bases', [])
                base_str = f" ({', '.join(bases)})" if bases else ""
                method_count = len(cls.get('methods', []))
                markers.append(f"class `{name}`{base_str} [{method_count} methods]")

            for func in f.get('functions', []):
                name = func['name']
                markers.append(f"fn `{name}`")

            for trait in f.get('traits', []):
                markers.append(f"trait `{trait['name']}`")

            for iface in f.get('interfaces', []):
                markers.append(f"interface `{iface['name']}`")

            detail = f" - {'; '.join(markers)}" if markers else ""
            lines.append(f"- `{f['path']}` ({f.get('line_count', '?')} lines){detail}")

        lines.append("")

    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(
        description="Generate a code map for AI agent consumption"
    )
    parser.add_argument("project_path", help="Path to project to map")
    parser.add_argument("--output", "-o", help="Output file (default: stdout)")
    parser.add_argument("--markdown", "-m", action="store_true",
                       help="Output as markdown instead of JSON")
    parser.add_argument("--max-files", type=int, default=2000,
                       help="Max files to scan (default: 2000)")
    parser.add_argument("--compact", "-c", action="store_true",
                       help="Compact JSON (no indentation)")

    args = parser.parse_args()

    project_path = Path(args.project_path).resolve()
    print(f"Mapping: {project_path}", flush=True)

    codemap = generate_codemap(str(project_path), args.max_files)

    if args.markdown:
        output = format_markdown(codemap)
    else:
        indent = None if args.compact else 2
        output = json.dumps(codemap, indent=indent, default=str)

    if args.output:
        Path(args.output).write_text(output)
        print(f"Code map written to: {args.output}")
        print(f"  Files mapped: {codemap['summary']['total_files']}")
        print(f"  Languages: {', '.join(codemap['summary']['languages'].keys())}")
    else:
        print(output)


if __name__ == "__main__":
    main()

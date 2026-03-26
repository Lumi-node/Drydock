#!/usr/bin/env python3
"""
Boundary Detector - Find natural component boundaries in codebases.

Analyzes the import/dependency graph to detect clusters of files that
naturally belong together. Helps AI agents decide WHERE to cut when
extracting components.

Outputs:
  - Detected component clusters (files that import each other heavily)
  - Bridge files (connect multiple clusters - extract carefully)
  - Orphan files (no imports to/from - easy to extract or remove)
  - Suggested extraction units with dependency counts
  - Cross-cluster dependencies (what breaks if you extract)

Supports: Python, JavaScript/TypeScript, Go, Rust

Usage:
    python boundary_detector.py <project_path>
    python boundary_detector.py <project_path> --output boundaries.json
    python boundary_detector.py <project_path> --markdown
    python boundary_detector.py <project_path> --min-cluster 3
"""

import argparse
import ast
import json
import os
import re
from collections import defaultdict
from pathlib import Path
from typing import Optional


SKIP_DIRS = {
    '.git', 'node_modules', '__pycache__', 'venv', '.venv',
    'dist', 'build', 'target', '.next', 'vendor', '.tox',
    'coverage', '.eggs', '.cache',
}


def extract_python_imports(filepath: Path, project_root: Path) -> list[str]:
    """Extract local imports from a Python file, resolved to file paths."""
    try:
        content = filepath.read_text(encoding='utf-8', errors='ignore')
        tree = ast.parse(content)
    except (SyntaxError, UnicodeDecodeError):
        return []

    imports = []
    rel_dir = filepath.parent.relative_to(project_root)

    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom):
            if node.level > 0:
                # Relative import
                parts = list(rel_dir.parts)
                up = node.level - 1
                if up > 0 and up <= len(parts):
                    parts = parts[:-up]
                if node.module:
                    parts.extend(node.module.split('.'))
                imports.append('/'.join(parts))
            elif node.module:
                # Could be local - we'll resolve later
                imports.append(node.module.replace('.', '/'))

        elif isinstance(node, ast.Import):
            for alias in node.names:
                imports.append(alias.name.replace('.', '/'))

    return imports


def extract_js_imports(filepath: Path, project_root: Path) -> list[str]:
    """Extract local imports from a JS/TS file."""
    try:
        content = filepath.read_text(encoding='utf-8', errors='ignore')
    except Exception:
        return []

    imports = []
    rel_dir = filepath.parent.relative_to(project_root)

    # import ... from '...'  or  require('...')
    patterns = [
        r"(?:import|export)\s+.*?from\s+['\"]([^'\"]+)['\"]",
        r"require\s*\(\s*['\"]([^'\"]+)['\"]\s*\)",
        r"import\s*\(\s*['\"]([^'\"]+)['\"]\s*\)",
    ]

    for pattern in patterns:
        for match in re.finditer(pattern, content):
            path = match.group(1)
            # Only local imports (start with . or /)
            if path.startswith('.'):
                # Resolve relative to file location
                resolved = (rel_dir / path).as_posix()
                # Normalize
                parts = []
                for part in resolved.split('/'):
                    if part == '..':
                        if parts:
                            parts.pop()
                    elif part != '.':
                        parts.append(part)
                imports.append('/'.join(parts))

    return imports


def extract_go_imports(filepath: Path, project_root: Path) -> list[str]:
    """Extract local imports from a Go file."""
    try:
        content = filepath.read_text(encoding='utf-8', errors='ignore')
    except Exception:
        return []

    imports = []

    # Find module name from go.mod
    go_mod = project_root / "go.mod"
    module_prefix = ""
    if go_mod.exists():
        try:
            mod_content = go_mod.read_text()
            m = re.search(r'^module\s+(\S+)', mod_content, re.MULTILINE)
            if m:
                module_prefix = m.group(1)
        except Exception:
            pass

    # Extract imports
    in_import_block = False
    for line in content.split('\n'):
        line = line.strip()

        if line.startswith('import ('):
            in_import_block = True
            continue
        if in_import_block and line == ')':
            in_import_block = False
            continue

        if in_import_block or line.startswith('import "'):
            m = re.search(r'"([^"]+)"', line)
            if m:
                imp = m.group(1)
                if module_prefix and imp.startswith(module_prefix):
                    # Local import
                    local = imp[len(module_prefix):].lstrip('/')
                    imports.append(local)

    return imports


def extract_rust_imports(filepath: Path, project_root: Path) -> list[str]:
    """Extract local imports from a Rust file."""
    try:
        content = filepath.read_text(encoding='utf-8', errors='ignore')
    except Exception:
        return []

    imports = []

    for line in content.split('\n'):
        line = line.strip()
        # use crate::... or mod ...
        m = re.match(r'(?:pub\s+)?use\s+crate::(\w+)', line)
        if m:
            imports.append(m.group(1))

        m = re.match(r'(?:pub\s+)?mod\s+(\w+)\s*;', line)
        if m:
            imports.append(m.group(1))

        # use super::...
        m = re.match(r'use\s+super::(\w+)', line)
        if m:
            imports.append(m.group(1))

    return imports


EXTRACTORS = {
    '.py': extract_python_imports,
    '.js': extract_js_imports,
    '.jsx': extract_js_imports,
    '.mjs': extract_js_imports,
    '.ts': extract_js_imports,
    '.tsx': extract_js_imports,
    '.go': extract_go_imports,
    '.rs': extract_rust_imports,
}


def build_import_graph(project_path: str) -> dict:
    """Build a full import graph for the project."""
    project = Path(project_path).resolve()

    # Map all source files
    all_files = {}  # normalized_path -> real relative path
    for root, dirs, files in os.walk(project):
        dirs[:] = [d for d in dirs if d not in SKIP_DIRS and not d.startswith('.')]

        for filename in files:
            filepath = Path(root) / filename
            ext = filepath.suffix.lower()
            if ext in EXTRACTORS:
                rel = str(filepath.relative_to(project))
                # Create normalized keys (without extension, for matching)
                norm = rel.rsplit('.', 1)[0]
                all_files[norm] = rel
                # Also index without /index suffix
                if norm.endswith('/index'):
                    all_files[norm[:-6]] = rel

    # Build graph
    graph = defaultdict(set)  # file -> set of files it imports
    reverse_graph = defaultdict(set)  # file -> set of files that import it

    for norm_path, rel_path in all_files.items():
        filepath = project / rel_path
        ext = filepath.suffix.lower()
        extractor = EXTRACTORS.get(ext)
        if not extractor:
            continue

        raw_imports = extractor(filepath, project)

        for imp in raw_imports:
            # Try to resolve to a known file
            candidates = [
                imp,
                imp + '/index',
                imp + '/__init__',
            ]
            for candidate in candidates:
                if candidate in all_files:
                    target = all_files[candidate]
                    if target != rel_path:  # No self-imports
                        graph[rel_path].add(target)
                        reverse_graph[target].add(rel_path)
                    break

    return {
        "files": {v: norm for norm, v in all_files.items()},
        "imports": {k: sorted(v) for k, v in graph.items()},
        "imported_by": {k: sorted(v) for k, v in reverse_graph.items()},
    }


def detect_clusters(graph: dict, min_cluster: int = 2) -> list[dict]:
    """
    Detect clusters of tightly connected files using simple community detection.

    Uses a greedy approach: start from each unvisited file, expand to include
    files that share the most import connections with the current cluster.
    """
    imports = graph["imports"]
    imported_by = graph["imported_by"]

    # Build bidirectional adjacency
    adjacency = defaultdict(set)
    for source, targets in imports.items():
        for target in targets:
            adjacency[source].add(target)
            adjacency[target].add(source)

    all_nodes = set(imports.keys()) | set(imported_by.keys())
    visited = set()
    clusters = []

    # Sort by connectivity (most connected first)
    nodes_by_degree = sorted(all_nodes, key=lambda n: len(adjacency[n]), reverse=True)

    for seed in nodes_by_degree:
        if seed in visited:
            continue

        # BFS to find connected component
        cluster = set()
        queue = [seed]

        while queue:
            node = queue.pop(0)
            if node in visited:
                continue
            visited.add(node)
            cluster.add(node)

            for neighbor in adjacency[node]:
                if neighbor not in visited:
                    queue.append(neighbor)

        if len(cluster) >= min_cluster:
            # Find common directory prefix
            parts_list = [f.split('/') for f in cluster]
            common_prefix = []
            if parts_list:
                for level_parts in zip(*parts_list):
                    if len(set(level_parts)) == 1:
                        common_prefix.append(level_parts[0])
                    else:
                        break

            # Calculate internal vs external imports
            internal_edges = 0
            external_deps = set()
            external_dependents = set()

            for f in cluster:
                for imp in imports.get(f, []):
                    if imp in cluster:
                        internal_edges += 1
                    else:
                        external_deps.add(imp)

                for dep in imported_by.get(f, []):
                    if dep not in cluster:
                        external_dependents.add(dep)

            cohesion = internal_edges / max(len(cluster), 1)

            clusters.append({
                "id": len(clusters),
                "files": sorted(cluster),
                "file_count": len(cluster),
                "common_prefix": '/'.join(common_prefix) if common_prefix else None,
                "internal_edges": internal_edges,
                "cohesion": round(cohesion, 2),
                "external_deps": sorted(external_deps),
                "external_dep_count": len(external_deps),
                "external_dependents": sorted(external_dependents),
                "external_dependent_count": len(external_dependents),
            })

    # Sort by size
    clusters.sort(key=lambda c: c["file_count"], reverse=True)
    return clusters


def find_bridge_files(graph: dict) -> list[dict]:
    """Find files that connect multiple clusters (high betweenness)."""
    imports = graph["imports"]
    imported_by = graph["imported_by"]

    bridges = []

    for filepath in set(imports.keys()) | set(imported_by.keys()):
        importers = set(imported_by.get(filepath, []))
        importees = set(imports.get(filepath, []))

        # A bridge connects different directories
        all_connected = importers | importees
        dirs = set()
        for f in all_connected:
            parts = f.split('/')
            if len(parts) > 1:
                dirs.add(parts[0] if len(parts) <= 2 else '/'.join(parts[:2]))

        if len(dirs) >= 2:
            bridges.append({
                "file": filepath,
                "connects_dirs": sorted(dirs),
                "imported_by_count": len(importers),
                "imports_count": len(importees),
                "total_connections": len(all_connected),
            })

    bridges.sort(key=lambda b: b["total_connections"], reverse=True)
    return bridges[:30]


def find_orphans(graph: dict, all_source_files: set) -> list[str]:
    """Find files with no import relationships (easy to extract/remove)."""
    connected = set(graph["imports"].keys()) | set(graph["imported_by"].keys())
    return sorted(all_source_files - connected)


def detect_boundaries(project_path: str, min_cluster: int = 2) -> dict:
    """Run full boundary detection."""
    project = Path(project_path).resolve()

    print("  Building import graph...", flush=True)
    graph = build_import_graph(str(project))

    print("  Detecting clusters...", flush=True)
    clusters = detect_clusters(graph, min_cluster)

    print("  Finding bridge files...", flush=True)
    bridges = find_bridge_files(graph)

    print("  Finding orphans...", flush=True)
    orphans = find_orphans(graph, set(graph["files"].values()))

    # Build extraction suggestions
    suggestions = []
    for cluster in clusters:
        extractable = cluster["external_dep_count"] == 0
        risk = "low" if extractable else (
            "medium" if cluster["external_dep_count"] <= 3 else "high"
        )

        suggestions.append({
            "cluster_id": cluster["id"],
            "name": cluster["common_prefix"] or f"cluster-{cluster['id']}",
            "files": cluster["file_count"],
            "extraction_risk": risk,
            "reason": (
                "No external dependencies - clean extraction"
                if extractable else
                f"{cluster['external_dep_count']} external deps, "
                f"{cluster['external_dependent_count']} external dependents"
            ),
        })

    return {
        "project": project.name,
        "root": str(project),
        "summary": {
            "total_source_files": len(graph["files"]),
            "total_import_edges": sum(len(v) for v in graph["imports"].values()),
            "clusters_found": len(clusters),
            "bridge_files": len(bridges),
            "orphan_files": len(orphans),
        },
        "clusters": clusters,
        "bridges": bridges,
        "orphans": orphans,
        "extraction_suggestions": suggestions,
        "import_graph": graph["imports"],
    }


def format_markdown(data: dict) -> str:
    """Format boundary detection as markdown."""
    lines = [
        f"# Boundary Detection: {data['project']}",
        "",
        "## Summary",
        "",
        f"| Metric | Value |",
        f"|--------|-------|",
        f"| Source Files | {data['summary']['total_source_files']} |",
        f"| Import Edges | {data['summary']['total_import_edges']} |",
        f"| Clusters | {data['summary']['clusters_found']} |",
        f"| Bridge Files | {data['summary']['bridge_files']} |",
        f"| Orphan Files | {data['summary']['orphan_files']} |",
        "",
        "## Extraction Suggestions",
        "",
        "| Component | Files | Risk | Notes |",
        "|-----------|-------|------|-------|",
    ]

    for s in data["extraction_suggestions"]:
        lines.append(f"| `{s['name']}` | {s['files']} | {s['extraction_risk']} | {s['reason']} |")

    lines.extend(["", "## Component Clusters", ""])

    for cluster in data["clusters"]:
        prefix = cluster['common_prefix'] or f"cluster-{cluster['id']}"
        lines.append(f"### {prefix} ({cluster['file_count']} files)")
        lines.append("")
        lines.append(f"**Cohesion:** {cluster['cohesion']} | "
                     f"**External deps:** {cluster['external_dep_count']} | "
                     f"**External dependents:** {cluster['external_dependent_count']}")
        lines.append("")

        lines.append("**Files:**")
        for f in cluster["files"][:20]:
            lines.append(f"- `{f}`")
        if len(cluster["files"]) > 20:
            lines.append(f"- ... and {len(cluster['files']) - 20} more")

        if cluster["external_deps"]:
            lines.append("")
            lines.append("**Depends on (external):**")
            for dep in cluster["external_deps"][:10]:
                lines.append(f"- `{dep}`")

        lines.append("")

    if data["bridges"]:
        lines.extend(["## Bridge Files", "",
                      "Files connecting multiple areas (extract carefully):", "",
                      "| File | Connects | Imported By | Imports |",
                      "|------|----------|-------------|---------|"])

        for b in data["bridges"][:15]:
            dirs = ', '.join(b['connects_dirs'][:4])
            lines.append(
                f"| `{b['file']}` | {dirs} | "
                f"{b['imported_by_count']} | {b['imports_count']} |"
            )
        lines.append("")

    if data["orphans"]:
        lines.extend(["## Orphan Files", "",
                      "No import relationships (easy to extract or remove):", ""])
        for f in data["orphans"][:20]:
            lines.append(f"- `{f}`")
        if len(data["orphans"]) > 20:
            lines.append(f"- ... and {len(data['orphans']) - 20} more")

    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(
        description="Detect component boundaries for AI agent consumption"
    )
    parser.add_argument("project_path", help="Path to project")
    parser.add_argument("--output", "-o", help="Output file (default: stdout)")
    parser.add_argument("--markdown", "-m", action="store_true",
                       help="Output as markdown instead of JSON")
    parser.add_argument("--min-cluster", type=int, default=2,
                       help="Minimum files per cluster (default: 2)")
    parser.add_argument("--compact", "-c", action="store_true",
                       help="Compact JSON output")

    args = parser.parse_args()

    project_path = Path(args.project_path).resolve()
    print(f"Detecting boundaries: {project_path}", flush=True)

    data = detect_boundaries(str(project_path), args.min_cluster)

    if args.markdown:
        output = format_markdown(data)
    else:
        indent = None if args.compact else 2
        output = json.dumps(data, indent=indent, default=str)

    if args.output:
        Path(args.output).write_text(output)
        print(f"Boundaries written to: {args.output}")
        s = data['summary']
        print(f"  Clusters: {s['clusters_found']}, "
              f"Bridges: {s['bridge_files']}, "
              f"Orphans: {s['orphan_files']}")
    else:
        print(output)


if __name__ == "__main__":
    main()

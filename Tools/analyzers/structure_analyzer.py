#!/usr/bin/env python3
"""
Structure Analyzer

Analyzes the directory structure of a project and produces a summary report.

Usage:
    python structure_analyzer.py <project_path> [--output <file>]

Example:
    python structure_analyzer.py ../Ship_Yard/_intake/semantic-kernel
"""

import argparse
import os
from collections import defaultdict
from pathlib import Path


def analyze_structure(project_path: str) -> dict:
    """Analyze the structure of a project directory."""

    project = Path(project_path)
    if not project.exists():
        raise FileNotFoundError(f"Project path not found: {project_path}")

    stats = {
        "total_files": 0,
        "total_dirs": 0,
        "total_size_bytes": 0,
        "file_types": defaultdict(lambda: {"count": 0, "size": 0}),
        "top_level_dirs": [],
        "largest_files": [],
        "deepest_path": {"path": "", "depth": 0},
    }

    all_files = []

    for root, dirs, files in os.walk(project):
        # Skip hidden and common ignore directories
        dirs[:] = [d for d in dirs if not d.startswith('.') and d not in {
            'node_modules', '__pycache__', 'venv', '.venv', 'dist', 'build',
            '.git', '.hg', '.svn'
        }]

        rel_root = Path(root).relative_to(project)
        depth = len(rel_root.parts)

        # Track deepest path
        if depth > stats["deepest_path"]["depth"]:
            stats["deepest_path"] = {"path": str(rel_root), "depth": depth}

        stats["total_dirs"] += len(dirs)

        # Track top-level directories
        if rel_root == Path('.'):
            stats["top_level_dirs"] = sorted(dirs)

        for file in files:
            if file.startswith('.'):
                continue

            file_path = Path(root) / file
            stats["total_files"] += 1

            try:
                size = file_path.stat().st_size
            except (OSError, PermissionError):
                size = 0

            stats["total_size_bytes"] += size

            # Track file types
            ext = file_path.suffix.lower() or "(no extension)"
            stats["file_types"][ext]["count"] += 1
            stats["file_types"][ext]["size"] += size

            all_files.append({
                "path": str(file_path.relative_to(project)),
                "size": size
            })

    # Get largest files
    all_files.sort(key=lambda x: x["size"], reverse=True)
    stats["largest_files"] = all_files[:20]

    # Convert defaultdict to regular dict
    stats["file_types"] = dict(stats["file_types"])

    return stats


def format_size(bytes_size: int) -> str:
    """Format bytes as human-readable size."""
    for unit in ['B', 'KB', 'MB', 'GB']:
        if bytes_size < 1024:
            return f"{bytes_size:.1f} {unit}"
        bytes_size /= 1024
    return f"{bytes_size:.1f} TB"


def generate_report(stats: dict, project_name: str) -> str:
    """Generate a markdown report from stats."""

    lines = [
        f"# Structure Analysis: {project_name}",
        "",
        "## Summary",
        "",
        f"| Metric | Value |",
        f"|--------|-------|",
        f"| Total Files | {stats['total_files']:,} |",
        f"| Total Directories | {stats['total_dirs']:,} |",
        f"| Total Size | {format_size(stats['total_size_bytes'])} |",
        f"| Max Depth | {stats['deepest_path']['depth']} levels |",
        "",
        "## Top-Level Directories",
        "",
    ]

    for d in stats["top_level_dirs"]:
        lines.append(f"- `{d}/`")

    lines.extend([
        "",
        "## File Types",
        "",
        "| Extension | Count | Size |",
        "|-----------|-------|------|",
    ])

    # Sort by count descending
    sorted_types = sorted(
        stats["file_types"].items(),
        key=lambda x: x[1]["count"],
        reverse=True
    )

    for ext, data in sorted_types[:20]:
        lines.append(f"| `{ext}` | {data['count']:,} | {format_size(data['size'])} |")

    lines.extend([
        "",
        "## Largest Files",
        "",
        "| File | Size |",
        "|------|------|",
    ])

    for f in stats["largest_files"][:15]:
        lines.append(f"| `{f['path']}` | {format_size(f['size'])} |")

    lines.extend([
        "",
        "## Deepest Path",
        "",
        f"`{stats['deepest_path']['path']}`",
        f"({stats['deepest_path']['depth']} levels deep)",
    ])

    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description="Analyze project structure")
    parser.add_argument("project_path", help="Path to project to analyze")
    parser.add_argument("--output", "-o", help="Output file (default: stdout)")
    parser.add_argument("--json", action="store_true", help="Output as JSON")

    args = parser.parse_args()

    project_path = Path(args.project_path).resolve()
    project_name = project_path.name

    print(f"Analyzing: {project_path}")
    stats = analyze_structure(str(project_path))

    if args.json:
        import json
        output = json.dumps(stats, indent=2)
    else:
        output = generate_report(stats, project_name)

    if args.output:
        Path(args.output).write_text(output)
        print(f"Report written to: {args.output}")
    else:
        print(output)


if __name__ == "__main__":
    main()

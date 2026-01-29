#!/usr/bin/env python3
"""
Git Analyzer - Analyze git history for extraction insights

Examines git history to understand:
- Hot files (frequently changed)
- Stable files (rarely changed, good extraction candidates)
- Contributor patterns
- Module evolution
- Coupling between files

Usage:
    python git_analyzer.py <repo_path> [--output file] [--days 365]

Example:
    python git_analyzer.py ../Ship_Yard/_intake/vscode --days 180
"""

import argparse
import subprocess
import sys
from collections import defaultdict
from datetime import datetime, timedelta
from pathlib import Path
from typing import Optional


def run_git(repo_path: Path, args: list[str]) -> Optional[str]:
    """Run a git command and return output."""
    try:
        result = subprocess.run(
            ["git"] + args,
            cwd=repo_path,
            capture_output=True,
            text=True,
            timeout=60
        )
        if result.returncode == 0:
            return result.stdout
        return None
    except (subprocess.TimeoutExpired, Exception):
        return None


def get_file_changes(repo_path: Path, days: int = 365) -> dict:
    """Get file change statistics."""

    since_date = (datetime.now() - timedelta(days=days)).strftime('%Y-%m-%d')

    # Get list of changed files with commit counts
    output = run_git(repo_path, [
        "log",
        f"--since={since_date}",
        "--name-only",
        "--pretty=format:",
        "--no-merges"
    ])

    if not output:
        return {}

    file_changes = defaultdict(int)
    for line in output.strip().split('\n'):
        line = line.strip()
        if line and not line.startswith('commit '):
            file_changes[line] += 1

    return dict(file_changes)


def get_file_authors(repo_path: Path, days: int = 365) -> dict:
    """Get author count per file."""

    since_date = (datetime.now() - timedelta(days=days)).strftime('%Y-%m-%d')

    output = run_git(repo_path, [
        "log",
        f"--since={since_date}",
        "--name-only",
        "--pretty=format:%ae",
        "--no-merges"
    ])

    if not output:
        return {}

    file_authors = defaultdict(set)
    current_author = None

    for line in output.strip().split('\n'):
        line = line.strip()
        if not line:
            continue
        if '@' in line:
            current_author = line
        elif current_author:
            file_authors[line].add(current_author)

    return {f: len(authors) for f, authors in file_authors.items()}


def get_recent_commits(repo_path: Path, limit: int = 20) -> list[dict]:
    """Get recent commits."""

    output = run_git(repo_path, [
        "log",
        f"-{limit}",
        "--pretty=format:%H|%ae|%ad|%s",
        "--date=short",
        "--no-merges"
    ])

    if not output:
        return []

    commits = []
    for line in output.strip().split('\n'):
        parts = line.split('|', 3)
        if len(parts) == 4:
            commits.append({
                "hash": parts[0][:8],
                "author": parts[1].split('@')[0],
                "date": parts[2],
                "message": parts[3][:60]
            })

    return commits


def get_top_contributors(repo_path: Path, days: int = 365) -> list[tuple]:
    """Get top contributors by commit count."""

    since_date = (datetime.now() - timedelta(days=days)).strftime('%Y-%m-%d')

    output = run_git(repo_path, [
        "shortlog",
        "-sne",
        f"--since={since_date}",
        "--no-merges",
        "HEAD"
    ])

    if not output:
        return []

    contributors = []
    for line in output.strip().split('\n'):
        line = line.strip()
        if line:
            parts = line.split('\t', 1)
            if len(parts) == 2:
                count = int(parts[0].strip())
                name = parts[1].split('<')[0].strip()
                contributors.append((name, count))

    return contributors[:15]


def get_directory_activity(file_changes: dict) -> dict:
    """Aggregate changes by directory."""

    dir_changes = defaultdict(int)

    for filepath, count in file_changes.items():
        parts = filepath.split('/')
        if len(parts) > 1:
            # Track top-level and second-level directories
            dir_changes[parts[0]] += count
            if len(parts) > 2:
                dir_changes[f"{parts[0]}/{parts[1]}"] += count

    return dict(sorted(dir_changes.items(), key=lambda x: x[1], reverse=True)[:20])


def categorize_files(file_changes: dict, file_authors: dict) -> dict:
    """Categorize files by stability and ownership."""

    if not file_changes:
        return {"hot": [], "stable": [], "volatile": [], "single_owner": []}

    max_changes = max(file_changes.values()) if file_changes else 1

    categories = {
        "hot": [],       # High changes, many authors
        "stable": [],    # Low changes, good for extraction
        "volatile": [],  # High changes, few authors (risky extraction)
        "single_owner": []  # Single maintainer files
    }

    for filepath, changes in file_changes.items():
        authors = file_authors.get(filepath, 1)
        change_ratio = changes / max_changes

        if change_ratio > 0.3 and authors > 2:
            categories["hot"].append((filepath, changes, authors))
        elif change_ratio < 0.1:
            categories["stable"].append((filepath, changes, authors))
        elif change_ratio > 0.3 and authors <= 2:
            categories["volatile"].append((filepath, changes, authors))

        if authors == 1:
            categories["single_owner"].append((filepath, changes))

    # Sort each category
    for key in categories:
        if categories[key]:
            categories[key].sort(key=lambda x: x[1], reverse=True)
            categories[key] = categories[key][:15]

    return categories


def get_coupling(repo_path: Path, days: int = 365, threshold: int = 5) -> list[tuple]:
    """Find files that are often changed together (coupling)."""

    since_date = (datetime.now() - timedelta(days=days)).strftime('%Y-%m-%d')

    output = run_git(repo_path, [
        "log",
        f"--since={since_date}",
        "--name-only",
        "--pretty=format:COMMIT",
        "--no-merges"
    ])

    if not output:
        return []

    # Group files by commit
    commits = []
    current_commit = []

    for line in output.strip().split('\n'):
        line = line.strip()
        if line == 'COMMIT':
            if current_commit:
                commits.append(current_commit)
            current_commit = []
        elif line:
            current_commit.append(line)

    if current_commit:
        commits.append(current_commit)

    # Count co-occurrences
    from itertools import combinations
    coupling = defaultdict(int)

    for commit_files in commits:
        if 2 <= len(commit_files) <= 10:  # Skip huge commits
            for f1, f2 in combinations(sorted(commit_files), 2):
                coupling[(f1, f2)] += 1

    # Filter and sort
    coupled = [(f1, f2, count) for (f1, f2), count in coupling.items() if count >= threshold]
    coupled.sort(key=lambda x: x[2], reverse=True)

    return coupled[:20]


def generate_report(
    repo_path: Path,
    file_changes: dict,
    file_authors: dict,
    contributors: list,
    categories: dict,
    dir_activity: dict,
    coupling: list,
    recent_commits: list,
    days: int
) -> str:
    """Generate markdown report."""

    project_name = repo_path.name
    total_files = len(file_changes)
    total_changes = sum(file_changes.values())

    lines = [
        f"# Git Analysis: {project_name}",
        "",
        f"**Analysis Period:** Last {days} days",
        f"**Files Changed:** {total_files:,}",
        f"**Total Commits Touching Files:** {total_changes:,}",
        "",
        "## Summary for Extraction",
        "",
        "### Stable Files (Good Extraction Candidates)",
        "",
        "Low change frequency = stable interfaces, safe to extract:",
        "",
        "| File | Changes | Authors |",
        "|------|---------|---------|",
    ]

    for filepath, changes, authors in categories.get("stable", [])[:10]:
        lines.append(f"| `{filepath}` | {changes} | {authors} |")

    lines.extend([
        "",
        "### Hot Files (Avoid Extracting)",
        "",
        "High change frequency, many contributors = still evolving:",
        "",
        "| File | Changes | Authors |",
        "|------|---------|---------|",
    ])

    for filepath, changes, authors in categories.get("hot", [])[:10]:
        lines.append(f"| `{filepath}` | {changes} | {authors} |")

    lines.extend([
        "",
        "## Directory Activity",
        "",
        "| Directory | Changes |",
        "|-----------|---------|",
    ])

    for dirname, changes in list(dir_activity.items())[:15]:
        lines.append(f"| `{dirname}/` | {changes} |")

    lines.extend([
        "",
        "## Top Contributors",
        "",
        "| Contributor | Commits |",
        "|-------------|---------|",
    ])

    for name, count in contributors[:10]:
        lines.append(f"| {name} | {count} |")

    if coupling:
        lines.extend([
            "",
            "## File Coupling (Changed Together)",
            "",
            "Files often modified in same commit - may need to extract together:",
            "",
            "| File 1 | File 2 | Co-changes |",
            "|--------|--------|------------|",
        ])

        for f1, f2, count in coupling[:10]:
            lines.append(f"| `{f1}` | `{f2}` | {count} |")

    lines.extend([
        "",
        "## Recent Commits",
        "",
        "| Date | Author | Message |",
        "|------|--------|---------|",
    ])

    for commit in recent_commits[:10]:
        lines.append(f"| {commit['date']} | {commit['author']} | {commit['message']} |")

    lines.extend([
        "",
        "## Extraction Recommendations",
        "",
        "Based on git history analysis:",
        "",
        "1. **Safe to Extract:** Files in 'Stable Files' section",
        "2. **Extract Together:** Check 'File Coupling' for dependencies",
        "3. **Avoid/Delay:** Files in 'Hot Files' are still actively developed",
        "4. **Watch Out:** Single-owner files may have hidden knowledge",
        "",
        "---",
        "",
        "*Generated by Drydock git_analyzer.py*"
    ])

    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(
        description="Analyze git history for extraction insights"
    )
    parser.add_argument("repo_path", help="Path to git repository")
    parser.add_argument("--output", "-o", help="Output file (default: stdout)")
    parser.add_argument("--days", "-d", type=int, default=365,
                       help="Days of history to analyze (default: 365)")
    parser.add_argument("--json", action="store_true", help="Output as JSON")

    args = parser.parse_args()

    repo_path = Path(args.repo_path).resolve()

    if not (repo_path / ".git").exists() and not (repo_path / ".git").is_file():
        # Check if it's a symlink to a git repo
        if repo_path.is_symlink():
            real_path = repo_path.resolve()
            if not (real_path / ".git").exists():
                print(f"Error: Not a git repository: {repo_path}")
                return 1
        else:
            print(f"Error: Not a git repository: {repo_path}")
            return 1

    print(f"Analyzing git history: {repo_path}")
    print(f"Period: last {args.days} days")
    print()

    # Gather data
    print("  Collecting file changes...")
    file_changes = get_file_changes(repo_path, args.days)

    print("  Analyzing authors...")
    file_authors = get_file_authors(repo_path, args.days)

    print("  Finding contributors...")
    contributors = get_top_contributors(repo_path, args.days)

    print("  Categorizing files...")
    categories = categorize_files(file_changes, file_authors)

    print("  Analyzing directories...")
    dir_activity = get_directory_activity(file_changes)

    print("  Detecting coupling...")
    coupling = get_coupling(repo_path, args.days)

    print("  Getting recent commits...")
    recent_commits = get_recent_commits(repo_path)

    if args.json:
        import json
        output = json.dumps({
            "file_changes": file_changes,
            "categories": {k: [list(x) for x in v] for k, v in categories.items()},
            "dir_activity": dir_activity,
            "contributors": contributors,
            "coupling": coupling,
            "recent_commits": recent_commits
        }, indent=2)
    else:
        output = generate_report(
            repo_path,
            file_changes,
            file_authors,
            contributors,
            categories,
            dir_activity,
            coupling,
            recent_commits,
            args.days
        )

    if args.output:
        Path(args.output).write_text(output)
        print(f"\nReport written to: {args.output}")
    else:
        print()
        print(output)

    return 0


if __name__ == "__main__":
    sys.exit(main())

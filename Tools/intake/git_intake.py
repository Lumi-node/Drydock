#!/usr/bin/env python3
"""
Git Intake - Bring projects into the Drydock

Streamlined tool for cloning/linking projects into Ship_Yard/_intake/
with automatic analysis setup.

Usage:
    python git_intake.py <url_or_path> [options]
    python git_intake.py https://github.com/microsoft/vscode --shallow
    python git_intake.py /local/path/to/project --link
    python git_intake.py https://github.com/org/repo --branch develop --analyze

Examples:
    # Clone from GitHub (shallow)
    python git_intake.py https://github.com/microsoft/vscode --shallow

    # Link local project (symlink, no copy)
    python git_intake.py /path/to/local/project --link

    # Clone specific branch and auto-analyze
    python git_intake.py https://github.com/org/repo --branch main --analyze

    # Clone specific tag
    python git_intake.py https://github.com/org/repo --tag v1.0.0
"""

import argparse
import os
import re
import subprocess
import sys
from datetime import datetime
from pathlib import Path
from urllib.parse import urlparse
from datetime import timezone

# Drydock paths
DRYDOCK_ROOT = Path(__file__).parent.parent.parent
INTAKE_DIR = DRYDOCK_ROOT / "Ship_Yard" / "_intake"
ANALYSIS_DIR = DRYDOCK_ROOT / "Ship_Yard" / "_analysis"
TOOLS_DIR = DRYDOCK_ROOT / "Tools"


def extract_project_name(source: str) -> str:
    """Extract project name from URL or path."""
    # Handle Git URLs
    if source.startswith(('http://', 'https://', 'git@')):
        # Remove trailing slashes and .git suffix, then extract last path component
        url = source.rstrip('/')
        path_part = url.split('/')[-1]
        # Remove .git suffix if present (use removesuffix for correct behavior)
        name = path_part.removesuffix('.git')
        return name

    # Handle local paths
    path = Path(source)
    return path.name


def extract_org_name(source: str) -> str:
    """Extract organization/user name from URL."""
    if source.startswith(('http://', 'https://')):
        parts = urlparse(source).path.strip('/').split('/')
        if len(parts) >= 2:
            return parts[0]
    elif source.startswith('git@'):
        # git@github.com:org/repo.git
        match = re.search(r':([^/]+)/', source)
        if match:
            return match.group(1)
    return "unknown"


def clone_repo(
    url: str,
    target_path: Path,
    branch: str = None,
    tag: str = None,
    shallow: bool = False,
    depth: int = 1
) -> bool:
    """Clone a git repository."""

    cmd = ["git", "clone"]

    if shallow:
        cmd.extend(["--depth", str(depth)])

    if branch:
        cmd.extend(["--branch", branch])
    elif tag:
        cmd.extend(["--branch", tag])

    cmd.extend([url, str(target_path)])

    print(f"Cloning: {url}")
    print(f"Target:  {target_path}")
    if branch:
        print(f"Branch:  {branch}")
    if tag:
        print(f"Tag:     {tag}")
    if shallow:
        print(f"Shallow: depth={depth}")

    print()

    result = subprocess.run(cmd, capture_output=False)
    return result.returncode == 0


def link_local(source: Path, target_path: Path) -> bool:
    """Create symlink to local project."""

    source = source.resolve()

    if not source.exists():
        print(f"Error: Source path does not exist: {source}")
        return False

    if not source.is_dir():
        print(f"Error: Source is not a directory: {source}")
        return False

    print(f"Linking: {source}")
    print(f"Target:  {target_path}")

    try:
        target_path.symlink_to(source)
        return True
    except OSError as e:
        print(f"Error creating symlink: {e}")
        return False


def get_git_info(repo_path: Path) -> dict:
    """Get git information from a repository."""

    info = {
        "commit": None,
        "branch": None,
        "remote": None,
        "tags": [],
    }

    try:
        # Get current commit
        result = subprocess.run(
            ["git", "rev-parse", "HEAD"],
            cwd=repo_path,
            capture_output=True,
            text=True
        )
        if result.returncode == 0:
            info["commit"] = result.stdout.strip()[:12]

        # Get current branch
        result = subprocess.run(
            ["git", "branch", "--show-current"],
            cwd=repo_path,
            capture_output=True,
            text=True
        )
        if result.returncode == 0:
            info["branch"] = result.stdout.strip() or "detached"

        # Get remote URL
        result = subprocess.run(
            ["git", "remote", "get-url", "origin"],
            cwd=repo_path,
            capture_output=True,
            text=True
        )
        if result.returncode == 0:
            info["remote"] = result.stdout.strip()

        # Get tags pointing to current commit
        result = subprocess.run(
            ["git", "tag", "--points-at", "HEAD"],
            cwd=repo_path,
            capture_output=True,
            text=True
        )
        if result.returncode == 0 and result.stdout.strip():
            info["tags"] = result.stdout.strip().split('\n')

    except Exception:
        pass

    return info


def create_analysis_folder(project_name: str, source: str, git_info: dict) -> Path:
    """Create analysis folder structure for the project."""

    analysis_path = ANALYSIS_DIR / project_name
    components_path = analysis_path / "components"

    analysis_path.mkdir(parents=True, exist_ok=True)
    components_path.mkdir(exist_ok=True)

    # Create intake record
    intake_record = f"""# Intake Record: {project_name}

## Source

| Field | Value |
|-------|-------|
| Source | `{source}` |
| Intake Date | {datetime.now().strftime('%Y-%m-%d %H:%M')} |
| Commit | `{git_info.get('commit', 'N/A')}` |
| Branch | `{git_info.get('branch', 'N/A')}` |
| Tags | {', '.join(git_info.get('tags', [])) or 'None'} |

## Status

- [ ] Structure analyzed
- [ ] Dependencies mapped
- [ ] Architecture documented
- [ ] Components identified
- [ ] Extraction plan created

## Notes

{{Add notes about this project}}

---

*Intake by: Drydock git_intake.py*
"""

    (analysis_path / "intake-record.md").write_text(intake_record)

    return analysis_path


def run_analyzers(project_path: Path, analysis_path: Path) -> None:
    """Run standard analyzers on the project."""

    analyzers = [
        ("structure_analyzer.py", "structure.md"),
        ("platform_detector.py", "platforms.md"),
        ("dependency_analyzer.py", "dependencies.md"),
    ]

    print("\nRunning analyzers...")

    for analyzer, output_file in analyzers:
        analyzer_path = TOOLS_DIR / "analyzers" / analyzer

        if not analyzer_path.exists():
            print(f"  Skipping {analyzer} (not found)")
            continue

        output_path = analysis_path / output_file

        print(f"  Running {analyzer}...")

        result = subprocess.run(
            [sys.executable, str(analyzer_path), str(project_path), "-o", str(output_path)],
            capture_output=True,
            text=True
        )

        if result.returncode == 0:
            print(f"    → {output_file}")
        else:
            print(f"    → Failed: {result.stderr[:100]}")


def validate_project_name(project_name: str, intake_dir: Path) -> tuple[bool, str]:
    """
    Validate that the project name is safe before any filesystem operations.

    Returns:
        (is_valid, error_message)
    """
    # Check for empty name
    if not project_name or not project_name.strip():
        return False, "Project name cannot be empty"

    # Check for path traversal attempts
    if project_name in ('.', '..') or '/' in project_name or '\\' in project_name:
        return False, f"Invalid project name: '{project_name}' (contains path separators or is . or ..)"

    # Resolve the target path and ensure it's a strict child of INTAKE_DIR
    target_path = intake_dir / project_name
    try:
        target_resolved = target_path.resolve()
        intake_resolved = intake_dir.resolve()

        # Ensure target is strictly under INTAKE_DIR
        if not str(target_resolved).startswith(str(intake_resolved) + '/'):
            # Also check if they're the same (which is also bad)
            if target_resolved == intake_resolved:
                return False, f"Project name would target the intake directory itself: {intake_resolved}"
            return False, f"Project name '{project_name}' resolves outside of INTAKE_DIR"
    except Exception as e:
        return False, f"Failed to validate project name path: {e}"

    return True, ""


def main():
    parser = argparse.ArgumentParser(
        description="Bring projects into the Drydock",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  %(prog)s https://github.com/microsoft/vscode --shallow
  %(prog)s /local/project --link
  %(prog)s https://github.com/org/repo --branch main --analyze
        """
    )

    parser.add_argument(
        "source",
        help="Git URL or local path to project"
    )
    parser.add_argument(
        "--name", "-n",
        help="Override project name (default: extracted from source)"
    )
    parser.add_argument(
        "--branch", "-b",
        help="Git branch to clone"
    )
    parser.add_argument(
        "--tag", "-t",
        help="Git tag to clone"
    )
    parser.add_argument(
        "--shallow", "-s",
        action="store_true",
        help="Shallow clone (--depth 1)"
    )
    parser.add_argument(
        "--depth", "-d",
        type=int,
        default=1,
        help="Clone depth (default: 1)"
    )
    parser.add_argument(
        "--link", "-l",
        action="store_true",
        help="Create symlink instead of cloning (for local paths)"
    )
    parser.add_argument(
        "--analyze", "-a",
        action="store_true",
        help="Run analyzers after intake"
    )
    parser.add_argument(
        "--force", "-f",
        action="store_true",
        help="Overwrite existing intake"
    )

    args = parser.parse_args()

    # Determine project name
    project_name = args.name or extract_project_name(args.source)

    # For local paths like . or /, resolve them first to get the actual directory name
    if not args.name and not args.source.startswith(('http://', 'https://', 'git@')):
        local_path = Path(args.source).resolve()
        if local_path.name:
            project_name = local_path.name

    # Validate project name BEFORE any filesystem operations
    is_valid, error_msg = validate_project_name(project_name, INTAKE_DIR)
    if not is_valid:
        print(f"Error: {error_msg}")
        return 1

    target_path = INTAKE_DIR / project_name

    print(f"\n{'='*60}")
    print(f"DRYDOCK INTAKE: {project_name}")
    print(f"{'='*60}\n")

    # Check if already exists
    if target_path.exists():
        if args.force:
            print(f"Removing existing intake: {target_path}")
            # Belt-and-braces check: ensure target is still under INTAKE_DIR
            assert target_path.resolve().parent == INTAKE_DIR.resolve(), \
                f"Safety check failed: target {target_path} is not a direct child of {INTAKE_DIR}"
            if target_path.is_symlink():
                target_path.unlink()
            else:
                import shutil
                shutil.rmtree(target_path)
        else:
            print(f"Error: Project already in intake: {target_path}")
            print("Use --force to overwrite")
            return 1

    # Ensure intake directory exists
    INTAKE_DIR.mkdir(parents=True, exist_ok=True)

    # Determine if this is a URL or local path
    is_url = args.source.startswith(('http://', 'https://', 'git@'))

    # Perform intake
    if args.link and not is_url:
        # Symlink local project
        success = link_local(Path(args.source), target_path)
    elif is_url:
        # Clone from URL
        success = clone_repo(
            args.source,
            target_path,
            branch=args.branch,
            tag=args.tag,
            shallow=args.shallow,
            depth=args.depth
        )
    else:
        # Local path without --link: suggest linking
        print(f"Local path detected: {args.source}")
        print("Tip: Use --link to create a symlink instead of copying")
        success = link_local(Path(args.source), target_path)

    if not success:
        print("\nIntake failed!")
        return 1

    # Get git info
    git_info = get_git_info(target_path)

    # Create analysis folder
    print("\nCreating analysis folder...")
    analysis_path = create_analysis_folder(project_name, args.source, git_info)
    print(f"  → {analysis_path}")

    # Run analyzers if requested
    if args.analyze:
        run_analyzers(target_path, analysis_path)

    # Summary
    print(f"\n{'='*60}")
    print("INTAKE COMPLETE")
    print(f"{'='*60}")
    print(f"\n  Project:  {project_name}")
    print(f"  Intake:   {target_path}")
    print(f"  Analysis: {analysis_path}")

    if git_info.get("commit"):
        print(f"  Commit:   {git_info['commit']}")
    if git_info.get("branch"):
        print(f"  Branch:   {git_info['branch']}")

    print("\nNext steps:")
    print(f"  1. Review {analysis_path}/intake-record.md")
    if not args.analyze:
        print(f"  2. Run: python Tools/analyzers/structure_analyzer.py {target_path}")
    print(f"  3. Document architecture in {analysis_path}/")
    print(f"  4. Identify components for extraction")

    return 0


if __name__ == "__main__":
    sys.exit(main())

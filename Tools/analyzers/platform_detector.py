#!/usr/bin/env python3
"""
Platform Detector - Detect programming platforms in projects

Based on Microsoft Oryx detection patterns. Auto-classifies projects
by scanning for marker files.

Usage:
    python platform_detector.py <project_path> [--json] [--output <file>]

Example:
    python platform_detector.py ../Ship_Yard/_intake/semantic-kernel
    python platform_detector.py ../Projects/my-app --json
"""

import argparse
import json
import re
from dataclasses import dataclass, field, asdict
from pathlib import Path
from typing import Optional


@dataclass
class PlatformDetection:
    """Detection result for a single platform."""
    platform: str
    version: Optional[str] = None
    confidence: str = "high"  # high, medium, low
    marker_files: list[str] = field(default_factory=list)
    version_source: Optional[str] = None


@dataclass
class DetectionResult:
    """Complete detection result for a project."""
    project_path: str
    project_name: str
    platforms: list[PlatformDetection] = field(default_factory=list)
    is_multi_platform: bool = False


# Platform detection configuration (based on Oryx patterns)
PLATFORM_CONFIG = {
    "nodejs": {
        "marker_files": [
            "package.json",
            "package-lock.json",
            "yarn.lock",
            "pnpm-lock.yaml",
        ],
        "version_files": [
            (".nvmrc", "file_content"),
            (".node-version", "file_content"),
            ("package.json", "json:engines.node"),
        ],
        "exclude_dirs": ["node_modules"],
    },
    "python": {
        "marker_files": [
            "requirements.txt",
            "setup.py",
            "pyproject.toml",
            "Pipfile",
            "setup.cfg",
            "conda.yaml",
            "environment.yml",
        ],
        "version_files": [
            ("runtime.txt", "file_content"),
            (".python-version", "file_content"),
            ("pyproject.toml", "toml:project.requires-python"),
            ("Pipfile", "toml:requires.python_version"),
        ],
        "exclude_dirs": ["__pycache__", "venv", ".venv", "env", ".env"],
    },
    "dotnet": {
        "marker_files": [
            "*.csproj",
            "*.fsproj",
            "*.vbproj",
            "*.sln",
        ],
        "version_files": [
            ("global.json", "json:sdk.version"),
            ("*.csproj", "xml:TargetFramework"),
        ],
        "exclude_dirs": ["bin", "obj"],
    },
    "java": {
        "marker_files": [
            "pom.xml",
            "build.gradle",
            "build.gradle.kts",
        ],
        "version_files": [
            ("pom.xml", "xml:maven.compiler.source"),
            (".java-version", "file_content"),
        ],
        "exclude_dirs": ["target", "build", ".gradle"],
    },
    "ruby": {
        "marker_files": [
            "Gemfile",
            "*.gemspec",
        ],
        "version_files": [
            (".ruby-version", "file_content"),
            ("Gemfile", "regex:ruby ['\"]([^'\"]+)['\"]"),
        ],
        "exclude_dirs": ["vendor"],
    },
    "php": {
        "marker_files": [
            "composer.json",
            "composer.lock",
        ],
        "version_files": [
            ("composer.json", "json:require.php"),
        ],
        "exclude_dirs": ["vendor"],
    },
    "go": {
        "marker_files": [
            "go.mod",
            "go.sum",
        ],
        "version_files": [
            ("go.mod", "regex:^go ([0-9.]+)"),
        ],
        "exclude_dirs": [],
    },
    "rust": {
        "marker_files": [
            "Cargo.toml",
            "Cargo.lock",
        ],
        "version_files": [
            ("rust-toolchain", "file_content"),
            ("rust-toolchain.toml", "toml:toolchain.channel"),
        ],
        "exclude_dirs": ["target"],
    },
    "hugo": {
        "marker_files": [
            "hugo.toml",
            "hugo.yaml",
            "hugo.json",
            "config.toml",  # Only if has [module] or theme
        ],
        "version_files": [],
        "exclude_dirs": ["public", "resources"],
    },
    "typescript": {
        "marker_files": [
            "tsconfig.json",
        ],
        "version_files": [
            ("package.json", "json:devDependencies.typescript"),
        ],
        "exclude_dirs": ["node_modules", "dist"],
    },
}


def detect_platform(
    project_path: Path,
    platform: str,
    config: dict
) -> Optional[PlatformDetection]:
    """
    Detect if a specific platform is present in the project.

    Args:
        project_path: Path to the project
        platform: Platform name
        config: Platform configuration

    Returns:
        PlatformDetection if found, None otherwise
    """
    found_markers = []

    # Check marker files
    for marker in config["marker_files"]:
        if "*" in marker:
            # Glob pattern
            matches = list(project_path.glob(marker))
            if matches:
                found_markers.extend([str(m.relative_to(project_path)) for m in matches[:3]])
        else:
            if (project_path / marker).exists():
                found_markers.append(marker)

    if not found_markers:
        return None

    # Try to detect version
    version = None
    version_source = None

    for version_file, method in config.get("version_files", []):
        version_path = project_path / version_file

        # Handle glob patterns
        if "*" in version_file:
            matches = list(project_path.glob(version_file))
            if matches:
                version_path = matches[0]
            else:
                continue

        if not version_path.exists():
            continue

        try:
            version = extract_version(version_path, method)
            if version:
                version_source = str(version_path.relative_to(project_path))
                break
        except Exception:
            continue

    return PlatformDetection(
        platform=platform,
        version=version,
        confidence="high" if len(found_markers) > 1 else "medium",
        marker_files=found_markers,
        version_source=version_source
    )


def extract_version(file_path: Path, method: str) -> Optional[str]:
    """
    Extract version from a file using the specified method.

    Methods:
        - file_content: Read entire file content as version
        - json:path.to.key: Extract from JSON using dot notation
        - toml:path.to.key: Extract from TOML using dot notation
        - xml:element: Extract from XML element
        - regex:pattern: Extract using regex with first capture group
    """
    content = file_path.read_text(encoding='utf-8', errors='ignore').strip()

    if method == "file_content":
        # Clean up version string
        version = content.split('\n')[0].strip()
        # Remove common prefixes
        version = re.sub(r'^[vV]', '', version)
        return version if version else None

    elif method.startswith("json:"):
        path = method[5:]  # Remove "json:" prefix
        try:
            data = json.loads(content)
            for key in path.split('.'):
                if isinstance(data, dict):
                    data = data.get(key)
                else:
                    return None
            return str(data) if data else None
        except json.JSONDecodeError:
            return None

    elif method.startswith("toml:"):
        path = method[5:]  # Remove "toml:" prefix
        try:
            import tomllib
            data = tomllib.loads(content)
            for key in path.split('.'):
                if isinstance(data, dict):
                    data = data.get(key)
                else:
                    return None
            return str(data) if data else None
        except Exception:
            # Fallback: simple regex for common patterns
            key = path.split('.')[-1]
            match = re.search(rf'{key}\s*=\s*["\']([^"\']+)["\']', content)
            return match.group(1) if match else None

    elif method.startswith("regex:"):
        pattern = method[6:]  # Remove "regex:" prefix
        match = re.search(pattern, content, re.MULTILINE)
        return match.group(1) if match else None

    elif method.startswith("xml:"):
        element = method[4:]  # Remove "xml:" prefix
        # Simple regex-based XML extraction
        match = re.search(rf'<{element}>([^<]+)</{element}>', content)
        return match.group(1) if match else None

    return None


def detect_all_platforms(project_path: Path) -> DetectionResult:
    """
    Detect all platforms in a project.

    Args:
        project_path: Path to the project

    Returns:
        DetectionResult with all detected platforms
    """
    project_path = project_path.resolve()

    result = DetectionResult(
        project_path=str(project_path),
        project_name=project_path.name
    )

    for platform, config in PLATFORM_CONFIG.items():
        detection = detect_platform(project_path, platform, config)
        if detection:
            result.platforms.append(detection)

    result.is_multi_platform = len(result.platforms) > 1

    return result


def generate_report(result: DetectionResult) -> str:
    """Generate a markdown report from detection result."""
    lines = [
        f"# Platform Detection: {result.project_name}",
        "",
        f"**Path:** `{result.project_path}`",
        f"**Multi-platform:** {'Yes' if result.is_multi_platform else 'No'}",
        "",
        "## Detected Platforms",
        "",
    ]

    if not result.platforms:
        lines.append("*No platforms detected.*")
    else:
        for p in result.platforms:
            lines.extend([
                f"### {p.platform.title()}",
                "",
                f"| Property | Value |",
                f"|----------|-------|",
                f"| Version | {p.version or 'Unknown'} |",
                f"| Confidence | {p.confidence} |",
                f"| Version Source | {p.version_source or 'N/A'} |",
                "",
                "**Marker Files:**",
            ])
            for marker in p.marker_files:
                lines.append(f"- `{marker}`")
            lines.append("")

    # Add recommendations
    lines.extend([
        "## Recommendations",
        "",
    ])

    if result.is_multi_platform:
        lines.append("This is a multi-platform project. Consider:")
        lines.append("- Using Oryx's `ENABLE_MULTIPLATFORM_BUILD=true`")
        lines.append("- Building each platform separately")
        lines.append("")

    for p in result.platforms:
        if p.platform == "nodejs" and not p.version:
            lines.append(f"- Add `.nvmrc` file to pin Node.js version")
        if p.platform == "python" and not p.version:
            lines.append(f"- Add `.python-version` or `runtime.txt` to pin Python version")

    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(
        description="Detect programming platforms in projects (Oryx-style)"
    )
    parser.add_argument("project_path", help="Path to project to analyze")
    parser.add_argument("--json", action="store_true", help="Output as JSON")
    parser.add_argument("--output", "-o", help="Output file (default: stdout)")

    args = parser.parse_args()

    project_path = Path(args.project_path)

    if not project_path.exists():
        print(f"Error: Project not found: {project_path}")
        return 1

    print(f"Detecting platforms in: {project_path}")
    result = detect_all_platforms(project_path)

    if args.json:
        # Convert to JSON-serializable format
        output_data = {
            "project_path": result.project_path,
            "project_name": result.project_name,
            "is_multi_platform": result.is_multi_platform,
            "platforms": [asdict(p) for p in result.platforms]
        }
        output = json.dumps(output_data, indent=2)
    else:
        output = generate_report(result)

    if args.output:
        Path(args.output).write_text(output)
        print(f"Report written to: {args.output}")
    else:
        print()
        print(output)

    return 0


if __name__ == "__main__":
    exit(main())

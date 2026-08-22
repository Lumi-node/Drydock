#!/usr/bin/env python3
"""
Oryx Builder - Build, Release, and Ship projects to the Ocean

The complete Drydock shipping system using Microsoft Oryx.

Usage:
    python oryx_builder.py check                           # Verify system ready
    python oryx_builder.py detect <project>                # Detect platforms
    python oryx_builder.py build <project> [--output dir]  # Build only
    python oryx_builder.py release <project> --version X   # Build + stage to Release/
    python oryx_builder.py ship <release> --registry URL   # Ship to Ocean
    python oryx_builder.py rollback <ocean_project> --to X # Rollback to version

Example:
    python oryx_builder.py release ../Projects/dynakernel --version v1.0.0
    python oryx_builder.py ship ../Release/dynakernel --registry ghcr.io/myorg
    python oryx_builder.py rollback ../Ocean/dynakernel --to v0.9.0
"""

import argparse
import json
import os
import shutil
import subprocess
import sys
from dataclasses import dataclass, field, asdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional
import re

# Oryx Docker image
def utc_now_iso() -> str:
    """Current UTC time as RFC 3339 with a trailing Z.

    Exists because this string was hand-built at seven call sites and one of
    them omitted the offset substitution, emitting a malformed
    ``...+00:00Z`` (both an offset and a Z) into deployment records.
    """
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")

ORYX_BUILD_IMAGE = "mcr.microsoft.com/oryx/build:latest"

# Drydock paths (relative to Tools/builders/)
DRYDOCK_ROOT = Path(__file__).parent.parent.parent
RELEASE_DIR = DRYDOCK_ROOT / "Release"
OCEAN_DIR = DRYDOCK_ROOT / "Ocean"


@dataclass
class BuildResult:
    """Result of an Oryx build."""
    success: bool
    project_path: str
    output_path: str
    platform: Optional[str] = None
    version: Optional[str] = None
    duration_seconds: float = 0.0
    log_path: Optional[str] = None
    error: Optional[str] = None
    manifest: dict = field(default_factory=dict)


@dataclass
class ReleaseResult:
    """Result of a release operation."""
    success: bool
    project_name: str
    version: str
    release_path: str
    build_result: Optional[BuildResult] = None
    error: Optional[str] = None


@dataclass
class ShipResult:
    """Result of shipping to Ocean."""
    success: bool
    project_name: str
    version: str
    image: str
    registry: str
    ocean_path: str
    error: Optional[str] = None


def check_docker() -> bool:
    """Check if Docker is available."""
    try:
        result = subprocess.run(
            ["docker", "--version"],
            capture_output=True,
            text=True
        )
        return result.returncode == 0
    except FileNotFoundError:
        return False


def check_oryx_image() -> bool:
    """Check if Oryx image is available locally."""
    result = subprocess.run(
        ["docker", "images", "-q", ORYX_BUILD_IMAGE],
        capture_output=True,
        text=True
    )
    return bool(result.stdout.strip())


def pull_oryx_image() -> bool:
    """Pull the Oryx build image."""
    print(f"Pulling Oryx image: {ORYX_BUILD_IMAGE}")
    result = subprocess.run(
        ["docker", "pull", ORYX_BUILD_IMAGE],
        capture_output=False
    )
    return result.returncode == 0


def detect_platform(project_path: Path) -> dict:
    """Detect platform using Oryx."""
    project_path = project_path.resolve()

    result = subprocess.run(
        [
            "docker", "run", "--rm",
            "-v", f"{project_path}:/app:ro",
            ORYX_BUILD_IMAGE,
            "oryx", "detect", "/app"
        ],
        capture_output=True,
        text=True
    )

    platforms = []
    for line in result.stdout.split('\n'):
        line = line.strip()
        if line and ':' in line and not line.startswith('Detecting'):
            parts = line.split(':')
            if len(parts) >= 2:
                platforms.append({
                    "platform": parts[0].strip().lower(),
                    "version": parts[1].strip() if len(parts) > 1 else None
                })

    return {"platforms": platforms} if platforms else {}


def build_project(
    project_path: Path,
    output_path: Optional[Path] = None,
    platform: Optional[str] = None,
    platform_version: Optional[str] = None,
    env_vars: Optional[dict] = None
) -> BuildResult:
    """Build a project using Oryx."""
    import time
    start_time = time.time()

    project_path = project_path.resolve()

    if output_path is None:
        output_path = project_path / "dist"
    else:
        output_path = output_path.resolve()

    output_path.mkdir(parents=True, exist_ok=True)

    docker_cmd = [
        "docker", "run", "--rm",
        "-v", f"{project_path}:/app",
        "-v", f"{output_path}:/output",
    ]

    env_vars = env_vars or {}
    if platform:
        env_vars["PLATFORM_NAME"] = platform
    if platform_version:
        env_vars["PLATFORM_VERSION"] = platform_version

    for key, value in env_vars.items():
        docker_cmd.extend(["-e", f"{key}={value}"])

    docker_cmd.extend([
        ORYX_BUILD_IMAGE,
        "oryx", "build", "/app",
        "--output", "/output"
    ])

    log_dir = project_path / ".drydock" / "logs"
    log_dir.mkdir(parents=True, exist_ok=True)
    log_path = log_dir / f"build-{datetime.now().strftime('%Y%m%d-%H%M%S')}.log"

    print(f"Building: {project_path}")
    print(f"Output:   {output_path}")

    with open(log_path, "w") as log_file:
        result = subprocess.run(
            docker_cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True
        )
        log_file.write(result.stdout)
        print(result.stdout)

    duration = time.time() - start_time

    manifest = {}
    manifest_path = output_path / "oryx-manifest.toml"
    if manifest_path.exists():
        manifest = parse_toml(manifest_path)

    return BuildResult(
        success=result.returncode == 0,
        project_path=str(project_path),
        output_path=str(output_path),
        platform=manifest.get("PlatformName"),
        version=manifest.get("NodeVersion") or manifest.get("PythonVersion") or manifest.get("DotNetCoreSdkVersion"),
        duration_seconds=duration,
        log_path=str(log_path),
        error=None if result.returncode == 0 else "Build failed",
        manifest=manifest
    )


def parse_toml(path: Path) -> dict:
    """Simple TOML parser for manifest files."""
    data = {}
    current_section = None

    try:
        with open(path) as f:
            for line in f:
                line = line.strip()
                if not line or line.startswith('#'):
                    continue

                # Section header
                if line.startswith('[') and line.endswith(']'):
                    current_section = line[1:-1]
                    if current_section not in data:
                        data[current_section] = {}
                    continue

                # Key-value
                if '=' in line:
                    key, value = line.split('=', 1)
                    key = key.strip()
                    value = value.strip().strip('"').strip("'")

                    if current_section:
                        data[current_section][key] = value
                    else:
                        data[key] = value
    except Exception:
        pass

    return data


def write_toml(path: Path, data: dict):
    """Write data to TOML file."""
    lines = []

    # Write top-level keys first
    for key, value in data.items():
        if not isinstance(value, dict):
            if isinstance(value, bool):
                lines.append(f'{key} = {str(value).lower()}')
            elif isinstance(value, (int, float)):
                lines.append(f'{key} = {value}')
            else:
                lines.append(f'{key} = "{value}"')

    if lines:
        lines.append('')

    # Write sections
    for section, values in data.items():
        if isinstance(values, dict):
            lines.append(f'[{section}]')
            for key, value in values.items():
                if isinstance(value, bool):
                    lines.append(f'{key} = {str(value).lower()}')
                elif isinstance(value, (int, float)):
                    lines.append(f'{key} = {value}')
                elif isinstance(value, list):
                    items = ', '.join(f'"{v}"' for v in value)
                    lines.append(f'{key} = [{items}]')
                else:
                    lines.append(f'{key} = "{value}"')
            lines.append('')

    path.write_text('\n'.join(lines))


def release_project(
    project_path: Path,
    version: str,
    platform: Optional[str] = None
) -> ReleaseResult:
    """Build and stage project to Release/."""

    project_path = project_path.resolve()
    project_name = project_path.name

    # Normalize version
    if not version.startswith('v'):
        version = f'v{version}'

    release_path = RELEASE_DIR / project_name
    # Build into a staging directory first to avoid losing the previous release if build fails
    staging_path = RELEASE_DIR / f".{project_name}-{version}.staging"

    print(f"\n{'='*60}")
    print(f"RELEASING {project_name} {version}")
    print(f"{'='*60}\n")

    # Clean staging directory if it exists
    if staging_path.exists():
        print(f"Cleaning staging directory: {staging_path}")
        shutil.rmtree(staging_path)

    staging_path.mkdir(parents=True)
    dist_path = staging_path / "dist"
    dist_path.mkdir()

    # Build
    print("\n[1/4] Building with Oryx...")
    build_result = build_project(project_path, dist_path, platform=platform)

    if not build_result.success:
        # Clean up staging directory on failure, leave previous release untouched
        if staging_path.exists():
            shutil.rmtree(staging_path)
        return ReleaseResult(
            success=False,
            project_name=project_name,
            version=version,
            release_path=str(release_path),
            build_result=build_result,
            error="Build failed"
        )

    # Generate drydock manifest (in staging)
    print("\n[2/4] Generating manifest...")
    manifest = generate_drydock_manifest(
        project_path,
        project_name,
        version,
        build_result
    )
    write_toml(staging_path / "drydock-manifest.toml", manifest)

    # Generate Dockerfile (in staging)
    print("\n[3/4] Generating Dockerfile...")
    dockerfile = generate_dockerfile(
        build_result.platform or "unknown",
        build_result.manifest
    )
    (staging_path / "Dockerfile").write_text(dockerfile)

    # Generate release notes template (in staging)
    print("\n[4/4] Generating release notes...")
    release_notes = generate_release_notes(project_name, version, build_result)
    (staging_path / "release-notes.md").write_text(release_notes)

    # Atomically swap staging into place
    # 1. If old release exists, move it aside
    # 2. Move staging into place
    # 3. Delete old release (best-effort)
    old_release_backup = None
    if release_path.exists():
        old_release_backup = RELEASE_DIR / f".{project_name}.old"
        if old_release_backup.exists():
            shutil.rmtree(old_release_backup)
        release_path.rename(old_release_backup)

    try:
        staging_path.rename(release_path)
        # Delete old backup on success
        if old_release_backup and old_release_backup.exists():
            shutil.rmtree(old_release_backup)
    except Exception as e:
        # If swap failed, try to restore from backup
        if old_release_backup and old_release_backup.exists():
            if release_path.exists():
                shutil.rmtree(release_path)
            old_release_backup.rename(release_path)
        # Clean up staging
        if staging_path.exists():
            shutil.rmtree(staging_path)
        raise e

    print(f"\n{'='*60}")
    print(f"RELEASE STAGED: {release_path}")
    print(f"{'='*60}")
    print(f"\nNext: Review release, then ship with:")
    print(f"  python oryx_builder.py ship {release_path} --registry <url>")

    return ReleaseResult(
        success=True,
        project_name=project_name,
        version=version,
        release_path=str(release_path),
        build_result=build_result
    )


def generate_drydock_manifest(
    project_path: Path,
    project_name: str,
    version: str,
    build_result: BuildResult
) -> dict:
    """Generate drydock-manifest.toml content."""

    # Try to read assembly manifest if it exists
    assembly_manifest_path = project_path / "assembly-manifest.toml"
    components = []
    if assembly_manifest_path.exists():
        assembly = parse_toml(assembly_manifest_path)
        components = assembly.get("components", {}).get("used", [])

    manifest = {
        "release": {
            "project": project_name,
            "version": version,
            "date": utc_now_iso(),
            "build_id": datetime.now().strftime('%Y%m%d-%H%M%S'),
        },
        "build": {
            "platform": build_result.platform or "unknown",
            "platform_version": build_result.version or "unknown",
            "duration_seconds": round(build_result.duration_seconds, 2),
            "oryx_image": ORYX_BUILD_IMAGE,
        },
        "artifacts": {
            "dist_path": "dist/",
            "dockerfile": "Dockerfile",
        },
        "provenance": {
            "source_project": str(project_path),
            "drydock_root": str(DRYDOCK_ROOT),
        }
    }

    return manifest


def generate_dockerfile(platform: str, oryx_manifest: dict) -> str:
    """Generate a Dockerfile based on platform."""

    platform = platform.lower()

    if platform in ("nodejs", "node"):
        version = oryx_manifest.get("NodeVersion", "18")
        return f"""# Generated by Drydock
FROM node:{version}-alpine
WORKDIR /app
COPY dist/ .
EXPOSE 3000
CMD ["node", "server.js"]
"""

    elif platform == "python":
        version = oryx_manifest.get("PythonVersion", "3.11")
        return f"""# Generated by Drydock
FROM python:{version}-slim
WORKDIR /app
COPY dist/ .
RUN pip install --no-cache-dir -r requirements.txt 2>/dev/null || true
EXPOSE 8000
CMD ["python", "-m", "gunicorn", "app:app", "--bind", "0.0.0.0:8000"]
"""

    elif platform in ("dotnet", "dotnetcore"):
        version = oryx_manifest.get("DotNetCoreSdkVersion", "8.0").split('.')[0] + ".0"
        dll = oryx_manifest.get("StartupDllFileName", "app.dll")
        return f"""# Generated by Drydock
FROM mcr.microsoft.com/dotnet/aspnet:{version}
WORKDIR /app
COPY dist/ .
EXPOSE 80
ENTRYPOINT ["dotnet", "{dll}"]
"""

    else:
        return """# Generated by Drydock
# Platform not recognized - customize as needed
FROM alpine:latest
WORKDIR /app
COPY dist/ .
CMD ["/bin/sh"]
"""


def generate_release_notes(
    project_name: str,
    version: str,
    build_result: BuildResult
) -> str:
    """Generate release notes template."""

    return f"""# Release Notes: {project_name} {version}

**Release Date:** {datetime.now().strftime('%Y-%m-%d')}
**Platform:** {build_result.platform or 'Unknown'}
**Platform Version:** {build_result.version or 'Unknown'}

## What's New

- {{Describe new features}}

## Bug Fixes

- {{List bug fixes}}

## Breaking Changes

- {{List breaking changes, or "None"}}

## Upgrade Instructions

```bash
# Pull new image
docker pull {{registry}}/{project_name}:{version}

# Or update deployment
kubectl set image deployment/{project_name} app={{registry}}/{project_name}:{version}
```

## Known Issues

- {{List known issues, or "None"}}

---

*Built with Drydock + Oryx*
"""


def ship_to_ocean(
    release_path: Path,
    registry: str,
    tag: Optional[str] = None
) -> ShipResult:
    """Ship a release to Ocean (production registry)."""

    release_path = release_path.resolve()

    # Read manifest to get version
    manifest_path = release_path / "drydock-manifest.toml"
    if not manifest_path.exists():
        return ShipResult(
            success=False,
            project_name="unknown",
            version="unknown",
            image="",
            registry=registry,
            ocean_path="",
            error=f"No drydock-manifest.toml found in {release_path}"
        )

    manifest = parse_toml(manifest_path)
    project_name = manifest.get("release", {}).get("project", release_path.name)
    version = manifest.get("release", {}).get("version", "unknown")

    if tag:
        version = tag if tag.startswith('v') else f'v{tag}'

    image_name = f"{registry}/{project_name}:{version}"

    print(f"\n{'='*60}")
    print(f"SHIPPING {project_name} {version}")
    print(f"{'='*60}\n")

    # Build container image
    print(f"[1/4] Building container image: {image_name}")

    result = subprocess.run(
        ["docker", "build", "-t", image_name, str(release_path)],
        capture_output=True,
        text=True
    )

    if result.returncode != 0:
        print(f"Error: {result.stderr}")
        return ShipResult(
            success=False,
            project_name=project_name,
            version=version,
            image=image_name,
            registry=registry,
            ocean_path="",
            error=f"Docker build failed: {result.stderr}"
        )

    print("  Image built successfully")

    # Push to registry
    print(f"\n[2/4] Pushing to registry: {registry}")

    push_result = subprocess.run(
        ["docker", "push", image_name],
        capture_output=True,
        text=True
    )

    if push_result.returncode != 0:
        print(f"  Warning: Push failed (registry may not be available)")
        print(f"  {push_result.stderr}")
        # Continue anyway - might be local testing
    else:
        print("  Pushed successfully")

    # Update Ocean
    print(f"\n[3/4] Updating Ocean registry...")
    ocean_path = update_ocean(project_name, version, image_name, manifest)
    print(f"  Ocean updated: {ocean_path}")

    # Summary
    print(f"\n[4/4] Generating deployment config...")
    generate_deployment_config(ocean_path, project_name, image_name)

    print(f"\n{'='*60}")
    print(f"SHIPPED TO OCEAN")
    print(f"{'='*60}")
    print(f"\n  Image:   {image_name}")
    print(f"  Ocean:   {ocean_path}")
    print(f"  Version: {version}")

    return ShipResult(
        success=True,
        project_name=project_name,
        version=version,
        image=image_name,
        registry=registry,
        ocean_path=str(ocean_path)
    )


def update_ocean(
    project_name: str,
    version: str,
    image: str,
    manifest: dict
) -> Path:
    """Update Ocean with new deployment."""

    ocean_project = OCEAN_DIR / project_name
    current_dir = ocean_project / "current"
    history_dir = ocean_project / "history"

    # Create directories
    ocean_project.mkdir(parents=True, exist_ok=True)
    history_dir.mkdir(exist_ok=True)

    # Archive current to history (if exists)
    # IMPORTANT: Always archive before deleting to prevent data loss
    if current_dir.exists():
        current_version_file = current_dir / "version.txt"
        archive_path = None

        # Try to get version from version.txt for a proper archive slot
        if current_version_file.exists():
            old_version = current_version_file.read_text().strip()
            if old_version:
                archive_path = history_dir / old_version

        # If version.txt is missing/empty, use a fallback slot
        if not archive_path:
            build_id = manifest.get('release', {}).get('build_id', datetime.now(timezone.utc).strftime('%Y%m%d-%H%M%S'))
            archive_path = history_dir / f"unversioned-{build_id}"

        # Archive the current deployment
        if not archive_path.exists():
            print(f"  Archiving current to {archive_path.name}/")
            try:
                shutil.copytree(current_dir, archive_path)
            except Exception as e:
                print(f"  ERROR: Failed to archive current deployment: {e}")
                raise RuntimeError(f"Failed to archive current deployment, aborting to prevent data loss: {e}")

        # Only delete after successful archive
        shutil.rmtree(current_dir)

    current_dir.mkdir()

    # Write current state
    (current_dir / "registry.txt").write_text(image)
    (current_dir / "version.txt").write_text(version)
    (current_dir / "deployed.txt").write_text(
        f"timestamp: {utc_now_iso()}\n"
        f"build_id: {manifest.get('release', {}).get('build_id', 'unknown')}\n"
        f"platform: {manifest.get('build', {}).get('platform', 'unknown')}\n"
    )

    return ocean_project


def generate_deployment_config(ocean_path: Path, project_name: str, image: str):
    """Generate deployment.yaml for the project."""

    current_dir = ocean_path / "current"

    # Kubernetes deployment
    k8s_deployment = f"""apiVersion: apps/v1
kind: Deployment
metadata:
  name: {project_name}
  labels:
    app: {project_name}
spec:
  replicas: 2
  selector:
    matchLabels:
      app: {project_name}
  template:
    metadata:
      labels:
        app: {project_name}
    spec:
      containers:
        - name: {project_name}
          image: {image}
          ports:
            - containerPort: 8000
          resources:
            limits:
              memory: "256Mi"
              cpu: "500m"
---
apiVersion: v1
kind: Service
metadata:
  name: {project_name}
spec:
  selector:
    app: {project_name}
  ports:
    - port: 80
      targetPort: 8000
  type: ClusterIP
"""

    (current_dir / "deployment.yaml").write_text(k8s_deployment)

    # Docker Compose alternative
    compose = f"""version: '3.8'
services:
  {project_name}:
    image: {image}
    ports:
      - "8000:8000"
    restart: unless-stopped
"""

    (current_dir / "docker-compose.yaml").write_text(compose)


def rollback(ocean_path: Path, target_version: str) -> bool:
    """Rollback to a previous version."""

    ocean_path = ocean_path.resolve()
    project_name = ocean_path.name

    current_dir = ocean_path / "current"
    history_dir = ocean_path / "history"

    # Normalize version
    if not target_version.startswith('v'):
        target_version = f'v{target_version}'

    target_dir = history_dir / target_version

    if not target_dir.exists():
        print(f"Error: Version {target_version} not found in history/")
        print(f"Available versions:")
        for v in sorted(history_dir.iterdir()):
            print(f"  - {v.name}")
        return False

    print(f"\n{'='*60}")
    print(f"ROLLING BACK {project_name} to {target_version}")
    print(f"{'='*60}\n")

    # Get current version
    current_version = "unknown"
    if (current_dir / "version.txt").exists():
        current_version = (current_dir / "version.txt").read_text().strip()

    # Archive current to history
    if current_dir.exists() and current_version != "unknown":
        archive_dir = history_dir / current_version
        if not archive_dir.exists():
            print(f"[1/3] Archiving current ({current_version}) to history/")
            shutil.copytree(current_dir, archive_dir)
        shutil.rmtree(current_dir)

    # Restore target version to current
    print(f"[2/3] Restoring {target_version} to current/")
    shutil.copytree(target_dir, current_dir)

    # Update deployed timestamp
    deployed_path = current_dir / "deployed.txt"
    deployed_content = deployed_path.read_text() if deployed_path.exists() else ""
    deployed_content += f"\nrollback_timestamp: {utc_now_iso()}"
    deployed_content += f"\nrolled_back_from: {current_version}"
    deployed_path.write_text(deployed_content)

    print(f"[3/3] Rollback complete")

    image = (current_dir / "registry.txt").read_text().strip()
    print(f"\n{'='*60}")
    print(f"ROLLBACK COMPLETE")
    print(f"{'='*60}")
    print(f"\n  From:  {current_version}")
    print(f"  To:    {target_version}")
    print(f"  Image: {image}")
    print(f"\nTo deploy, apply the deployment config:")
    print(f"  kubectl apply -f {current_dir}/deployment.yaml")

    return True


def main():
    parser = argparse.ArgumentParser(
        description="Drydock Shipping System - Build, Release, and Ship with Oryx"
    )

    subparsers = parser.add_subparsers(dest="command", help="Commands")

    # Check command
    subparsers.add_parser("check", help="Check system readiness")

    # Detect command
    detect_parser = subparsers.add_parser("detect", help="Detect project platform")
    detect_parser.add_argument("project_path", help="Path to project")

    # Build command
    build_parser = subparsers.add_parser("build", help="Build project (dist only)")
    build_parser.add_argument("project_path", help="Path to project")
    build_parser.add_argument("--output", "-o", help="Output directory")
    build_parser.add_argument("--platform", "-p", help="Force platform")

    # Release command
    release_parser = subparsers.add_parser("release", help="Build and stage to Release/")
    release_parser.add_argument("project_path", help="Path to project in Projects/")
    release_parser.add_argument("--version", "-v", required=True, help="Release version (e.g., v1.0.0)")
    release_parser.add_argument("--platform", "-p", help="Force platform")

    # Ship command
    ship_parser = subparsers.add_parser("ship", help="Ship release to Ocean")
    ship_parser.add_argument("release_path", help="Path to release in Release/")
    ship_parser.add_argument("--registry", "-r", required=True, help="Container registry URL")
    ship_parser.add_argument("--tag", "-t", help="Override version tag")

    # Rollback command
    rollback_parser = subparsers.add_parser("rollback", help="Rollback to previous version")
    rollback_parser.add_argument("ocean_path", help="Path to project in Ocean/")
    rollback_parser.add_argument("--to", required=True, help="Target version (e.g., v1.0.0)")

    # Status command
    status_parser = subparsers.add_parser("status", help="Show Ocean deployment status")
    status_parser.add_argument("project", nargs="?", help="Project name (optional)")

    args = parser.parse_args()

    if args.command == "check":
        print("Drydock Shipping System Status")
        print("=" * 40)

        if not check_docker():
            print("  Docker:     NOT FOUND")
            print("\nInstall Docker: https://docker.com")
            sys.exit(1)
        print("  Docker:     OK")

        if not check_oryx_image():
            print(f"  Oryx Image: NOT FOUND")
            if pull_oryx_image():
                print("  Oryx Image: OK (pulled)")
            else:
                print("  Oryx Image: FAILED")
                sys.exit(1)
        else:
            print("  Oryx Image: OK")

        print(f"  Release/:   {RELEASE_DIR}")
        print(f"  Ocean/:     {OCEAN_DIR}")
        print("\nShipping system ready!")

    elif args.command == "detect":
        if not check_docker() or not check_oryx_image():
            print("Error: Run 'check' first")
            sys.exit(1)

        result = detect_platform(Path(args.project_path))
        if result.get("platforms"):
            print("\nDetected platforms:")
            for p in result["platforms"]:
                print(f"  - {p['platform']}: {p.get('version', 'unknown')}")
        else:
            print("\nNo platforms detected")

    elif args.command == "build":
        if not check_docker() or not check_oryx_image():
            print("Error: Run 'check' first")
            sys.exit(1)

        output = Path(args.output) if args.output else None
        result = build_project(Path(args.project_path), output, platform=args.platform)

        if result.success:
            print(f"\nBuild successful: {result.output_path}")
        else:
            print(f"\nBuild failed: {result.error}")
            sys.exit(1)

    elif args.command == "release":
        if not check_docker() or not check_oryx_image():
            print("Error: Run 'check' first")
            sys.exit(1)

        result = release_project(
            Path(args.project_path),
            args.version,
            platform=args.platform
        )

        if not result.success:
            print(f"\nRelease failed: {result.error}")
            sys.exit(1)

    elif args.command == "ship":
        if not check_docker():
            print("Error: Docker required")
            sys.exit(1)

        result = ship_to_ocean(
            Path(args.release_path),
            args.registry,
            tag=args.tag
        )

        if not result.success:
            print(f"\nShip failed: {result.error}")
            sys.exit(1)

    elif args.command == "rollback":
        if not rollback(Path(args.ocean_path), args.to):
            sys.exit(1)

    elif args.command == "status":
        print("\nOcean Deployment Status")
        print("=" * 60)

        if args.project:
            projects = [OCEAN_DIR / args.project]
        else:
            projects = [p for p in OCEAN_DIR.iterdir() if p.is_dir() and not p.name.startswith('.')]

        for project_dir in sorted(projects):
            if not project_dir.is_dir():
                continue

            current = project_dir / "current"
            if not current.exists():
                continue

            name = project_dir.name
            version = (current / "version.txt").read_text().strip() if (current / "version.txt").exists() else "?"
            image = (current / "registry.txt").read_text().strip() if (current / "registry.txt").exists() else "?"

            history = project_dir / "history"
            history_count = len(list(history.iterdir())) if history.exists() else 0

            print(f"\n{name}")
            print(f"  Current:  {version}")
            print(f"  Image:    {image}")
            print(f"  History:  {history_count} versions")

    else:
        parser.print_help()


if __name__ == "__main__":
    main()

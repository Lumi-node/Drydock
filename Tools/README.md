# Drydock Tools

Utilities for analyzing, extracting, scaffolding, building, and shipping projects.

## Directory Structure

```
Tools/
├── intake/             # Project intake tools
├── analyzers/          # Code analysis tools
├── extractors/         # Component extraction tools
├── scaffolders/        # Project scaffolding tools
├── validators/         # Validation tools
├── builders/           # Build and ship tools (Oryx, containerd)
└── shippers/           # Artifact shipping tools
```

## Quick Reference

### Intake

| Tool | Purpose | Usage |
|------|---------|-------|
| `git_intake.py` | Bring projects into Drydock | `python intake/git_intake.py <url_or_path> [--shallow] [--analyze]` |

### Analyzers

| Tool | Purpose | Usage |
|------|---------|-------|
| `structure_analyzer.py` | Map project structure | `python analyzers/structure_analyzer.py <path>` |
| `dependency_analyzer.py` | Map imports/dependencies | `python analyzers/dependency_analyzer.py <path>` |
| `platform_detector.py` | Detect project platforms (Oryx-style) | `python analyzers/platform_detector.py <path>` |
| `git_analyzer.py` | Analyze git history for extraction insights | `python analyzers/git_analyzer.py <path> [--days 365]` |

### Extractors

| Tool | Purpose | Usage |
|------|---------|-------|
| `component_extractor.py` | Extract component files | `python extractors/component_extractor.py --config <plan.yaml>` |
| `interface_extractor.py` | Extract interfaces only | `python extractors/interface_extractor.py <path> <class>` |

### Scaffolders

| Tool | Purpose | Usage |
|------|---------|-------|
| `project_scaffolder.py` | Create new project structure | `python scaffolders/project_scaffolder.py --name <name>` |
| `module_scaffolder.py` | Create module boilerplate | `python scaffolders/module_scaffolder.py --name <name>` |

### Validators

| Tool | Purpose | Usage |
|------|---------|-------|
| `extraction_validator.py` | Validate extracted component | `python validators/extraction_validator.py <path>` |
| `import_validator.py` | Check for broken imports | `python validators/import_validator.py <path>` |

### Builders

| Tool | Purpose | Usage |
|------|---------|-------|
| `oryx_builder.py` | Build & ship with Oryx (Docker) | `python builders/oryx_builder.py build <path>` |
| `containerd_builder.py` | Build & ship with containerd (Docker-free) | `python builders/containerd_builder.py build <path> -v <ver>` |

See `builders/README.md` for detailed documentation.

## Workflow Integration

```
┌─────────────────────────────────────────────────────────────────────────┐
│                         DRYDOCK WORKFLOW                                │
│                                                                         │
│  INTAKE        ANALYSIS        EXTRACTION     ASSEMBLY    RELEASE  SHIP │
│                                                                         │
│  git_intake ─▶ structure_analyzer ─▶ extractors ─▶ Projects/ ─▶ Release/ │
│               dependency_analyzer                   scaffolders     │    │
│               platform_detector                                    ↓    │
│               git_analyzer                          oryx_builder (Docker)│
│                                                     containerd_builder   │
│                                                                    ↓    │
│                                                              Ocean/     │
└─────────────────────────────────────────────────────────────────────────┘
```

## Requirements

### Core Tools
```bash
pip install pathlib pyyaml
```

### Platform Detection (Python 3.11+)
```bash
# tomllib is built-in for Python 3.11+
# For older versions:
pip install tomli
```

### Builders (Oryx - Docker)
```bash
# Requires Docker
docker pull mcr.microsoft.com/oryx/build:latest
```

### Builders (containerd - Docker-free)
```bash
# Requires containerd running
sudo systemctl start containerd
# Optional: BuildKit for Dockerfile-based builds
# https://github.com/moby/buildkit
```

## Adding New Tools

1. Place in appropriate category folder
2. Follow naming convention: `{action}_{target}.py`
3. Include docstring with usage
4. Update this README

## Tool Categories

### Intake
Tools that bring external projects into the Drydock for analysis.
- Input: Git URL or local path
- Output: Project in `_intake/`, analysis folder in `_analysis/`

### Analyzers
Tools that examine projects and produce reports without modifying anything.
- Input: Project path
- Output: Reports (markdown, JSON)

### Extractors
Tools that pull components out of projects with clean boundaries.
- Input: Project path + extraction config
- Output: Extracted component in `_extraction/`

### Scaffolders
Tools that create new project/module structures.
- Input: Name + type
- Output: New project in `Projects/`

### Validators
Tools that verify extracted components or assembled projects.
- Input: Component/project path
- Output: Validation report

### Builders
Tools that build assembled projects into deployable artifacts.
- Input: Project path
- Output: Built artifacts (dist/, container images)

### Shippers
Tools that push artifacts to registries or deployment targets.
- Input: Built artifact path
- Output: Deployed artifact

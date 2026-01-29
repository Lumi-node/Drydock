# StartHere - Drydock Documentation

## What is Drydock?

Drydock is a dedicated workspace for large-scale software architecture work. It provides:

1. **Structured intake** of existing projects
2. **Analysis tools** for understanding architectures
3. **Extraction workflows** for pulling out components
4. **Assembly space** for building new projects
5. **Release staging** for build preparation
6. **Shipping** to production (Ocean) with rollback support
7. **Experimentation area** for prototypes

## Directory Structure

```
Drydock/
│
├── StartHere/                  # YOU ARE HERE
│   ├── README.md               # This file
│   ├── guides/                 # How-to guides
│   │   ├── intake-workflow.md
│   │   ├── analysis-workflow.md
│   │   ├── extraction-workflow.md
│   │   └── assembly-workflow.md
│   └── templates/              # Document templates
│       ├── project-analysis.md
│       ├── component-map.md
│       └── extraction-plan.md
│
├── Ship_Yard/                  # Incoming projects
│   ├── _intake/                # Raw project clones (READ-ONLY)
│   │   └── {project-name}/     # e.g., semantic-kernel/
│   │
│   ├── _analysis/              # Analysis documents
│   │   └── {project-name}/     # e.g., semantic-kernel/
│   │       ├── overview.md
│   │       ├── architecture.md
│   │       ├── components/
│   │       │   ├── {component}.md
│   │       │   └── ...
│   │       └── dependencies.md
│   │
│   └── _extraction/            # Extracted components
│       └── {project-name}/     # e.g., semantic-kernel/
│           └── {component}/    # e.g., kernel-core/
│               ├── README.md
│               ├── src/
│               └── tests/
│
├── Tools/                      # Drydock utilities
│   ├── intake/                 # Project intake tools
│   ├── analyzers/              # Code analysis tools
│   ├── extractors/             # Component extraction tools
│   ├── scaffolders/            # Project scaffolding tools
│   ├── validators/             # Validation tools
│   ├── builders/               # Build and ship tools (Oryx, containerd)
│   └── shippers/               # Artifact shipping tools
│
├── Projects/                   # New projects being built
│   └── {project-name}/         # e.g., dynakernel/
│       ├── README.md
│       ├── docs/
│       │   ├── vision.md
│       │   ├── architecture.md
│       │   └── decisions/      # ADRs
│       ├── src/
│       └── tests/
│
├── Release/                    # Launch preparation dock
│   └── {project-name}/         # e.g., dynakernel/
│       ├── dist/               # Built artifacts
│       ├── Dockerfile          # Container definition
│       └── manifest.toml       # Build metadata
│
├── Ocean/                      # Deployed fleet registry
│   └── {project-name}/         # e.g., dynakernel/
│       ├── current/            # Active deployment
│       └── history/            # Previous versions
│           ├── v1.0.0/
│           └── v0.9.0/
│
└── Workbench/                  # Experiments
    ├── experiments/            # Named experiments
    ├── prototypes/             # Quick prototypes
    └── scratch/                # Temporary work
```

## Naming Conventions

### Files

| Type | Convention | Example |
|------|------------|---------|
| Documentation | `kebab-case.md` | `component-map.md` |
| Python modules | `snake_case.py` | `dag_builder.py` |
| Python classes | `PascalCase` | `DagBuilder` |
| Analysis docs | `{subject}.md` | `kernel.md` |

### Folders

| Type | Convention | Example |
|------|------------|---------|
| System folders | `_prefix` | `_intake/`, `_analysis/` |
| Project folders | `kebab-case` | `semantic-kernel/` |
| Component folders | `kebab-case` | `kernel-core/` |
| Category folders | `lowercase` | `analyzers/`, `extractors/` |

### Avoiding Conflicts

1. **Never duplicate names** across different purposes
2. **Prefix system folders** with `_` to sort them first
3. **Use project namespacing** in analysis/extraction folders
4. **Date-prefix experiments** if needed: `2025-01-29-filter-poc/`

## Workflows

### 1. Intake Workflow

```
External Project
      │
      ▼
┌─────────────────┐
│  Clone/Copy to  │
│  _intake/       │
│  (READ-ONLY)    │
└─────────────────┘
      │
      ▼
┌─────────────────┐
│  Create folder  │
│  in _analysis/  │
└─────────────────┘
```

**Rules:**
- NEVER modify files in `_intake/`
- Clone with `--depth 1` for large repos (unless you need history)
- Symlink if project is local and you want live reference

### 2. Analysis Workflow

```
_intake/{project}/
      │
      ▼
┌─────────────────┐
│  Run analyzers  │
│  from Tools/    │
└─────────────────┘
      │
      ▼
┌─────────────────┐
│  Document in    │
│  _analysis/     │
└─────────────────┘
```

**Deliverables:**
- `overview.md` - What is this project?
- `architecture.md` - How is it structured?
- `components/{name}.md` - Deep dive on each component
- `dependencies.md` - Internal and external deps

### 3. Extraction Workflow

```
_analysis/{project}/
      │
      ▼
┌─────────────────┐
│  Identify       │
│  components to  │
│  extract        │
└─────────────────┘
      │
      ▼
┌─────────────────┐
│  Use extractors │
│  to pull code   │
└─────────────────┘
      │
      ▼
┌─────────────────┐
│  Place in       │
│  _extraction/   │
└─────────────────┘
```

**Rules:**
- Each extracted component gets its own folder
- Include README explaining what was extracted
- Include minimal dependencies only
- Write tests to verify extraction works

### 4. Assembly Workflow

```
_extraction/{project}/{components}
      │
      ▼
┌─────────────────┐
│  Create new     │
│  project in     │
│  Projects/      │
└─────────────────┘
      │
      ▼
┌─────────────────┐
│  Copy/adapt     │
│  extracted      │
│  components     │
└─────────────────┘
      │
      ▼
┌─────────────────┐
│  Build new      │
│  integrations   │
└─────────────────┘
```

### 5. Release Workflow

```
Projects/{project}/
      │
      ▼
┌─────────────────┐
│  Build with     │
│  oryx_builder   │
│  or containerd  │
└─────────────────┘
      │
      ▼
┌─────────────────┐
│  Stage to       │
│  Release/       │
│  (versioned)    │
└─────────────────┘
```

**Commands:**
```bash
# Build + stage to Release/
python Tools/builders/oryx_builder.py release Projects/my-app --version v1.0.0
# Or Docker-free:
python Tools/builders/containerd_builder.py release Projects/my-app --version v1.0.0
```

### 6. Ship & Rollback Workflow

```
Release/{project}/
      │
      ▼
┌─────────────────┐
│  Ship to Ocean  │
│  (push + track) │
└─────────────────┘
      │
      ▼
Ocean/{project}/current/
      │
      ▼  (if needed)
┌─────────────────┐
│  Rollback to    │
│  previous ver   │
└─────────────────┘
```

**Commands:**
```bash
# Ship to production
python Tools/builders/oryx_builder.py ship Release/my-app --registry ghcr.io/org

# View fleet status
python Tools/builders/oryx_builder.py status

# Rollback
python Tools/builders/oryx_builder.py rollback Ocean/my-app --to v0.9.0
```

**Rules:**
- Ocean keeps full deployment history for rollback
- Each version is archived before being replaced
- Use `status` command to see all deployed projects

## File Size Guidelines

| File Type | Max Lines | If Exceeded |
|-----------|-----------|-------------|
| Documentation | 300 | Split into sections |
| Python module | 300 | Extract classes/functions |
| Analysis doc | 200 | Split by component |
| Config files | 100 | Use includes/imports |

## Tools Reference

See `Tools/README.md` for available utilities.

## Getting Help

- Check `guides/` for detailed workflows
- Check `templates/` for document starters
- Workbench is for trying things out safely

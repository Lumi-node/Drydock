# Drydock

A large-scale staging environment for deconstructing, analyzing, and reconstructing software architectures.

## Philosophy

Like a naval drydock where ships are brought in for major overhauls, this workspace is designed for:

- **Decompartmentalization** - Breaking down large projects into understandable components
- **Analysis** - Mapping architectures, dependencies, and interfaces
- **Extraction** - Pulling out reusable pieces with clean boundaries
- **Synthesis** - Building new projects from extracted and original components
- **Shipping** - Releasing assembled projects back to the Ocean (production)

## The Complete Lifecycle

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                         THE DRYDOCK LIFECYCLE                               │
│                                                                             │
│    OCEAN                    DRYDOCK                            OCEAN        │
│  (upstream)               (your yard)                       (downstream)    │
│                                                                             │
│  ┌─────────┐     ┌───────────────────────────────────┐     ┌─────────┐     │
│  │Microsoft│     │                                   │     │  Your   │     │
│  │ GitHub  │ ──▶ │  INTAKE → WORK → RELEASE → SHIP  │ ──▶ │  Prod   │     │
│  │ etc.    │     │                                   │     │ Deploy  │     │
│  └─────────┘     └───────────────────────────────────┘     └─────────┘     │
│                                                                             │
│  Ships arrive    Ships get rebuilt with new parts      Ships return to sea │
│  for overhaul                                          as new vessels      │
│                                                                             │
└─────────────────────────────────────────────────────────────────────────────┘
```

## Structure

```
Drydock/
├── StartHere/          # Documentation, guides, templates
├── Ship_Yard/          # Incoming projects for decomposition
│   ├── _intake/        # Raw project clones (READ-ONLY)
│   ├── _analysis/      # Analysis documents
│   └── _extraction/    # Extracted components
├── Tools/              # Utilities for drydock operations
│   ├── intake/         # Project intake tools
│   ├── analyzers/      # Code analysis tools
│   ├── extractors/     # Component extraction tools
│   ├── scaffolders/    # Project scaffolding tools
│   ├── validators/     # Validation tools
│   ├── builders/       # Build and ship tools (Oryx, containerd)
│   └── shippers/       # Artifact shipping tools
├── Projects/           # New projects being assembled
├── Workbench/          # Experiments and prototypes
├── Release/            # Launch preparation dock
└── Ocean/              # Deployed fleet registry
```

## Quick Start

### 1. Intake - Bring in a ship for overhaul
```bash
# Using git_intake (recommended - auto-creates analysis folder)
python Tools/intake/git_intake.py https://github.com/microsoft/oryx --shallow --analyze

# Or manual clone
cd Ship_Yard/_intake
git clone --depth 1 https://github.com/microsoft/oryx
```

### 2. Analyze - Inspect the ship
```bash
python Tools/analyzers/structure_analyzer.py Ship_Yard/_intake/oryx
python Tools/analyzers/platform_detector.py Ship_Yard/_intake/oryx
```

### 3. Extract - Salvage useful parts
```bash
# Document in Ship_Yard/_analysis/oryx/
# Extract to Ship_Yard/_extraction/oryx/
```

### 4. Assemble - Build new ship
```bash
python Tools/scaffolders/project_scaffolder.py --name my-new-project
# Copy components from _extraction/ into Projects/my-new-project/
```

### 5. Release - Prepare for launch
```bash
python Tools/builders/oryx_builder.py release Projects/my-new-project --version v1.0.0
# Review Release/my-new-project/
```

### 6. Ship - Launch to Ocean
```bash
python Tools/builders/oryx_builder.py ship Release/my-new-project --registry ghcr.io/myorg
# Deployed! Check Ocean/my-new-project/current/
```

### 7. Rollback - Return to safe harbor (if needed)
```bash
python Tools/builders/oryx_builder.py rollback Ocean/my-new-project --to v0.9.0
```

## Workflow Diagram

```
Ship_Yard/_intake/           Ship_Yard/_analysis/         Ship_Yard/_extraction/
┌──────────────────┐        ┌──────────────────┐         ┌──────────────────┐
│ oryx/            │   ──▶  │ oryx/            │   ──▶   │ oryx/            │
│ semantic-kernel/ │        │   overview.md    │         │   detector/      │
│ dynabots/        │        │   architecture.md│         │   interfaces/    │
└──────────────────┘        │   components/    │         └──────────────────┘
     (read-only)            └──────────────────┘              (parts)
                                                                  │
                                                                  ▼
Projects/                   Release/                      Ocean/
┌──────────────────┐        ┌──────────────────┐         ┌──────────────────┐
│ dynakernel/      │   ──▶  │ dynakernel/      │   ──▶   │ dynakernel/      │
│   src/           │        │   dist/          │         │   current/       │
│   tests/         │        │   Dockerfile     │         │   history/       │
│   docs/          │        │   manifest.toml  │         │     v1.0.0/      │
└──────────────────┘        └──────────────────┘         │     v0.9.0/      │
   (assembled)                 (staged)                  └──────────────────┘
                                                            (deployed)
```

## Conventions

- **No fat files** - Keep files focused, <300 lines preferred
- **No overlapping names** - Each file/folder has a unique, clear purpose
- **Clear delineation** - Operations are separated into distinct phases
- **Immutable sources** - Never modify files in `_intake/`
- **History preserved** - Ocean keeps deployment history for rollback

## Current Projects

| Project | Status | Description |
|---------|--------|-------------|
| DynaKernel | Planning | SK + DynaBots fusion |

## Tools Quick Reference

| Tool | Category | Purpose |
|------|----------|---------|
| `git_intake.py` | Intake | Bring projects into Drydock (clone/link + auto-analyze) |
| `structure_analyzer.py` | Analyzer | Map project file structure |
| `dependency_analyzer.py` | Analyzer | Map imports and dependencies |
| `platform_detector.py` | Analyzer | Detect project platforms (Oryx-style) |
| `git_analyzer.py` | Analyzer | Analyze git history for extraction insights |
| `project_scaffolder.py` | Scaffolder | Create new project structure |
| `oryx_builder.py` | Builder | Build, release, ship, rollback (Docker) |
| `containerd_builder.py` | Builder | Build, release, ship, rollback (Docker-free) |

## Shipping Commands

```bash
# Check system readiness
python Tools/builders/oryx_builder.py check

# Build only (no staging)
python Tools/builders/oryx_builder.py build Projects/my-app

# Release (build + stage)
python Tools/builders/oryx_builder.py release Projects/my-app --version v1.0.0

# Ship to production
python Tools/builders/oryx_builder.py ship Release/my-app --registry ghcr.io/org

# View fleet status
python Tools/builders/oryx_builder.py status

# Rollback
python Tools/builders/oryx_builder.py rollback Ocean/my-app --to v0.9.0
```

---

*"Ships in harbor are safe, but that's not what ships are built for."*

*Created: 2025-01-29*

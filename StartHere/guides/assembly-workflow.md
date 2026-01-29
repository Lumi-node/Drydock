# Assembly Workflow

How to build new projects from extracted components.

## Overview

Assembly combines extracted components with new code to create new projects.

## Steps

### 1. Create Project

```bash
python Tools/scaffolders/project_scaffolder.py \
  --name {project-name} \
  --type python \
  --output Projects/
```

Or manually:

```bash
mkdir -p Projects/{project-name}/{docs,src,tests}
```

### 2. Define Vision

Create `Projects/{project}/docs/vision.md`:

- What are we building?
- Why? (motivation)
- Key principles
- Success criteria

### 3. Design Architecture

Create `Projects/{project}/docs/architecture.md`:

- Layer diagram
- Component responsibilities
- Data flow
- Integration points

### 4. Import Extracted Components

Copy from extraction:

```bash
cp -r Ship_Yard/_extraction/{source}/{component}/src/* \
  Projects/{project}/src/{target}/
```

### 5. Write Integration Code

Build the glue that connects:
- Extracted components to each other
- Extracted components to new code
- New interfaces and abstractions

### 6. Document Decisions

Create ADRs in `Projects/{project}/docs/decisions/`:

```
001-{decision-title}.md
002-{decision-title}.md
```

### 7. Iterate

- Prototype in `Workbench/` first
- Move proven code to `Projects/`
- Refactor as patterns emerge

## Project Structure

```
Projects/{project}/
├── README.md               # Project overview
├── docs/
│   ├── vision.md           # Why we're building this
│   ├── architecture.md     # How it's structured
│   └── decisions/          # ADRs
│       ├── 001-*.md
│       └── ...
├── src/
│   └── {package}/
│       ├── __init__.py
│       └── ...
├── tests/
│   ├── unit/
│   └── integration/
├── pyproject.toml          # Or setup.py
└── requirements.txt
```

## Rules

1. **Vision first** - Know what you're building before coding
2. **Document decisions** - ADRs prevent rehashing debates
3. **Test early** - Don't accumulate untested code
4. **Iterate small** - Many small changes > few big changes

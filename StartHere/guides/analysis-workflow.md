# Analysis Workflow

How to analyze a project's architecture and components.

## Overview

Analysis produces documentation that enables informed extraction decisions.

## Steps

### 1. Run Structure Analysis

```bash
python Tools/analyzers/structure_analyzer.py Ship_Yard/_intake/{project}
```

This produces:
- Directory tree
- File type distribution
- Size analysis

### 2. Run Dependency Analysis

```bash
python Tools/analyzers/dependency_analyzer.py Ship_Yard/_intake/{project}
```

This produces:
- Import graph
- External dependencies
- Internal coupling metrics

### 3. Document Architecture

Create `Ship_Yard/_analysis/{project}/architecture.md`:

- Layer diagram
- Component relationships
- Data flow
- Key abstractions

### 4. Document Each Component

For each major component, create `Ship_Yard/_analysis/{project}/components/{name}.md`:

- Purpose
- Public interface
- Dependencies (in and out)
- Extraction complexity

### 5. Create Component Map

Create `Ship_Yard/_analysis/{project}/component-map.md`:

- Visual map of all components
- Relationships and dependencies
- Extraction priority ranking

## Deliverables

| Document | Purpose |
|----------|---------|
| `overview.md` | What is this project? |
| `architecture.md` | How is it structured? |
| `components/{name}.md` | Deep dive per component |
| `component-map.md` | Visual relationship map |
| `dependencies.md` | All dependencies |

## Tips

- Start broad, then go deep
- Focus on interfaces, not implementation details
- Note anything surprising or non-obvious
- Mark components that are tightly coupled (hard to extract)

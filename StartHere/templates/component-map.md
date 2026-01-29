# Component Map: {PROJECT_NAME}

## Visual Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                     {LAYER NAME}                            │
│  ┌─────────┐  ┌─────────┐  ┌─────────┐  ┌─────────┐       │
│  │ Comp A  │  │ Comp B  │  │ Comp C  │  │ Comp D  │       │
│  └────┬────┘  └────┬────┘  └────┬────┘  └────┬────┘       │
└───────┼────────────┼────────────┼────────────┼─────────────┘
        │            │            │            │
        ▼            ▼            ▼            ▼
┌─────────────────────────────────────────────────────────────┐
│                     {LAYER NAME}                            │
│  ┌─────────┐  ┌─────────┐  ┌─────────┐                    │
│  │ Comp E  │  │ Comp F  │  │ Comp G  │                    │
│  └─────────┘  └─────────┘  └─────────┘                    │
└─────────────────────────────────────────────────────────────┘
```

## Component Inventory

### {Layer 1 Name}

| Component | Files | Lines | Deps In | Deps Out | Extract? |
|-----------|-------|-------|---------|----------|----------|
| {name} | {n} | {n} | {list} | {list} | Yes/No |

### {Layer 2 Name}

| Component | Files | Lines | Deps In | Deps Out | Extract? |
|-----------|-------|-------|---------|----------|----------|
| {name} | {n} | {n} | {list} | {list} | Yes/No |

## Dependency Graph

```
ComponentA ──────► ComponentB
    │                  │
    │                  ▼
    │            ComponentC
    │                  │
    ▼                  ▼
ComponentD ◄───── ComponentE
```

## Coupling Analysis

### Tightly Coupled (Hard to Extract)

- `ComponentA` ↔ `ComponentB`: {why}

### Loosely Coupled (Easy to Extract)

- `ComponentC`: {why}

## Extraction Order

Recommended order based on dependencies:

1. **{Component}** - No dependencies, foundation
2. **{Component}** - Depends only on #1
3. **{Component}** - Depends on #1, #2

## Notes

{Any additional observations about component relationships}

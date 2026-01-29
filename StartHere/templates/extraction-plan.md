# Extraction Plan: {COMPONENT_NAME}

## Source

| Attribute | Value |
|-----------|-------|
| **Project** | {source project} |
| **Component** | {component name} |
| **Location** | `{path/to/component}` |

## Purpose

{Why are we extracting this component?}

## Scope

### Files to Extract

```
{source}/
├── file1.py          # {purpose}
├── file2.py          # {purpose}
└── subdir/
    └── file3.py      # {purpose}
```

### Files to Exclude

- `{file}` - {reason}

## Dependencies

### Internal (from same project)

| Dependency | Required? | Action |
|------------|-----------|--------|
| `{module}` | Yes/No | Extract / Stub / Remove |

### External (pip packages)

| Package | Version | Required? |
|---------|---------|-----------|
| `{package}` | {version} | Yes/No |

## Modifications Required

### Must Change

1. **{file.py}**: {what to change and why}

### Should Change

1. **{file.py}**: {what to change and why}

### Nice to Have

1. **{file.py}**: {what to change and why}

## Interface Changes

### Current Interface

```python
# How it's used in the source project
{code example}
```

### Target Interface

```python
# How we want to use it
{code example}
```

## Test Strategy

### Tests to Copy

- `test_{name}.py`

### Tests to Write

- Integration test for {scenario}

### Validation Criteria

- [ ] All copied tests pass
- [ ] No import errors
- [ ] No references to non-extracted code
- [ ] Can be used independently

## Risks

| Risk | Likelihood | Impact | Mitigation |
|------|------------|--------|------------|
| {risk} | High/Med/Low | High/Med/Low | {mitigation} |

## Timeline

| Step | Estimated Effort |
|------|------------------|
| Copy files | - |
| Modify dependencies | - |
| Write tests | - |
| Validate | - |

---

*Plan Created: {date}*
*Created By: {name}*

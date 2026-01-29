# Extraction Workflow

How to extract components from analyzed projects.

## Overview

Extraction pulls specific components out of a project with clean boundaries.

## Steps

### 1. Review Analysis

Before extracting, ensure you have:
- Component documentation
- Dependency map
- Clear extraction boundaries

### 2. Plan Extraction

Create extraction plan:

```markdown
## Component: {name}

### Files to Extract
- path/to/file1.py
- path/to/file2.py

### Dependencies Required
- internal: module_a, module_b
- external: package_x, package_y

### Modifications Needed
- Remove coupling to X
- Abstract interface Y

### Test Strategy
- Unit tests to copy
- New integration tests needed
```

### 3. Create Extraction Folder

```bash
mkdir -p Ship_Yard/_extraction/{project}/{component}/src
mkdir -p Ship_Yard/_extraction/{project}/{component}/tests
```

### 4. Extract Files

```bash
python Tools/extractors/component_extractor.py \
  --source Ship_Yard/_intake/{project} \
  --component {component} \
  --output Ship_Yard/_extraction/{project}/{component}
```

Or manually copy with modifications.

### 5. Document Extraction

Create `Ship_Yard/_extraction/{project}/{component}/README.md`:

- What was extracted
- What was modified
- How to use it
- Dependencies

### 6. Validate Extraction

```bash
python Tools/validators/extraction_validator.py \
  Ship_Yard/_extraction/{project}/{component}
```

Checks:
- No broken imports
- Tests pass
- No references to non-extracted code

## Rules

1. **Extract minimally** - Only what you need
2. **Document changes** - What you modified from original
3. **Test independently** - Extracted code must work alone
4. **Clean interfaces** - No leaky abstractions

## Extraction Patterns

### Pattern: Interface Extraction
Extract just the abstract interface, implement separately.

### Pattern: Adapter Wrapper
Keep original code, wrap with new interface.

### Pattern: Full Extraction
Copy and modify to be standalone.

### Pattern: Inspired Rewrite
Use original as reference, write fresh.

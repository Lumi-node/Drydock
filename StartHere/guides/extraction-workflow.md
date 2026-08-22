# Extraction Workflow

How to extract components from analyzed projects using the real `drydock extract` command.

## Overview

Extraction takes a selection of files and materializes them as a standalone package with:
- Dependency closure automatically pulled in
- Imports rewritten for the new package structure
- Build files generated (`pyproject.toml`, `.gitignore`, etc.)
- Detailed extraction report and manifest
- Zero writes until you provide an output path (plan-only is the safe default)

## Steps

### 1. Identify Extraction Boundaries

Run boundary analysis to find safe extraction points:

```bash
python3 -m drydock.cli boundaries /path/to/project -o boundaries.json
```

Look for:
- **Clusters** with low `external_dep_count`
- **Bridge files** showing where boundaries are thin
- **Extraction risk** level for each cluster

### 2. Plan the Extraction (Safe)

Plan mode shows what will happen without writing anything.

**By directory:**
```bash
python3 -m drydock.cli extract /path/to/project --dir component_path
```

**By cluster ID:**
```bash
python3 -m drydock.cli extract /path/to/project --cluster 0
```

**By explicit files:**
```bash
python3 -m drydock.cli extract /path/to/project --files src/core.py,src/api.py
```

**View as markdown (more readable):**
```bash
python3 -m drydock.cli extract /path/to/project --dir component_path --markdown
```

The plan will show:
- **Selected files** — What you asked for
- **Pulled by closure** — Dependencies automatically included
- **Issues** — Blocking errors (must resolve) and warnings (should review)
- **Safety verdict** — "Safe to extract: Yes/No"

### 3. Review the Plan

Critical things to check:

1. **Closure size** — If closure pulls in many files you didn't expect, that's tight coupling. Extraction may succeed but the result won't be independent.

2. **Blocking issues** — Errors that must be resolved before extraction. Usually means you selected files with external dependencies.

3. **Warnings** — About external code that imports what you're extracting (it will break in the source project after extraction).

If you see problems:
- Use `--no-closure` to see what breaks if you extract _only_ your selection
- Expand your selection to include more files
- Run boundaries again to find a better cut point

### 4. Execute the Extraction

Once the plan is safe, provide an output path to materialize the package:

```bash
python3 -m drydock.cli extract /path/to/project \
  --dir component_path \
  --component mycomponent \
  -o /output/location
```

The command will:
1. Stage all selected and closure files
2. Rewrite imports to match the new package structure
3. Generate build files (`pyproject.toml`, `.gitignore`, etc.)
4. Write documentation (`README.md`, `EXTRACTION.md`)
5. Create a manifest for traceability

### 5. Verify the Extraction

Check what was generated:

```bash
tree /output/location -L 2
```

You should see:
- `README.md` — Auto-generated documentation
- `EXTRACTION.md` — Detailed plan and metadata
- `drydock-manifest.json` — Source commit and file mapping
- `pyproject.toml` (Python), `go.mod` (Go), `package.json` (JS), etc.
- `<component>/` — The actual source code

### 6. Fix Generated Files (Required)

Before publishing or using, you **must** update:

**pyproject.toml (Python):**
- Add proper version: `version = "0.1.0"` → `"1.0.0"` or semantic version
- Pin dependencies: `requires-python = "*"` → `">=3.10"`
- Add license: Add `license = {text = "Apache-2.0"}` or your choice
- Add author: Add `authors = [{name = "...", email = "..."}]`

**Imports:**
- If you see TypeScript path alias errors (`@/components`), update `tsconfig.json`
- If relative imports broke, update them manually or use `--copy-package-inits` during extraction

**Optional:**
- Add a proper `README.md` (replace the auto-generated one)
- Add tests in a `tests/` folder
- Add documentation

### 7. Test the Extracted Package

Install and verify it works:

```bash
cd /output/location
pip install -e .           # For Python
npm install && npm test    # For JavaScript
go build ./...             # For Go
cargo build                # For Rust
```

Try importing the main API:

```bash
python3 -c "from mycomponent import MyClass; print(MyClass.__name__)"
```

## Example Workflow: Extracting Drydock's Language Parsers

```bash
cd /mnt/24TB_HDD/Drydock

# 1. Plan extraction of the langs directory
python3 -m drydock.cli extract . --dir drydock/langs --markdown

# Review the plan output...
# - 9 selected files (the language parsers)
# - 1 closure file (core/models.py - needed by the parsers)
# - 22 warnings (other code imports langs, so it will break there - OK)
# - Safe to extract: Yes

# 2. Execute extraction
python3 -m drydock.cli extract . \
  --dir drydock/langs \
  --component langpack \
  -o /tmp/langpack

# 3. Inspect what was created
tree /tmp/langpack

# 4. Fix pyproject.toml
# Add version, author, license (currently unpinned and unlicensed)

# 5. Test it
cd /tmp/langpack
pip install -e .
python3 -c "from langpack.langs import python_ast; print('Success!')"
```

## Advanced: Strict Closure (`--no-closure`)

When extracting an interface to reimplement:

```bash
python3 -m drydock.cli extract /path/to/project \
  --dir interfaces/ \
  --no-closure
```

This turns off automatic dependency pulling. Every unincluded import becomes a **blocking error**, showing you exactly what you need to reimplement.

## Advanced: Copy Original Package Inits

By default, Drydock synthesizes minimal `__init__.py` files (safer). To use originals:

```bash
python3 -m drydock.cli extract /path/to/project \
  --dir component_path \
  -o output \
  --copy-package-inits
```

This can increase closure size significantly (re-exporting `__init__.py` pulls the entire package).

## Rules

1. **Always plan first** — No `-o` means plan-only and safe
2. **Review closure** — Large closure = tight coupling, extraction may not be independent
3. **Address blocking issues** — The plan won't let you execute with unresolved errors
4. **Fix generated files** — Versions, licenses, and descriptions must be set before publishing
5. **Test extracted code** — Make sure imports work and all dependencies resolve

## See Also

- [Boundary Detector](../../docs/tools/boundary-detector.md) — Find safe extraction points
- [Extract Tool Reference](../../docs/tools/extract.md) — Complete flag reference
- [Extending Drydock](../../docs/extending.md) — Write custom import rewriters

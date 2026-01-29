# Release - Launch Preparation Dock

Ships that have been assembled in `Projects/` come here for final preparation before returning to the Ocean (production).

## Purpose

The Release dock is where:
- Build artifacts are staged
- Manifests are finalized
- Container images are prepared
- Final quality checks happen

## Structure

```
Release/
└── {project-name}/
    ├── dist/                    # Build artifacts (compiled code, bundles)
    ├── drydock-manifest.toml    # Complete provenance record
    ├── Dockerfile               # Runtime container blueprint
    └── release-notes.md         # What's in this release
```

## Workflow

```
Projects/{project}/
        │
        ▼ oryx_builder.py build
        │
Release/{project}/
        │
        ├── (1) Build artifacts land in dist/
        ├── (2) Manifest generated with provenance
        ├── (3) Dockerfile generated for runtime
        ├── (4) Manual review / QA
        │
        ▼ oryx_builder.py ship
        │
Ocean/{project}/current/
```

## Commands

```bash
# Build and stage to Release/
python Tools/builders/oryx_builder.py release ../Projects/my-app

# Review what's staged
ls Release/my-app/

# Ship to ocean (production)
python Tools/builders/oryx_builder.py ship Release/my-app --registry ghcr.io/myorg
```

## Manifest Format

Each release includes a `drydock-manifest.toml`:

```toml
[release]
project = "dynakernel"
version = "1.0.0"
date = "2025-01-29T15:30:00Z"
build_id = "abc123"

[build]
platform = "python"
platform_version = "3.12"
oryx_version = "0.2.0"
build_duration_seconds = 45.2

[provenance]
# Where did the components come from?

[[provenance.components]]
name = "kernel-core"
source_project = "semantic-kernel"
extraction_date = "2025-01-28"
original_path = "python/semantic_kernel/kernel"

[[provenance.components]]
name = "bot-framework"
source_project = "dynabots"
extraction_date = "2025-01-27"
original_path = "src/framework"

[artifacts]
dist_path = "dist/"
image_name = "ghcr.io/myorg/dynakernel"
image_tag = "1.0.0"
dockerfile = "Dockerfile"
```

## Quality Gates

Before shipping to Ocean, verify:

- [ ] All tests pass
- [ ] Manifest is complete
- [ ] Version is incremented
- [ ] Release notes written
- [ ] Security scan clean

## Cleanup

Old releases can be archived or deleted:

```bash
# Archive old release
mv Release/my-app Release/.archive/my-app-v0.9.0

# Or delete
rm -rf Release/my-app
```

The Ocean keeps the history, so Release/ is just staging.

---

*"Ships ready for sea, cargo loaded, crew aboard."*

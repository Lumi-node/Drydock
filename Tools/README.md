# Drydock CLI Tools

All Drydock tools are now available via the unified `drydock` CLI, installed with `pip install -e .`.

**Primary purpose:** Accelerate AI agents working with codebases. All analyzers output
JSON by default (machine-consumable) with optional `--markdown` for human review.

For backward compatibility, the old `Tools/analyzers/*.py` paths still work and print a deprecation notice.

## Directory Structure

```
Tools/
├── mcp_server.py       # MCP server (use analyzers from any AI assistant)
├── intake/             # Project intake tools
├── analyzers/          # Code analysis + AI context tools
├── builders/           # Build and ship tools (Oryx, containerd)
└── shippers/           # Artifact shipping tools

drydock/
├── extract/            # Component extraction (package extraction, import rewriting)
├── analyzers/          # All analysis tools
├── langs/              # Language-specific parsers (Python AST, JavaScript, Go, Rust, etc.)
└── core/               # Shared models and utilities
```

## MCP Server (AI Assistant Integration)

Use Drydock analyzers directly from Claude Code, Cursor, VS Code, or any MCP-compatible assistant.

```bash
# Install with MCP support
pip install -e ".[mcp]"
```

**Claude Code** (`~/.claude/settings.json`):
```json
{
  "mcpServers": {
    "drydock": {
      "command": "python",
      "args": ["-m", "drydock.mcp"]
    }
  }
}
```

**VS Code** (`.vscode/mcp.json`):
```json
{
  "servers": {
    "drydock": {
      "command": "python",
      "args": ["-m", "drydock.mcp"]
    }
  }
}
```

**Available MCP tools:**

| Tool | What it does |
|------|-------------|
| `drydock_context` | One-shot full analysis (runs all analyzers) |
| `drydock_codemap` | Map files, classes, functions, entry points |
| `drydock_boundaries` | Find component clusters and extraction risks |
| `drydock_extract` | Extract component as standalone package (plan-only by default) |
| `drydock_architecture` | Analyze architectural principles and design facts |
| `drydock_dependencies` | Map external and internal dependencies |
| `drydock_interfaces` | Extract public API surfaces |
| `drydock_structure` | File counts, types, sizes, depth |
| `drydock_platforms` | Detect runtimes (Node, Python, Rust, Go, .NET) |
| `drydock_git` | Analyze git history for extraction stability and risk |
| `drydock_catalog_ingest` | Ingest a repository into your component library |
| `drydock_catalog_list` | List repositories in your catalog |
| `drydock_catalog_components` | List extracted and detected components |
| `drydock_catalog_facts` | Get architectural facts from ingested repos |
| `drydock_catalog_search` | Full-text search across your catalog |

## Quick Reference

### The One-Shot Command

```bash
# Generate a complete AI-ready context for any project:
python3 -m drydock.cli context <project_path> --output context.json

# Or human-readable:
python3 -m drydock.cli context <project_path> --markdown --output context.md
```

This runs ALL analyzers and compiles a single document an AI agent can consume
to fully understand a project. Use this first, then drill into specifics.

### All Analyzers & Tools

| Tool | What it answers | Default Output |
|------|----------------|---|
| `context` | **Everything** (runs all analyzers) | JSON |
| `codemap` | "What's in this codebase?" | JSON |
| `interfaces` | "What does each module expose?" | JSON |
| `boundaries` | "Where should I cut?" | JSON |
| `extract` | "Create standalone package from selection" | JSON (plan), Files (execute) |
| `architecture` | "What are the design principles?" | JSON |
| `dependencies` | "What depends on what?" | JSON |
| `structure` | "How big/deep is this?" | JSON |
| `platforms` | "What platforms/runtimes?" | JSON |
| `git` | "What's stable/volatile?" | JSON |
| `catalog` | Build and search your library of ingested projects | JSON/Markdown |

Add `--markdown` or `-m` to any command for human-readable output. Extract defaults to plan-only (no writes) unless you provide `-o`. Catalog commands use `drydock catalog <subcommand>`.

### Usage Patterns

```bash
# Full context (one-shot, best for AI agents)
python3 -m drydock.cli context /path/to/project -o context.json

# Quick code map
python3 -m drydock.cli codemap /path/to/project -o codemap.json

# Just the public interfaces
python3 -m drydock.cli interfaces /path/to/project -o interfaces.json

# Where to extract components (identify safe boundaries)
python3 -m drydock.cli boundaries /path/to/project -o boundaries.json

# Find plugin seams: contracts + their implementations (ranked by extractability)
python3 -m drydock.cli extract /path/to/project --list-seams --markdown

# Plan an extraction by directory (preview what will happen)
python3 -m drydock.cli extract /path/to/project --dir component_path --markdown

# Plan extraction of a plugin seam (contract + implementers)
python3 -m drydock.cli extract /path/to/project --seam path/to/contract.py

# Execute extraction (create standalone package)
python3 -m drydock.cli extract /path/to/project --dir component_path -o /output

# Architecture analysis (design principles and metrics)
python3 -m drydock.cli architecture /path/to/project --markdown

# External dependencies
python3 -m drydock.cli dependencies /path/to/project -o deps.json

# File structure overview (markdown for readability)
python3 -m drydock.cli structure /path/to/project --markdown

# Platform detection
python3 -m drydock.cli platforms /path/to/project -o platforms.json

# Git history analysis (needs full clone, not --depth 1)
python3 -m drydock.cli git /path/to/project --days 180

# Build your library: ingest and search across projects
python3 -m drydock.cli catalog ingest /path/to/project --store
python3 -m drydock.cli catalog list
python3 -m drydock.cli catalog search "Parser" --kind capability
python3 -m drydock.cli catalog diagram repo_id --kind layers --markdown

# List all available commands
python3 -m drydock.cli list
```

### Scaffolders

| Tool | Purpose | Usage |
|------|---------|-------|
| `project_scaffolder.py` | Create new project structure | `python scaffolders/project_scaffolder.py --name <name>` |

### Builders

| Tool | Purpose | Usage |
|------|---------|-------|
| `oryx_builder.py` | Build & ship with Oryx (Docker) | `python builders/oryx_builder.py build <path>` |
| `containerd_builder.py` | Build & ship with containerd (Docker-free) | `python builders/containerd_builder.py build <path>` |

See `builders/README.md` for detailed documentation.

## Language Support

All analyzers work across all supported languages. Language backends use AST analysis for Python and regex for others.

| Language | Extensions | Fidelity | Analysis |
|----------|-----------|----------|---|
| Python   | `.py`, `.pyi` | AST    | Full symbol extraction, import resolution, interfaces |
| JavaScript | `.js`, `.jsx`, `.mjs`, `.cjs` | Regex | Imports, exports, declarations |
| TypeScript | `.ts`, `.tsx`, `.mts`, `.cts` | Regex | Imports, exports, type declarations |
| Go       | `.go` | Regex | Imports, packages, public identifiers |
| Rust     | `.rs` | Regex | Use/mod declarations, public APIs |
| C#       | `.cs` | Regex | Using/namespace, public members |
| Java     | `.java` | Regex | Import/package, public classes/interfaces |

**Note:** AST backends see nested/conditional declarations. Regex backends work without additional dependencies.

## Workflow Integration

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                          DRYDOCK WORKFLOW                                   │
│                                                                             │
│  INTAKE      ANALYSIS            EXTRACTION       ASSEMBLY        SHIP     │
│                                                                             │
│  git_intake  context_compiler    extract          Projects/       oryx_    │
│      ▼        ├── codemap        (plan & run)    scaffolder      builder   │
│   (ready)    ├── interfaces                         │             ▼        │
│              ├── boundaries                         ▼           Ocean/     │
│              ├── dependencies    materializes  assembled         (fleet)   │
│              ├── platform        standalone     w/ parts                    │
│              └── git              packages                                  │
│                                                                             │
│                 (AI reviews)      (AI verifies)  (humans assemble)          │
└─────────────────────────────────────────────────────────────────────────────┘
```

## Design Principles

1. **JSON-first** - All tools default to JSON output for AI consumption
2. **Composable** - Each tool does one thing; context_compiler orchestrates all
3. **Fast** - Regex-based parsing for non-Python languages (no external deps)
4. **No external deps** - Pure Python stdlib only (ast, re, json, pathlib)
5. **Non-destructive** - Analyzers never modify the source project

## Adding New Tools

1. Place in appropriate category folder
2. Follow naming convention: `{action}_{target}.py`
3. Output JSON by default, support `--markdown` flag
4. Include docstring with usage
5. Update this README

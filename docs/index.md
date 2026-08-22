---
hide:
  - navigation
---

<p align="center">
  <img src="assets/Drydock.jpg" alt="Drydock Banner" width="100%"/>
</p>

# Drydock

**An agentic toolchest for deconstructing, analyzing, and reconstructing software architectures.**

<div class="grid cards" markdown>

-   :material-robot:{ .lg .middle } **MCP Server Included**

    ---

    Plug into Claude Code, Cursor, or VS Code. Your AI assistant gets
    architecture analysis as native tool calls.

    [:octicons-arrow-right-24: MCP Setup](getting-started/mcp-setup.md)

-   :material-language-python:{ .lg .middle } **Pure Python, Zero Deps**

    ---

    Every analyzer is stdlib-only. Clone and run — no `pip install`,
    no virtual environment, no build step.

    [:octicons-arrow-right-24: Installation](getting-started/installation.md)

-   :material-graph:{ .lg .middle } **Extraction & Boundaries**

    ---

    Detect safe extraction points and materialize components as standalone
    packages with dependencies resolved and imports rewritten.

    [:octicons-arrow-right-24: Extract](tools/extract.md)

-   :material-library:{ .lg .middle } **Persistent Catalog**

    ---

    Ingest and accumulate repositories. Search across your library of
    projects and components. Generate architectural diagrams.

    [:octicons-arrow-right-24: Catalog](tools/catalog.md)

-   :material-code-json:{ .lg .middle } **JSON-First Output**

    ---

    All tools default to structured JSON for AI consumption.
    Add `--markdown` for human-readable reports.

    [:octicons-arrow-right-24: CLI Usage](getting-started/cli-usage.md)

</div>

## What It Does

Drydock analyzes codebases and produces structured intelligence that AI agents (or humans) can act on:

```bash
# One command — understand an entire project
drydock context /path/to/project -o context.json
```

```json
{
  "summary": {
    "total_files": 8,
    "files_in_graph": 8,
    "resolved_edges": 5,
    "clusters_found": 1,
    "bridge_files": 0,
    "orphan_files": 0
  },
  "clusters": [
    {
      "id": 0,
      "file_count": 6,
      "files": ["src/core.py", "src/api.py", "src/db.py", "src/models.py", "src/auth.py", "src/utils.py"],
      "extraction_risk": "low",
      "extraction_reason": "No external dependencies or dependents"
    }
  ],
  "meta": {"project": "my-project", "files_walked": 8, "truncated": false}
}
```

## Language Support

All analyzers work across all supported languages. Backends use AST for Python, regex for others.

| Language | Extensions | Fidelity | Analysis |
|----------|-----------|----------|---|
| Python   | `.py`, `.pyi` | AST | Full symbol extraction, import resolution, interfaces |
| JavaScript | `.js`, `.jsx`, `.mjs`, `.cjs` | Regex | Imports, exports, declarations |
| TypeScript | `.ts`, `.tsx`, `.mts`, `.cts` | Regex | Imports, exports, type declarations |
| Go       | `.go` | Regex | Imports, packages, public identifiers |
| Rust     | `.rs` | Regex | Use/mod declarations, public APIs |
| C#       | `.cs` | Regex | Using/namespace, public members |
| Java     | `.java` | Regex | Import/package, public classes/interfaces |

## Quick Links

- [MCP Server Setup](getting-started/mcp-setup.md) — Use from Claude Code / Cursor / VS Code
- [CLI Quick Start](getting-started/cli-usage.md) — Run from the terminal
- [All Tools](tools/index.md) — Complete tool reference
- [API Reference](reference/analyzers.md) — Auto-generated from docstrings

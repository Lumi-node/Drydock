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

-   :material-graph:{ .lg .middle } **Boundary Detection**

    ---

    One command tells you exactly which components can be safely extracted
    with zero dependency risk.

    [:octicons-arrow-right-24: Boundary Detector](tools/boundary-detector.md)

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
python Tools/analyzers/context_compiler.py /path/to/project -o context.json
```

```json
{
  "summary": {
    "total_source_files": 8,
    "clusters_found": 1,
    "bridge_files": 0
  },
  "extraction_suggestions": [
    {
      "name": "core",
      "files": 6,
      "extraction_risk": "low",
      "reason": "No external dependencies - clean extraction"
    }
  ]
}
```

## Language Support

| Language | Code Map | Interfaces | Boundaries | Dependencies |
|----------|----------|------------|------------|-------------|
| Python   | Full AST | Full AST   | imports    | AST + stdlib |
| JS/TS    | Regex    | Regex      | imports    | package.json |
| Rust     | Regex    | Regex      | use/mod    | Cargo.toml   |
| Go       | Regex    | Regex      | imports    | go.mod       |
| C#       | Regex    | Partial    | —          | —            |
| Java     | Regex    | Partial    | —          | —            |

## Quick Links

- [MCP Server Setup](getting-started/mcp-setup.md) — Use from Claude Code / Cursor / VS Code
- [CLI Quick Start](getting-started/cli-usage.md) — Run from the terminal
- [All Tools](tools/index.md) — Complete tool reference
- [API Reference](reference/analyzers.md) — Auto-generated from docstrings

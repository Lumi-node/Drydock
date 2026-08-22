# Tools Overview

Drydock's tools are organized by function. All analyzers output JSON by default with optional `--markdown` for human review.

## MCP Server

| Tool | Purpose |
|------|---------|
| [mcp_server.py](mcp-server.md) | Use all analyzers from Claude Code, Cursor, VS Code |

## Analyzers

| Tool | What it answers |
|------|----------------|
| [context_compiler.py](context-compiler.md) | **Everything** — runs all analyzers in one shot |
| [codemap.py](codemap.md) | "What files, classes, and functions are in here?" |
| [boundary_detector.py](boundary-detector.md) | "Where can I safely extract components?" |
| [interface_extractor.py](interface-extractor.md) | "What does each module expose?" |
| [architecture.py](architecture.md) | "What are the design principles?" |
| [security.py](security.md) | "Which modules handle secrets? Can ingress reach execution? What's the blast radius?" |
| [dependency_analyzer.py](dependency-analyzer.md) | "What does this project depend on?" |
| [structure_analyzer.py](structure-analyzer.md) | "How big and deep is this codebase?" |
| [platform_detector.py](platform-detector.md) | "What tech stack / runtimes are used?" |
| [git_analyzer.py](git-analyzer.md) | "What's changed recently? What's volatile?" |

## Intake / Build / Ship

| Tool | Purpose |
|------|---------|
| `git_intake.py` | Clone/link projects into Drydock with auto-analysis |
| `project_scaffolder.py` | Create new project structure from templates |
| `oryx_builder.py` | Build, release, ship, rollback via Docker |
| `containerd_builder.py` | Build, release, ship, rollback without Docker |

## Language Support

| Language | Code Map | Interfaces | Boundaries | Dependencies |
|----------|----------|------------|------------|-------------|
| Python   | Full AST | Full AST   | imports    | AST + stdlib |
| JS/TS    | Regex    | Regex      | imports    | package.json |
| Rust     | Regex    | Regex      | use/mod    | Cargo.toml   |
| Go       | Regex    | Regex      | imports    | go.mod       |
| C#       | Regex    | Partial    | —          | —            |
| Java     | Regex    | Partial    | —          | —            |

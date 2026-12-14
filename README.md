# Drydock

Drydock reads a codebase without running it, maps its files, imports and interfaces, and
shows which groups of files could be extracted as separate components, from the command
line or from an AI assistant over MCP.

<p align="center">
  <a href="https://github.com/Lumi-node/Drydock/actions/workflows/tests.yml"><img src="https://img.shields.io/github/actions/workflow/status/Lumi-node/Drydock/tests.yml?branch=main&style=flat-square&label=tests" alt="Tests workflow status"></a>
  <a href="https://lumi-node.github.io/Drydock/"><img src="https://img.shields.io/github/actions/workflow/status/Lumi-node/Drydock/docs.yml?branch=main&style=flat-square&label=docs" alt="Docs workflow status"></a>
  <a href="LICENSE"><img src="https://img.shields.io/github/license/Lumi-node/Drydock?style=flat-square" alt="License: Apache 2.0"></a>
</p>

**Status:** version 0.2.0, installed from source (it is not on PyPI). The tests run in CI on
Python 3.10 to 3.13. Java and C# files are parsed, but their imports are not resolved, so the
boundary analysis does not cover those two languages.

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/assets/figures/boundaries-dark.svg">
    <img src="docs/assets/figures/boundaries-light.svg" alt="One boundary analysis of this repository, simplified. Cluster 11, drydock/extract with 10 files, imports 8 files in drydock/core and drydock/arch and is rated high extraction risk. Cluster 12, drydock/extract/rewriters with 7 files, imports nothing outside itself and is imported only by the bridge file drydock/extract/__init__.py and by drydock/mcp.py, so it is rated low risk. Tools/builders/oryx_builder.py is an orphan: it imports no project file and none imports it." width="792">
  </picture>
</p>

A codebase rarely says where it could be cut. Drydock builds the import graph from the
source, groups files that import each other into **clusters**, and for each cluster counts
the files across its edge: the files it imports and the files that import it. Few files
across the edge means low **extraction risk**. A file whose imports reach into two or more
clusters is a **bridge**; a file that imports no other project file, and that no project
file imports, is an **orphan**. The
figure is one real run on this repository, simplified (the command and its output are
below). The risk levels come from a fixed rule on those counts ([table](#how-boundaries-are-found));
the repository does not include a test of how well they predict real extractions.
Drydock uses only the Python standard library and does not change the project it reads.

## Try it

### From the command line

```bash
git clone https://github.com/Lumi-node/Drydock.git
cd Drydock
python3 -m drydock.cli boundaries . -o boundaries.json
```

No install is needed for the command line: run it from the clone with Python 3.10 or later.
Here Drydock reads its own repository as of commit `83c0988` (104 source files; later commits add files, so a run on a newer checkout gives other counts). The JSON below is that run,
trimmed to the summary, one of the 14 clusters, one of the 55 bridge files and the orphans:

```json
{
  "summary": {
    "total_files": 104,
    "files_in_graph": 104,
    "resolved_edges": 326,
    "unresolved_imports": 0,
    "external_imports": 422,
    "ambiguous_imports": 0,
    "clusters_found": 14,
    "bridge_files": 30,
    "bridge_files_total": 55,
    "orphan_files": 8
  },
  "clusters": [
    {
      "id": 12,
      "file_count": 7,
      "files": [
        "drydock/extract/rewriters/__init__.py",
        "drydock/extract/rewriters/base.py",
        "drydock/extract/rewriters/go.py",
        "drydock/extract/rewriters/javascript.py",
        "drydock/extract/rewriters/python.py",
        "drydock/extract/rewriters/rust.py",
        "tests/test_extract_rewriters.py"
      ],
      "common_prefix": null,
      "internal_edges": 8,
      "cohesion": 0.38095238095238093,
      "external_dep_count": 0,
      "external_deps": [],
      "external_dependent_count": 2,
      "external_dependents": [
        "drydock/extract/__init__.py",
        "drydock/mcp.py"
      ],
      "extraction_risk": "low",
      "extraction_reason": "0 external deps, 2 external dependents"
    }
  ],
  "bridges": {
    "total": 55,
    "top": [
      {
        "file": "drydock/extract/__init__.py",
        "connects_dirs": [
          "drydock",
          "drydock/extract",
          "drydock/extract/rewriters",
          "tests"
        ],
        "imported_by_count": 3,
        "imports_count": 4,
        "total_connections": 7
      }
    ]
  },
  "orphans": [
    "Projects/dynakernel/tests/__init__.py",
    "Projects/dynakernel/tests/integration/__init__.py",
    "Projects/dynakernel/tests/unit/__init__.py",
    "Tools/builders/containerd_builder.py",
    "Tools/builders/oryx_builder.py",
    "Tools/intake/git_intake.py",
    "Tools/scaffolders/project_scaffolder.py",
    "tests/test_safety.py"
  ]
}
```

Cluster 12 is the import rewriters used by `extract`, with their test. No file in it imports
a file outside it, and two files outside import it, so its risk is low. Cluster 11, the rest
of `drydock/extract/` with three of its tests, imports 9 files elsewhere (8 in
`drydock/core/` and `drydock/arch/`, plus the rewriters' `__init__.py`) and is imported by
4: high. `drydock/extract/__init__.py` is a bridge because its imports reach both clusters.
A cluster with nothing across its edge reads `"No external dependencies or dependents"`; in
this run those are cluster 0 (`Projects/dynakernel/`) and cluster 13 (the two scripts that
draw the figures in this README). The numbers change as the code changes; these are from
a run on 2026-12-11.

Next, plan pulling cluster 12 out. Without `-o`, `extract` prints a plan and writes nothing:

```bash
python3 -m drydock.cli extract . --cluster 12 --markdown
```

```text
# Extraction Plan: cluster-12

**Project:** Drydock
**Selected files:** 7
**Total files:** 10 (including closure)
**Safe to extract:** Yes
```

The plan goes on to list the files, the third-party packages the selection needs (here
`pytest`, for the test) and 7 warnings, each naming a file left behind whose import would
break. With `-o DIR` it writes the files as a package, with a `pyproject.toml`, a
`README.md`, an `EXTRACTION.md` and a `drydock-manifest.json`.

### From an AI assistant (MCP)

The MCP server needs Drydock installed from the clone, with the `mcp` extra:

```bash
pip install -e ".[mcp]"
```

The server runs on `mcp` 1.x (1.30.0 tested) and on 2.x (2.3.0 tested), where
`mcp.server.fastmcp` was renamed `mcp.server.mcpserver`. In both, an `initialize`, a
`tools/list` (16 tools) and a `drydock_structure` call over stdio on a two-file directory
returned a normal result; `tests/test_mcp_server.py` repeats that round trip, and is skipped
when `mcp` is not installed.

Register the server with Claude Code:

```bash
claude mcp add drydock -- python -m drydock.mcp
```

or, in a client that reads an `mcpServers` block in JSON:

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

`python` must be the interpreter you installed into. `drydock mcp` starts the same server.
Then ask, for example, "Which parts of this project could be extracted?"; `drydock_boundaries`
answers that. All 16 tools are listed [below](#tools).

Alternative without installing Drydock: point the client at the script in the clone. The
Python that runs it still needs `mcp`.

```json
{
  "mcpServers": {
    "drydock": {
      "command": "python",
      "args": ["/path/to/Drydock/Tools/mcp_server.py"]
    }
  }
}
```

## How it works

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/assets/figures/parts-dark.svg">
    <img src="docs/assets/figures/parts-light.svg" alt="How Drydock&#x27;s parts fit. Each run walks the project once and parses each file once. The ten analyzers read that shared pass and report in JSON or Markdown without changing the project; context runs seven of them at once. Two commands act on the results: extract plans a component from a cluster, a seam, a folder or a list of files and writes it as a package only when given an output directory, and catalog ingest records a project&#x27;s architecture facts and components in ~/.drydock so they can be searched later." width="792">
  </picture>
</p>

Each run walks the project once (skipping folders such as `.git`, `node_modules`, `build`
and `venv`), parses each file once and resolves imports to files. The ten analyzers read
that shared pass and return JSON, or Markdown with `--markdown`; none of them writes to the
project. `context` runs seven of them (structure, platforms, codemap, interfaces,
boundaries, architecture, dependencies) and returns one result, with excerpts of the
project's own README and architecture docs.

Two commands act on the results. `extract` plans a component from a cluster (`--cluster`),
a seam (`--seam`), a folder (`--dir`) or a list of files (`--files`), and writes it only
when given `-o`. A **seam** is a module that declares a contract, together with the modules
that implement it; `extract --list-seams` lists them. `catalog ingest` records a project's
architecture findings and its components (its seams, or its clusters when it has no seam)
in a SQLite catalog under `~/.drydock`, so you can search across projects later.

### How boundaries are found

- **Graph.** One node per source file, one edge per import that resolves to another file in
  the project. Imports of anything else (the standard library, third-party packages) are
  counted in the summary but are not edges.
- **Clusters.** Files connected by imports form a group. A group larger than 15 files
  (`--max-cluster-split`) is split by greedy modularity, which keeps tightly linked files
  together. Groups smaller than 2 files (`--min-cluster`) are dropped. Modularity cannot
  find groups much smaller than the square root of the number of edges.
- **Bridges.** A file whose imports, in either direction, reach files in two or more
  clusters. The 30 with the most connections are listed; the total is counted.
- **Orphans.** A source file that imports no other project file and that no project file
  imports.
- **Cohesion.** Import edges inside the cluster divided by n(n-1)/2, for a cluster of n files.
- **Extraction risk.** From the number of distinct files across the cluster's edge: the
  files it imports (`external_deps`) plus the files that import it (`external_dependents`).

| Files across the edge | `extraction_risk` | `extraction_reason` |
|---|---|---|
| 0 | low | No external dependencies or dependents |
| 1 or 2 | low | *d* external deps, *e* external dependents |
| 3 to 5 | medium | *d* external deps, *e* external dependents |
| 6 or more | high | *d* external deps, *e* external dependents - tightly integrated |

## Tools

Each analyzer is both a command (`python3 -m drydock.cli <name>`) and an MCP tool
(`drydock_<name>`). `extract` and five catalog commands are MCP tools too.

| MCP tool | Command | What it answers |
|---|---|---|
| `drydock_context` | `context` | Seven analyzers in one result (structure, platforms, codemap, interfaces, boundaries, architecture, dependencies), plus excerpts of the project's docs. `--budget` trims it to a size |
| `drydock_codemap` | `codemap` | Which files, classes, functions, constants and types are here, and where are the entry points? |
| `drydock_boundaries` | `boundaries` | Which files form clusters, and how risky is each to extract? |
| `drydock_extract` | `extract` | What would it take to pull out this cluster, seam, folder or file list? Plans only, unless given an output directory (over MCP: `dry_run=false` and `output`) |
| `drydock_architecture` | `architecture` | Are dependencies acyclic and layered, do they flow toward stable modules, do the most-used modules define abstract contracts, is any module a chokepoint, do tests use the public surface? Each answer carries its evidence |
| `drydock_security` | `security` | Which modules handle credentials, take outside input, run subprocesses or deserialize data; what can reach them; how much third-party code they pull in. Structure only, not a vulnerability scan |
| `drydock_dependencies` | `dependencies` | Which third-party packages are declared and which are imported, and do they match? |
| `drydock_interfaces` | `interfaces` | What does each module expose? |
| `drydock_structure` | `structure` | How big and deep is the tree, and which files are largest? |
| `drydock_platforms` | `platforms` | Which platforms and versions (Node.js, Python, .NET, Java, Ruby, PHP, Go, Rust, Hugo)? |
| `drydock_git` | `git` | Which files are stable, which change often, and which change together? Needs full history: it refuses a shallow clone |
| `drydock_catalog_ingest` | `catalog ingest` | Record a project in the catalog (this writes to the catalog) |
| `drydock_catalog_list` | `catalog list` | Which projects are in the catalog? |
| `drydock_catalog_components` | `catalog components` | Which components were found, by project, kind, language or cohesion? |
| `drydock_catalog_facts` | `catalog show <repo>` | Which architecture findings were recorded? |
| `drydock_catalog_search` | `catalog search` | Is there already a component or symbol that does this? |

## Command line

```bash
python3 -m drydock.cli list                      # the analyzers, one line each
python3 -m drydock.cli languages                 # language support
python3 -m drydock.cli boundaries --help         # options of one analyzer

python3 -m drydock.cli context /path/to/project -o context.json
python3 -m drydock.cli boundaries /path/to/project -o boundaries.json
python3 -m drydock.cli architecture /path/to/project --markdown
python3 -m drydock.cli codemap /path/to/project --markdown
python3 -m drydock.cli interfaces /path/to/project --markdown
python3 -m drydock.cli dependencies /path/to/project
python3 -m drydock.cli security /path/to/project --markdown
python3 -m drydock.cli git /path/to/project --days 90

# Extraction: without -o it prints a plan; with -o it writes the package
python3 -m drydock.cli extract /path/to/project --list-seams --markdown
python3 -m drydock.cli extract /path/to/project --cluster 3 --markdown
python3 -m drydock.cli extract /path/to/project --dir path/to/component --markdown
python3 -m drydock.cli extract /path/to/project --seam path/to/contract.py -o /output

# The catalog (in ~/.drydock; set DRYDOCK_CATALOG or --catalog to move it)
python3 -m drydock.cli catalog ingest /path/to/project --store
python3 -m drydock.cli catalog list --markdown
python3 -m drydock.cli catalog components --markdown
python3 -m drydock.cli catalog search "Parser"
python3 -m drydock.cli catalog diagram Drydock --kind layers --markdown   # Mermaid source
```

After `pip install -e .`, the command `drydock` does the same as `python3 -m drydock.cli`.
Every analyzer takes `-o FILE`, `--markdown`, `--compact`, `--quiet`, `--no-tests`,
`--max-files N`, `--skip-dir NAME` and `--follow-symlinks`. The exit status is 0 only when
the analysis succeeded, 1 when it failed and 2 for a usage error.

## Languages

| Language | Extensions | Parsed with | Imports resolved into the graph |
|---|---|---|---|
| Python | `.py`, `.pyi` | the syntax tree (`ast`) | yes |
| JavaScript | `.js`, `.jsx`, `.mjs`, `.cjs` | regular expressions | yes |
| TypeScript | `.ts`, `.tsx`, `.mts`, `.cts` | regular expressions | yes |
| Go | `.go` | regular expressions | yes |
| Rust | `.rs` | regular expressions | yes |
| Java | `.java` | regular expressions | no |
| C# | `.cs` | regular expressions | no |

All seven backends read symbols and public interfaces. The regular-expression backends find
nested or conditional declarations on a best-effort basis and may cut long generic
signatures short. Java and C# imports are read but not resolved to files, so `boundaries`
and `extract` see Java and C# files as unconnected: every one is reported as an orphan.

## Install

Drydock is not on PyPI. The name `drydock` there belongs to an unrelated project (a Docker
cluster tool), so `pip install drydock` installs the wrong thing. Install from the clone:

```bash
git clone https://github.com/Lumi-node/Drydock.git
cd Drydock
pip install -e .                   # the drydock command; no dependencies
pip install -e ".[mcp]"            # and the MCP server
pip install -e ".[dev]"            # and pytest and mcp, to run the tests
```

Python 3.10 or later. The package itself has no dependencies; the MCP server needs `mcp` 1.30 or later.

## Extending it

Analyzers, language backends and architecture principles are registered through entry
points (`drydock.analyzers`, `drydock.languages`, `drydock.principles` in
[pyproject.toml](pyproject.toml)). The built-ins use the same path. Each analyzer declares
its options once, and both the command line and the MCP server are generated from that
declaration, so an installed plugin appears in both. See
[docs/extending.md](docs/extending.md).

## The workspace around the package

The name comes from a dry dock, where ships are taken out of the water to be rebuilt.
Besides the `drydock` package, the repository is laid out as a workspace for taking other
projects apart and assembling new ones. These are scripts and folders, not part of the
installed package:

| Path | What it holds |
|---|---|
| `Tools/intake/git_intake.py` | Clone or link a project into `Ship_Yard/_intake/` (created when first used) |
| `Ship_Yard/_analysis/` | Written analyses of other projects: dynabots, oryx, presidio, semantic-kernel, vscode |
| `Tools/scaffolders/project_scaffolder.py` | Create a new project under `Projects/` |
| `Tools/builders/oryx_builder.py` | Build, release, ship and roll back a project as a container image, with Docker and Microsoft Oryx |
| `Tools/builders/containerd_builder.py` | The same with containerd (`ctr`) instead of Docker |
| `Projects/`, `Release/`, `Ocean/` | Projects being assembled, staged releases, and the record of shipped ones |
| `StartHere/` | Guides and templates for intake, analysis, extraction and assembly |
| `Tools/analyzers/*.py`, `Tools/mcp_server.py` | Entry points from before version 0.2, kept so old commands and MCP configurations still work; they forward to the package |

The builders need Docker with Oryx, or containerd. Their descriptions above come from the
scripts' own documentation.

## Documentation

The full documentation, with a page per tool, is at
[lumi-node.github.io/Drydock](https://lumi-node.github.io/Drydock/) (source in [docs/](docs/)).
See also [CONTRIBUTING.md](CONTRIBUTING.md) and [SECURITY.md](SECURITY.md).

## License

Apache License 2.0. See [LICENSE](LICENSE).

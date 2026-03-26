# DynaKernel

A next-generation AI orchestration framework combining Semantic Kernel's plugin architecture with DAG-based parallel execution.

**Status:** Early development (scaffolded via Drydock)

## Overview

DynaKernel aims to merge the best of two worlds:
- **Semantic Kernel** - Plugin architecture, provider abstraction, filter middleware
- **DynaBots** - DAG-based execution, wave parallelism, dynamic workflows

See [docs/vision.md](docs/vision.md) for the full design rationale.

## Installation

```bash
pip install -e .
```

## Development

```bash
pip install -e ".[dev]"
pytest
```

## License

Apache 2.0 - See [LICENSE](../../LICENSE)

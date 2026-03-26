# Architecture: DynaKernel

**Status:** Design phase - see [vision.md](vision.md) for the target architecture.

## Target Layers

```
┌─────────────────────────────────────────────────────────────────┐
│                         DynaKernel                              │
├─────────────────────────────────────────────────────────────────┤
│  CORE         Kernel, Plugins, Functions, Filters, Templates    │
│  PROVIDERS    OpenAI, Anthropic, Google, Ollama, Selector       │
│  ORCHESTRATION DAG, Nodes, Waves, Executor, Router, Decomposer │
│  STATE        Workflow, Context, Results, History, Checkpoints  │
│  ADAPTERS     Teams, Slack, API, CLI, Database, Logging         │
└─────────────────────────────────────────────────────────────────┘
```

## Components

Components will be extracted from source projects in `Ship_Yard/` and assembled here. See the [component mapping](../../Ship_Yard/_analysis/component-mapping.md) for extraction plans.

## Key Decisions

See `decisions/` for Architecture Decision Records (ADRs).

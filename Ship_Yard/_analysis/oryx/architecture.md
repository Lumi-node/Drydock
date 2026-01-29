# Oryx - Architecture Analysis

## High-Level Architecture

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                              ORYX SYSTEM                                    │
│                                                                             │
│  ┌─────────────────────────────────────────────────────────────────────┐   │
│  │                         CLI LAYER                                    │   │
│  │  BuildScriptGeneratorCli/                                           │   │
│  │    - Program.cs (entry point)                                       │   │
│  │    - Commands: build, detect, create-script, dockerfile             │   │
│  └─────────────────────────────────────────────────────────────────────┘   │
│                                    │                                        │
│                                    ▼                                        │
│  ┌─────────────────────────────────────────────────────────────────────┐   │
│  │                    ORCHESTRATION LAYER                               │   │
│  │  BuildScriptGenerator/                                              │   │
│  │    - DefaultBuildScriptGenerator.cs                                 │   │
│  │    - Coordinates detection, script generation, validation           │   │
│  └─────────────────────────────────────────────────────────────────────┘   │
│                                    │                                        │
│                                    ▼                                        │
│  ┌─────────────────────────────────────────────────────────────────────┐   │
│  │                      PLATFORM LAYER                                  │   │
│  │  ┌──────────┐ ┌──────────┐ ┌──────────┐ ┌──────────┐ ┌──────────┐  │   │
│  │  │  Node    │ │  Python  │ │  DotNet  │ │   PHP    │ │   Java   │  │   │
│  │  │ Platform │ │ Platform │ │ Platform │ │ Platform │ │ Platform │  │   │
│  │  └──────────┘ └──────────┘ └──────────┘ └──────────┘ └──────────┘  │   │
│  │  Each implements IProgrammingPlatform                               │   │
│  └─────────────────────────────────────────────────────────────────────┘   │
│                                    │                                        │
│                                    ▼                                        │
│  ┌─────────────────────────────────────────────────────────────────────┐   │
│  │                   INFRASTRUCTURE LAYER                               │   │
│  │  - ISourceRepo (file system abstraction)                            │   │
│  │  - IEnvironment (environment variables)                             │   │
│  │  - TemplateHelper (Scriban templates)                               │   │
│  │  - Version Providers (SDK resolution)                               │   │
│  └─────────────────────────────────────────────────────────────────────┘   │
│                                                                             │
└─────────────────────────────────────────────────────────────────────────────┘

┌─────────────────────────────────────────────────────────────────────────────┐
│                         RUNTIME LAYER (Go)                                  │
│  startupscriptgenerator/                                                   │
│    - Separate Go binaries per platform                                     │
│    - Generates run.sh for runtime containers                               │
│    - Reads oryx-manifest.toml from build phase                             │
└─────────────────────────────────────────────────────────────────────────────┘
```

## Directory Structure Map

```
src/
├── BuildScriptGenerator/           # Core library (C#)
│   ├── Contracts/                  # Interfaces
│   │   ├── IProgrammingPlatform.cs # ★ Key abstraction
│   │   ├── IBuildScriptGenerator.cs
│   │   ├── IChecker.cs
│   │   └── IEnvironment.cs
│   ├── SourceRepo/                 # File system abstraction
│   │   ├── ISourceRepo.cs
│   │   └── LocalSourceRepo.cs
│   ├── Node/                       # Node.js platform
│   │   ├── NodePlatform.cs
│   │   ├── NodeDetector.cs
│   │   └── VersionProviders/
│   ├── Python/                     # Python platform
│   ├── DotNetCore/                 # .NET platform
│   ├── Php/                        # PHP platform
│   ├── Java/                       # Java platform
│   ├── Ruby/                       # Ruby platform
│   ├── Golang/                     # Go platform
│   ├── Hugo/                       # Hugo platform
│   ├── Exceptions/                 # Custom exceptions
│   └── Resources/                  # Templates, strings
│
├── BuildScriptGeneratorCli/        # CLI (C#)
│   ├── Program.cs                  # Entry point
│   ├── Commands/
│   │   ├── BuildCommand.cs
│   │   ├── DetectCommand.cs
│   │   └── DockerfileCommand.cs
│   └── Options/
│
├── Detector/                       # Detection library (C#)
│   ├── ISourceRepo.cs
│   ├── Detectors/
│   │   ├── NodeDetector.cs
│   │   ├── PythonDetector.cs
│   │   └── ...
│   └── PlatformDetectorResult.cs
│
├── BuildServer/                    # HTTP API (C#)
│   ├── Controllers/
│   │   └── BuildController.cs      # POST /api/builds
│   ├── Services/
│   │   └── IBuildService.cs
│   └── Models/
│       └── Build.cs
│
├── startupscriptgenerator/         # Runtime scripts (Go)
│   └── src/
│       ├── common/
│       ├── node/main.go
│       ├── python/main.go
│       └── dotnetcore/main.go
│
└── Oryx.Common/                    # Shared utilities
```

## Design Patterns

### 1. Strategy Pattern (Platform System)

```csharp
// Each platform implements the same interface
public interface IProgrammingPlatform
{
    string Name { get; }
    PlatformDetectorResult Detect(RepositoryContext context);
    BuildScriptSnippet GenerateBashBuildScriptSnippet(...);
    bool IsEnabled(RepositoryContext ctx);
}

// Implementations
class NodePlatform : IProgrammingPlatform { }
class PythonPlatform : IProgrammingPlatform { }
class DotNetCorePlatform : IProgrammingPlatform { }
```

**Drydock Value**: Copy this pattern for platform-specific extractors.

### 2. Dependency Injection

```csharp
// Services registered in DI container
services.AddNodeScriptGeneratorServices();
services.AddPythonScriptGeneratorServices();

// Injected via constructor
public class DefaultBuildScriptGenerator
{
    public DefaultBuildScriptGenerator(
        IOptions<BuildScriptGeneratorOptions> options,
        IEnumerable<IChecker> checkers,
        ILogger<DefaultBuildScriptGenerator> logger)
    { }
}
```

**Drydock Value**: Use DI for tool extensibility.

### 3. Attribute-Based Discovery

```csharp
[Checker(NodeConstants.NodeToolName)]
public class NodeVersionChecker : IChecker { }

// Auto-discovered via reflection
foreach (Type type in assembly.GetTypes())
{
    if (type.GetCustomAttributes(typeof(CheckerAttribute), false).Any())
        services.AddSingleton(typeof(IChecker), type);
}
```

**Drydock Value**: Auto-register extractors/analyzers.

### 4. Template Method (Script Generation)

```csharp
// Base template with placeholders
var props = new BaseBashBuildScriptProperties
{
    PreBuildCommand = preBuildCommand,
    BuildScriptSnippets = snippets,
    PostBuildCommand = postBuildCommand,
};

script = TemplateHelper.Render(TemplateResource.BaseBashScript, props);
```

**Drydock Value**: Generate extraction manifests, scaffolds.

## Data Flow

### Build Phase

```
Source Repository
       │
       ▼
┌──────────────┐
│   Detect     │  ← Scan for package.json, requirements.txt, etc.
│   Platforms  │
└──────────────┘
       │
       ▼
┌──────────────┐
│   Resolve    │  ← Determine exact SDK versions
│   Versions   │
└──────────────┘
       │
       ▼
┌──────────────┐
│   Generate   │  ← Create bash build script
│   Script     │
└──────────────┘
       │
       ▼
┌──────────────┐
│   Execute    │  ← npm install, pip install, dotnet build
│   Build      │
└──────────────┘
       │
       ▼
┌──────────────┐
│   Write      │  ← oryx-manifest.toml
│   Manifest   │
└──────────────┘
       │
       ▼
   Build Output
```

### Runtime Phase

```
Build Output + Manifest
          │
          ▼
   ┌──────────────┐
   │  Read        │  ← Parse oryx-manifest.toml
   │  Manifest    │
   └──────────────┘
          │
          ▼
   ┌──────────────┐
   │  Generate    │  ← Create run.sh
   │  Startup     │
   └──────────────┘
          │
          ▼
   Application Running
```

## Key Interfaces for Extraction

| Interface | Location | Purpose | Extract? |
|-----------|----------|---------|----------|
| `IProgrammingPlatform` | Contracts/ | Platform abstraction | YES |
| `ISourceRepo` | SourceRepo/ | File system abstraction | YES |
| `IChecker` | Contracts/ | Validation plugins | MAYBE |
| `IBuildScriptGenerator` | Contracts/ | Build orchestration | REFERENCE |
| `IBuildService` | BuildServer/ | HTTP API contract | YES |

## Configuration Flow

```
Environment Variables (highest priority)
          │
          ▼
    appsvc.yaml file
          │
          ▼
   Platform defaults (lowest priority)
```

Key variables:
- `PLATFORM_NAME` / `PLATFORM_VERSION`
- `PRE_BUILD_COMMAND` / `POST_BUILD_COMMAND`
- `ENABLE_DYNAMIC_INSTALL`
- Platform-specific: `NODE_VERSION`, `PYTHON_VERSION`, etc.

## Testing Architecture

```
tests/
├── BuildScriptGenerator.Tests/     # Unit tests
├── Detector.Tests/                 # Detection unit tests
├── Oryx.BuildImage.Tests/          # Docker integration tests
├── Oryx.RuntimeImage.Tests/        # Runtime integration tests
└── SampleApps/                     # Test fixtures
    ├── nodejs/
    ├── python/
    └── dotnet/
```

## Extraction Boundaries

### Clean Extraction (Minimal Dependencies)

- `Detector/` - Standalone detection logic
- `ISourceRepo` - File abstraction interface
- `IProgrammingPlatform` - Platform interface pattern

### Requires Adaptation

- `BuildServer/` - Needs Azure deps removed
- Platform implementations - Tied to Oryx infrastructure

### Reference Only

- `DefaultBuildScriptGenerator` - Complex orchestration, study don't extract

---

*Analysis by: Drydock*
*Last Updated: 2025-01-29*

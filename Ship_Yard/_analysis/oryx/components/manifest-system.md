# Component Analysis: Manifest System

## Overview

The manifest system tracks **build provenance** - what was built, with what versions, and how. This bridges the build phase and runtime phase.

## Location

```
Manifest file: oryx-manifest.toml (generated during build)

Related code:
src/BuildScriptGenerator/
├── ManifestFilePropertyKeys.cs     # Property key constants
├── FilePaths.cs                    # File path constants
└── DefaultBuildScriptGenerator.cs  # Manifest generation
```

## Manifest Format

```toml
# oryx-manifest.toml

# Metadata
OperationId = "|abc123.def456_"
SourceDirectoryInBuildContainer = "/app"
CompressDestinationDir = "false"

# Platform info
PlatformName = "nodejs"
NodeVersion = "18.17.0"

# Or for Python:
PlatformName = "python"
PythonVersion = "3.11.0"
virtualEnvName = "antenv3.11"

# Or for .NET:
PlatformName = "dotnet"
DotNetCoreSdkVersion = "8.0.100"
StartupDllFileName = "MyApp.dll"
```

## Property Keys

```csharp
public static class ManifestFilePropertyKeys
{
    // Common
    public const string OperationId = "OperationId";
    public const string PlatformName = "PlatformName";
    public const string SourceDirectoryInBuildContainer = "SourceDirectoryInBuildContainer";
    public const string CompressDestinationDir = "CompressDestinationDir";

    // Node
    public const string NodeVersion = "NodeVersion";

    // Python
    public const string PythonVersion = "PythonVersion";
    public const string VirtualEnvName = "virtualEnvName";

    // .NET
    public const string DotNetCoreSdkVersion = "DotNetCoreSdkVersion";
    public const string StartupDllFileName = "StartupDllFileName";

    // ... more per platform
}
```

## How It's Generated

```csharp
// In DefaultBuildScriptGenerator.BuildScriptFromSnippets()

Dictionary<string, string> buildProperties = buildScriptSnippets
    .Where(s => s.BuildProperties != null)
    .SelectMany(s => s.BuildProperties)
    .ToDictionary(p => p.Key, p => p.Value);

buildProperties[ManifestFilePropertyKeys.OperationId] = context.OperationId;
buildProperties[ManifestFilePropertyKeys.PlatformName] = platformName;
buildProperties[ManifestFilePropertyKeys.CompressDestinationDir] =
    cliOptions.CompressDestinationDir.ToString().ToLower();
```

## How It's Used at Runtime

```go
// In startupscriptgenerator (Go)

func getManifest(appPath string) map[string]string {
    manifestPath := filepath.Join(appPath, "oryx-manifest.toml")
    // Parse TOML file
    // Return key-value map
}

func main() {
    manifest := getManifest("/app")
    pythonVersion := manifest["PythonVersion"]
    virtualEnv := manifest["virtualEnvName"]
    // Generate run.sh using this info
}
```

## Extraction Value: MEDIUM

### Why Extract?

1. **Provenance tracking** - Know exactly what was extracted/built
2. **Reproducibility** - Rebuild with same versions
3. **Runtime bridge** - Build info available at runtime
4. **Audit trail** - Track lineage of components

### Adaptation for Drydock

```toml
# extraction-manifest.toml (for extracted components)

[source]
project = "microsoft/oryx"
repository = "https://github.com/microsoft/Oryx"
commit = "7e2cffc1e"
branch = "main"
extraction_date = "2025-01-29T10:30:00Z"

[component]
name = "detector-core"
original_path = "src/Detector"
platform = "dotnet"
version = "1.0.0"

[dependencies]
external = [
    "Microsoft.Extensions.Logging",
    "Microsoft.Extensions.Options"
]
internal = []
removed = [
    "Microsoft.ApplicationInsights"  # Stripped Azure telemetry
]

[modifications]
description = "Stripped Azure-specific code, simplified interfaces"
files_modified = [
    "ISourceRepo.cs",
    "NodeDetector.cs"
]
files_removed = [
    "TelemetryHelper.cs"
]

[verification]
tests_pass = true
build_pass = true
verified_date = "2025-01-29T11:00:00Z"
```

```python
# Tools/extractors/manifest.py

import toml
from datetime import datetime
from pathlib import Path
from dataclasses import dataclass, asdict

@dataclass
class ExtractionManifest:
    # Source info
    source_project: str
    source_repo: str
    source_commit: str
    source_branch: str
    extraction_date: str

    # Component info
    component_name: str
    original_path: str
    platform: str

    # Dependencies
    external_deps: list[str]
    internal_deps: list[str]
    removed_deps: list[str]

    # Modifications
    description: str
    files_modified: list[str]
    files_removed: list[str]

    def save(self, output_path: Path):
        manifest_path = output_path / "extraction-manifest.toml"
        with open(manifest_path, "w") as f:
            toml.dump(asdict(self), f)

    @classmethod
    def load(cls, manifest_path: Path) -> "ExtractionManifest":
        with open(manifest_path) as f:
            data = toml.load(f)
        return cls(**data)
```

## Drydock Manifest Locations

```
Ship_Yard/
└── _extraction/
    └── oryx/
        └── detector-core/
            ├── extraction-manifest.toml  ← Source provenance
            ├── README.md
            └── src/

Projects/
└── my-assembled-project/
    ├── assembly-manifest.toml          ← What components used
    └── src/
```

### Assembly Manifest

```toml
# assembly-manifest.toml (for assembled projects)

[project]
name = "drydock-cli"
version = "0.1.0"
created = "2025-01-29"

[components]
# List of extracted components used

[[components.used]]
name = "detector-core"
source = "oryx"
extraction_manifest = "../Ship_Yard/_extraction/oryx/detector-core/extraction-manifest.toml"
integrated_date = "2025-01-29"
location = "src/detector/"

[[components.used]]
name = "platform-interface"
source = "oryx"
extraction_manifest = "../Ship_Yard/_extraction/oryx/platform-interface/extraction-manifest.toml"
integrated_date = "2025-01-29"
location = "src/platforms/"

[build]
# Build info (populated after shipping)
last_build_date = "2025-01-29T15:00:00Z"
build_id = "abc-123"
oryx_version = "0.2.0"
```

---

*Analysis by: Drydock*
*Last Updated: 2025-01-29*

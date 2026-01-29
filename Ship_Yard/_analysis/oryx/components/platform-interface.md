# Component Analysis: Platform Interface Pattern

## Overview

The `IProgrammingPlatform` interface is Oryx's **strategy pattern** for handling different programming languages. Each platform implements this interface, enabling consistent behavior across Node, Python, .NET, etc.

## Location

```
src/BuildScriptGenerator/
├── Contracts/
│   └── IProgrammingPlatform.cs    # ★ The interface
├── Node/
│   └── NodePlatform.cs            # Node implementation
├── Python/
│   └── PythonPlatform.cs          # Python implementation
├── DotNetCore/
│   └── DotNetCorePlatform.cs      # .NET implementation
└── ... (other platforms)
```

## Core Interface

```csharp
public interface IProgrammingPlatform
{
    // Identity
    string Name { get; }
    IEnumerable<string> SupportedVersions { get; }

    // Detection
    PlatformDetectorResult Detect(RepositoryContext context);
    bool IsEnabled(RepositoryContext ctx);
    bool IsCleanRepo(ISourceRepo repo);

    // Build Script Generation
    BuildScriptSnippet GenerateBashBuildScriptSnippet(
        BuildScriptGeneratorContext context,
        PlatformDetectorResult detectorResult);

    // Version Resolution
    void ResolveVersions(RepositoryContext context, PlatformDetectorResult result);

    // SDK Installation
    string GetInstallerScriptSnippet(
        BuildScriptGeneratorContext context,
        PlatformDetectorResult detectorResult);

    // Runtime
    string GenerateBashRunTimeInstallationScript(
        RunTimeInstallationScriptGeneratorOptions options);

    // Path Configuration
    IDictionary<string, string> GetToolsToBeSetInPath(
        RepositoryContext context,
        PlatformDetectorResult detectorResult);

    // Exclusions
    IEnumerable<string> GetDirectoriesToExcludeFromCopyToBuildOutputDir(...);
    IEnumerable<string> GetDirectoriesToExcludeFromCopyToIntermediateDir(...);

    // Multi-platform
    bool IsEnabledForMultiPlatformBuild(RepositoryContext ctx);
}
```

## Implementation Pattern

Each platform follows this structure:

```
src/BuildScriptGenerator/{Platform}/
├── {Platform}Platform.cs           # Main implementation
├── {Platform}Detector.cs           # Detection logic
├── {Platform}Constants.cs          # Platform constants
├── {Platform}PlatformInstaller.cs  # SDK installer
├── {Platform}ScriptGeneratorOptions.cs  # Configuration
├── VersionProviders/
│   ├── {Platform}OnDiskVersionProvider.cs
│   └── {Platform}SdkStorageVersionProvider.cs
└── Resources/
    └── {Platform}BashBuildSnippet.sh.tpl  # Build script template
```

## Extraction Value: HIGH

### Why Extract?

1. **Clean abstraction** - Perfect strategy pattern example
2. **Extensible design** - Add platforms without modifying core
3. **Testable** - Interface enables mocking
4. **Drydock parallel** - Same pattern for extractors

### Adaptation for Drydock

```python
# Tools/extractors/base_extractor.py

from abc import ABC, abstractmethod
from pathlib import Path
from typing import Optional
from dataclasses import dataclass

@dataclass
class ExtractionResult:
    platform: str
    source_path: Path
    output_path: Path
    components: list[str]
    manifest: dict

class PlatformExtractor(ABC):
    """
    Base class for platform-specific extractors.
    Adapted from Oryx's IProgrammingPlatform pattern.
    """

    @property
    @abstractmethod
    def name(self) -> str:
        """Platform identifier (e.g., 'python', 'nodejs')."""
        pass

    @property
    @abstractmethod
    def marker_files(self) -> list[str]:
        """Files that indicate this platform."""
        pass

    @abstractmethod
    def detect(self, repo_path: Path) -> Optional[dict]:
        """
        Detect if platform is present.
        Returns detection info or None.
        """
        pass

    @abstractmethod
    def get_components(self, repo_path: Path) -> list[dict]:
        """
        Identify extractable components.
        Returns list of component metadata.
        """
        pass

    @abstractmethod
    def extract(
        self,
        repo_path: Path,
        component: str,
        output_path: Path
    ) -> ExtractionResult:
        """
        Extract a specific component.
        """
        pass

    def is_clean_repo(self, repo_path: Path) -> bool:
        """Check if repo has no build artifacts."""
        return True  # Override per platform
```

## Platform-Specific Patterns

### Node Platform Key Methods

```csharp
// Detection
if (sourceRepo.FileExists("package.json"))
    return new PlatformDetectorResult { Platform = "nodejs" };

// Build script
return new BuildScriptSnippet {
    BashBuildScriptSnippet = "npm install && npm run build"
};

// Exclusions
return new[] { "node_modules" };
```

### Python Platform Key Methods

```csharp
// Detection
if (sourceRepo.FileExists("requirements.txt") ||
    sourceRepo.FileExists("pyproject.toml"))
    return new PlatformDetectorResult { Platform = "python" };

// Build script
return new BuildScriptSnippet {
    BashBuildScriptSnippet = "pip install -r requirements.txt"
};

// Exclusions
return new[] { "__pycache__", "venv", ".venv" };
```

## Registration Pattern

```csharp
// Each platform registers itself
public static class NodeServiceCollectionExtensions
{
    public static IServiceCollection AddNodeScriptGeneratorServices(
        this IServiceCollection services)
    {
        services.AddSingleton<IProgrammingPlatform, NodePlatform>();
        services.AddSingleton<INodeVersionProvider, NodeVersionProvider>();
        // ... more registrations
        return services;
    }
}

// All platforms registered in one place
services.AddNodeScriptGeneratorServices();
services.AddPythonScriptGeneratorServices();
services.AddDotNetCoreScriptGeneratorServices();
// ... etc
```

## Drydock Equivalent

```python
# Tools/extractors/__init__.py

from .python_extractor import PythonExtractor
from .dotnet_extractor import DotNetExtractor
from .node_extractor import NodeExtractor

EXTRACTORS = [
    PythonExtractor(),
    DotNetExtractor(),
    NodeExtractor(),
]

def get_extractor_for_platform(platform: str):
    for extractor in EXTRACTORS:
        if extractor.name == platform:
            return extractor
    return None

def detect_all_platforms(repo_path: Path) -> list[dict]:
    results = []
    for extractor in EXTRACTORS:
        detection = extractor.detect(repo_path)
        if detection:
            results.append(detection)
    return results
```

---

*Analysis by: Drydock*
*Last Updated: 2025-01-29*

# Component Analysis: Detector System

## Overview

The Detector system is Oryx's **platform identification engine**. It scans a source repository and determines which programming platforms are present.

## Location

```
src/Detector/
├── ISourceRepo.cs              # File system abstraction
├── PlatformDetectorResult.cs   # Detection result model
├── Detectors/
│   ├── NodeDetector.cs
│   ├── PythonDetector.cs
│   ├── DotNetCoreDetector.cs
│   ├── PhpDetector.cs
│   ├── JavaDetector.cs
│   ├── RubyDetector.cs
│   ├── GolangDetector.cs
│   └── HugoDetector.cs
└── Extensions/
```

## Core Interface

```csharp
public interface IPlatformDetector
{
    PlatformDetectorResult Detect(DetectorContext context);
}

public class PlatformDetectorResult
{
    public string Platform { get; set; }
    public string PlatformVersion { get; set; }
    public string AppDirectory { get; set; }
}
```

## Detection Logic by Platform

### Node.js
```csharp
// Marker files (priority order)
1. package.json           → Parse for "engines.node" version
2. package-lock.json      → Confirms npm usage
3. yarn.lock              → Confirms yarn usage
4. .nvmrc                 → Explicit version file
5. .node-version          → Explicit version file
```

### Python
```csharp
// Marker files
1. requirements.txt       → Standard deps file
2. setup.py               → Package setup
3. pyproject.toml         → Modern config (PEP 518)
4. Pipfile                → Pipenv
5. runtime.txt            → Explicit version (Heroku-style)
6. conda.yaml             → Conda environment
```

### .NET Core
```csharp
// Marker files
1. *.csproj               → C# project
2. *.fsproj               → F# project
3. *.vbproj               → VB project
4. *.sln                  → Solution file
5. global.json            → SDK version pinning
```

### Java
```csharp
// Marker files
1. pom.xml                → Maven
2. build.gradle           → Gradle (Groovy)
3. build.gradle.kts       → Gradle (Kotlin)
```

## Extraction Value: HIGH

### Why Extract?

1. **Standalone** - Minimal external dependencies
2. **Reusable** - Any build system needs platform detection
3. **Extensible** - Easy to add new platforms
4. **Well-tested** - Battle-tested detection logic

### Extraction Plan

```python
# Adapt to Python for Drydock Tools

PLATFORM_MARKERS = {
    "nodejs": {
        "files": ["package.json"],
        "version_sources": [".nvmrc", ".node-version", "package.json:engines.node"]
    },
    "python": {
        "files": ["requirements.txt", "setup.py", "pyproject.toml", "Pipfile"],
        "version_sources": ["runtime.txt", ".python-version", "pyproject.toml:python"]
    },
    # ... etc
}
```

### Drydock Tool Target

`Tools/analyzers/platform_detector.py`

## Dependencies

- `ISourceRepo` - File system abstraction (also extract)
- Logging - Replace with Python logging
- No external NuGet packages required

## Sample Detection Flow

```
Input: /path/to/project

1. Scan root directory
2. For each detector:
   a. Check marker files exist
   b. If found, parse for version
   c. Return PlatformDetectorResult
3. Aggregate all detected platforms
4. Return list (supports multi-platform apps)

Output: [
  { platform: "nodejs", version: "18.0.0" },
  { platform: "python", version: "3.11" }
]
```

---

*Analysis by: Drydock*
*Last Updated: 2025-01-29*

# Oryx - Project Overview

## Source

| Field | Value |
|-------|-------|
| Origin | Microsoft |
| Repository | https://github.com/microsoft/Oryx |
| Local Path | `Ship_Yard/_intake/oryx/` |
| License | MIT |
| Primary Language | C# (.NET 8.0), Go |
| Intake Date | 2025-01-29 |

## What Is It?

Oryx is Microsoft's **automated build system** that powers Azure App Service. It intelligently:

1. **Detects** application platforms by scanning for marker files
2. **Generates** build scripts tailored to detected platforms
3. **Executes** builds in containerized environments
4. **Produces** runtime-ready artifacts with startup scripts

## Why It's In Drydock

### For Extraction (Parts)

| Component | Value | Extraction Priority |
|-----------|-------|---------------------|
| Platform Detection System | Auto-classify any project type | HIGH |
| IProgrammingPlatform Interface | Extensible strategy pattern | HIGH |
| Manifest System | Track build provenance | MEDIUM |
| Template Engine Integration | Generate scaffolds | MEDIUM |
| Build Server API | HTTP-based build service | MEDIUM |
| Version Provider Chain | Fallback version resolution | LOW |

### For Whole Use (Shipping)

Oryx serves as the **shipping system** for assembled Drydock projects:

```
Projects/{assembled-project}/
        │
        ▼
   ┌─────────┐
   │  Oryx   │  ← Detects, builds, packages
   │  Build  │
   └─────────┘
        │
        ▼
Enterprise-Ready Artifact
```

## Key Characteristics

### Strengths

- **Multi-platform**: Node, Python, .NET, PHP, Java, Ruby, Go, Hugo
- **Zero-config**: Works out of the box via detection
- **Extensible**: Clean interfaces for adding platforms
- **Battle-tested**: Powers Azure App Service at scale
- **Well-documented**: Comprehensive docs and configuration options

### Considerations

- **Azure-centric**: Some telemetry/Azure-specific code to strip
- **.NET dependency**: Core is C#, requires .NET runtime
- **Docker-oriented**: Designed for containerized builds

## Supported Platforms

| Platform | Detection Files | Versions |
|----------|-----------------|----------|
| Node.js | `package.json`, `.nvmrc` | 10 - 22 |
| Python | `requirements.txt`, `pyproject.toml` | 2.7, 3.6 - 3.12 |
| .NET | `*.csproj`, `*.sln` | 2.1 - 8.0 |
| PHP | `composer.json` | 5.6 - 8.3 |
| Java | `pom.xml`, `build.gradle` | 8 - 21 |
| Ruby | `Gemfile` | 2.3 - 3.3 |
| Go | `go.mod` | 1.11+ |
| Hugo | `config.toml` | 0.76+ |

## Project Stats

```
Total Files: ~3,000+
Total Size: ~50MB (excluding test samples)
Languages: C# (70%), Go (15%), Bash (10%), Dockerfile (5%)
Test Coverage: Extensive (unit + integration)
```

## Related Analysis Documents

- [architecture.md](architecture.md) - Detailed architecture breakdown
- [components/detector.md](components/detector.md) - Detection system deep dive
- [components/platform-interface.md](components/platform-interface.md) - IProgrammingPlatform pattern
- [components/build-server.md](components/build-server.md) - HTTP API analysis
- [components/manifest-system.md](components/manifest-system.md) - Build manifest tracking

## Extraction Plan

See `_extraction/oryx/` for extracted components.

---

*Analysis by: Drydock*
*Last Updated: 2025-01-29*

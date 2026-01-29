# Component Analysis: Build Server API

## Overview

The Build Server provides an **HTTP API** for triggering builds remotely. This enables self-service builds without direct CLI access.

## Location

```
src/BuildServer/
├── Program.cs                  # ASP.NET Core entry
├── Startup.cs                  # Service configuration
├── Controllers/
│   └── BuildController.cs      # API endpoints
├── Services/
│   ├── IBuildService.cs        # Service interface
│   └── BuildService.cs         # Implementation
└── Models/
    └── Build.cs                # Build model
```

## API Endpoints

### POST /api/builds

Start a new build.

**Request:**
```json
{
    "sourcePath": "/path/to/source",
    "outputPath": "/path/to/output",
    "platform": "nodejs",        // optional, auto-detect if omitted
    "version": "18.0.0"          // optional
}
```

**Response:**
```json
{
    "id": "abc-123",
    "status": "Running",
    "sourcePath": "/path/to/source",
    "outputPath": "/path/to/output",
    "platform": "nodejs",
    "version": "18.0.0",
    "logPath": "/var/logs/builds/abc-123.log"
}
```

### GET /api/builds/{id}

Get build status.

**Response:**
```json
{
    "id": "abc-123",
    "status": "Completed",  // or "Running", "Failed", "Cancelled"
    "sourcePath": "/path/to/source",
    "outputPath": "/path/to/output",
    "platform": "nodejs",
    "version": "18.0.0",
    "logPath": "/var/logs/builds/abc-123.log"
}
```

## Core Interfaces

```csharp
// Models/Build.cs
public class Build
{
    public string Id { get; set; }
    public string Status { get; set; }
    public string Platform { get; set; }
    public string Version { get; set; }
    public string SourcePath { get; set; }
    public string OutputPath { get; set; }
    public string LogPath { get; set; }
}

// Services/IBuildService.cs
public interface IBuildService
{
    Task<Build> StartBuildAsync(Build build);
    Task<Build> GetBuildAsync(string id);
    Task<Build> MarkCompletedAsync(Build build);
    Task<Build> MarkFailedAsync(Build build);
    Task<Build> MarkCancelledAsync(Build build);
}
```

## Controller Implementation

```csharp
[Route("api/builds")]
[ApiController]
public class BuildController : ControllerBase
{
    private readonly IBuildService buildService;

    public BuildController(IBuildService buildService)
    {
        this.buildService = buildService;
    }

    [HttpPost]
    public async Task<IActionResult> PostAsync([FromBody] Build build)
    {
        var createdBuild = await this.buildService.StartBuildAsync(build);
        return this.Created($"api/builds/{createdBuild.Id}", createdBuild);
    }

    [HttpGet("{id}")]
    public async Task<IActionResult> GetAsync(string id)
    {
        var build = await this.buildService.GetBuildAsync(id);
        if (build == null) return this.NotFound();
        return this.Ok(build);
    }
}
```

## Extraction Value: MEDIUM

### Why Extract?

1. **Shipping system** - HTTP API for building assembled projects
2. **Self-service** - Developers trigger builds without CLI
3. **Async capable** - Long builds don't block
4. **Status tracking** - Monitor build progress

### Adaptation for Drydock

The Build Server becomes the **shipping dock** - projects assembled in Drydock get shipped out via this API.

```python
# Tools/shippers/build_server.py
# Python equivalent using FastAPI

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
import subprocess
import uuid

app = FastAPI(title="Drydock Build Server")

class BuildRequest(BaseModel):
    source_path: str
    output_path: str
    platform: str = None  # Auto-detect if not specified

class BuildResponse(BaseModel):
    id: str
    status: str
    source_path: str
    output_path: str
    platform: str
    log_path: str

builds = {}  # In-memory store (use Redis/DB in production)

@app.post("/api/builds", response_model=BuildResponse)
async def start_build(request: BuildRequest):
    build_id = str(uuid.uuid4())[:8]

    build = BuildResponse(
        id=build_id,
        status="Running",
        source_path=request.source_path,
        output_path=request.output_path,
        platform=request.platform or "auto",
        log_path=f"/var/logs/builds/{build_id}.log"
    )

    builds[build_id] = build

    # Trigger Oryx build in background
    # subprocess.Popen([...])

    return build

@app.get("/api/builds/{build_id}", response_model=BuildResponse)
async def get_build(build_id: str):
    if build_id not in builds:
        raise HTTPException(status_code=404, detail="Build not found")
    return builds[build_id]
```

## Integration with Drydock

```
Projects/{assembled-project}/
          │
          ▼
    POST /api/builds
          │
          ▼
   ┌──────────────────┐
   │  Drydock Build   │
   │  Server          │
   │                  │
   │  1. Detect plat  │
   │  2. Run Oryx     │
   │  3. Package      │
   └──────────────────┘
          │
          ▼
   Enterprise Artifact
```

## Dependencies to Remove

- Azure-specific telemetry
- ApplicationInsights integration
- Azure storage dependencies

## Keep / Adapt

- Controller pattern
- Build model
- Service interface
- Status tracking

---

*Analysis by: Drydock*
*Last Updated: 2025-01-29*

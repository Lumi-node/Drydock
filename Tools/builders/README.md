# Drydock Builders

Tools for building and shipping assembled projects.

## Overview

Builders take assembled Drydock projects and prepare them for deployment:

```
Projects/{my-project}/
        │
        ▼
   ┌─────────────────┐
   │    Builders     │
   │                 │
   │  - Detect plat  │
   │  - Build        │
   │  - Package      │
   │  - Ship         │
   └─────────────────┘
        │
        ▼
Enterprise-Ready Artifact
```

## Available Tools

### oryx_builder.py

**Ship projects using Microsoft Oryx.**

Oryx is the automated build system that powers Azure App Service. It auto-detects platforms and builds projects consistently.

```bash
# Check system readiness
python builders/oryx_builder.py check

# Detect platforms in a project
python builders/oryx_builder.py detect ../Projects/my-app

# Build a project
python builders/oryx_builder.py build ../Projects/my-app

# Build with specific output directory
python builders/oryx_builder.py build ../Projects/my-app --output /tmp/build

# Release (build + stage to Release/)
python builders/oryx_builder.py release ../Projects/my-app --version v1.0.0

# Ship to container registry + update Ocean
python builders/oryx_builder.py ship ../Release/my-app --registry ghcr.io/myorg

# View fleet deployment status
python builders/oryx_builder.py status

# Rollback to previous version
python builders/oryx_builder.py rollback ../Ocean/my-app --to v0.9.0
```

**Commands:**

| Command | Description |
|---------|-------------|
| `check` | Verify Docker and Oryx image availability |
| `detect` | Detect project platforms using Oryx |
| `build` | Build project with Oryx |
| `release` | Build + stage to Release/ with versioned manifest |
| `ship` | Ship release to Ocean (push + update tracking) |
| `status` | Show Ocean deployment status for all projects |
| `rollback` | Rollback Ocean project to previous version |

**Requirements:**
- Docker installed and running
- Internet access (to pull Oryx image)

**Supported Platforms:**
- Node.js (10-22)
- Python (2.7, 3.6-3.12)
- .NET Core (2.1-8.0)
- PHP (5.6-8.3)
- Java (8-21)
- Ruby (2.3-3.3)
- Go (1.11+)
- Hugo (0.76+)

## Workflow

### 1. Assemble Project

First, assemble your project in `Projects/` using extracted components.

### 2. Detect Platforms

```bash
python builders/oryx_builder.py detect ../Projects/my-app
```

Output:
```
Detected platforms:
  - nodejs: 18.0.0
  - python: 3.11
```

### 3. Build

```bash
python builders/oryx_builder.py build ../Projects/my-app
```

This creates:
- `Projects/my-app/dist/` - Built artifacts
- `Projects/my-app/dist/oryx-manifest.toml` - Build metadata
- `Projects/my-app/.drydock/logs/` - Build logs

### 4. Release

```bash
python builders/oryx_builder.py release ../Projects/my-app --version v1.0.0
```

This creates:
- `Release/my-app/dist/` - Built artifacts
- `Release/my-app/Dockerfile` - Container definition
- `Release/my-app/drydock-manifest.toml` - Build metadata with version

### 5. Ship

```bash
python builders/oryx_builder.py ship ../Release/my-app --registry myregistry.io
```

This:
- Builds a container image from Release/
- Pushes to the specified registry
- Updates `Ocean/my-app/current/` with deployment info
- Archives previous version to `Ocean/my-app/history/`

### 6. Status

```bash
python builders/oryx_builder.py status
```

Shows all projects deployed to Ocean/ with their current version, registry, and deployment date.

### 7. Rollback

```bash
python builders/oryx_builder.py rollback ../Ocean/my-app --to v0.9.0
```

Restores a previous version from `Ocean/my-app/history/` back to `current/`.

## Configuration

### Environment Variables

Pass to `build` command via `--env`:

| Variable | Description |
|----------|-------------|
| `PLATFORM_NAME` | Force platform (nodejs, python, etc.) |
| `PLATFORM_VERSION` | Force version |
| `PRE_BUILD_COMMAND` | Run before build |
| `POST_BUILD_COMMAND` | Run after build |
| `ENABLE_DYNAMIC_INSTALL` | Install SDKs dynamically |

### Project Configuration

Add `appsvc.yaml` to your project root:

```yaml
version: 1
pre-build: |
  echo "Running pre-build..."
post-build: |
  echo "Running post-build..."
```

## containerd_builder.py

**Docker-free container management using containerd directly.**

For environments without Docker daemon, uses containerd's `ctr` CLI for OCI-native operations. Supports air-gapped workflows via OCI archive import/export.

```bash
# Check system readiness
python builders/containerd_builder.py check

# Build project into containerd image
python builders/containerd_builder.py build ../Projects/my-app --version v1.0.0

# Release (build + stage to Release/)
python builders/containerd_builder.py release ../Projects/my-app --version v1.0.0

# Ship to Ocean via registry
python builders/containerd_builder.py ship ../Release/my-app --registry ghcr.io/myorg

# Export OCI archive (for air-gapped transfer)
python builders/containerd_builder.py export drydock/my-app:v1.0.0 --output my-app.tar

# Import OCI archive on target host
python builders/containerd_builder.py import my-app.tar

# List images in drydock namespace
python builders/containerd_builder.py images

# Rollback
python builders/containerd_builder.py rollback ../Ocean/my-app --to v0.9.0
```

**Commands:**

| Command | Description |
|---------|-------------|
| `check` | Verify containerd, ctr, socket, namespace |
| `pull` | Pull image from registry into drydock namespace |
| `push` | Push image to registry |
| `build` | Build project into containerd image |
| `release` | Build + stage to Release/ with OCI archive |
| `ship` | Ship release to Ocean (push + update tracking) |
| `export` | Export image as OCI tar archive |
| `import` | Import OCI tar archive |
| `images` | List images in drydock namespace |
| `rollback` | Rollback Ocean project to previous version |
| `status` | Show Ocean deployment status |

**Requirements:**
- containerd running (`sudo systemctl start containerd`)
- `ctr` CLI available
- Root/sudo access (containerd socket is root-only by default)
- BuildKit (optional, for Dockerfile-based builds)

**Air-Gapped Workflow:**
```
Build Host                    Target Host
──────────                    ───────────
containerd_builder.py build
containerd_builder.py export  ──→  scp archive.tar  ──→  containerd_builder.py import
                                                          ctr run ...
```

## Choosing a Builder

| Feature | oryx_builder.py | containerd_builder.py |
|---------|-----------------|----------------------|
| Container runtime | Docker | containerd |
| Build method | Oryx auto-detect | BuildKit / ctr layer |
| Platform detection | Oryx (comprehensive) | Marker-based (built-in) |
| Release/Ship/Rollback | Yes | Yes |
| Air-gapped support | No | Yes (OCI archives) |
| Namespace isolation | No | Yes (drydock namespace) |
| Requires Docker daemon | Yes | No |
| Run scripts | docker-compose.yaml | run.sh (ctr native) |

**Use oryx_builder.py when:**
- Docker is available
- You need Oryx's comprehensive platform auto-detection
- Building for Azure App Service compatibility

**Use containerd_builder.py when:**
- No Docker daemon available
- Need air-gapped deployments (OCI archive export/import)
- Want namespace isolation in containerd
- Running on minimal container hosts (containerd-only)

## Integration with Drydock

The builders are the final stage of the Drydock workflow:

```
Intake → Analysis → Extraction → Assembly → BUILDING/SHIPPING
                                                    ↑
                                               You are here

                                    ┌───────────────────────┐
                                    │     Choose Builder    │
                                    │                       │
                                    │  Docker? → oryx       │
                                    │  containerd? → ctr    │
                                    │  Air-gapped? → ctr    │
                                    └───────────────────────┘
```

Build artifacts can be:
- Deployed directly
- Pushed to container registries
- Exported as OCI archives for air-gapped transfer
- Stored in artifact repositories
- Used as base for further customization

---

*Drydock Tools*

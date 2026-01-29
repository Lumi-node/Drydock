# Ocean - Deployed Fleet Registry

The Ocean is where ships sail after leaving the Drydock. This directory tracks what's currently deployed and maintains history for rollback and audit.

## Philosophy

> "A ship in harbor is safe, but that is not what ships are built for."

The Ocean represents production - where your assembled and built projects actually run. Unlike the Drydock (development), the Ocean is:
- **Immutable** - What's deployed doesn't change until a new version ships
- **Traceable** - Every deployment is recorded
- **Reversible** - Can rollback to any previous voyage

## Structure

```
Ocean/
└── {project-name}/
    ├── current/                    # What's deployed NOW
    │   ├── registry.txt            # Container image URL
    │   ├── version.txt             # Semantic version
    │   ├── deployed.txt            # Deployment timestamp
    │   └── deployment.yaml         # Deployment configuration
    │
    └── history/                    # Past deployments (for rollback)
        ├── v1.2.0/
        │   ├── registry.txt
        │   ├── deployed.txt
        │   └── deployment.yaml
        ├── v1.1.0/
        │   └── ...
        └── v1.0.0/
            └── ...
```

## Files Explained

### current/registry.txt
The container image location:
```
ghcr.io/myorg/dynakernel:v1.2.0
```

### current/version.txt
Just the version number:
```
v1.2.0
```

### current/deployed.txt
Deployment metadata:
```
timestamp: 2025-01-29T16:00:00Z
deployed_by: ci-pipeline
build_id: abc123
release_path: Release/dynakernel
```

### current/deployment.yaml
How to deploy this version:
```yaml
# Kubernetes example
apiVersion: apps/v1
kind: Deployment
metadata:
  name: dynakernel
spec:
  replicas: 3
  template:
    spec:
      containers:
        - name: dynakernel
          image: ghcr.io/myorg/dynakernel:v1.2.0
          ports:
            - containerPort: 8000
```

Or Docker Compose:
```yaml
version: '3.8'
services:
  dynakernel:
    image: ghcr.io/myorg/dynakernel:v1.2.0
    ports:
      - "8000:8000"
```

## Commands

```bash
# Ship a release to Ocean (records in current/ and history/)
python Tools/builders/oryx_builder.py ship Release/my-app \
  --registry ghcr.io/myorg \
  --version v1.2.0

# View what's currently deployed
cat Ocean/my-app/current/version.txt

# View deployment history
ls Ocean/my-app/history/

# Rollback to previous version
python Tools/builders/oryx_builder.py rollback Ocean/my-app --to v1.1.0
```

## Workflow

### Shipping to Ocean

```
Release/dynakernel/
        │
        ▼ ship command
        │
┌───────────────────────────────────────┐
│  1. Push image to registry            │
│  2. Copy current/ → history/v{old}    │
│  3. Update current/ with new version  │
│  4. Record deployment metadata        │
└───────────────────────────────────────┘
        │
        ▼
Ocean/dynakernel/
├── current/          ← Updated to v1.2.0
└── history/
    └── v1.1.0/       ← Previous version preserved
```

### Rollback

```
Ocean/dynakernel/
├── current/          ← v1.2.0 (problematic)
└── history/
    └── v1.1.0/       ← Known good
        │
        ▼ rollback command
        │
┌───────────────────────────────────────┐
│  1. Copy current/ → history/v1.2.0    │
│  2. Copy history/v1.1.0 → current/    │
│  3. (Optional) Re-deploy              │
└───────────────────────────────────────┘
```

## Use Cases

### 1. "What's deployed?"
```bash
cat Ocean/dynakernel/current/version.txt
# v1.2.0
```

### 2. "When did we deploy this?"
```bash
cat Ocean/dynakernel/current/deployed.txt
# timestamp: 2025-01-29T16:00:00Z
```

### 3. "What versions have we shipped?"
```bash
ls Ocean/dynakernel/history/
# v1.0.0/  v1.1.0/
```

### 4. "What changed between v1.1 and v1.2?"
```bash
diff Ocean/dynakernel/history/v1.1.0/deployment.yaml \
     Ocean/dynakernel/current/deployment.yaml
```

### 5. "Rollback to last known good"
```bash
python Tools/builders/oryx_builder.py rollback Ocean/dynakernel --to v1.1.0
```

## Retention Policy

Suggested history retention:
- Keep last **5 versions** for quick rollback
- Archive older versions to cold storage
- Never delete versions that are in use somewhere

## Integration with CI/CD

The Ocean can be the source of truth for CI/CD:

```yaml
# GitHub Actions example
- name: Deploy
  run: |
    VERSION=$(cat Ocean/my-app/current/version.txt)
    IMAGE=$(cat Ocean/my-app/current/registry.txt)
    kubectl set image deployment/my-app app=$IMAGE
```

---

*"Ships at sea, sailing true."*

# Intake Workflow

How to bring a project into the Drydock for analysis.

## Steps

### 1. Prepare Intake Folder

```bash
mkdir -p Ship_Yard/_intake/{project-name}
```

### 2. Clone or Symlink

**For remote repositories:**
```bash
# Shallow clone (faster, no history)
git clone --depth 1 {repo-url} Ship_Yard/_intake/{project-name}

# Full clone (if you need history)
git clone {repo-url} Ship_Yard/_intake/{project-name}
```

**For local projects:**
```bash
# Symlink (live reference, no duplication)
ln -s /path/to/project Ship_Yard/_intake/{project-name}

# Copy (if you want a snapshot)
cp -r /path/to/project Ship_Yard/_intake/{project-name}
```

### 3. Create Analysis Folder

```bash
mkdir -p Ship_Yard/_analysis/{project-name}/components
```

### 4. Create Initial Analysis Doc

```bash
cp StartHere/templates/project-analysis.md Ship_Yard/_analysis/{project-name}/overview.md
```

Edit the overview with basic project information.

## Rules

1. **NEVER modify files in `_intake/`** - It's read-only reference
2. **Document everything** - Even obvious things, for future reference
3. **One project per folder** - No mixing projects in intake

## Checklist

- [ ] Project cloned/symlinked to `_intake/`
- [ ] Analysis folder created in `_analysis/`
- [ ] Overview document started
- [ ] README noted in Drydock root (Current Projects table)

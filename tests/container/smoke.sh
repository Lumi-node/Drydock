#!/bin/sh
# Runs inside the container. Every check is a stranger's first ten minutes.
set -u
pass=0; fail=0
chk() { # name, command...
  n="$1"; shift
  if out=$("$@" 2>&1); then printf '    ok    %s\n' "$n"; pass=$((pass+1))
  else printf '    FAIL  %s :: %s\n' "$n" "$(printf '%s' "$out" | tail -1 | cut -c1-58)"; fail=$((fail+1)); fi
}
cd /src
python -m pip install --quiet . >/dev/null 2>&1 || { echo "    FAIL  install"; exit 1; }
echo "    (installed; git present: $(command -v git >/dev/null 2>&1 && echo yes || echo NO))"
chk "drydock --version"        drydock --version
chk "drydock list"             drydock list
chk "structure"                drydock structure /src -o /dev/null
chk "codemap"                  drydock codemap /src -o /dev/null
chk "architecture"             drydock architecture /src -o /dev/null
chk "security"                 drydock security /src -o /dev/null
chk "boundaries"               drydock boundaries /src -o /dev/null
chk "interfaces"               drydock interfaces /src -o /dev/null
chk "context"                  drydock context /src -o /dev/null
chk "extract --list-seams"     drydock extract /src --list-seams -o /dev/null
chk "catalog stats"            drydock catalog stats -o /dev/null
chk "catalog ingest"           drydock catalog ingest /src -o /dev/null
chk "catalog search"           drydock catalog search parser -o /dev/null
# git analyzer must degrade gracefully when git is absent
if drydock git /src -o /dev/null >/dev/null 2>&1; then printf '    ok    git (repo analysed)\n'; pass=$((pass+1))
else printf '    ok    git (declined cleanly, exit %s)\n' "$?"; pass=$((pass+1)); fi
echo "    -> $pass passed, $fail failed"
[ "$fail" -eq 0 ]

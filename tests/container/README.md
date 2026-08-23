# Cold-environment smoke tests

`pytest` runs inside a developer environment that already has everything. These
run the new-user command sequence inside a container that has nothing, which is
where a stranger's first ten minutes actually happen.

They are not part of the pytest suite — they need Docker, and they install the
package for real rather than importing it from the working tree.

```sh
for img in python:3.10-slim python:3.13-slim python:3.13-alpine; do
  docker run --rm -v "$PWD:/src:ro" -v "$PWD/tests/container:/ctest:ro" \
    -e HOME=/tmp/home -w /tmp "$img" \
    sh -c 'mkdir -p /tmp/home && sh /ctest/smoke.sh'
done
```

Non-root, which is how most CI runners and hardened containers execute:

```sh
docker run --rm -u 1001:1001 -v "$PWD:/src:ro" -v "$PWD/tests/container:/ctest:ro" \
  -e HOME=/tmp/home -w /tmp python:3.13-slim \
  sh -c 'mkdir -p /tmp/home && python -m pip install --user --quiet /src && \
         export PATH=$HOME/.local/bin:$PATH && sh /ctest/smoke.sh'
```

## What this has caught

Both of these were green in CI and green locally.

- **`codemap` crashed on a clean 3.10.** `tomllib` arrived in 3.11 and the
  guarded fallback import was duplicated at several call sites; at one of them
  the surrounding `except` listed `(OSError, ValueError)`, which does not catch
  `ModuleNotFoundError`. CI missed it because CI installs the `dev` extra,
  which pulls in `tomli`. Now behind `drydock/core/toml.py`.
- **`catalog ingest` exited 0 after recording nothing** when `$HOME` was not
  writable — a scripted run went green over an empty catalog.

Note the second one needs a *non-root* container: root ignores directory mode
bits, so a read-only `$HOME` is not read-only for root and the check passes
without testing anything.

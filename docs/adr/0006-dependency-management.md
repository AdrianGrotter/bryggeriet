# 0006: Dependency Management (Nix + uv + npm)

**Status:** Proposed

**Date:** 2026-05-11

**Context:** Friends-only homebrew tracking app

**Related ADRs:**
- [0001: System Architecture Overview](0001-system-architecture-overview.md)
- [0004: Local Development Orchestration](0004-local-development-orchestration.md)
- [0005: Deployment Topology](0005-deployment-topology.md)

---

## Context

Local development for Bryggeriet touches three language runtimes — Python (the FastAPI api), Node (the Next.js web), and .NET (the Aspire AppHost from [ADR 0004](0004-local-development-orchestration.md)) — plus a handful of ambient tools: the `psql` client, `jq`, the GitHub CLI, the Vercel CLI, and the Bruno CLI for API tests. The friend group includes occasional contributors who may not have any of these installed, and who will not stick around to debug "your Python is 3.11 but the project wants 3.13" or "your `dotnet` is .NET 9 but Aspire 13 needs .NET 10".

The forcing function is the gap between `git clone` and a working dev shell. A README that lists eight `brew install`s and three `nvm`/`pyenv`/`dotnet install-script` steps is the failure mode we are avoiding. We want one command that puts every tool on the `PATH` at the right version, and we want CI to use the same one.

A secondary constraint is that we are not going to fight language ecosystems. Python wheels, npm modules, and NuGet packages each have a mature native package manager; treating them as Nix packages would mean repackaging every dependency upgrade. We use Nix for the toolchain layer (the runtimes and CLIs) and let each language manage its own deps with the tool the language community uses.

---

## Decision

### Toolchain layer (Nix flake)

A `flake.nix` at the repo root pins the toolchain to `nixos-25.05` (or whichever channel is the current stable as of May 2026). The flake exposes a single `devShell` containing:

- `uv` — Python project/dep manager.
- `python313` — the Python interpreter (`UV_PYTHON=python3.13` set in `shellHook`).
- `nodejs_22` and `corepack` — Node runtime and the package-manager shim.
- `dotnet-sdk_10` — .NET SDK for Aspire 13 (the AppHost targets `net10.0`).
- `postgresql_16` — the `psql` client (the server runs in a container, see [ADR 0004](0004-local-development-orchestration.md)).
- `git`, `direnv`, `jq`, `gh` — ambient tooling.
- `vercel-cli` — best-effort; if the Nixpkgs build lags, the flake notes the `npm i -g vercel` fallback in a comment.

`shellHook` sets:

```sh
export UV_PYTHON=python3.13
export DOTNET_CLI_TELEMETRY_OPTOUT=1
```

### Auto-entry

A `.envrc` at the repo root containing `use flake` causes `direnv` to enter the dev shell automatically on `cd`, provided the contributor has `nix-direnv` installed. The first-time setup is `direnv allow`.

### Language dep layer

1. **Python.** `apps/api/pyproject.toml` declares deps; `uv.lock` pins them. All Python commands run as `uv run <command>` from `apps/api/`.
2. **Node.** `apps/web/package.json` declares deps; `package-lock.json` pins them. `npm ci` for fresh installs, `npm install` for adds.
3. **.NET.** `apps/apphost/Bryggeriet.AppHost.csproj` declares NuGet refs; `packages.lock.json` pins them via `<RestorePackagesWithLockFile>true</RestorePackagesWithLockFile>` in the csproj.

### Bruno CLI

Bruno CLI is best-effort via Nix. If the Nixpkgs derivation is not current, the flake's `shellHook` falls back to checking for `@usebruno/cli` on the path and prints a one-line `npm i -g @usebruno/cli` hint. The Bruno GUI (used interactively, not in CI) is available via `nix shell nixpkgs#bruno` on demand and is not in the dev shell.

### CI

CI invokes commands through `nix develop -c <command>`, so the CI runner gets the same pinned toolchain as a contributor's laptop. No separate "set up Python 3.13" / "set up Node 22" steps in the workflow file.

---

## Rationale

### Why Nix over a README full of `brew install`s?

Reproducibility and single-command onboarding. A README has no way to enforce that a contributor's `python3` is 3.13 and not 3.11, or that their `dotnet` SDK is 9 and not 8 — Nix does. The cost is the Nix learning curve, but that cost is paid once at install time; daily use is `direnv allow` and the shell is just there.

### Why uv over Poetry or pip-tools?

Speed (uv is dramatically faster than Poetry on lock and install), native interpreter management (uv can pick the right Python without a separate `pyenv`), and a lockfile format that is well-supported by Nix and by CI. Poetry would also work; we picked uv because it is the lower-friction option on the install side and is what the Python community is converging on.

### Why npm over pnpm or yarn?

Vercel handles `package-lock.json` natively without configuration. Choosing pnpm would mean enabling Corepack on the Vercel build side and accepting a small ongoing risk of build-side breakage when pnpm versions change. We do not have a workspace large enough to benefit from pnpm's content-addressed store, and we are not running yarn-specific plugins anywhere. Default-path is the right path here.

### Why per-language package managers instead of putting every dep into Nix?

Treating Python wheels, npm modules, and NuGet packages as Nix packages would mean fighting each language ecosystem on every dependency upgrade. Nix is excellent at toolchain (the interpreters and CLIs); each language's native package manager is excellent at its own deps. We split the layers cleanly: Nix owns "what's on `PATH`", uv/npm/NuGet own "what's importable".

---

## Consequences

### Positive

1. **One command to onboard**: `direnv allow` (or `nix develop` for the explicit form) yields the full toolchain at the pinned versions.
2. **No version drift**: every contributor and CI run uses the same `python313`, `nodejs_22`, and `dotnet-sdk_10` from the same Nixpkgs commit.
3. **CI and local dev share the toolchain**: CI uses `nix develop -c <command>`; the only difference between local and CI is the working directory and the env vars.
4. **No `pyenv`/`nvm`/`dotnet install-script` chain**: contributors do not install language-specific version managers separately. The flake replaces all three.

### Negative

1. **Nix learning curve**: contributors new to Nix have to learn what `flake.nix` is, what `direnv allow` does, and what `nix develop` means before they can be productive. The README mitigates this but cannot eliminate it.
2. **First-time install is heavy**: a fresh Nix install plus the dev shell pulls multi-GB of derivations. Subsequent shells are instant; the first one is not.
3. **macOS Nix has rough edges**: code-signing interactions and `dotnet-sdk` on Apple Silicon have historically required small workarounds (a `LD_LIBRARY_PATH` tweak here, a Rosetta nudge there). These are tracked inline in the flake when they appear.
4. **Vercel CLI in Nixpkgs lags upstream**: the `vercel-cli` derivation is occasionally one or two minor versions behind. The flake includes a comment with the `npm i -g vercel` fallback when this matters.

### Neutral

1. **Three lockfiles, three sources of truth**: `uv.lock`, `package-lock.json`, and `packages.lock.json` each pin their own ecosystem. There is no unified "all deps" file; each is the source of truth for its language.
2. **Bruno CLI is best-effort in the flake**: when the Nixpkgs derivation is unavailable or stale, contributors fall back to a global npm install. Acceptable because Bruno is dev-only and not on the request path.
3. **The flake pins the Nixpkgs channel, not individual package versions**: bumping `nixos-25.05` to `nixos-25.11` upgrades everything in lock-step. That is the right default for this scale; we revisit if a single tool needs to move independently of the channel.

---

## Future Directions

1. **Cachix (or similar) binary cache.** A shared cache for the flake's closure cuts first-shell-entry time from "go get coffee" to "go fill a glass". Worth setting up once we have more than one contributor.
2. **CI cache for the Nix store.** The GitHub Action that wraps `nix develop -c <command>` can cache `/nix/store` between runs and skip the build phase entirely on cache hits.
3. **A `flake check` job in CI.** Validates the flake itself (evaluation, formatter, dead code) on every push; catches `flake.nix` regressions before they bite a contributor at `direnv allow` time.

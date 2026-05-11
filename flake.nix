# Bryggeriet — development environment flake
#
# Provides a reproducible dev shell for the Bryggeriet full-stack brewing-management app:
#   - Python 3.13 + uv (FastAPI backend)
#   - Node 22 LTS + corepack (Next.js frontend; pnpm/yarn via corepack)
#   - .NET SDK 10 (Aspire 13 AppHost for local orchestration)
#   - Aspire CLI (`aspire run`, `aspire publish` — the Aspire 13 workflow tool)
#   - PostgreSQL 16 client tooling (psql, pg_dump); server runs via Aspire/Docker
#   - Vercel CLI (deploy target), gh, jq, git, direnv
#
# Enter the shell with:
#     nix develop
# or, with nix-direnv installed and a matching .envrc, simply `cd` into the repo.
{
  description = "Bryggeriet dev shell — Python/FastAPI + Next.js + .NET Aspire + Postgres";

  inputs = {
    # Pinned to nixos-25.11 (stable channel current as of May 2026).
    nixpkgs.url = "github:NixOS/nixpkgs/nixos-25.11";
    flake-utils.url = "github:numtide/flake-utils";

    # Aspire 13 CLI — `aspire run` / `aspire publish` etc. Bundles its own
    # dotnet acquisition path so it works even when nixpkgs' dotnet lags.
    aspire-cli.url = "github:KennethHoff/aspire-cli-flake";
  };

  outputs = { self, nixpkgs, flake-utils, aspire-cli }:
    flake-utils.lib.eachSystem [
      "x86_64-darwin"
      "aarch64-darwin"
      "x86_64-linux"
      "aarch64-linux"
    ] (system:
      let
        pkgs = import nixpkgs {
          inherit system;
          # vercel-cli and a few others are marked unfree / require this in some channels.
          config.allowUnfree = true;
        };

        # .NET SDK 10 — required by Aspire 13 (the AppHost targets net10.0).
        # If your nixpkgs channel hasn't picked up dotnet-sdk_10 yet, fall back
        # to `pkgs.dotnet-sdk_9` and the AppHost csproj will need a TargetFramework
        # bump as a temporary workaround.
        dotnetSdk = pkgs.dotnet-sdk_10;

        # vercel-cli: present in nixpkgs as `nodePackages.vercel` (or `pkgs.vercel`
        # in newer channels). If neither resolves on your system, drop this entry
        # and run `npm i -g vercel` (or `corepack pnpm dlx vercel`) instead.
        vercelCli = pkgs.nodePackages.vercel or pkgs.vercel or null;

        # Bruno: the `bruno` package in nixpkgs is the Electron GUI app, NOT the CLI.
        # The CLI lives at `@usebruno/cli` on npm. We expose it via corepack/npm
        # rather than pulling in the desktop derivation here. If you want the GUI:
        #   nix shell nixpkgs#bruno
        # For the CLI in this shell, run once:
        #   npm i -g @usebruno/cli   # or: corepack pnpm add -g @usebruno/cli

        baseTools = with pkgs; [
          uv
          python313
          nodejs_22
          corepack_22
          dotnetSdk
          postgresql_16        # client tools: psql, pg_dump, pg_restore, etc.
          git
          direnv
          jq
          gh
        ];

        optionalTools =
          (if vercelCli != null then [ vercelCli ] else [ ]);
      in
      {
        devShells.default = pkgs.mkShell {
          packages = baseTools ++ optionalTools ++ [
            aspire-cli.packages.${system}.default
          ];

          shellHook = ''
            export UV_PYTHON=python3.13
            export DOTNET_CLI_TELEMETRY_OPTOUT=1
            echo "bryggeriet dev shell — $(python --version 2>&1), node $(node --version), .NET $(dotnet --version), aspire $(aspire --version 2>/dev/null || echo unknown)"
          '';
        };
      });
}

#!/usr/bin/env sh
# Build every C# / .NET target framework in Release (net8.0 .. net11.0 of QSP.Cli).
#   ./build.sh                 # dotnet build QSP.sln -c Release
#   ./build.sh --no-restore    # extra args are passed through to dotnet build
# Future variants (e.g. NativeAOT publish) can be added here behind an argument without touching langs.json.
set -eu
cd "$(dirname "$0")"
DOTNET="${DOTNET:-dotnet}"
export DOTNET_NOLOGO=1 DOTNET_CLI_TELEMETRY_OPTOUT=1
"$DOTNET" build QSP.sln -c Release "$@"

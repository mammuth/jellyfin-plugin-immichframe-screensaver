#!/usr/bin/env bash
# Builds dist/ImmichFrame Screensaver_1.0.0.0/ with the .NET SDK container. No local dotnet needed.
set -euo pipefail
cd "$(dirname "$0")"
out="dist/ImmichFrame Screensaver_1.0.0.0"
docker run --rm -u "$(id -u):$(id -g)" -e HOME=/tmp -e DOTNET_CLI_TELEMETRY_OPTOUT=1 \
  -e HTTP_PROXY -e HTTPS_PROXY -e NO_PROXY \
  -v "$PWD:/work" -w /work/src mcr.microsoft.com/dotnet/sdk:10.0 dotnet build -c Release --nologo -v quiet
mkdir -p "$out"
cp src/bin/Release/net10.0/Jellyfin.Plugin.ImmichFrame.dll meta.json "$out/"
ls -l "$out"

#!/usr/bin/env bash
# Builds dist/ImmichFrame Screensaver_<version>/ and the release zip with the .NET SDK container. No local dotnet needed.
# The version comes from meta.json.
set -euo pipefail
cd "$(dirname "$0")"
version=$(python3 -c 'import json; print(json.load(open("meta.json"))["version"])')
out="dist/ImmichFrame Screensaver_$version"
rm -rf dist
docker run --rm -u "$(id -u):$(id -g)" -e HOME=/tmp -e DOTNET_CLI_TELEMETRY_OPTOUT=1 \
  -e HTTP_PROXY -e HTTPS_PROXY -e NO_PROXY -e NUGET_PACKAGES=/tmp/nuget \
  -v "$PWD:/work" -w /work/src mcr.microsoft.com/dotnet/sdk:10.0 \
  dotnet build -c Release --nologo -v quiet "-p:Version=$version"
mkdir -p "$out"
cp src/bin/Release/net10.0/Jellyfin.Plugin.ImmichFrame.dll meta.json "$out/"
# DLL only: Jellyfin writes its own meta.json on catalog installs. Ours would turn off automatic updates.
python3 -m zipfile -c "dist/immichframe-screensaver_$version.zip" "$out/Jellyfin.Plugin.ImmichFrame.dll"
ls -l dist "$out"

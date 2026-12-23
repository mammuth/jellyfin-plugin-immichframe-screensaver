#!/usr/bin/env python3
"""Adds the version from meta.json to manifest.json, the catalog file Jellyfin reads.
Usage: update_manifest.py <plugin.zip> <download url> <release notes url>"""
import datetime, hashlib, json, os, sys

archive, source_url, notes_url = sys.argv[1:]
meta = json.load(open("meta.json"))
old = json.load(open("manifest.json"))[0]["versions"] if os.path.exists("manifest.json") else []

version = {
    "version": meta["version"],
    "changelog": notes_url,
    "targetAbi": meta["targetAbi"],
    "sourceUrl": source_url,
    "checksum": hashlib.md5(open(archive, "rb").read()).hexdigest(),  # Jellyfin only supports MD5 here
    "timestamp": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
}
plugin = {k: meta[k] for k in ("guid", "name", "description", "overview", "owner", "category")}
plugin["versions"] = [version] + [v for v in old if v["version"] != meta["version"]]
with open("manifest.json", "w") as f:
    f.write(json.dumps([plugin], indent=2, ensure_ascii=False) + "\n")

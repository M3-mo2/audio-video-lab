"""Resolve the first mp3 of an archive.org item and download it (public-domain sources only)."""
import json
import os
import sys
import urllib.parse
import urllib.request

ident = sys.argv[1] if len(sys.argv) > 1 else os.environ.get("ID", "")
if not ident:
    raise SystemExit("usage: fetch_audio.py <archive.org identifier>")

meta = json.load(urllib.request.urlopen(f"https://archive.org/metadata/{ident}"))
files = [f for f in meta.get("files", []) if f.get("name", "").lower().endswith(".mp3")]
if not files:
    raise SystemExit(f"no mp3 in {ident}")

url = f"https://archive.org/download/{ident}/" + urllib.parse.quote(files[0]["name"])
lic = meta.get("metadata", {}).get("licenseurl", "unknown")
title = meta.get("metadata", {}).get("title", ident)
creator = meta.get("metadata", {}).get("creator", "unknown")

print("item    :", ident)
print("title   :", title)
print("creator :", creator)
print("license :", lic)
print("audio   :", url)

urllib.request.urlretrieve(url, "src.mp3")
with open("LICENSE.txt", "w") as fh:
    fh.write(
        f"title: {title}\ncreator: {creator}\n"
        f"source: https://archive.org/details/{ident}\nlicense: {lic}\nfile: {files[0]['name']}\n"
    )
print("saved src.mp3", os.path.getsize("src.mp3") // 1024, "KB")

"""Refresh the bundled Genshin localization snapshot from the public npm registry."""
import hashlib
import io
import json
from pathlib import Path
import tarfile
from urllib.request import urlopen

LANGUAGES = ("ChineseTraditional", "English", "Japanese", "Korean", "Russian")
REGISTRY = "https://registry.npmjs.org/genshin-db"


def refresh():
    with urlopen(f"{REGISTRY}/latest", timeout=20) as response:
        release = json.load(response)
    version = release["version"]
    with urlopen(f"{REGISTRY}/-/genshin-db-{version}.tgz", timeout=30) as response:
        archive = response.read()
    if hashlib.sha1(archive).hexdigest() != release["dist"]["shasum"]:
        raise ValueError("Unexpected genshin-db archive checksum")
    with tarfile.open(fileobj=io.BytesIO(archive), mode="r:gz") as package:
        with package.extractfile("package/src/min/data.min.json") as data:
            localized = json.load(data)["data"]
    names = localized["ChineseSimplified"]["characters"]
    if len(names) < 100:
        raise ValueError("Incomplete genshin-db character roster")
    aliases = {}
    for ident, character in names.items():
        name = character["name"]
        if ident.startswith("traveler") or name in {"旅行者", "空", "荧"}:
            continue
        variants = aliases.setdefault(name, set())
        for language in LANGUAGES:
            entry = localized[language]["characters"].get(ident)
            if entry and entry["name"] != name:
                variants.add(entry["name"])
    snapshot = {"source": "https://www.npmjs.com/package/genshin-db", "version": version,
                "characters": {name: sorted(variants) for name, variants in sorted(aliases.items())}}
    output = Path(__file__).with_name("genshin_names.json")
    if output.exists():
        previous = json.loads(output.read_text(encoding="utf8"))["characters"]
        if len(snapshot["characters"]) < len(previous):
            raise ValueError("The upstream snapshot has fewer characters than the bundled snapshot")
    output.write_text(json.dumps(snapshot, ensure_ascii=False, indent=2) + "\n", encoding="utf8")
    print(f"genshin-db {version}: {len(aliases)} character names")


if __name__ == "__main__":
    refresh()

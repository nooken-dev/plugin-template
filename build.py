#!/usr/bin/env python3
"""Build the sample ZIPs with plugin.json at each archive root."""

import argparse
import json
from pathlib import Path
import subprocess
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

from tools.assets import field_kit_assets

ROOT = Path(__file__).resolve().parent
DIST = ROOT / "dist"
GUEST = ROOT / "guest"
TARGET = "wasm32-unknown-unknown"
PACKAGES = (ROOT / "field-kit", ROOT / "themes/field-kit-colors", ROOT / "themes/field-kit-interface")
GROUPS = ("commands", "models", "characters", "playable_characters", "wearables", "viewers")


def build_guest():
    output = GUEST / "target"
    subprocess.run(["cargo", "build", "--locked", "--release", "--target", TARGET,
                    "--target-dir", str(output)], cwd=GUEST, check=True)
    return (output / TARGET / "release/field_kit.wasm").read_bytes()


def package(source):
    manifest_bytes = (source / "plugin.json").read_bytes()
    manifest = json.loads(manifest_bytes)
    generated = field_kit_assets() if source.name == "field-kit" else {}
    if wasm := manifest.get("wasm"):
        generated[wasm] = build_guest()

    paths = {manifest.get("icon"), manifest.get("wasm")}
    for group in GROUPS:
        for entry in manifest.get(group, []):
            paths.update((entry.get("asset"), entry.get("icon")))
    interface = manifest.get("host_theme", {}).get("interface", {})
    paths.update(interface.get("fonts", {}).values())
    paths.update(name for name in ("LICENSE", "LICENSE.txt", "README.txt") if (source / name).is_file())
    files = {"plugin.json": manifest_bytes}
    for path in sorted(paths - {None}):
        local = source / path
        if local.is_file():
            files[path] = local.read_bytes()
        elif path in generated:
            files[path] = generated[path]
        else:
            raise SystemExit(f"{source.name}: Missing declared archive file {path}")

    DIST.mkdir(exist_ok=True)
    destination = DIST / (source.name + ".zip")
    with ZipFile(destination, "w") as archive:
        for name, content in files.items():
            archive.writestr(ZipInfo(name), content, compress_type=ZIP_DEFLATED)
    print(destination.relative_to(ROOT))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("package", nargs="?", choices=[source.name for source in PACKAGES],
                        help="build one sample ZIP (default: build all)")
    args = parser.parse_args()
    for source in PACKAGES:
        if args.package is None or args.package == source.name:
            package(source)


if __name__ == "__main__":
    main()

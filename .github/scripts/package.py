#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# Function: Assemble the release zip for one target (COM3D2 / COM3D25)
"""Assemble the release zip for one target.

Extracting the archive into the game root produces the layout BepInEx expects:

    BepInEx/plugins/<Plugin>.dll
    BepInEx/config/ShapekeyMaster/english.json
    BepInEx/config/ShapekeyMaster/ChineseSimplified.json
    BepInEx/config/ShapekeyMaster/espanol.json
    README.md

The translation files are required: ShapeKeyMaster refuses to start when the config
folder or its JSON files are missing.
"""

import argparse
import os
import sys
import time
import zipfile

PLUGIN_DIR = "BepInEx/plugins"
CONFIG_DIR = "BepInEx/config/ShapekeyMaster"
TRANSLATIONS_SOURCE = os.path.join("ShapekeyMaster", "Translations")

# Target definitions
TARGETS = {
    "COM3D2": {
        "plugin_dll": "COM3D2.ShapekeyMaster.Plugin.dll",
        "build_dir": "COM3D2",
        "tfm": "net35",
        "zip_name": "COM3D2.ShapekeyMaster.Plugin",
    },
    "COM3D25": {
        "plugin_dll": "COM3D25.ShapekeyMaster.Plugin.dll",
        "build_dir": "COM3D25",
        "tfm": "net48",
        "zip_name": "COM3D25.ShapekeyMaster.Plugin",
    },
}


def zip_date_time(path=None):
    """Timestamp for a zip entry: a file keeps its own modification time, a directory gets
    the packaging time."""
    stamp = os.path.getmtime(path) if path else time.time()
    local = time.localtime(stamp)
    # the zip timestamp cannot represent years before 1980
    if local.tm_year < 1980:
        return (1980, 1, 1, 0, 0, 0)
    return local[:6]


def add_dir(zf, name):
    info = zipfile.ZipInfo(name.rstrip("/") + "/", date_time=zip_date_time())
    info.external_attr = (0o40755 << 16) | 0x10
    info.compress_type = zipfile.ZIP_STORED
    zf.writestr(info, b"")


def add_file(zf, src, arcname):
    info = zipfile.ZipInfo(arcname, date_time=zip_date_time(src))
    info.external_attr = 0o100644 << 16
    info.compress_type = zipfile.ZIP_DEFLATED
    with open(src, "rb") as f:
        zf.writestr(info, f.read(), compresslevel=9)


def find_plugin_dll(build_root, target):
    """Search both <build_root>/<sub_dir>/<tfm> and <build_root>/<sub_dir> so packaging works
    regardless of AppendTargetFrameworkToOutputPath."""
    dll_name = target["plugin_dll"]
    candidates = [
        os.path.join(build_root, target["build_dir"], target["tfm"], dll_name),
        os.path.join(build_root, target["build_dir"], dll_name),
    ]
    for path in candidates:
        if os.path.isfile(path):
            return path
    searched = ", ".join(candidates)
    sys.exit(f"::error::{dll_name} not found (searched: {searched})")


def main():
    parser = argparse.ArgumentParser(description="Assemble a release zip")
    parser.add_argument("--target", required=True, choices=sorted(TARGETS))
    parser.add_argument("--version", required=True, help="e.g. 1.8.0")
    parser.add_argument(
        "--build-root",
        required=True,
        help="dotnet build output root (ShapekeyMaster/bin/Release)",
    )
    parser.add_argument("--repo-root", default=".", help="repository root")
    parser.add_argument("--output-dir", default="dist", help="output directory")
    args = parser.parse_args()

    target = TARGETS[args.target]
    repo_root = os.path.abspath(args.repo_root)
    build_root = os.path.abspath(args.build_root)

    if not os.path.isdir(build_root):
        sys.exit(f"::error::build root not found: {build_root}")

    plugin_dll_name = target["plugin_dll"]
    plugin_dll_path = find_plugin_dll(build_root, target)

    translations_dir = os.path.join(repo_root, TRANSLATIONS_SOURCE)
    if not os.path.isdir(translations_dir):
        sys.exit(f"::error::translations folder not found: {translations_dir}")

    translations = sorted(
        name for name in os.listdir(translations_dir)
        if name.lower().endswith(".json")
    )
    if not translations:
        sys.exit(f"::error::no translation json found in {translations_dir}")

    readme_md = os.path.join(repo_root, "README.md")
    if not os.path.isfile(readme_md):
        sys.exit(f"::error::missing file: {readme_md}")

    out_dir = os.path.join(repo_root, args.output_dir)
    os.makedirs(out_dir, exist_ok=True)
    zip_path = os.path.join(out_dir, f"{target['zip_name']}-{args.version}.zip")

    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as zf:
        add_dir(zf, "BepInEx")
        add_dir(zf, PLUGIN_DIR)
        add_dir(zf, "BepInEx/config")
        add_dir(zf, CONFIG_DIR)

        add_file(zf, plugin_dll_path, f"{PLUGIN_DIR}/{plugin_dll_name}")
        for name in translations:
            add_file(zf, os.path.join(translations_dir, name), f"{CONFIG_DIR}/{name}")

        add_file(zf, readme_md, "README.md")

    # Sanity check: no pdb debug symbols, and plugin/translation files are present
    with zipfile.ZipFile(zip_path) as zf:
        names = zf.namelist()
    bad = [n for n in names if n.lower().endswith(".pdb")]
    if bad:
        sys.exit(f"::error::unexpected entries in {zip_path}: {bad}")

    required = {f"{PLUGIN_DIR}/{plugin_dll_name}"}
    required.update(f"{CONFIG_DIR}/{name}" for name in translations)
    missing = sorted(required - set(names))
    if missing:
        sys.exit(f"::error::missing entries in {zip_path}: {missing}")

    size = os.path.getsize(zip_path)
    print(f"built {zip_path} ({len(names)} entries, {size} bytes)")
    print(f"  plugin dll: {plugin_dll_path}")
    print(f"  translations: {', '.join(translations)}")


if __name__ == "__main__":
    main()

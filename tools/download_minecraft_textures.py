#!/usr/bin/env python3
"""Download selected Minecraft Programmer Art textures into this repository.

The files are pulled from Mojang's official Java Edition client jars. By
default this script extracts the classic pre-Texture-Update block texture set
from 1.13.2, plus clouds, sun, moon phases, water, oak leaves/log textures,
and a legacy terrain.png atlas from 1.5.2.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import tempfile
import urllib.request
import zipfile
from pathlib import Path
from typing import Any

MANIFEST_URL = "https://piston-meta.mojang.com/mc/game/version_manifest_v2.json"
DEFAULT_PROGRAMMER_ART_VERSION = "1.13.2"
DEFAULT_LEGACY_TERRAIN_VERSION = "1.5.2"

KNOWN_CLIENT_DOWNLOADS = {
    # Official Mojang URLs, mirrored in the version manifest. These let the
    # downloader keep working if the manifest is temporarily unreachable.
    "1.13.2": {
        "sha1": "30bfe37a8db404db11c7edf02cb5165817afb4d9",
        "url": "https://piston-data.mojang.com/v1/objects/30bfe37a8db404db11c7edf02cb5165817afb4d9/client.jar",
    },
    "1.5.2": {
        "sha1": "465378c9dc2f779ae1d6e8046ebc46fb53a57968",
        "url": "https://piston-data.mojang.com/v1/objects/465378c9dc2f779ae1d6e8046ebc46fb53a57968/client.jar",
    },
}

BLOCK_ALIAS_FILES = {
    "leaves_oak.png": "oak_leaves.png",
    "log_oak.png": "oak_log.png",
    "log_oak_top.png": "oak_log_top.png",
    "water_still.png": "water_still.png",
    "water_still.png.mcmeta": "water_still.png.mcmeta",
    "water_flow.png": "water_flow.png",
    "water_flow.png.mcmeta": "water_flow.png.mcmeta",
}

ENVIRONMENT_FILES = (
    "clouds.png",
    "sun.png",
    "moon_phases.png",
)


def read_json(url: str) -> dict[str, Any]:
    with urllib.request.urlopen(url) as response:
        return json.load(response)


def download_file(url: str, destination: Path) -> None:
    destination.parent.mkdir(parents=True, exist_ok=True)
    with urllib.request.urlopen(url) as response, destination.open("wb") as output:
        shutil.copyfileobj(response, output)


def sha1sum(path: Path) -> str:
    digest = hashlib.sha1()
    with path.open("rb") as file:
        for chunk in iter(lambda: file.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def find_version_url(manifest: dict[str, Any], version: str) -> str:
    for entry in manifest["versions"]:
        if entry["id"] == version:
            return entry["url"]
    raise ValueError(f"Minecraft version {version!r} was not found in the official manifest")


def get_client_download(version: str, manifest: dict[str, Any] | None) -> dict[str, str]:
    if manifest is not None:
        version_json = read_json(find_version_url(manifest, version))
        return version_json["downloads"]["client"]
    try:
        return KNOWN_CLIENT_DOWNLOADS[version]
    except KeyError as exc:
        raise RuntimeError(
            f"No built-in client URL for {version!r}; rerun when the Mojang manifest is reachable"
        ) from exc


def download_client_jar(version: str, cache_dir: Path, manifest: dict[str, Any] | None) -> Path:
    client = get_client_download(version, manifest)
    jar = cache_dir / f"minecraft-client-{version}.jar"

    if not jar.exists() or sha1sum(jar) != client["sha1"]:
        print(f"Downloading Minecraft Java Edition {version} client jar...")
        download_file(client["url"], jar)

    actual = sha1sum(jar)
    if actual != client["sha1"]:
        raise RuntimeError(
            f"SHA-1 mismatch for {jar}: expected {client['sha1']}, got {actual}"
        )
    return jar


def extract_member(jar: Path, member: str, destination: Path) -> bool:
    with zipfile.ZipFile(jar) as archive:
        try:
            info = archive.getinfo(member)
        except KeyError:
            return False
        destination.parent.mkdir(parents=True, exist_ok=True)
        with archive.open(info) as source, destination.open("wb") as output:
            shutil.copyfileobj(source, output)
        return True


def extract_programmer_art(jar: Path, output_dir: Path) -> None:
    texture_dir = output_dir / "textures"
    blocks_dir = texture_dir / "blocks"
    aliases_dir = texture_dir / "block"
    environment_dir = texture_dir / "environment"

    with zipfile.ZipFile(jar) as archive:
        block_members = [
            name
            for name in archive.namelist()
            if name.startswith("assets/minecraft/textures/blocks/")
            and not name.endswith("/")
        ]
        if not block_members:
            raise RuntimeError(f"No classic block textures found in {jar}")

        for member in block_members:
            relative = Path(member).relative_to("assets/minecraft/textures/blocks")
            target = blocks_dir / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            with archive.open(member) as source, target.open("wb") as output:
                shutil.copyfileobj(source, output)

        for source_name, alias_name in BLOCK_ALIAS_FILES.items():
            source = blocks_dir / source_name
            if not source.exists():
                raise RuntimeError(f"Expected extracted texture is missing: {source}")
            shutil.copy2(source, aliases_dir / alias_name)

        for filename in ENVIRONMENT_FILES:
            member = f"assets/minecraft/textures/environment/{filename}"
            try:
                info = archive.getinfo(member)
            except KeyError as exc:
                raise RuntimeError(f"Expected environment texture is missing: {member}") from exc
            target = environment_dir / filename
            target.parent.mkdir(parents=True, exist_ok=True)
            with archive.open(info) as source, target.open("wb") as output:
                shutil.copyfileobj(source, output)

    print(f"Extracted {len(block_members)} terrain/block texture files to {blocks_dir}")
    print(f"Wrote oak/water aliases to {aliases_dir}")
    print(f"Wrote clouds, sun, and moon textures to {environment_dir}")


def extract_legacy_terrain(jar: Path, output_dir: Path) -> None:
    target = output_dir / "legacy" / "terrain.png"
    if not extract_member(jar, "terrain.png", target):
        raise RuntimeError(f"Expected legacy terrain.png was not found in {jar}")
    print(f"Wrote legacy terrain atlas to {target}")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("assets/programmer_art"),
        help="Directory to populate with extracted textures.",
    )
    parser.add_argument(
        "--cache-dir",
        type=Path,
        default=None,
        help="Optional directory for downloaded client jars; defaults to a temporary directory.",
    )
    parser.add_argument(
        "--programmer-art-version",
        default=DEFAULT_PROGRAMMER_ART_VERSION,
        help="Minecraft Java Edition version used for classic individual block textures.",
    )
    parser.add_argument(
        "--legacy-terrain-version",
        default=DEFAULT_LEGACY_TERRAIN_VERSION,
        help="Minecraft Java Edition version used for legacy terrain.png.",
    )
    parser.add_argument(
        "--skip-legacy-terrain",
        action="store_true",
        help="Do not download/extract legacy terrain.png.",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    args.output.mkdir(parents=True, exist_ok=True)

    print("Reading Mojang version manifest...")
    try:
        manifest = read_json(MANIFEST_URL)
    except OSError as exc:
        print(
            "Warning: could not read the Mojang version manifest; "
            "falling back to built-in official URLs for the default versions."
        )
        print(f"Manifest error: {exc}")
        manifest = None

    if args.cache_dir is None:
        with tempfile.TemporaryDirectory(prefix="minecraft-textures-") as temp:
            cache_dir = Path(temp)
            programmer_jar = download_client_jar(args.programmer_art_version, cache_dir, manifest)
            extract_programmer_art(programmer_jar, args.output)
            if not args.skip_legacy_terrain:
                legacy_jar = download_client_jar(args.legacy_terrain_version, cache_dir, manifest)
                extract_legacy_terrain(legacy_jar, args.output)
    else:
        args.cache_dir.mkdir(parents=True, exist_ok=True)
        programmer_jar = download_client_jar(args.programmer_art_version, args.cache_dir, manifest)
        extract_programmer_art(programmer_jar, args.output)
        if not args.skip_legacy_terrain:
            legacy_jar = download_client_jar(args.legacy_terrain_version, args.cache_dir, manifest)
            extract_legacy_terrain(legacy_jar, args.output)


if __name__ == "__main__":
    main()

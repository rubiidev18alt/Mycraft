# Minecraft texture assets

This folder is reserved for the Minecraft texture assets used by Mycraft.

The repository includes `tools/download_minecraft_textures.py`, which populates
`assets/programmer_art/` from Mojang's official Java Edition client jars:

```sh
python3 tools/download_minecraft_textures.py
```

The downloader extracts:

- the classic pre-Texture-Update terrain/block textures from Java Edition 1.13.2;
- oak leaves, oak log side/top, still water, and flowing water aliases under
  `assets/programmer_art/textures/block/`;
- `clouds.png`, `sun.png`, and `moon_phases.png` under
  `assets/programmer_art/textures/environment/`;
- a legacy `terrain.png` atlas from Java Edition 1.5.2 under
  `assets/programmer_art/legacy/`.

Minecraft textures are Mojang/Microsoft assets. Make sure your use of downloaded
files complies with the Minecraft EULA and usage guidelines before distributing
them.

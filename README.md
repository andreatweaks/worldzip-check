# WorldZip Check

**[Try WorldZip Check in your browser](https://worldzip-check.harmoniouspineapple6.chatgpt.site/)**. No install and no ZIP upload.

Know whether a Minecraft Java backup ZIP actually contains your worlds **before** wiping a drive or migrating a launcher. WorldZip Check works offline, needs only Python 3.9 or later, and never extracts a file or modifies a save.

```sh
python3 worldzip.py /path/to/backup.zip
python3 worldzip.py /path/to/backup.zip --expect 'Cabin World' --verify
python3 worldzip.py /path/to/modpack.zip --json
```

On Windows, replace `python3` with `py -3`. Export or back up the instance while Minecraft is closed. You can inspect manual world ZIPs and launcher exports without opening Minecraft or providing account credentials.

- Finds `level.dat` or `level.dat_old` inside ZIPs, including nested instance folders; reports the paths and counts direct world region files.
- Recognizes common Prism/MultiMC, CurseForge and Modrinth archive markers. A pack manifest does not mean that player worlds were included.
- `--expect` checks a world folder name or an exact ZIP-relative path; repeat for multiple worlds.
- `--verify` streams payloads for ZIP CRC checks. It skips encrypted archives and archives declaring more than 4 GiB uncompressed. Use it with backups you trust.
- Exit status: 0 = no flagged issues; 1 = warnings or missing expected worlds; 2 = bad arguments or unreadable ZIP.

A nonempty `level.dat` and valid ZIP checksums do **not** prove that a world is playable, that it has every required mod, or that all chunks are present. The tool does not parse NBT, inspect nested ZIPs, or restore files. Keep the original until a copied world loads in a compatible Minecraft instance.

## Development

Run `python3 -m unittest -v` from this folder. The tests create disposable ZIPs; no real save data is required. For bug reports, include a sanitized list of archive paths and the launcher version; don’t upload private save files.

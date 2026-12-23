# Spleen

Filters the clutter out of your photos. Written in [Blood](https://github.com/anomalyco/blood).

**Status:** early. `spleen scan FOLDER` finds clutter and `spleen list FOLDER` shows it. It cannot move anything yet: `spleen review FOLDER` opens a placeholder page. The scan needs the image model at `~/.local/share/spleen/clip-vit-b16.spleen`, made with `tools/convert_weights.py`. See the [plan](PLAN.md).

## Develop

Needs Blood 0.0.19, Clang 16 or newer, and `uv` for the developer tools.

| Command | What it does |
|---|---|
| `blood check && blood lint` | Type-check and lint |
| `blood test` | Generated-input tests |
| `blood test --release` | Ordinary tests. Without `--release` they don't link on Linux with GNU `ld` in Blood 0.0.19 |
| `tools/check_model.sh CACHE_DIR` | Compares the Blood model with ONNX Runtime on the photos in `CACHE_DIR/images` |

| Path | Contents |
|---|---|
| `matrix.blood` | Fast matrix multiplication |
| `vision.blood` | The image half of CLIP ViT-B/16 |
| `scan.blood` | Looks through a folder and remembers what it saw |
| `suggest.blood` | Decides what is clutter |
| `kinds.blood`, `kinds_table.blood` | Compares a photo with descriptions of each kind |
| `picture.blood`, `exif.blood` | Turns a photo's bytes into what Spleen compares |
| `review.blood` | The private review page |
| `moves.blood` | Moves files, survives crashes, undoes moves. Not reachable from the command line yet |
| `tools/prototype/` | The Python test the plan is based on, kept to check results against |

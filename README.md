# Spleen

Filters the clutter out of your photos. Written in [Blood](https://github.com/anomalyco/blood).

**Status:** early. The image model works, and `spleen review FOLDER` opens a placeholder page. There is nothing useful to run yet. See the [plan](PLAN.md).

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
| `picture.blood` | Turns a photo into the model's input |
| `review.blood` | The private review page |
| `moves.blood` | Moves files, survives crashes, undoes moves. Not reachable from the command line yet |
| `tools/prototype/` | The Python test the plan is based on, kept to check results against |

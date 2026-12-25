This is a Blood package (`package.blood` + `.blood` files).
Run `blood guide` for syntax/laws, `blood guide std` for typed stdlib signatures, and `blood guide list` for all topics.
Run `blood check` and `blood test` after edits (both auto-sync disk).

Tests need two runs in Blood 0.0.19 on Linux: `blood test` for generated-input tests and `blood test --release` for ordinary ones. A test counts only if it ran in one of them.
`tools/check_model.sh` proves changes to `matrix.blood`, `vision.blood` or `picture.blood`.
`tools/check_scan.py ./spleen CACHE_DIR` (run with `uv run --script`) proves changes to scanning and suggestions, against the Python prototype.
`tools/check_review.py ./spleen CACHE_DIR` (same way) proves changes to the review page, moving and undoing, in Google Chrome.
`tools/check_agent.py ./spleen CACHE_DIR haiku tidy` (or `approve`; same way) proves changes to `--help` and to what agents can do. It costs the owner's Claude usage, so run it only for those.

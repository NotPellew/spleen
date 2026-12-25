This is a Blood workspace: the engine and command line at the root, the phone app's screen in `phone/`, and its Android side in `android/`.
Run `blood guide` for syntax/laws, `blood guide std` for typed stdlib signatures, and `blood guide list` for all topics.
Run `blood check` and `BLOOD_TEST_VM=1 blood test` after edits (both auto-sync disk).

`tools/check_model.sh` proves changes to `matrix.blood`, `vision.blood` or `picture.blood`.
`tools/check_scan.py ./spleen CACHE_DIR` (run with `uv run --script`) proves changes to scanning and suggestions, against the Python prototype.
`tools/check_review.py ./spleen CACHE_DIR` (same way) proves changes to the review page, moving and undoing, in Google Chrome.
`tools/check_agent.py ./spleen CACHE_DIR haiku tidy` (or `approve`; same way) proves changes to `--help` and to what agents can do. It costs the owner's Claude usage, so run it only for those.
`tools/build_android.py MODEL OUTPUT.apk` builds the Android app. Prove changes to `phone/` or `android/` on a phone: scan, move, refuse, undo, and end the app halfway. Moving needs the phone unlocked. With `--test`, everything else also works over the lock screen. In the x86 emulator, Blood 0.0.23 misreads files because it asks for the processor type at run time.

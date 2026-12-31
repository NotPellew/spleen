This is a Blood workspace: the engine and command line at the root, the phone app's screen in `phone/`, and its Android side in `android/`.
Everything people see is in English and German, side by side: `phone/texts.blood`, `page_texts.blood`, `window_texts.blood` and `trash_texts.blood`. The German says "du" and is as plain as the English. What programs and agents read stays English.
Run `blood guide` for syntax/laws, `blood guide std` for typed stdlib signatures, and `blood guide list` for all topics.
Run `blood check` and `blood test` after edits (both auto-sync disk).

`tools/check_scan.py ./spleen CACHE_DIR` (run with `uv run --script`) proves changes to scanning, suggestions and the image model, against the same model in Python. `CACHE_DIR` needs `kinds-1.spleen` and some photos in `images/`.
`tools/train/compare.py` proves a new image model against the big one. Examine it on pictures it did not learn from. After publishing one, raise the numbers in `seen-3.jsonl`, `looks-1.bin` and `taste-1.json` (`scan.blood`) with each new model, or photos seen before keep the old model's answers.
`tools/check_review.py ./spleen CACHE_DIR` (same way) proves changes to the review page, moving, undoing and deleting, in Google Chrome.
Both also run on Windows. Changes to `system.blood`, `dialog.blood`, `desktop.blood`, `trash.blood` or `trash_windows.c`, to what a double-click does, or to how files are listed, moved and flushed, need them there as well.
`tools/check_agent.py ./spleen CACHE_DIR haiku tidy` (or `approve`; same way) proves changes to `--help` and to what agents can do. It costs the owner's Claude usage, so run it only for those.
`tools/build_android.py MODEL OUTPUT.apk` builds the Android app. Prove changes to `phone/` or `android/` on a phone: scan, refuse, delete, undo, learn, forget, and end the app halfway. Deleting needs the phone unlocked. With `--test`, everything else also works over the lock screen. In the x86 emulator, Blood 0.0.26 misreads files because it asks for the processor type at run time. For a try there, add a `uname` to `android/bridge.c` that says `aarch64`.

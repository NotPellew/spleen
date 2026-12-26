# Spleen

Filters the clutter out of your photos. Written in [Blood](https://github.com/anomalyco/blood).

**Status:** early, tested on made-up folders only. `spleen scan FOLDER` finds clutter, and `spleen review FOLDER` opens a page where you choose what moves to `FOLDER/Clutter`. Nothing is ever deleted: the page's Undo button or `spleen undo FOLDER` puts the last move back. Spleen refuses to move photos on disks that can't rename a file without the risk of overwriting another, such as NFS, or that give files no lasting numbers, such as FAT and exFAT on memory cards and USB sticks. Undo works only in the very folder the photos were moved in, not in a copy of it from a backup. Photos you let stay are not suggested again. The scan needs the image model at `~/.local/share/spleen/kinds-1.spleen` (16 MB; [elsewhere on Windows](#on-windows)), made with `tools/train/`. See the [plan](PLAN.md).

## Use it with an AI agent

Any agent with a shell can use Spleen: `spleen --help` tells it everything. It can scan, list and drop suggestions and open the review page, but only you can approve a move, on that page. Spleen gives the agent file names, types and scores, but no pictures. File names do reach the agent's provider. An agent that may read your files could also open the photos itself; the help tells it not to, but only the agent's own permissions can prevent it.

## On Windows

For Windows 10 and 11 with an Intel Haswell, AMD Zen or newer processor. You need `spleen.exe`, which works without installing anything else, and the image model:

1. Put `spleen.exe` in a folder of your choice, and `kinds-1.spleen` in `%LOCALAPPDATA%\spleen` (paste that into Explorer's address bar; create the folder if it is missing).
2. Open a terminal in the folder with `spleen.exe`: right-click in it and choose *Open in Terminal*.
3. Run `.\spleen scan "$HOME\Pictures"`, then `.\spleen review "$HOME\Pictures"`. Ctrl+C in the terminal ends the review as well.

`spleen.exe` is not signed, so Windows may warn that it protected your PC. *More info* and *Run anyway* start it. A double-click only makes a window flash up: Spleen needs a command.

- **OneDrive:** photos that are only online, or might be, are skipped and counted, never downloaded. To include them, choose *Always keep on this device* in Explorer and scan again.
- **Photos that another program has open**, or in folders you may not write to, may refuse to move. They stay where they are, and you can try again.
- **Memory cards and USB sticks:** Spleen moves nothing on FAT and exFAT, because files have no lasting numbers there and it could not tell after a crash which photo is which.
- **Not tested:** a real OneDrive account (only folders set up through the same Windows functions), other cloud drives, network drives, ReFS, a power cut, Windows 10.

## On an Android phone

A first test version for Android 13 and newer. You choose a folder in `DCIM` or `Pictures`, or everything in one of them. Android doesn't let apps move photos anywhere else, so downloads and WhatsApp's own folder stay out of reach. The app looks through the folder, shows what it found, and moves what you approve to `DCIM/Clutter` or `Pictures/Clutter`. The magnifying glass on a photo opens it over the whole screen, where you swipe through all suggestions and zoom in. Android asks you before the app may see your photos and before each move. Undo works as on the PC, and an album stays in the list while its photos are in Clutter.

A Pixel 7a looks at about 40 photos a second, and only new ones the next time. Keep the app open meanwhile: in the background Android slows it down or stops it, and then it goes on when you come back. Backup apps such as Google Photos, Immich and Nextcloud keep what they already have, so the clutter stays in the cloud. If Nextcloud's app uploads all of `DCIM` or `Pictures`, it uploads moved photos a second time. On a PC with Nextcloud's sync folder, the moves happen on the server too.

The app is Blood too, except for the window, permissions and the moves themselves, which only Android's Java classes can do. Build it with `tools/build_android.py`, which says what it needs.

## Develop

Needs Blood 0.0.23, Clang 16 or newer, and `uv` for the developer tools. On Windows also `lld-link` (part of LLVM) and the Visual Studio Build Tools with a Windows SDK.

| Command | What it does |
|---|---|
| `blood pkg fetch` | Get Blood's packages, once |
| `blood build spleen.main --release -o spleen` | Build the program. On Windows, `-o spleen.exe` |
| `blood check && blood lint` | Type-check and lint |
| `BLOOD_TEST_VM=1 blood test` | All tests. The setting runs the phone screen's tests without Blood's window code, which doesn't compile for tests on Linux in Blood 0.0.23 |
| `tools/check_scan.py`, `tools/check_review.py` | Check a built `spleen` on a made-up folder, the second one in Google Chrome. Both take `./spleen CACHE_DIR` and run with `uv run --script`, on Windows too |
| `tools/check_agent.py` | Lets Claude Code tidy a made-up folder. Uses your Claude account |
| `tools/train/pictures.py`, then `tools/train/train.py` | Make the image model. Needs an Nvidia card with 16 GB |
| `tools/train/compare.py` | Compares that model with the big one it learned from, on folders of your own |
| `spleen judge MODEL PHOTO...` | Says how well each photo fits each kind, and how long that took |

| Path | Contents |
|---|---|
| `matrix.blood` | Fast matrix multiplication |
| `vision.blood`, `judge.blood` | The image model, and a command to try it |
| `scan.blood` | Looks through a folder and remembers what it saw |
| `suggest.blood`, `drops.blood` | Decide what is clutter, and remember what you let stay |
| `picture.blood`, `exif.blood` | Turns a photo's bytes into what Spleen compares |
| `review.blood`, `page.blood` | The private review page: its server, and its HTML, CSS and JavaScript |
| `moves.blood` | Moves files, survives crashes, undoes moves. `moves_model_tests.blood` proves the steps |
| `system.blood` | The few Linux and Windows functions that Blood's library lacks |
| `phone/` | The phone app's screen |
| `android/` | What connects that screen and the engine above with Android |
| `tools/train/` | Teaches the image model what CLIP ViT-B/16 knows about photos, screenshots, papers and memes |
| `tools/prototype/` | The Python test the plan is based on, kept to check results against |

## Licence

[MIT](LICENSE)

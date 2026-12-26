# Spleen

Filters the clutter out of your photos. Written in [Blood](https://github.com/anomalyco/blood).

**Status:** early, tested on made-up folders only. `spleen scan FOLDER` finds clutter, and `spleen review FOLDER` opens a page where you choose what moves to `FOLDER/Clutter`. Nothing is ever deleted: the page's Undo button or `spleen undo FOLDER` puts the last move back. Photos you let stay are not suggested again. The scan needs the image model at `~/.local/share/spleen/kinds-1.spleen` (16 MB), made with `tools/train/`. See the [plan](PLAN.md).

## Use it with an AI agent

Any agent with a shell can use Spleen: `spleen --help` tells it everything. It can scan, list and drop suggestions and open the review page, but only you can approve a move, on that page. Spleen gives the agent file names, types and scores, but no pictures. File names do reach the agent's provider. An agent that may read your files could also open the photos itself; the help tells it not to, but only the agent's own permissions can prevent it.

## On an Android phone

A first test version for Android 13 and newer. You choose a folder in `DCIM` or `Pictures`, or everything in one of them. Android doesn't let apps move photos anywhere else, so downloads and WhatsApp's own folder stay out of reach. The app looks through the folder, shows what it found, and moves what you approve to `DCIM/Clutter` or `Pictures/Clutter`. The magnifying glass on a photo opens it over the whole screen, where you swipe through all suggestions and zoom in. Android asks you before the app may see your photos and before each move. Undo works as on the PC.

A Pixel 7a looks at about 40 photos a second, and only new ones the next time. Keep the app open meanwhile: in the background Android slows it down or stops it, and then it goes on when you come back. Backup apps such as Google Photos, Immich and Nextcloud keep what they already have, so the clutter stays in the cloud. If Nextcloud's app uploads all of `DCIM` or `Pictures`, it uploads moved photos a second time. On a PC with Nextcloud's sync folder, the moves happen on the server too.

The app is Blood too, except for the window, permissions and the moves themselves, which only Android's Java classes can do. Build it with `tools/build_android.py`, which says what it needs.

## Develop

Needs Blood 0.0.23, Clang 16 or newer, and `uv` for the developer tools.

| Command | What it does |
|---|---|
| `blood check && blood lint` | Type-check and lint |
| `BLOOD_TEST_VM=1 blood test` | All tests. The setting runs the phone screen's tests without Blood's window code, which doesn't compile for tests on Linux in Blood 0.0.23 |
| `tools/check_scan.py`, `tools/check_review.py` | Check a built `spleen` on a made-up folder, the second one in Google Chrome. Both take `./spleen CACHE_DIR` and run with `uv run --script` |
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
| `moves.blood` | Moves files, survives crashes, undoes moves |
| `phone/` | The phone app's screen |
| `android/` | What connects that screen and the engine above with Android |
| `tools/train/` | Teaches the image model what CLIP ViT-B/16 knows about photos, screenshots, papers and memes |
| `tools/prototype/` | The Python test the plan is based on, kept to check results against |

## Licence

[MIT](LICENSE)

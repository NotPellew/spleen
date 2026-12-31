![A small, cracked, purple spleen with a monocle beside a receipt for a toaster, in candlelight](docs/banner.jpg)

# Spleen, the photo tidier

**Finds the screenshots, receipts and copies among your photos and puts them in one place, so that you can delete them all at once.** On a phone, it also learns from what you delete and finds more like it. It runs on your own device, deletes nothing unless you press Delete, and has an undo button.

By hand, you would open thousands of photos one by one. Spleen looks at all of them, sorts the clutter into groups and marks it for you. You look it over, tap what should stay, and press one button.

Your spleen filters your blood. This one filters your photos, and it is written in [Blood](https://github.com/anomalyco/blood).

## It learns what you call clutter

Your clutter isn't mine. So the phone app looks at what is in your phone's trash and what you left alone, and marks photos like those you deleted, in a group of their own. After each deletion it looks again, and often finds more. That works for any kind of picture, not only for those Spleen knows.

- It starts once 20 photos are in the trash and at least 50 stay. What you deleted before you had Spleen counts, too.
- Undo takes the lesson back. A photo that you let stay counts three times.
- What it learned stays on your phone. A switch turns it off, and then Spleen forgets everything.

In a test with the author's own photos, it found 321 of 403 deleted photos that it hadn't learned from, and marked 10 that had stayed.

## On a phone and on a computer

| | Android | Linux and Windows |
|---|---|---|
| Looks at | The whole phone, or one folder | One folder |
| Marks | Screenshots, papers and receipts, copies, what you usually delete, and memes if you want | Screenshots, papers and receipts, copies |
| Then | *Delete* puts them in the phone's trash | One button moves them to the folder `Clutter`, *Delete all* puts them in the trash |
| Undo | For 30 days, until Android empties its trash | Until you delete them |
| Learns from you | Yes | Not yet |

## Can and can't

| Can | Can't |
|---|---|
| Find screenshots, photographed papers and receipts, and copies of the same photo | Find blurry photos or similar shots |
| Read JPEG, PNG and WebP | Read HEIC, AVIF, TIFF, DNG or videos |
| Look at 1,000 photos in about 24 seconds on a Pixel 7a, and only at new ones the next time | Run on a Mac or an iPhone |
| Keep the best one of several copies | Always be right |
| Speak English or German, whichever your device speaks | Speak other languages |

**How often is it right before it learns anything?** On 299 of the author's own photos it recognised 59 of 62 screenshots, all 8 papers and all 28 copies. Of 2,000 ordinary public photos, it wrongly suggested 13. It recognises only some memes. That is why nothing happens until you say so.

## Your photos are safe

- **Nothing is deleted unless you press Delete, and delete means the trash.** You are asked once more, with the number of photos. Then they are in the trash of your system, where you can get them back until it is emptied. Some systems do that by themselves after a while, Android after 30 days. Spleen never deletes for good.
- **What is marked as a copy goes only while its better version is still there**, unless you chose that one as well. Screenshots, papers and photos like those you usually delete are marked with all their copies, because they are clutter themselves. A photo that changed since Spleen looked at it stays. Whatever stays, Spleen says how many and why.
- **Nothing is uploaded.** There is no account. The image model has 16 MB and runs on your device.
- **Nothing is overwritten.** On a computer, each photo moves to `Clutter` in a single step that fails if something has the name already. Where a disk can't promise that, Spleen refuses to move anything. On a phone, Spleen moves nothing itself.
- **Crashes are planned for.** The tests kill Spleen at 60 random moments while it moves and deletes on a computer, and [a model of every step](PLAN.md) is checked for all possible orders of events.

Spleen is new, though, so keep a backup, as you should anyway.

## Install

**There is no download yet.** For now, Spleen is for people who can build a program themselves. You need two things: the program, which takes a few minutes, and the image model, which takes a strong graphics card. Without the model, Spleen builds and passes its tests, but can't scan photos.

### 1. The image model

Spleen looks for a file named `kinds-1.spleen` (16 MB). It isn't in this repository, and is planned as a download with the first release. Until then, you can train one on Linux with an Nvidia card with 16 GB, [uv](https://docs.astral.sh/uv/), and common fonts such as DejaVu or Liberation:

```sh
mkdir model
uv run --script tools/train/pictures.py model
uv run --script tools/train/train.py model kinds-1.spleen
```

The first script downloads about 18 GB of public pictures and keeps 3 GB. The second takes about 25 minutes on a GeForce RTX 5070 Ti. Your model will not be exactly the one that the numbers above are about.

### 2. The program

Spleen needs exactly Blood 0.0.26, because Blood still changes a lot between versions. If you already have a newer one, set `BLOOD_TOOLCHAIN_AUTO=1`, and it gets the right one by itself on Linux.

#### Linux

You need an Intel Haswell, AMD Zen or newer processor, `git`, `curl` and Clang 16 or newer. On Ubuntu 24.04, `sudo apt install git curl clang` is enough.

```sh
curl -fsSLO https://github.com/anomalyco/blood/raw/HEAD/tools/install/install.sh
sh install.sh --version 0.0.26
export PATH="$HOME/.blood/bin:$PATH"

git clone https://github.com/NotPellew/spleen && cd spleen
blood pkg fetch
blood build spleen.main --release -o spleen
```

Put `kinds-1.spleen` beside `spleen` or in `~/.local/share/spleen/`. If both have one, the one beside it counts. Then run `./spleen scan ~/Pictures` and `./spleen review ~/Pictures`. The review opens in your browser.

#### Windows 11

You need an Intel Haswell, AMD Zen or newer processor, Clang 16 or newer with `lld-link` (both part of LLVM), the Visual Studio Build Tools with a Windows SDK, and [Blood 0.0.26 for Windows](https://github.com/anomalyco/blood/releases/tag/v0.0.26).

```powershell
blood pkg fetch
blood build spleen.main --release -o spleen.exe
python tools/windows_icon.py spleen.exe
```

The last line gives the program its icon and needs Python. You can leave it out.

1. Put `kinds-1.spleen` beside `spleen.exe`, or in `%LOCALAPPDATA%\spleen`. The one beside it goes first.
2. Double-click `spleen.exe` and choose the folder with your photos. A window shows how far Spleen is.
3. The review opens in your browser. Press *Finish* there when you are done, or close Spleen's window.

If something goes wrong, the window stays open and says what to do. To undo a move later, double-click again and choose the same folder. In a terminal, Spleen takes commands: `.\spleen --help` lists them.

#### Android 13 or newer

The app is built on Linux, with Blood and the packages from above. You also need a JDK (21 works), the Android NDK (r30 works), and the Android SDK with a platform and build tools (37 works).

```sh
export JAVA_HOME=... ANDROID_NDK_HOME=... ANDROID_HOME=...
export PATH="$JAVA_HOME/bin:$PATH"
python3 tools/build_android.py kinds-1.spleen spleen.apk
```

The app contains the model. Install it with `adb install spleen.apk`, and open it. It is signed with a key that the script makes on your computer, so it can't be updated later by an app from somebody else, including a future release.

## Good to know

**Phones**
- Spleen sees the photos of all apps, also downloads and those from WhatsApp. If you delete a photo from there, it will probably be missing from the chat, too.
- Android asks you before the app may see your photos, before each deletion and before each undo.
- One deletion takes up to 2,000 photos, because Android accepts no more in one question. Then there is a next one.
- After a deletion, everything that you left counts as worth keeping, also what you didn't scroll to. The more you look through, the better it learns.
- Keep the app open while it looks through your photos. In the background, Android slows it down or stops it. It goes on when you come back.

**Cloud backups**
- On a phone, a cloud app may keep its copy of a photo you delete, or delete it as well. That is up to the app, and not tested yet.
- On a PC with Nextcloud's sync folder, the moves happen on the server too.
- OneDrive on Windows: photos that are only online, or might be, are skipped and counted, never downloaded. To include them, choose *Always keep on this device* in Explorer and scan again.

**Where it refuses to delete photos**
- Places without a trash, such as many network drives. You can still open `Clutter` and delete there.
- On Windows, when the recycle bin is switched off or nearly full, or a photo is too large for it, because Windows would delete something for good then.
- Copies moved with a version of Spleen from before the delete button, because it didn't write down which better version they belong to.

**Where it refuses to move photos**
- Memory cards and USB sticks with FAT or exFAT on a PC, because files have no lasting numbers there, and Spleen could not tell after a crash which photo is which.
- Network drives over NFS.
- Undo works only in the very folder the photos were moved in, not in a copy of it from a backup.

**Not tested yet:** what cloud apps on a phone do when you delete, Windows 10, Android 13 to 16, phones other than Pixels, a full recycle bin, a real OneDrive account, Dropbox, Google Drive, network drives on Windows, a real power cut.

## Use it with an AI agent

Any agent with a shell can use Spleen: `spleen --help` tells it everything. It can scan, list and drop suggestions and open the review page, but only you can approve a move or delete anything, on that page. Spleen gives the agent file names, types and scores, but no pictures. File names do reach the agent's provider. An agent that may read your files could also open the photos itself; the help tells it not to, but only the agent's own permissions can prevent it.

## Develop

[Install](#install) says what you need. The developer tools also need `uv`.

| Command | What it does |
|---|---|
| `blood pkg fetch` | Get Blood's packages, once |
| `blood build spleen.main --release -o spleen` | Build the program. On Windows, `-o spleen.exe` |
| `blood check` | Type-check |
| `blood lint` | Style advice. It lists some known warnings and then ends with status 1 |
| `blood test` | All tests |
| `tools/check_scan.py`, `tools/check_review.py` | Check a built `spleen` on a made-up folder, the second one in Google Chrome. Both take `./spleen CACHE_DIR` and run with `uv run --script`, on Windows too. `CACHE_DIR` needs `kinds-1.spleen` and a folder `images` with some photos |
| `tools/check_agent.py` | Lets Claude Code tidy a made-up folder. Uses your Claude account |
| `tools/build_android.py MODEL OUTPUT.apk` | Builds the Android app. With `--test`, it also opens over the lock screen |
| `tools/windows_icon.py spleen.exe` | Puts the icon into a built `spleen.exe`, on Windows |
| `tools/make_icons.py` | Makes the icons for Android and Windows from `docs/icon.svg` and `docs/icon-one-colour.svg`. Needs Google Chrome. Run it with `uv run --script` |
| `tools/train/pictures.py`, then `tools/train/train.py` | Make the image model. Needs an Nvidia card with 16 GB |
| `tools/train/compare.py` | Compares that model with the big one it learned from, on folders of your own |
| `spleen judge MODEL PHOTO...` | Says how well each photo fits each kind, and how long that took |

| Path | Contents |
|---|---|
| `main.blood` | The commands, and what a double-click on Windows does |
| `matrix.blood` | Fast matrix multiplication |
| `vision.blood`, `judge.blood` | The image model, and a command to try it |
| `scan.blood` | Looks through a folder and remembers what it saw |
| `suggest.blood`, `drops.blood` | Decide what is clutter, and remember what you let stay |
| `learn.blood` | Learns from what a person deletes |
| `picture.blood`, `exif.blood` | Turns a photo's bytes into what Spleen compares |
| `review.blood`, `page.blood` | The private review page: its server, and its HTML, CSS and JavaScript |
| `moves.blood` | Moves files, survives crashes, undoes moves. `moves_model_tests.blood` proves the steps |
| `deleting.blood`, `trash.blood` | Decide what may go from Clutter to the trash, and put it there. `trash_windows.c` does the last step on Windows |
| `system.blood`, `dialog.blood` | The few Linux and Windows functions that Blood's library lacks, and Windows' dialog for choosing a folder |
| `bin.blood` | Decides what may go to the trash of a phone, and finds it there for an undo |
| `phone/` | The phone app's screen |
| `android/` | What connects that screen and the engine above with Android |
| `tools/train/` | Teaches the image model what CLIP ViT-B/16 knows about photos, screenshots, papers and memes |
| `tools/prototype/` | The Python test the plan is based on, kept to check results against |

## Licence

Spleen's code is under the [MIT licence](LICENSE). The image model started from [TinyCLIP](https://github.com/wkcn/TinyCLIP) (MIT) and learned from [OpenAI's CLIP](https://github.com/openai/CLIP) (its repository is under MIT and doesn't mention the model files separately), with made-up pictures and public ones listed under CC BY 2.0 or 4.0, Apache 2.0, MIT or CDLA-Permissive 1.0. [`tools/train/pictures.py`](tools/train/pictures.py) names every collection.

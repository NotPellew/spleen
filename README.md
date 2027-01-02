![A purple spleen with a monocle mops up the paint that drips from a sign: Spleen, written in Blood](docs/banner.jpg)

# Spleen, the photo tidier

**Finds the screenshots, receipts and copies among your photos and puts them in one place, so that you can delete them all at once.** On a phone, it also learns from what you delete and finds more like it. It runs on your own device, deletes nothing unless you press Delete, and has an undo button.

By hand, you would open thousands of photos one by one. Spleen looks at all of them, sorts the clutter into groups and marks it for you. You look it over, tap what should stay, and press one button.

Your spleen filters your blood. This one filters your photos, and it is written in [Blood](https://github.com/anomalyco/blood).

**[Get Spleen](#install)** · Two short films: [The Trial, 53 seconds](https://github.com/NotPellew/spleen/releases/latest/download/spleen-film.mp4) · [The Museum, 59 seconds](https://github.com/NotPellew/spleen/releases/latest/download/spleen-museum.mp4), also [in German](https://github.com/NotPellew/spleen/releases/latest/download/spleen-museum-de.mp4)

![The phone app twice: screenshots marked for the trash, and below them copies, of which the best one stays](docs/phone.png)

## It learns what you call clutter

Your clutter isn't mine. So the phone app looks at what is in your phone's trash and what you left alone, and marks photos like those you deleted, in a group of their own. After each deletion it looks again, and often finds more. That works for any kind of picture, not only for those Spleen knows.

- It starts once 20 photos are in the trash and at least 50 stay. Screenshots and copies don't count, because Spleen finds those anyway. What you deleted before you had Spleen counts, too.
- Undo takes the lesson back. A photo that you let stay counts three times.
- What it learned stays on your phone. A switch turns it off, and then Spleen forgets everything.

In a test with the author's own photos, it found 321 of 403 deleted photos that it hadn't learned from, and marked 10 that had stayed.

## On a phone and on a computer

| | Android | Linux and Windows |
|---|---|---|
| Looks at | The whole phone, or one folder | One folder |
| Marks | Screenshots, papers and receipts, copies, what you usually delete, and memes if you want | Screenshots, papers and receipts, copies |
| Then | *Delete* puts them in the phone's trash | One button moves them to the folder `Clutter` (in German `Aussortiert`), *Delete all* puts them in the trash |
| Undo | For 30 days, until Android empties its trash | Until you delete them |
| Learns from you | Yes | Not yet |

## Can and can't

| Can | Can't |
|---|---|
| Find screenshots, photographed papers and receipts, and copies of the same photo | Find blurry photos or similar shots |
| Read JPEG, PNG, WebP and HEIC, the format of iPhones | Read AVIF, TIFF, DNG or videos |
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

Get the file for your device from the [latest release](https://github.com/NotPellew/spleen/releases/latest). The image model is included, and nothing else is downloaded later.

**Android 13 or newer:** open `spleen-android.apk` on your phone, and allow your browser to install apps if Android asks. Android may warn you about an app from outside its store, and in some countries it makes you wait a day first.

**Windows 11:** unpack `spleen-windows.zip` and double-click `spleen.exe`. Windows doesn't know who made it and says so. *More info*, then *Run anyway* starts it.

1. Choose the folder with your photos. A window shows how far Spleen is.
2. The review opens in your browser. Press *Finish* there when you are done, or close Spleen's window.
3. To undo a move later, double-click again and choose the same folder.

If something goes wrong, the window stays open and says what to do. In a terminal, `.\spleen --help` lists the commands.

**Linux, such as Ubuntu 22.04 or newer:**

```sh
tar -xzf spleen-linux.tar.gz && cd spleen
./spleen scan ~/Pictures
./spleen review ~/Pictures
```

The review opens in your browser.

On a computer, you need an Intel Haswell, AMD Zen or newer processor, so most from 2013 on. `SHA256SUMS` in the release has a checksum for every file. You can also [build Spleen yourself](docs/BUILDING.md).

## Good to know

**HEIC photos**
- They take longer than others: about half a second each on one processor core of a PC, where a JPEG takes a few hundredths. Spleen uses up to eight cores, and looks at each photo only once.
- On the review page you see a JPEG that Spleen makes for the moment, because most browsers can't show HEIC. Your file stays as it is.
- A Live Photo's short film is a file of its own (`.MOV`). Spleen doesn't know it, so it stays where it is when its photo goes.
- Rare kinds can't be read, for example with full colour detail (4:4:4). Spleen names each file that it can't read.

**Huge photos**
- Spleen reads photos with 108 or 200 megapixels, as some Samsung and Xiaomi phones take them.
- The limits are 1,000 megapixels for JPEG and PNG and 67 for WebP, and 300 MB for each file. Rare kinds end at 32 megapixels: WebP that is transparent, lossless or animated, and interlaced PNG.

**Phones**
- Spleen sees the photos of all apps, also downloads and those from WhatsApp. If you delete a photo from WhatsApp, it will be gone from the chat, too.
- Android asks you before the app may see your photos, before each deletion and before each undo.
- One deletion takes up to 2,000 photos, because Android accepts no more in one question. Then there is a next one.
- After a deletion, everything that you left counts as worth keeping, also what you didn't scroll to. The more you look through, the better it learns.
- Keep the app open while it looks through your photos. In the background, Android slows it down or stops it. It goes on when you come back.

**Cloud backups**
- On a phone, a cloud app may keep its copy of a photo you delete, or delete it as well. That is up to the app, and not tested yet.
- On a PC with Nextcloud's sync folder, the moves happen on the server too.
- OneDrive on Windows: photos that are only online, or might be, are skipped and counted, never downloaded. To include them, choose *Always keep on this device* in Explorer and scan again.

**Where it refuses to delete photos**
- Places without a trash that only you can open, such as many network drives. You can still open `Clutter` and delete there.
- On Windows, when the recycle bin is switched off or nearly full, or a photo is too large for it, because Windows would delete something for good then.
- Copies moved with a version of Spleen from before the delete button, because it didn't write down which better version they belong to.

**Where it refuses to move photos**
- Memory cards and USB sticks with FAT or exFAT on a PC, because files have no lasting numbers there, and Spleen could not tell after a crash which photo is which.
- Network drives over NFS.
- Undo works only in the very folder the photos were moved in, not in a copy of it from a backup.

**Not tested yet:** what cloud apps on a phone do when you delete, Windows 10, Android 13, phones other than Pixels (Android 14 to 16 ran only in an emulator), a full recycle bin, a real OneDrive account, Dropbox, Google Drive, network drives on Windows, a real power cut.

## Use it with an AI agent

Any agent with a shell can use Spleen: `spleen --help` tells it everything. It can scan, list and drop suggestions and open the review page, but only you can approve a move or delete anything, on that page. Spleen gives the agent file names, types and scores, but no pictures. File names do reach the agent's provider. An agent that may read your files could also open the photos itself; the help tells it not to, but only the agent's own permissions can prevent it.

## Develop

[Build Spleen yourself](docs/BUILDING.md) says what you need. The developer tools also need `uv`.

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
| `tools/package.py LINUX WINDOWS APK MODEL FOLDER` | Packs the downloads for a release |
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
| `huge_jpeg.blood`, `huge_png.blood` | Read JPEGs and PNGs that are too large for Blood's own library |
| `heic.blood`, `hevc.blood` and the other `hevc_*.blood` | Read HEIC files and decode the pictures in them |
| `review.blood`, `page.blood` | The private review page: its server, and its HTML, CSS and JavaScript |
| `moves.blood` | Moves files, survives crashes, undoes moves. `moves_model_tests.blood` proves the steps |
| `deleting.blood`, `trash.blood` | Decide what may go from Clutter to the trash, and put it there. `trash_windows.c` does the last step on Windows |
| `system.blood`, `dialog.blood` | The few Linux and Windows functions that Blood's library lacks, and Windows' dialog for choosing a folder |
| `visitors.blood` | Keeps other accounts on the same computer off the review page |
| `bin.blood` | Decides what may go to the trash of a phone, and finds it there for an undo |
| `phone/` | The phone app's screen |
| `android/` | What connects that screen and the engine above with Android |
| `tools/train/` | Teaches the image model what CLIP ViT-B/16 knows about photos, screenshots, papers and memes |
| `tools/prototype/` | The Python test the plan is based on, kept to check results against |

## Licence

Spleen's code is under the [MIT licence](LICENSE). The image model started from [TinyCLIP](https://github.com/wkcn/TinyCLIP) (MIT) and learned from [OpenAI's CLIP](https://github.com/openai/CLIP) (its repository is under MIT and doesn't mention the model files separately), with made-up pictures and public ones listed under CC BY 2.0 or 4.0, Apache 2.0, MIT or CDLA-Permissive 1.0. [`tools/train/pictures.py`](tools/train/pictures.py) names every collection. [`docs/NOTICES.txt`](docs/NOTICES.txt) has the licences of everything that is part of a download.

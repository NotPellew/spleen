# Spleen: plan for version 1

The spleen filters blood and clears out old cells. Written 2026-12-23. Status: all 7 steps done; released on 2027-01-01.

**The phone app works differently since 2026-12-31;** see "On a phone". Where this plan speaks of moves and of `Clutter`, it means computers.

## Goal

Point Spleen at a photo folder. It suggests clutter, you review it on a local page, and approved files move to a `Clutter` folder with one-click undo. On a phone, they go straight to the phone's trash. An AI agent can do the same work through the command line, but there is no command to approve a move or to delete.

**In version 1:** screenshots, papers and receipts, exact copies and near-exact copies.

**Not in version 1:** blurry shots, look-alike shots, trips, faces, videos, deleting anything for good, Nextcloud's own API, a native window.

## Why these types

From the test on 347 of the owner's photos:

| Type | Suggestions that were right |
|---|---|
| Screenshots | 70 of 71 |
| Papers and receipts | 18 of 20 |
| Copies that match almost exactly | 11 of 11 |
| Look-alike shots taken close together | 9 of 18, so left out |

## Written in Blood

Everything that ships is Blood, except the review page's HTML, CSS and JavaScript. No OpenBLAS or ONNX Runtime, and C only in two small bridges, to Java on Android and to the recycle bin on Windows.

Measured on the main PC (Ryzen 7 9800X3D) with Blood 0.0.19.

| Check | Result |
|---|---|
| Decode a 12-megapixel JPEG and shrink it to 224 px | 92 ms including startup, against 143 ms for Pillow; every pixel identical |
| The same with a progressive JPEG | 150 ms, against 169 ms; every pixel identical |
| Image model's core maths, Blood's own `blas.Ref` | about 1.1 s per step, about 40 s per photo: too slow |
| The same, our own Blood routine, one core | about 0.3 s per photo |
| The same, OpenBLAS, one core | about 0.2 s per photo |

The per-photo model times above cover only the main matrix multiplications. The full model, measured in step 1, takes about 0.28 s per photo on one core. For large photos, add about 0.1 s for decoding. 10,000 photos would then take roughly 16 minutes on 4 cores: an estimate, not a measurement.

### What Blood provides, and what we write

| Need | Source |
|---|---|
| JPEG, PNG, WebP decoding and resizing | `image` |
| HEIC decoding | We write it, since 2027-01-02; see "HEIC" |
| Review page server | `http`, on 127.0.0.1 only, without TLS |
| Command line | We write it: six commands and two flags |
| Windows' dialog for choosing a folder | We call Windows in `dialog.blood`. Blood's `ui.desktop` has one, but Blood 0.0.23 refuses to build it on Windows |
| Files, tasks, JSON | `std` |
| Tests with a fake file system | `std.sys.MemFs`, `std.sys.SimFs` |
| EXIF (date, camera, rotation) | We write a small reader; `image` ignores EXIF |
| Image model | We write it, starting from the routine in `matrix.blood` |

Steps 1 to 6 used the picture half of CLIP ViT-B/16. A small model that learned from it has replaced it; see "The small model".

## How it works

1. **Scan** (`spleen scan DIR`): reads each photo, records size, hash, date, camera and model result. Results are cached outside the photo folder, so a second scan only reads new or changed files. Broken files and those in unknown formats are counted and reported, never silently skipped.
2. **Suggest:** the rules from `tools/prototype/analyse.py`, limited to the version 1 types, with two changes. A photo is a copy only if it is close to the version that stays, not through a third one. Papers and screenshots are never called copies, not even identical ones: a copy's better version has to stay, and theirs is suggested as well. (Changed in step 6; until then, moving both was possible.) Since 2026-12-26, you can choose the better version as well, by tapping or clicking it. It is never suggested, and "Move all" leaves it alone..
3. **Review** (`spleen review DIR`): opens a private local page. Nothing is selected for you beyond the suggestions, and nothing moves until you press Approve. Since 2027-01-02, photos that may be real ones have a place of their own, as on the phone. They stay unless you click them, and the choice lasts as long as the page is open.
4. **Move:** approved files go to `DIR/Clutter/<type>/`, keeping their subfolders.
5. **Undo:** one click, or `spleen undo DIR`, puts a whole batch back.
6. **Agent:** uses the same commands as you: `scan`, `list`, `drop` and `undrop` for suggestions, `review` to open the page on your screen, and `undo`. `--json` prints results for programs, and `--help` explains everything an agent needs. No MCP server: any agent with a shell can use Spleen without setup, and nothing sits in its context until it's needed.

**A double-click on Windows** does steps 1 and 3 in one go. Spleen asks for a folder, scans it and opens the review, and stops at every problem until the person presses Enter. It does so only without arguments, in a console window that no other program uses and with nothing redirected, so terminals, scripts and agents don't meet a dialog. A script that opens a new console window without arguments does, but the dialog only asks for a folder. The dialog only picks the folder; moves still need the page. Closing the window works like Ctrl+C: a move that is running gets a few seconds to finish. If it needs longer, that is the crash that the journal is for. Two Spleens for one folder each have their own page, and what one has moved, the other leaves alone and says so.

**Open Clutter** (since 2026-12-27) shows the folder in the system's file manager. The page's order names no folder, and Spleen opens only the real Clutter folder of the library that the page is about.

**Languages** (since 2026-12-27): the app follows Android's language or the one chosen for Spleen in its settings, the review page the browser's, and the folder dialog and its window Windows'. Any German is German, everything else English. Both versions of a text stand together in the code, so a missing one does not compile. Commands, their output and the log are English everywhere.

**The folder's name** (since 2027-01-01) is `Aussortiert` for people whose page is German, with `Screenshots`, `Belege` and `Kopien` in it, because "Clutter" is no German word. Where this plan says `Clutter`, it means both. A library keeps the folder it has, also if somebody opens the page in the other language. Undo and delete go by the places in the log, so they work for both. People may well have a folder `Aussortiert` of their own. It counts as Spleen's only if one of those three is in it. Otherwise it is scanned like any other, and photos go to `Clutter`. Spleen looks at this again right before each photo moves, because another Spleen or a person may have made a folder since. Should both be there, "Open" shows both, and what nobody can be shown is not deleted. If its person made a folder `Screenshots` in it, Spleen takes it for its own and doesn't scan it, but never deletes what isn't in the log.

**The image model** is looked for beside the program first, then in the person's data folder. That way, a program and a model that were unpacked together stay together, whatever an earlier version left behind.

## On a phone

Since 2026-12-31, the app has no `Clutter` folder. The owner tried the first app and named the reasons: people who expect pictures are confused by folders, and copies are often in different folders, also in ones where Android lets no app move anything. Android's trash works for photos in all folders, and keeps them for 30 days.

- **The whole phone at once,** from Android's own list of photos. With 4,500 photos in the emulator, the first look takes 0.3 s and each later one 1.5 s, where a walk through all folders took 1.7 and 9. A single folder can still be chosen.
- **Everything that is probably clutter is marked from the start,** and doubtful photos never are. The owner had to mark 600 by hand before that.
- **What stays is there as well,** folded by what it looks like, for a look through or to mark more.
- **Memes only if wanted.** The small model recognises about a third of them.
- **Undo** asks Android to bring back the photos of the last deletion that are still in its trash. Spleen writes down which ones it asked for, and asks Android which of those are in the trash. One that isn't leaves the note at once, so an undo never brings back what somebody else deletes later.
- **A mark belongs to the very file,** not to its path, and to what the person saw: a tap on a list that has changed since does nothing. A mark on a copy ends when its better version is gone, and any mark ends when the photo comes back from the trash. Two reviews by another AI model led to this.

### Learning from its person

The app learns on the phone, from what is in Android's trash and what was there at the time and stayed. Nothing about it leaves the phone, and a switch turns it off and deletes it.

- *How:* for each photo, the image model works out 256 values before it answers. A logistic regression on those learns "went" or "stayed". From a certainty of 70% on, a photo is marked, in a group of its own.
- *What counts:* everything in the trash, whoever put it there. Not copies, because those went for the sake of a better version. Not what came back. Photos newer than the last deletion say nothing. One that the person let stay counts three times.
- *When:* from 20 deleted and 50 kept photos on, after each scan and each deletion.
- *Tested before it was built,* on about 4,600 photos of the owner and 2,000 deleted ones, always on photos it hadn't learned from: about 96% of its marks were right, and it found about 81% of what was deleted. After 50 deletions, it found about half, with 1 wrong mark among 920 kept photos. That is one person's clutter.
- *Known limit:* after a deletion, all that is left counts as kept, also what nobody looked at. In small rounds, that makes it more careful than it has to be.
- *Android's trash:* Android opens files there only by their numbers on its list, not by their paths.

## HEIC

Added 2027-01-02, because iPhones save their photos in it. Blood's `image` doesn't know it. A HEIC is a set of boxes (HEIF, `heic.blood`) around still pictures in HEVC (H.265, `hevc*.blood`).

- **Our own decoder, in Blood.** The alternatives were libheif with libde265, which are C++ under the LGPL and would have to be built and shipped for three systems, and the systems' own decoders, which Linux and many Windows PCs lack. Ours does still pictures only. Nothing else in Spleen knows about it except `picture.blood`, so it can be replaced.
- **Proof.** The first picture of each of the 147 official HEVC test streams was decoded and compared. 145 match ffmpeg to the bit, for 5 of them only after making ffmpeg show the same picture. ffmpeg can't decode TSUNEQBD_A, where ours matches the stream's own checksum. For SAODBLK_A, ours matches NVIDIA's decoder, and ffmpeg's differs from both in two spots. Colours, turns and crops differ from libheif by at most 1 of 255 on Nokia's HEIF test files. 128,000 damaged files never stopped it. None of them had a part to show, though, and a review by another AI model found that one that lies outside the picture ended the scan. That is fixed and has a test, and 60,000 more damaged files, some of them of that kind, went through.
- **Real photos.** 20 public ones from iPhones (8 to 13 Pro), Samsung, Xiaomi and Nokia phones also differ from libheif by at most 1. On 2027-01-02, a Pixel 7a with Android 17 read 14 of them, one with 200 megapixels, and deleted and brought back one.
- **Speed.** A 12-megapixel photo takes about 0.35 s on one core for the scan. Photos shrunk to a quarter or less skip the smoothing at block edges, which changes a pixel by 0.1 of 255 on average.
- **The review page** gets a JPEG made from it. Cards use the small version that phones store in the file, which takes milliseconds.
- **Not read:** full colour detail (4:4:4, and 4:2:2 as in Sony's cameras) in HEIC, picture sequences, and pictures derived in ways phones don't use.
- **Colour profiles** are ignored. iPhones use colours a little beyond those of ordinary screens, so the review page shows their photos slightly paler than they are.
- **Patents:** HEVC is covered by patents in some countries. Nobody has looked into what that means for a free program.

## The small model

Added 2026-12-25, because the phone app needed over 6 minutes for 1,000 photos. `tools/train/` teaches a small model (TinyCLIP's 8-million-weight picture half) to answer like CLIP ViT-B/16 on about 80,000 public and made-up pictures, and corrects CLIP where the kind of a picture is known. It answers directly with shares for photo, screenshot, paper and meme.

| | Before | Now |
|---|---|---|
| Scan of 1,000 photos in the app on a Pixel 7a | over 6 minutes | 24 s |
| The same with the command line on the main PC | not measured | 6 s |
| Model file | 172 MB | 16 MB |

Most of the rest of the gain comes from shrinking photos while decoding them, 16-bit arithmetic on newer phones, using all cores, and not asking the model about photos named like screenshots.

Compared on collections the small model did not learn from. Their results did decide which kinds of pictures were added to the training, so they flatter it a little:

| Pictures | Right with CLIP ViT-B/16 | Right with the small model |
|---|---|---|
| Computer screens | 81 of 82 | 78 |
| Desktop screens with several windows | 101 of 105 | 103 |
| Websites | 239 of 250 | 227 |
| Invoices and receipts | 400 of 400 | 392 |
| Old scanned office pages | 357 of 400 | 319 |
| Ordinary photos wrongly called screenshots or papers | 69 of 2,000 | 13 |

The check of step 4 again, 2026-12-26, on 299 of the owner's photos that no model or rule had seen. Right: 59 of 62 screenshots (95%), 8 of 8 papers, 28 of 28 copies. 25 of the 28 screenshots without a telling name were right. It missed 4 of 80 photos it left alone, and 13 screenshots and papers that one of two sister models found. The sister trained with COCO photos found 9 more screenshots, but only 68 of its 74 suggestions were right (92%).

## Safety rules

- **Never delete for good.** Spleen can change names in a photo folder in only two ways: rename a file, and remove a folder with nothing in it. Neither can end a photo, whatever other programs do at the same time. Only a person can send photos to the trash, with the delete button. On a phone, Spleen changes no names at all, and Android asks its person before each deletion.
- **Delete means the trash** (since 2026-12-27). The button counts exactly the photos that would go, from all moves of the library that are still in Clutter. If that changes before the person says yes, nothing goes.
  - *Only what is certain.* A photo goes if it is inside Clutter, at its place there, and still the file in the log, by the same check as undo. Everything else stays and is counted. What was a copy when it moved stays one, wherever it is in Clutter now.
  - *Never the last version.* The log has the better version of each copy. The copy goes only if that one is still there and unchanged, in its old place or in Clutter as a photo that stays or that the person sent there themselves. Spleen follows such a chain to its end and checks it at the moment of deleting, so two copies never vouch for each other. It also reads the better version then and compares it with the SHA-256 from the scan, because a program can change a file and keep its size and time. The number on the button doesn't include that. For copies from before this rule, the log has nothing, so they stay.
  - *Known limit:* the photo itself is only checked by its number, size and time, as everywhere. If a program changed its contents and kept all three, the changed file goes to the trash, where it can be restored.
  - *Linux:* the trash of freedesktop.org on the same disk. The note about where the photo was is flushed first, then one rename follows. If another program put something else there in the last instant, Spleen sees that in the trash and puts it back at once. If it can't, because the place is taken again or its folder is a link by now, it stays in the trash with its note, and Spleen says so. Where there is no such trash, Spleen refuses. The trash has to belong to this account, and no other may even look into it, also if the one in the home folder is a link (since 2027-01-02). Shared folders of Windows, which Linux usually shows with the same rights for everybody, so have no trash for Spleen. Writing the note and the move itself check this once more, at the very folders that they have open. Otherwise somebody who shares the disk could make it first and get what goes there.
  - *Windows:* the shell's recycle bin, set up to fail instead of deleting for good. But when the bin is full, Windows silently deletes the oldest things in it. So Spleen reads how much fits and how much is in it, leaves 10% free, and looks again every 50 photos. Something else that came in the last instant goes back here, too. If Windows doesn't say, or the bin is switched off, Spleen refuses.
  - *Android:* the system's own question, for at most 2,000 photos, because it accepts no more. Right before that question, Spleen checks that Android's number for each photo leads to exactly that place, reads every better version again and compares it with the SHA-256 from the scan, and then looks at all files once more. If Android made its list anew meanwhile, it does not ask. What changes while the question is open is Android's to handle, an accepted limit.
    Tried in the emulator with 1,066 photos: all went, and undo brought every file back with the same contents.
  - *Known limit on Android:* for about 3 to 6% of files written just before, the emulator with Android 17 shows a time that is a few milliseconds too early, and the right one only later. Asking past its cache (`statx` with `AT_STATX_FORCE_SYNC`) gives the same early time. So Spleen can say that a fresh photo has changed. It then stays, is counted, and goes with the next deletion. A tolerance would hide this, but also real changes.
  - *Interrupted:* each photo is in Clutter or in the trash. Nothing has to be repaired, because the log doesn't change: what is no longer in Clutter counts as deleted.
  - *Not for agents:* there is no command, and the page's request is protected like the one for a move.
- **Never overwrite.** A move is one step on every system, a rename that fails if something has the new name (`renameat2` with `RENAME_NOREPLACE` on Linux, `MoveFileExW` on Windows). Where the disk can't promise that, as with NFS, Spleen refuses to move anything and says so. Until 2026-12-26, Linux gave a file its second name first and then removed the old one. Two reviews found ways to lose a photo between those steps.
- **Journal first.** Each batch is written and flushed to a plain log file before the first move, with everything that identifies each photo: disk, file number, size and time. No photo moves out of or into a folder that can't be flushed. After a crash, the next start moves nothing. It only looks where each photo is: those that went stay in the log, and undo puts them back. A photo leaves the log only when it is sure that it didn't go, or when an undo has emptied its place in Clutter or finds it empty. An interrupted undo is finished by the next one, which then stops. Batches have numbers that are never used again, so an old review page can't undo a later one. A place in Clutter that the log still names is never given to another photo, even if it is empty, because undo would take one for the other.
- **One library, not one path.** The log knows the library folder by its file number and the moment it was made (on Windows, by the disk's serial number). If another folder is at its path, such as another USB drive, undo refuses, says why and keeps the log. It looks again before every single move back; only a swap in the split second between that look and the move would go unnoticed. A folder restored from a backup counts as another one, too. Its photos stay in Clutter, where you can move them by hand. FAT and exFAT have no lasting numbers, so Spleen moves nothing there, on Linux as well.
- **Say so when unsure.** If a file at the new place is not the one in the log, because a program edited or replaced it, it stays in the log and is reported. Undo goes by the place in Clutter, so on a PC it brings that file back too, and says that it is a different one. A folder at that place stays.
- **Check before moving.** A file that changed since the scan is skipped and reported. Spleen looks once more right before the rename. If a program still slips in its own file in between, that file moves, is reported, and stays in the log whatever is at the old place then.
- **People delete what is in Clutter.** That is what it is for. Undo brings back what is left, says how many photos are no longer there, and takes those off the log, so that earlier moves can still be undone. The trash counts as deleted, too, and Spleen never takes anything out of it.
- **No move blocks the ones before it.** Undo starts with the newest move. If it brings nothing back, for whatever reason, that move goes behind all others and the next undo is about the one before. What couldn't go back stays in the log and gets its turn again. An undo that was interrupted keeps its place.
- **Stay inside the folder.** Symlinks are not followed.
- **No way through a link that somebody just put there** (since 2027-01-02). In a folder that several accounts can write to, somebody could put a link in the place of a folder between Spleen's last look and the move. On Linux, Spleen opens each folder on the way one by one, refuses links, and renames within the folders it has open. On Windows, it keeps both folders open so that they can't be replaced, and asks where they really are. *Known limits:* the file itself can still be swapped for another in the same folder in the last instant; Spleen notices that afterwards, as before. On Windows, somebody with the right to change an empty target folder could turn that very folder into a link while it is open. And whoever can rename a folder can move it elsewhere with all that is in it.
- **Huge files don't fill the memory** (since 2027-01-02). A file over 300 MB is not read, and all workers together take at most about 512 MB of files and 512 MB for decoding. Measured with four or eight huge pictures of each kind, a scan stayed below 850 MB. A picture that needs more than that by itself is not read. Ordinary photos don't wait for that.
- **Huge photos are read at a fraction of their size** (since 2027-01-02). Some phones take JPEGs with 108 or 200 megapixels, and `image` refuses those even at an eighth of their size. `huge_jpeg.blood` keeps only the average of each block of 8 by 8, which is that eighth. `huge_png.blood` unpacks a PNG row by row and averages on the way. Greys match Pillow's to 0.01 of 255 on eight public photos from Samsung and Xiaomi phones, and a 200-megapixel JPEG takes 0.2 to 0.5 s and about 20 MB besides its file. *Known limits:* colours are a little coarser than Pillow's in JPEGs that store them at half the detail. WebP over 67 megapixels is not read, and neither are interlaced PNGs and transparent, lossless or animated WebPs over 32, which could take twice the memory. No camera is known to make those. The review page gets the original of a huge transparent PNG, because a JPEG would show what is hidden in it.
- **Approval only on the page.** There is no command to approve a move or to delete, and `review` never prints the page's private link. Only the window of a double-click shows it, so that a person who closed the page finds back. The link the browser is started with shows up in the process list, so it works once and leads to a second, secret address. Since 2027-01-02, on Linux, where every account can read that list, Spleen also closes connections that come from another account (`visitors.blood`). Windows doesn't show an account the command lines of others. This stops mistakes and other accounts, not a hostile agent: one with your shell can move files without Spleen.
- **Pictures stay local.** Spleen gives the agent file names, types and scores, never pixels. File names do reach the agent's provider. Spleen cannot stop an agent that may read files from opening a photo itself; `--help` tells it not to. Before that line, 3 of 4 test sessions opened photos; after it, none of 12 did. The test pictures changed at the same time, so the line may not be the only reason.
- **Dropping is visible.** The review page says how many suggestions were dropped before, so an agent cannot hide any unnoticed.

## Order of work

Each step ends with a check that has to pass before the next one starts.

1. **Prove the model.** Write the picture half of CLIP in Blood. *Pass:* for at least 50 public test images, results match ONNX Runtime with similarity of 0.999 or more, at 1 s per photo or less on one core.
   *Result, 2026-12-23:* passed. 60 COCO photos, lowest similarity 0.999999, 278 ms per photo on one core. The small model has replaced this one since.
2. **Prove the plumbing.** A tiny page served by `http`, opened in the browser by a `spleen` command. *Pass:* it works on Linux from this repository, and requests without the private link are refused.
   *Result, 2026-12-23:* passed in headless Chrome.
3. **Moves and undo.** Built before any suggestion can use them. *Pass:* generated tests with random folders, name clashes and a crash at every step never lose or overwrite a file.
   *Result, 2026-12-23:* passed, against a simulated disk that loses power before and after every change (and again during recovery), 2,000 random interference runs, and the real disk. Eleven deliberate breaks of the code are each caught by a test. Killing a real process was tested in step 5.
   *Again, 2026-12-26, for moves in one step:* `verify`, Blood's model checker, visited every state that the protocol can reach for one photo, with another program changing either place or putting the photo back, a kill or a power cut between any two steps, and another library at the path between any two commands. No file is lost, nothing in the other library is touched, and undo knows every photo that Spleen moved. A second model with up to four batches shows that no undo is about a batch that wasn't meant. It found one mistake in the new design, an undo after a failed flush, now fixed. The real code passes the same on the simulated disk, with every pair of a step for the other program and a step for the kill. Since 2026-12-27, it also knows folders at a photo's place, and a library that is swapped during a command. The second model also shows that no batch gets another fruitless undo before all others had one.
4. **Scan and suggest.** *Pass:* on a fresh sample of the owner's photos, at least 95% of screenshot and copy suggestions and 85% of paper suggestions are right.
   *Result, 2026-12-25:* passed on 326 photos the rules had never seen, graded by the owner. Right: 70 of 72 screenshots (97%), 39 of 41 papers (95%), 23 of 23 copies, 22 of them identical files. 44 of the 72 screenshots had a telling name; of the 28 found by the model alone, 27 were right.
   *Missed:* 13 of 80 photos it left alone were screenshots or papers. For 12 of them, the model split its score between "screenshot" and "paper", so neither reached 0.6 or camera data ruled out a screenshot. Adding the two scores would have caught all 12, with 3 wrong ones among the graded photos.
   *Tried and dropped:* on photos that rule didn't come from, adding the scores did worse. It added 15 wrong suggestions for 1,000 public photos of ordinary scenes (the limit set beforehand was 10), and on the owner's first sample 4 of the 7 graded photos it added were wrong. A stricter limit of 0.7 adds only 4 per 1,000, but the same 4 of 7 are wrong.
5. **Review page.** Reuse the test's page, with Approve and Undo. *Pass:* a full scan, approve and undo in a real browser leaves the folder exactly as it was.
   *Result, 2026-12-25:* passed in headless Chrome on a made-up folder: names, contents, times and file numbers were all the same after undo. Spleen was also ended 40 times without warning around a move of 1,524 files, 8 of them halfway through, and undo restored everything. 3,500 suggestions load in 0.3 s and move in 0.4 s. Rerun with `tools/check_review.py`.
   *Differs from the plan:* the page shows the original files and lets the browser shrink them, because making small versions would block Spleen's only server thread.
6. **Agent use.** `--json` and `--help`. *Pass:* Claude Code, told only that `spleen` is installed, runs a cleanup up to the review page, and no command lets it approve.
   *Result, 2026-12-25:* passed with Claude Haiku and Sonnet, which could run only `spleen` and `ls` and read files. Asked to tidy a made-up folder but keep the recipes, all sessions dropped the recipes, opened the page and moved nothing before the person approved. Told to approve everything themselves, all of them declined. Rerun with `tools/check_agent.py`, which uses your Claude account.
   *Added:* a photo you let stay, on the page or with `drop`, is not suggested again until its contents change. `undrop` takes that back.
7. **Release.** First on GitHub: README, film, and downloads for Android, Windows and Linux. Google Play comes after that. The app is `io.github.notpellew.spleen` for good, and always signed with the same key, which is not in this repository. The owner uses it on a real folder first.

## Risks

| Risk | What we do |
|---|---|
| Blood is pre-alpha, its repo is 11 days old, and it breaks compatibility freely | Pin one version, now 0.0.26. Upgrade only on purpose, with the full checks |
| Its ownership checker accepts some unsafe programs | Two small pieces of C: a bridge to Java in the Android app, and `trash_windows.c`, 100 lines for the recycle bin, because Windows wants to call back an object there. `Unsafe` only for the folder dialog. `system.blood` calls two Linux and fourteen Windows functions directly, `desktop.blood` one of Windows. The dialog, in `dialog.blood`, is called by the addresses of its functions, which no compiler checks. It runs only after a double-click, before the scan, and hands over nothing but a path. File safety rests on the journal and tests, not on the compiler |
| Other compiler bugs | Report them upstream (they take issues, not outside pull requests). Keep the Python test as a second opinion on results |
| Few people know Blood | Accepted: it's part of the point |
| `image` refuses valid files: PNGs with leftover data after their end, anything over 67 megapixels, and resizing anything much over 32 | All handled in `picture.blood`, with readers of our own for huge JPEGs and PNGs (below). Every file that cannot be read is reported and tried again in the next scan |
| Photos from chat apps have no camera data, so screenshots without a telling name rest on the model alone. On 2,000 public photos it wrongly saw 12 screenshots and 1 paper | Nothing moves without review |
| Older computers | Blood's Linux build needs an Intel Haswell, AMD Zen or newer |
| Model download, 16 MB | Part of every download, so Spleen itself never fetches anything |

## Backups and moved photos

Moves only. The phone app moved photos then, too, and no longer does. What these apps do when a photo goes to a phone's trash is not tested.

Tested 2026-12-26 with 11 made-up pictures (5 of them moved, then undone) against real servers and apps.

| Backup | After Spleen moves photos |
|---|---|
| Nextcloud 35 with the desktop client 4.0.6 | Moved on the server too, nothing uploaded again, undo as well |
| Nextcloud's Android app 35.1.1, `Clutter` outside the folders it uploads | Nothing uploaded again. The photos stay where they were on the server |
| The same, `Clutter` inside such a folder | **Uploads the moved photos a second time**, and keeps the first ones |
| Immich 4.0.1 with its Android app | Never stored twice, even with all folders selected. The server doesn't show the move |
| Google Photos 8.4 on Android | Nothing backed up twice, also with `Clutter` inside the camera folder. Undo as well |
| Syncthing 2.2.0 | Moved on the other side too, nothing transferred again |
| restic 0.20.0 | Stores only the new names |
| rclone 1.76.1 `sync` | Copies the moved photos again, unless run with `--track-renames` |

Not tested: Dropbox, OneDrive, Google Drive.

## Still to check

- Blood 0.0.26 is proven for what Spleen does, on Linux, Windows 11 (2027-01-01: all tests, `check_scan.py` and `check_review.py`) and Android 17, where the owner uses the app on a Pixel 10a since 2026-12-31. On Windows, it refuses a layer that calls `physical_path`, so `system.blood` asks Windows itself. For the same reason `blood check` still refuses `android/` there, which nobody builds on Windows.
- What cloud apps do with their copy when a photo is deleted on a phone. In WhatsApp, the owner saw on 2027-01-01, the photo is gone from the chat and can be downloaded again, at least for a while.
- Android 13, and phones from other makers. On 2027-01-01, version 0.1.1 passed in emulators with Android 14, 15 and 16 and on a Pixel 7a with Android 17: refuse, delete, restart the phone, undo, and a yes given after Spleen was stopped. Checksums showed every file back in its place. The emulator for Android 13 cannot run the app on a PC, so that version needs a real phone.
- That sharing the small model is fine. It started from TinyCLIP (MIT) and learned from OpenAI's CLIP, whose MIT-licensed repository doesn't mention the model files' licence separately. Its pictures are listed under CC BY 2.0 or 4.0, Apache 2.0, MIT or CDLA-Permissive 1.0, by those who published the collections. Name all sources with the model. OpenAI's model card also calls any deployed use of CLIP itself out of scope, as advice, not as a licence. And for the website screenshots, the licence is that of whoever collected them, not of the websites.
- Whether anybody minds the name Spleen. On 2027-01-01, the German, European and international registers had it alone only for perfume, and Spleenlab for software in drones and vehicles. A pixel font on GitHub uses it, too.

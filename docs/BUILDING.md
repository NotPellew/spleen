# Build Spleen yourself

You need two things: the program, which takes a few minutes, and the image model. Without the model, Spleen builds and passes its tests, but can't scan photos.

## 1. The image model

Spleen looks for a file named `kinds-1.spleen` (16 MB). It isn't in this repository. Take it from the [latest release](https://github.com/NotPellew/spleen/releases/latest), or train one on Linux with an Nvidia card with 16 GB, [uv](https://docs.astral.sh/uv/), and common fonts such as DejaVu or Liberation:

```sh
mkdir model
uv run --script tools/train/pictures.py model
uv run --script tools/train/train.py model kinds-1.spleen
```

The first script downloads about 18 GB of public pictures and keeps 3 GB. The second takes about 25 minutes on a GeForce RTX 5070 Ti. Your model will not be exactly the one that the numbers in the README are about.

## 2. The program

Spleen needs exactly Blood 0.0.26, because Blood still changes a lot between versions. If you already have a newer one, set `BLOOD_TOOLCHAIN_AUTO=1`, and it gets the right one by itself on Linux.

### Linux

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

### Windows 11

You need an Intel Haswell, AMD Zen or newer processor, Clang 16 or newer with `lld-link` (both part of LLVM), the Visual Studio Build Tools with a Windows SDK, and [Blood 0.0.26 for Windows](https://github.com/anomalyco/blood/releases/tag/v0.0.26).

```powershell
blood pkg fetch
blood build spleen.main --release -o spleen.exe
python tools/windows_icon.py spleen.exe
```

The last line gives the program its icon and needs Python. You can leave it out.

Put `kinds-1.spleen` beside `spleen.exe`, or in `%LOCALAPPDATA%\spleen`. The one beside it goes first.

### Android 13 or newer

The app is built on Linux, with Blood and the packages from above. You also need a JDK (21 works), the Android NDK (r30 works), and the Android SDK with a platform and build tools (37 works).

```sh
export JAVA_HOME=... ANDROID_NDK_HOME=... ANDROID_HOME=...
export PATH="$JAVA_HOME/bin:$PATH"
python3 tools/build_android.py kinds-1.spleen spleen.apk
```

The app contains the model. Install it with `adb install spleen.apk`, and open it. It is signed with a key that the script makes on your computer, so it can't replace an app from a release, or be updated by one. Remove that one first.

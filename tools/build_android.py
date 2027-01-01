"""Build the Android app. Usage: build_android.py MODEL OUTPUT.apk [--test]

Run `blood pkg fetch` first. Needs `blood`, `git` and `java` on the PATH, ANDROID_NDK_HOME, and ANDROID_HOME with a platform and build tools.
MODEL is the image model, kinds-1.spleen. --test lets the app open over the lock screen.
For a release, SPLEEN_KEY is the keystore with the key `spleen`, and SPLEEN_KEY_PASSWORD its password.
"""
import os
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

repo = Path(__file__).resolve().parent.parent
model, output = (Path(a).resolve() for a in sys.argv[1:3])
test = "--test" in sys.argv[3:]
version = subprocess.run(["blood", "--version"], check=True, capture_output=True, text=True).stdout.split()[1].split("+")[0]
sdk = Path(os.environ["ANDROID_HOME"])
platform = max((sdk / "platforms").iterdir()) / "android.jar"
tools = max((sdk / "build-tools").iterdir())
cache = Path(os.environ.get("XDG_CACHE_HOME", Path.home() / ".cache")) / "spleen-dev"


def run(*command: object) -> None:
    subprocess.run([str(c) for c in command], check=True)


# Blood's C and Java files for Android are not part of its downloads.
source = cache / f"blood-{version}"
if not source.exists():
    cache.mkdir(parents=True, exist_ok=True)
    part = Path(tempfile.mkdtemp(prefix="blood-", dir=cache))
    run("git", "clone", "--quiet", "--depth=1", "--filter=blob:none", "--sparse", f"--branch=v{version}", "https://github.com/anomalyco/blood.git", part)
    run("git", "-C", part, "sparse-checkout", "set", "pkg/ui")
    part.rename(source)
ui, copy = source / "pkg/ui", repo / "android/blood"
shutil.rmtree(copy, ignore_errors=True)
shutil.copytree(ui / "android/host", copy / "android/host", ignore=shutil.ignore_patterns("shaders", "test_stubs", "*_test.c"))
shutil.copy(ui / "android/AndroidApp.h", copy / "android")
(copy / "mac").mkdir()
shutil.copy(ui / "mac/ui_types.h", copy / "mac")
for name in ("ui_host_abi.h", "ui_host_abi_gen.h", "ui_clips.h", "ui_icons.h"):
    shutil.copy(ui / name, copy)

with tempfile.TemporaryDirectory(prefix="spleen-apk-", dir="/var/tmp") as folder:
    work = Path(folder)
    # Phones since about 2018 can calculate with 16-bit numbers, which makes a scan twice as fast. Engine.java
    # picks the library. The Cortex-A55 is the smallest core that can, so its instructions work on all of them.
    for name, processor in (("libspleen.so", "generic"), ("libspleen_newer.so", "cortex-a55")):
        subprocess.run(
            ["blood", "build", "spleen.android", "--release", "--emit", "cdylib", "--target", "android-arm64", "-o", work / name],
            check=True, cwd=repo, env={**os.environ, "BLOOD_CPU": processor})
    manifest = (repo / "android/AndroidManifest.xml").read_text()
    if test:
        manifest = manifest.replace('android:launchMode=', 'android:showWhenLocked="true" android:turnScreenOn="true" android:launchMode=')
        # With this, `adb shell appops set io.github.notpellew.spleen MANAGE_MEDIA allow` answers the question about moving photos.
        manifest = manifest.replace("  <application ", '  <uses-permission android:name="android.permission.MANAGE_MEDIA"/>\n  <application ')
        manifest = manifest.replace("<application ", '<application android:debuggable="true" ')
    (work / "AndroidManifest.xml").write_text(manifest)
    run(tools / "aapt2", "compile", "--dir", repo / "android/res", "-o", work / "res.zip")
    run(tools / "aapt2", "link", "-I", platform, "--manifest", work / "AndroidManifest.xml", "-o", work / "app.apk", work / "res.zip")
    java = [*(repo / "android/java").rglob("*.java"), *(ui / "android/java").rglob("*.java")]
    run("javac", "-nowarn", "-Xlint:-options", "-Xlint:-deprecation", "--release", "17", "-classpath", platform, "-d", work / "classes", *java)
    run(tools / "d8", "--release", "--min-api", "33", "--lib", platform, "--output", work, *(work / "classes").rglob("*.class"))
    with zipfile.ZipFile(work / "app.apk", "a", zipfile.ZIP_STORED) as apk:
        apk.write(work / "classes.dex", "classes.dex")
        for library in work.glob("libspleen*.so"):
            apk.write(library, f"lib/arm64-v8a/{library.name}")
        apk.write(model, "assets/kinds-1.spleen")
        apk.write(repo / "LICENSE", "assets/LICENSE.txt")
        apk.write(repo / "docs/NOTICES.txt", "assets/NOTICES.txt")
    run(tools / "zipalign", "-f", "-P", "16", "4", work / "app.apk", work / "aligned.apk")
    # Updates install over each other only while the key stays the same. Without the one for releases, this is one for trying the app out.
    release = os.environ.get("SPLEEN_KEY")
    key = Path(release) if release else cache / "debug.jks"
    if not release and not key.exists():
        run("keytool", "-genkeypair", "-keystore", key, "-storepass", "android", "-keypass", "android", "-alias", "debug", "-keyalg", "RSA", "-validity", "10000", "-dname", "CN=Spleen debug")
    run(tools / "apksigner", "sign", "--ks", key, "--ks-pass", "env:SPLEEN_KEY_PASSWORD" if release else "pass:android", "--out", output, work / "aligned.apk")
print(output, output.stat().st_size // 1_000_000, "MB")

package org.spleen;

import android.content.Context;
import android.os.Environment;
import android.os.Handler;
import android.os.Looper;
import android.os.SystemClock;
import android.util.Log;
import java.io.File;
import java.io.FileOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.nio.ByteBuffer;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.ScheduledExecutorService;
import java.util.concurrent.TimeUnit;

/** Runs Blood's jobs on threads of their own and carries messages. The numbers are those in engine.blood. */
final class Engine {
    static final int PROBLEM = 3, ACCESS = 4, NIGHT = 6, LANGUAGE = 9, RETURNED = 10;
    static final int NOTE = 99, ASK_ACCESS = 100, ORDER = 101, SCAN = 110, LOOK = 111, SHOW = 112, ANSWERED = 116, START = 117, LIST = 118, LEARN = 121, FORGET = 122, AGAIN = 123, UNASKED = 124;
    private static final int NUMBER = 1, ALL = 3, TRASHED = 4, OPEN = 5, TRASHED_NUMBERS = 6;
    /** The places of NoSpace and NoFile in TROUBLES, texts.blood. */
    static final byte NO_SPACE = 1, NO_FILE = 2;
    private static final String MODEL = "kinds-1.spleen";

    private static final Handler main = new Handler(Looper.getMainLooper());
    private static final ExecutorService scanner = Executors.newSingleThreadExecutor();
    private static final ExecutorService painters = Executors.newFixedThreadPool(3);
    /** Everything else that touches files, one after another. */
    static final ScheduledExecutorService desk = Executors.newSingleThreadScheduledExecutor();
    private static Context app;
    /** The folder of the running scan, if any. Only the main thread changes it. */
    private static volatile byte[] scanned;
    /** The number of the newest scan. */
    private static volatile int turn;
    /** The screen that is open, if any. */
    static volatile Main screen;

    private Engine() {}

    /** Does one job of engine.blood about a folder, a path in the phone's storage. */
    static native void work(int job, long number, byte[] folder);

    /** Whether the running scan shall end. */
    private static native void end(boolean now);

    private static native void set(String variable, String value);

    /** Loads Blood once, and tells it where its folders are. */
    static void start(Context context, File storage) {
        if (app != null) return;
        app = context;
        System.loadLibrary(isNewer() ? "spleen_newer" : "spleen");
        String home = context.getFilesDir().getPath();
        set("HOME", home);
        set("XDG_DATA_HOME", home + "/data");
        set("XDG_STATE_HOME", home + "/state");
        set("SPLEEN_STORAGE", storage.getPath());
    }

    /** Whether every core has the instructions that tools/build_android.py builds spleen_newer for. */
    private static boolean isNewer() {
        try {
            List<String> cores = new ArrayList<>(Files.readAllLines(Path.of("/proc/cpuinfo")));
            cores.removeIf(line -> !line.startsWith("Features"));
            return !cores.isEmpty() && cores.stream().allMatch(line -> List.of(line.split("\\s+")).containsAll(List.of("asimdhp", "asimddp", "atomics", "lrcpc")));
        } catch (IOException e) {
            Log.w("Spleen", "cannot tell which processor this is", e);
            return false;
        }
    }

    /** Blood calls this from any of its threads. */
    @SuppressWarnings("unused")
    static void told(int code, byte[] data) {
        if (code == NOTE) {
            Log.e("Spleen", new String(data, StandardCharsets.UTF_8));
        } else if (code < ASK_ACCESS) {
            main.post(() -> { if (screen != null) screen.say(code, data); });
        } else if (code == ASK_ACCESS) {
            main.post(() -> { if (screen != null) screen.askAccess(); });
        } else if (code == ORDER) {
            String order = new String(data, StandardCharsets.UTF_8);
            main.post(() -> { if (screen != null) screen.ask(order); });
        } else {
            long number = ByteBuffer.wrap(data).getLong();
            byte[] folder = Arrays.copyOfRange(data, 8, data.length);
            if (code == SCAN) main.post(() -> { if (screen != null) scan(screen, folder); });
            else if (code == AGAIN) main.post(() -> { if (screen != null && scanned == null) scan(screen, folder); });
            else if (code == LEARN || code == FORGET) scanner.execute(() -> {
                work(code, 0, folder);
                main.post(() -> { if (scanned == null) desk.execute(() -> work(LOOK, 0, folder)); });
            });
            else (code == SHOW || code == START || code == LIST ? painters : desk).execute(() -> work(code, number, folder));
        }
    }

    /** Blood asks for a photo's number, place or content and waits. Any of its threads may. */
    @SuppressWarnings("unused")
    static byte[] asked(int question, byte[] data) {
        String about = new String(data, StandardCharsets.UTF_8);
        if (question == ALL || question == TRASHED) {
            String all = Photos.all(app, question == TRASHED);
            return all == null ? null : all.getBytes(StandardCharsets.UTF_8);
        }
        if (question == TRASHED_NUMBERS) {
            String all = Photos.trashed(app);
            return all == null ? null : all.getBytes(StandardCharsets.UTF_8);
        }
        if (question == OPEN) {
            int file = Photos.open(app, about);
            return file < 0 ? null : Integer.toString(file).getBytes(StandardCharsets.UTF_8);
        }
        String answer = question == NUMBER ? Photos.number(app, new File(about)) : Photos.place(app, about);
        if (answer == null) return null;
        if (question != NUMBER && !answer.isEmpty() && !answer.equals(Photos.TRASH)) answer = new File(Environment.getExternalStorageDirectory(), answer).getPath();
        return answer.getBytes(StandardCharsets.UTF_8);
    }

    /** Looks through a folder, with the screen following along. A scan of another folder ends first. */
    private static void scan(Main from, byte[] folder) {
        from.keepAwake(true);
        if (Arrays.equals(folder, scanned)) return;
        scanned = folder;
        int mine;
        synchronized (Engine.class) {
            mine = ++turn;
            end(true);
        }
        Context context = from.getApplicationContext();
        desk.execute(() -> follow(mine, folder));
        scanner.execute(() -> {
            synchronized (Engine.class) {
                if (mine != turn) return;
                end(false);
            }
            try {
                unpackModel(context);
                work(SCAN, 0, folder);
            } catch (IOException e) {
                Log.e("Spleen", "cannot unpack the image model", e);
                told(PROBLEM, new byte[] {NO_SPACE});
            }
            main.post(() -> {
                if (mine != turn) return;
                scanned = null;
                if (screen != null) screen.keepAwake(false);
                desk.execute(() -> work(LOOK, 0, folder));
            });
        });
    }

    /** Looks at what is known so far, more rarely if that takes long. */
    private static void follow(int mine, byte[] folder) {
        if (mine != turn || scanned == null) return;
        long start = SystemClock.elapsedRealtime();
        work(LOOK, 1, folder);
        long pause = Math.max(1500, 4 * (SystemClock.elapsedRealtime() - start));
        desk.schedule(() -> follow(mine, folder), pause, TimeUnit.MILLISECONDS);
    }

    /** Again after each update of the app, because a new model can have the size of the old one. */
    private static void unpackModel(Context context) throws IOException {
        File target = new File(context.getFilesDir(), "data/spleen/" + MODEL);
        try (var packed = context.getAssets().openFd(MODEL)) {
            long installed = new File(context.getPackageCodePath()).lastModified();
            if (target.length() == packed.getLength() && target.lastModified() > installed) return;
            File part = new File(target.getPath() + ".part");
            part.getParentFile().mkdirs();
            try (InputStream in = packed.createInputStream(); FileOutputStream out = new FileOutputStream(part)) {
                in.transferTo(out);
                out.getFD().sync();
            }
            if (!part.renameTo(target)) throw new IOException("cannot rename " + part);
        }
    }
}

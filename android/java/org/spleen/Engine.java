package org.spleen;

import android.content.Context;
import android.os.Handler;
import android.os.Looper;
import android.util.Log;
import java.io.File;
import java.io.FileOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.nio.ByteBuffer;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.ScheduledExecutorService;
import java.util.concurrent.TimeUnit;

/** Runs Blood's jobs on threads of their own and carries messages. The numbers are those in engine.blood. */
final class Engine {
    static final int PROBLEM = 3, ACCESS = 4, NIGHT = 6;
    static final int NOTE = 99, ASK_ACCESS = 100, CARRY = 101, SCAN = 110, LOOK = 111, SHOW = 112, SETTLE = 116;
    private static final String MODEL = "clip-vit-b16.spleen";

    private static final Handler main = new Handler(Looper.getMainLooper());
    private static final ExecutorService scanner = Executors.newSingleThreadExecutor();
    private static final ExecutorService painters = Executors.newFixedThreadPool(3);
    /** Everything else that touches files, one after another. */
    static final ScheduledExecutorService desk = Executors.newSingleThreadScheduledExecutor();
    private static boolean started;
    private static volatile boolean scanning;
    /** The screen that is open, if any. */
    static volatile Main screen;

    private Engine() {}

    /** Does one job of engine.blood. */
    static native void work(int job, long number);

    private static native void set(String variable, String value);

    /** Loads Blood once, and tells it where its folders are. */
    static void start(Context context, File library) {
        if (started) return;
        started = true;
        System.loadLibrary("spleen");
        String home = context.getFilesDir().getPath();
        set("HOME", home);
        set("XDG_DATA_HOME", home + "/data");
        set("XDG_STATE_HOME", home + "/state");
        set("SPLEEN_LIBRARY", library.getPath());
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
        } else if (code == CARRY) {
            String errands = new String(data, StandardCharsets.UTF_8);
            main.post(() -> { if (screen != null) screen.carry(errands); });
        } else {
            long number = ByteBuffer.wrap(data).getLong();
            if (code == SCAN) main.post(() -> { if (screen != null) scan(screen); });
            else (code == SHOW ? painters : desk).execute(() -> work(code, number));
        }
    }

    /** Looks through the library, with the screen following along. */
    static void scan(Main from) {
        if (scanning) return;
        scanning = true;
        from.keepAwake(true);
        Context context = from.getApplicationContext();
        desk.execute(Engine::follow);
        scanner.execute(() -> {
            try {
                unpackModel(context);
                work(SCAN, 0);
            } catch (IOException e) {
                Log.e("Spleen", "cannot unpack the image model", e);
                told(PROBLEM, "There is not enough free space on your phone.".getBytes(StandardCharsets.UTF_8));
            }
            scanning = false;
            desk.execute(() -> work(LOOK, 0));
            main.post(() -> { if (screen != null) screen.keepAwake(false); });
        });
    }

    private static void follow() {
        if (!scanning) return;
        work(LOOK, 1);
        desk.schedule(Engine::follow, 1500, TimeUnit.MILLISECONDS);
    }

    private static void unpackModel(Context context) throws IOException {
        File target = new File(context.getFilesDir(), "data/spleen/" + MODEL);
        try (var packed = context.getAssets().openFd(MODEL)) {
            if (target.length() == packed.getLength()) return;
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

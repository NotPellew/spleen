package org.spleen;

import android.Manifest;
import android.app.Activity;
import android.app.PendingIntent;
import android.content.ContentUris;
import android.content.ContentValues;
import android.content.Intent;
import android.content.IntentSender;
import android.content.pm.PackageManager;
import android.content.res.Configuration;
import android.database.Cursor;
import android.media.MediaScannerConnection;
import android.net.Uri;
import android.os.Bundle;
import android.os.Environment;
import android.os.SystemClock;
import android.provider.MediaStore;
import android.provider.Settings;
import android.util.Log;
import android.view.WindowManager;
import java.io.File;
import java.nio.charset.StandardCharsets;
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import org.bloodlang.ui.BloodView;
import org.json.JSONArray;
import org.json.JSONException;
import org.json.JSONObject;

/** The window around Blood's screen, and the things that only Android's own classes can do: ask for access and move photos. */
public final class Main extends Activity {
    private static final String PERMISSION = Manifest.permission.READ_MEDIA_IMAGES;
    private static final int ACCESS_ANSWER = 1, MOVE_ANSWER = 2;

    private record Message(int code, byte[] data) {}

    private record Errand(Uri photo, String from, String to) {}

    private final File storage = Environment.getExternalStorageDirectory();
    private BloodView view;
    /** What to do once the person agrees, and the chosen folder that this is about. */
    private List<Errand> errands = List.of();
    private String asked = "";
    private boolean hadAccess;
    private final ArrayDeque<Message> waiting = new ArrayDeque<>();
    private long askedAt;

    @Override protected void onCreate(Bundle saved) {
        super.onCreate(saved);
        Engine.start(getApplicationContext(), storage);
        view = new BloodView(this, BloodView.Blending.SRGB);
        setContentView(view);
        Engine.screen = this;
        sayNight(getResources().getConfiguration());
    }

    @Override protected void onResume() {
        super.onResume();
        boolean access = checkSelfPermission(PERMISSION) == PackageManager.PERMISSION_GRANTED;
        if (access == hadAccess && access) return;
        hadAccess = access;
        say(Engine.ACCESS, flag(access));
    }

    @Override protected void onDestroy() {
        if (Engine.screen == this) Engine.screen = null;
        super.onDestroy();
    }

    @Override public void onConfigurationChanged(Configuration now) {
        super.onConfigurationChanged(now);
        sayNight(now);
    }

    private void sayNight(Configuration now) {
        boolean night = (now.uiMode & Configuration.UI_MODE_NIGHT_MASK) == Configuration.UI_MODE_NIGHT_YES;
        view.setDarkStatusBarIcons(!night);
        say(Engine.NIGHT, flag(night));
    }

    private static byte[] flag(boolean on) { return new byte[] {(byte) (on ? 1 : 0)}; }

    /** Tells Blood's screen something. Until the screen is there, messages wait in their order. */
    void say(int code, byte[] data) {
        waiting.add(new Message(code, data));
        if (waiting.size() == 1) deliver();
    }

    private void deliver() {
        while (!waiting.isEmpty() && view.postEvent(waiting.peek().code, waiting.peek().data)) waiting.remove();
        if (!waiting.isEmpty() && !isDestroyed()) view.postDelayed(this::deliver, 50);
    }

    void keepAwake(boolean on) {
        if (on) getWindow().addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
        else getWindow().clearFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
    }

    void askAccess() {
        askedAt = SystemClock.elapsedRealtime();
        requestPermissions(new String[] {PERMISSION}, ACCESS_ANSWER);
    }

    @Override public void onRequestPermissionsResult(int request, String[] permissions, int[] results) {
        boolean refused = results.length > 0 && results[0] != PackageManager.PERMISSION_GRANTED;
        // After two refusals Android says no by itself, faster than any person. Only its settings are left then.
        if (request == ACCESS_ANSWER && refused && SystemClock.elapsedRealtime() - askedAt < 400) {
            startActivity(new Intent(Settings.ACTION_APPLICATION_DETAILS_SETTINGS, Uri.fromParts("package", getPackageName(), null)));
        }
    }

    /** Asks the person whether the photos in {@code json}, a chosen folder and places inside "base", may go where it says. */
    void carry(String json) {
        Engine.desk.execute(() -> {
            String folder = "";
            try {
                JSONObject order = new JSONObject(json);
                folder = order.getString("folder");
                String base = order.getString("base");
                List<Errand> found = new ArrayList<>();
                JSONArray list = order.getJSONArray("errands");
                for (int i = 0; i < list.length(); i++) {
                    JSONObject one = list.getJSONObject(i);
                    Uri photo = find(new File(storage, base + "/" + one.getString("from")));
                    if (photo != null) found.add(new Errand(photo, base + "/" + one.getString("from"), base + "/" + one.getString("to")));
                }
                if (found.isEmpty()) {
                    settle(folder);
                    return;
                }
                List<Uri> photos = new ArrayList<>();
                for (Errand e : found) photos.add(e.photo);
                PendingIntent question = MediaStore.createWriteRequest(getContentResolver(), photos);
                String about = folder;
                runOnUiThread(() -> {
                    errands = found;
                    asked = about;
                    try {
                        startIntentSenderForResult(question.getIntentSender(), MOVE_ANSWER, null, 0, 0, 0);
                    } catch (IntentSender.SendIntentException e) {
                        Log.e("Spleen", "Android did not ask", e);
                        Engine.desk.execute(() -> settle(about));
                    }
                });
            } catch (JSONException | RuntimeException e) {
                Log.e("Spleen", "cannot ask for these photos", e);
                settle(folder);
            }
        });
    }

    @Override protected void onActivityResult(int request, int result, Intent data) {
        super.onActivityResult(request, result, data);
        // If Android ended the app meanwhile, the next scan sorts out what was left.
        if (request != MOVE_ANSWER || asked.isEmpty()) return;
        List<Errand> agreed = result == RESULT_OK ? errands : List.of();
        String folder = asked;
        errands = List.of();
        Engine.desk.execute(() -> {
            for (Errand e : agreed) move(e, folder);
            settle(folder);
        });
    }

    /** Blood looks where every photo is now, whatever happened before. */
    private static void settle(String folder) {
        byte[] name = folder.getBytes(StandardCharsets.UTF_8);
        Engine.work(Engine.SETTLE, 0, name);
        Engine.work(Engine.LOOK, 0, name);
    }

    private void move(Errand e, String folder) {
        File target = new File(storage, e.to);
        if (target.exists()) return;
        ContentValues place = new ContentValues();
        place.put(MediaStore.MediaColumns.RELATIVE_PATH, new File(e.to).getParent() + "/");
        place.put(MediaStore.MediaColumns.DISPLAY_NAME, target.getName());
        try {
            getContentResolver().update(e.photo, place, null, null);
        } catch (RuntimeException refused) {
            Log.w("Spleen", "Android did not move a photo", refused);
        }
        // If another file took the name just now, Android adds a number to it. Blood has to know before anything else happens.
        String real = place(e.photo);
        if (real == null || real.equals(e.to) || real.equals(e.from)) return;
        try {
            byte[] news = new JSONObject().put("folder", folder).put("meant", e.to).put("real", real).toString().getBytes(StandardCharsets.UTF_8);
            Engine.work(Engine.LANDED, 0, news);
        } catch (JSONException impossible) {
            Log.e("Spleen", "cannot say where a photo went", impossible);
        }
    }

    /** Where Android says that a photo is, inside the phone's storage. */
    private String place(Uri photo) {
        String[] columns = {MediaStore.MediaColumns.RELATIVE_PATH, MediaStore.MediaColumns.DISPLAY_NAME};
        try (Cursor c = getContentResolver().query(photo, columns, null, null, null)) {
            return c != null && c.moveToFirst() ? c.getString(0) + c.getString(1) : null;
        } catch (RuntimeException refused) {
            Log.w("Spleen", "Android does not say where a photo is", refused);
            return null;
        }
    }

    /** Android's name for a photo. Files that it has not noticed yet are shown to it first. */
    private Uri find(File file) {
        Uri known = lookUp(file);
        if (known != null) return known;
        CountDownLatch noticed = new CountDownLatch(1);
        MediaScannerConnection.scanFile(this, new String[] {file.getPath()}, null, (path, uri) -> noticed.countDown());
        try {
            noticed.await(10, TimeUnit.SECONDS);
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
        }
        return lookUp(file);
    }

    private Uri lookUp(File file) {
        Uri all = MediaStore.Images.Media.getContentUri(MediaStore.VOLUME_EXTERNAL_PRIMARY);
        try (Cursor c = getContentResolver().query(all, new String[] {MediaStore.Images.Media._ID}, MediaStore.Images.Media.DATA + "=?", new String[] {file.getPath()}, null)) {
            return c != null && c.moveToFirst() ? ContentUris.withAppendedId(all, c.getLong(0)) : null;
        }
    }
}

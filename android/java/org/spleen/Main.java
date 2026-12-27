package org.spleen;

import android.Manifest;
import android.app.Activity;
import android.app.PendingIntent;
import android.content.ActivityNotFoundException;
import android.content.ContentValues;
import android.content.Intent;
import android.content.IntentSender;
import android.content.pm.PackageManager;
import android.content.res.Configuration;
import android.net.Uri;
import android.os.Bundle;
import android.os.Environment;
import android.os.SystemClock;
import android.provider.DocumentsContract;
import android.provider.MediaStore;
import android.provider.Settings;
import android.util.Log;
import android.view.WindowManager;
import java.io.File;
import java.nio.charset.StandardCharsets;
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import org.bloodlang.ui.BloodView;
import org.json.JSONArray;
import org.json.JSONException;
import org.json.JSONObject;

/** The window around Blood's screen, and the things that only Android's own classes can do: ask for access and move photos. */
public final class Main extends Activity {
    private static final int ACCESS_ANSWER = 1, MOVE_ANSWER = 2, TRASH_ANSWER = 3;

    private record Message(int code, byte[] data) {}

    private record Errand(String photo, long inode, String from, String to) {}

    private final File storage = Environment.getExternalStorageDirectory();
    private BloodView view;
    /** What to do once the person agrees, and the chosen folder that this is about. */
    private List<Errand> errands = List.of();
    private String asked = "";
    /** The photos that the person was asked to delete. */
    private JSONObject unwanted;
    /** What Blood was told last: 0 for no photos, 1 for all of them, 2 for those the person chose. */
    private byte access;
    private final ArrayDeque<Message> waiting = new ArrayDeque<>();
    private long askedAt;

    @Override protected void onCreate(Bundle saved) {
        super.onCreate(saved);
        Engine.start(getApplicationContext(), storage);
        view = new BloodView(this, BloodView.Blending.SRGB);
        setContentView(view);
        Engine.screen = this;
        sayNight(getResources().getConfiguration());
        sayLanguage(getResources().getConfiguration());
    }

    @Override protected void onResume() {
        super.onResume();
        byte now = (byte) (Photos.seesAll(this) ? 1 : Photos.seesSome(this) ? 2 : 0);
        if (now == access && now != 0) {
            say(Engine.RETURNED, new byte[0]);
            return;
        }
        access = now;
        say(Engine.ACCESS, new byte[] {now});
    }

    @Override protected void onDestroy() {
        if (Engine.screen == this) Engine.screen = null;
        super.onDestroy();
    }

    @Override public void onConfigurationChanged(Configuration now) {
        super.onConfigurationChanged(now);
        sayNight(now);
        sayLanguage(now);
    }

    private void sayNight(Configuration now) {
        boolean night = (now.uiMode & Configuration.UI_MODE_NIGHT_MASK) == Configuration.UI_MODE_NIGHT_YES;
        view.setDarkStatusBarIcons(!night);
        say(Engine.NIGHT, flag(night));
    }

    /** The first of the person's languages, or the one that they chose for this app in Android's settings. */
    private void sayLanguage(Configuration now) { say(Engine.LANGUAGE, now.getLocales().get(0).toLanguageTag().getBytes(StandardCharsets.UTF_8)); }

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
        requestPermissions(new String[] {Manifest.permission.READ_MEDIA_IMAGES, Manifest.permission.READ_MEDIA_VISUAL_USER_SELECTED}, ACCESS_ANSWER);
    }

    @Override public void onRequestPermissionsResult(int request, String[] permissions, int[] results) {
        // The person may have chosen other photos this time, so onResume has to tell Blood again.
        access = 0;
        boolean refused = results.length > 0 && Arrays.stream(results).allMatch(one -> one != PackageManager.PERMISSION_GRANTED);
        // After two refusals Android says no by itself, faster than any person. Only its settings are left then.
        if (request == ACCESS_ANSWER && refused && SystemClock.elapsedRealtime() - askedAt < 400) {
            startActivity(new Intent(Settings.ACTION_APPLICATION_DETAILS_SETTINGS, Uri.fromParts("package", getPackageName(), null)));
        }
    }

    /** Shows a folder of the phone's storage in Android's own Files app. Galleries can't be asked for a folder. */
    void open(String folder) {
        Uri place = DocumentsContract.buildDocumentUri("com.android.externalstorage.documents", "primary:" + folder);
        try {
            startActivity(new Intent(Intent.ACTION_VIEW).setDataAndType(place, DocumentsContract.Document.MIME_TYPE_DIR));
        } catch (ActivityNotFoundException | SecurityException e) {
            Log.w("Spleen", "no app shows folders", e);
            say(Engine.PROBLEM, new byte[] {Engine.NO_FILES_APP});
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
                    found.add(new Errand(one.getString("photo"), one.getLong("inode"), base + "/" + one.getString("from"), base + "/" + one.getString("to")));
                }
                if (found.isEmpty()) {
                    settle(folder);
                    return;
                }
                List<Uri> photos = new ArrayList<>();
                for (Errand e : found) photos.add(Photos.uri(e.photo));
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

    /** Asks the person whether the photos in {@code json} may go to the trash. Android puts them there itself. */
    void discard(String json) {
        Engine.desk.execute(() -> {
            try {
                JSONObject order = new JSONObject(json);
                JSONArray list = order.getJSONArray("photos");
                List<Uri> photos = new ArrayList<>();
                for (int i = 0; i < list.length(); i++) photos.add(Photos.uri(list.getString(i)));
                PendingIntent question = photos.isEmpty() ? null : MediaStore.createTrashRequest(getContentResolver(), photos, true);
                runOnUiThread(() -> {
                    unwanted = order;
                    try {
                        if (question == null) discarded(true);
                        else startIntentSenderForResult(question.getIntentSender(), TRASH_ANSWER, null, 0, 0, 0);
                    } catch (IntentSender.SendIntentException e) {
                        Log.e("Spleen", "Android did not ask", e);
                        discarded(true);
                    }
                });
            } catch (JSONException | RuntimeException e) {
                Log.e("Spleen", "cannot ask for these photos", e);
                say(Engine.PROBLEM, new byte[] {Engine.NO_FILE});
            }
        });
    }

    /** Lets Blood see what became of the photos. */
    private void discarded(boolean agreed) {
        try {
            byte[] news = new JSONObject().put("order", unwanted).put("agreed", agreed).toString().getBytes(StandardCharsets.UTF_8);
            byte[] folder = unwanted.getString("folder").getBytes(StandardCharsets.UTF_8);
            Engine.desk.execute(() -> {
                Engine.work(Engine.DISCARDED, 0, news);
                Engine.work(Engine.LOOK, 0, folder);
            });
        } catch (JSONException impossible) {
            throw new IllegalStateException(impossible);
        }
        unwanted = null;
    }

    @Override protected void onActivityResult(int request, int result, Intent data) {
        super.onActivityResult(request, result, data);
        if (request == TRASH_ANSWER && unwanted != null) discarded(result == RESULT_OK);
        // If Android ended the app meanwhile, the next scan sorts out what was left.
        if (request != MOVE_ANSWER || asked.isEmpty()) return;
        List<Errand> all = errands;
        String folder = asked;
        errands = List.of();
        Engine.desk.execute(() -> {
            JSONArray stayed = new JSONArray();
            for (Errand e : all) if (result != RESULT_OK || !move(e, folder)) stayed.put(landed(e, e.from));
            if (stayed.length() > 0) tell(folder, stayed);
            settle(folder);
        });
    }

    /** Blood looks where every photo is now, whatever happened before. */
    private static void settle(String folder) {
        byte[] name = folder.getBytes(StandardCharsets.UTF_8);
        Engine.work(Engine.SETTLE, 0, name);
        Engine.work(Engine.LOOK, 0, name);
    }

    /** Moves one photo. False if it should still be where it was. Blood makes sure of that. */
    private boolean move(Errand e, String folder) {
        File target = new File(storage, e.to);
        // The person took a while to answer.
        if (target.exists() || !e.from.equals(Photos.place(this, e.photo)) || !Photos.isFile(new File(storage, e.from), e.inode)) return false;
        ContentValues place = new ContentValues();
        place.put(MediaStore.MediaColumns.RELATIVE_PATH, new File(e.to).getParent() + "/");
        place.put(MediaStore.MediaColumns.DISPLAY_NAME, target.getName());
        try {
            getContentResolver().update(Photos.uri(e.photo), place, null, null);
        } catch (RuntimeException refused) {
            Log.w("Spleen", "Android did not move a photo", refused);
        }
        String real = Photos.place(this, e.photo);
        if (e.from.equals(real)) return false;
        // Android changes some names, for example if another file took this one just now. Blood has to know before
        // anything else happens. If the app ends before that, Blood asks for the photo by its number.
        if (real != null && !real.isEmpty() && !real.equals(e.to)) tell(folder, new JSONArray().put(landed(e, real)));
        return true;
    }

    private static JSONObject landed(Errand e, String real) {
        try {
            return new JSONObject().put("photo", e.photo).put("real", real);
        } catch (JSONException impossible) {
            throw new IllegalStateException(impossible);
        }
    }

    /** Tells Blood where photos are after their errands. */
    private static void tell(String folder, JSONArray photos) {
        try {
            Engine.work(Engine.LANDED, 0, new JSONObject().put("folder", folder).put("photos", photos).toString().getBytes(StandardCharsets.UTF_8));
        } catch (JSONException impossible) {
            throw new IllegalStateException(impossible);
        }
    }
}

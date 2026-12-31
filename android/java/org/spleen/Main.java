package org.spleen;

import android.Manifest;
import android.app.Activity;
import android.app.PendingIntent;
import android.content.Intent;
import android.content.IntentSender;
import android.content.pm.PackageManager;
import android.content.res.Configuration;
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
import java.util.Arrays;
import java.util.List;
import org.bloodlang.ui.BloodView;
import org.json.JSONArray;
import org.json.JSONException;
import org.json.JSONObject;

/** The window around Blood's screen, and the things that only Android's own classes can do: ask for access and use the trash. */
public final class Main extends Activity {
    private static final int ACCESS_ANSWER = 1, TRASH_ANSWER = 2;

    private record Message(int code, byte[] data) {}

    private final File storage = Environment.getExternalStorageDirectory();
    private BloodView view;
    /** The order that the person is asked about. Android may make this screen anew meanwhile, and gives the answer to the new one. */
    private static JSONObject asked;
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

    /** Asks the person whether the photos in {@code json} may go to the trash, or back from there. Android moves them itself. */
    void ask(String json) {
        Engine.desk.execute(() -> {
            try {
                JSONObject order = new JSONObject(json);
                JSONArray list = order.getJSONArray("photos");
                List<Uri> photos = new ArrayList<>();
                String version = Photos.version(this);
                for (int i = 0; i < list.length(); i++) photos.add(Photos.uri(version, list.getString(i)));
                PendingIntent question = photos.isEmpty() ? null : MediaStore.createTrashRequest(getContentResolver(), photos, !order.getBoolean("is_undo"));
                runOnUiThread(() -> {
                    asked = order;
                    try {
                        if (question == null) answered(true);
                        else startIntentSenderForResult(question.getIntentSender(), TRASH_ANSWER, null, 0, 0, 0);
                    } catch (IntentSender.SendIntentException e) {
                        Log.e("Spleen", "Android did not ask", e);
                        answered(true);
                    }
                });
            } catch (JSONException | RuntimeException e) {
                Log.e("Spleen", "cannot ask for these photos", e);
                Engine.work(Engine.UNASKED, 0, new byte[0]);
                Engine.told(Engine.PROBLEM, new byte[] {Engine.NO_FILE});
            }
        });
    }

    /** Lets Blood see what became of the photos. */
    private void answered(boolean agreed) {
        try {
            byte[] news = new JSONObject().put("order", asked).put("agreed", agreed).toString().getBytes(StandardCharsets.UTF_8);
            byte[] folder = asked.getString("folder").getBytes(StandardCharsets.UTF_8);
            Engine.desk.execute(() -> {
                Engine.work(Engine.ANSWERED, 0, news);
                Engine.work(Engine.LOOK, 0, folder);
            });
        } catch (JSONException impossible) {
            throw new IllegalStateException(impossible);
        }
        asked = null;
    }

    @Override protected void onActivityResult(int request, int result, Intent data) {
        super.onActivityResult(request, result, data);
        // If Android ended the app meanwhile, the next look finds out what is in the trash.
        if (request == TRASH_ANSWER && asked != null) answered(result == RESULT_OK);
    }
}

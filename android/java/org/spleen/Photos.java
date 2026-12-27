package org.spleen;

import android.Manifest;
import android.content.ContentUris;
import android.content.Context;
import android.content.pm.PackageManager;
import android.database.Cursor;
import android.media.MediaScannerConnection;
import android.net.Uri;
import android.os.Environment;
import android.provider.MediaStore;
import android.util.Log;
import java.io.File;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;

/**
 * Android's list of photos. It has a number for each photo, which stays the same when the photo moves. If Android makes
 * the list anew, it gives out new numbers, so the ones that Spleen writes down have the list's version behind an "@".
 */
final class Photos {
    private static final Uri ALL = MediaStore.Images.Media.getContentUri(MediaStore.VOLUME_EXTERNAL_PRIMARY);

    private Photos() {}

    static Uri uri(String number) { return ContentUris.withAppendedId(ALL, Long.parseLong(number.substring(0, number.indexOf('@')))); }

    /** The number of the photo at {@code file}, or null. A file that Android has not noticed yet is shown to it first. */
    static String number(Context app, File file) {
        String known = lookUp(app, file);
        if (known != null) return known;
        CountDownLatch noticed = new CountDownLatch(1);
        MediaScannerConnection.scanFile(app, new String[] {file.getPath()}, null, (path, uri) -> noticed.countDown());
        try {
            noticed.await(10, TimeUnit.SECONDS);
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
        }
        return lookUp(app, file);
    }

    private static String lookUp(Context app, File file) {
        try (Cursor c = app.getContentResolver().query(ALL, new String[] {MediaStore.Images.Media._ID}, MediaStore.Images.Media.DATA + "=?", new String[] {file.getPath()}, null)) {
            return c != null && c.moveToFirst() ? c.getLong(0) + "@" + version(app) : null;
        } catch (RuntimeException refused) {
            Log.w("Spleen", "Android does not say which photo this is", refused);
            return null;
        }
    }

    /** Where the photo is in the phone's storage, "" if it is not on the list, or null if Android can't say. */
    static String place(Context app, String number) {
        try {
            if (!number.endsWith("@" + version(app))) return null;
            try (Cursor c = app.getContentResolver().query(uri(number), new String[] {MediaStore.Images.Media.DATA}, null, null, null)) {
                if (c == null) return null;
                if (c.moveToFirst()) {
                    String storage = Environment.getExternalStorageDirectory().getPath() + "/", path = c.getString(0);
                    return path.startsWith(storage) ? path.substring(storage.length()) : null;
                }
            }
            // Without access to all photos, a missing one says nothing.
            return app.checkSelfPermission(Manifest.permission.READ_MEDIA_IMAGES) == PackageManager.PERMISSION_GRANTED ? "" : null;
        } catch (RuntimeException refused) {
            Log.w("Spleen", "Android does not say where a photo is", refused);
            return null;
        }
    }

    private static String version(Context app) { return MediaStore.getVersion(app, MediaStore.VOLUME_EXTERNAL_PRIMARY); }
}

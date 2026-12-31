package org.spleen;

import android.Manifest;
import android.content.ContentResolver;
import android.content.ContentUris;
import android.content.Context;
import android.content.pm.PackageManager;
import android.database.Cursor;
import android.media.MediaScannerConnection;
import android.net.Uri;
import android.os.Bundle;
import android.os.Environment;
import android.os.ParcelFileDescriptor;
import android.provider.MediaStore;
import android.util.Log;
import java.io.File;
import java.io.IOException;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;

/**
 * Android's list of photos. It has a number for each photo, which stays the same when the photo moves. If Android makes
 * the list anew, it gives out new numbers, so the ones that Spleen writes down have the list's version behind an "@".
 */
final class Photos {
    private static final Uri ALL = MediaStore.Images.Media.getContentUri(MediaStore.VOLUME_EXTERNAL_PRIMARY);

    /** The place of a photo in Android's trash. */
    static final String TRASH = "/trash";

    private Photos() {}

    /** The photo with this number, if the number is from this {@code version} of the list. */
    static Uri uri(String version, String number) {
        if (!number.endsWith("@" + version)) throw new IllegalStateException("Android made its list anew");
        return uri(number);
    }

    private static Uri uri(String number) { return ContentUris.withAppendedId(ALL, Long.parseLong(number.substring(0, number.indexOf('@')))); }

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

    /** The paths of all photos in the trash, or of all others, one per line, or null if Android can't say. */
    static String all(Context app, boolean trashed) {
        Bundle which = new Bundle();
        which.putInt(MediaStore.QUERY_ARG_MATCH_TRASHED, trashed ? MediaStore.MATCH_ONLY : MediaStore.MATCH_EXCLUDE);
        try (Cursor c = app.getContentResolver().query(ALL, new String[] {MediaStore.Images.Media.DATA}, which, null)) {
            if (c == null) return null;
            StringBuilder out = new StringBuilder();
            while (c.moveToNext()) {
                String path = c.getString(0);
                if (path != null && path.indexOf('\n') < 0) out.append(path).append('\n');
            }
            return out.toString();
        } catch (RuntimeException refused) {
            Log.w("Spleen", "Android does not list its photos", refused);
            return null;
        }
    }

    /** The numbers of the photos in the trash, one per line, after "all" or "some". Null if Android can't say. */
    static String trashed(Context app) {
        Bundle which = new Bundle();
        which.putInt(MediaStore.QUERY_ARG_MATCH_TRASHED, MediaStore.MATCH_ONLY);
        try (Cursor c = app.getContentResolver().query(ALL, new String[] {MediaStore.Images.Media._ID}, which, null)) {
            if (c == null) return null;
            String version = version(app);
            // Without access to all photos, a missing one says nothing.
            StringBuilder out = new StringBuilder(seesAll(app) ? "all\n" : "some\n");
            while (c.moveToNext()) out.append(c.getLong(0)).append('@').append(version).append('\n');
            return out.toString();
        } catch (RuntimeException refused) {
            Log.w("Spleen", "Android does not say what is in its trash", refused);
            return null;
        }
    }

    /** Opens the photo at {@code path}, also one in the trash, for someone else to close. Less than 0 if that fails. */
    static int open(Context app, String path) {
        Bundle which = new Bundle();
        which.putInt(MediaStore.QUERY_ARG_MATCH_TRASHED, MediaStore.MATCH_INCLUDE);
        which.putString(ContentResolver.QUERY_ARG_SQL_SELECTION, MediaStore.Images.Media.DATA + "=?");
        which.putStringArray(ContentResolver.QUERY_ARG_SQL_SELECTION_ARGS, new String[] {path});
        try (Cursor c = app.getContentResolver().query(ALL, new String[] {MediaStore.Images.Media._ID}, which, null)) {
            if (c == null || !c.moveToFirst()) return -1;
            ParcelFileDescriptor file = app.getContentResolver().openFileDescriptor(ContentUris.withAppendedId(ALL, c.getLong(0)), "r");
            return file == null ? -1 : file.detachFd();
        } catch (IOException | RuntimeException refused) {
            Log.w("Spleen", "Android does not open a photo", refused);
            return -1;
        }
    }

    private static String lookUp(Context app, File file) {
        try (Cursor c = app.getContentResolver().query(ALL, new String[] {MediaStore.Images.Media._ID}, MediaStore.Images.Media.DATA + "=?", new String[] {file.getPath()}, null)) {
            return c != null && c.moveToFirst() ? c.getLong(0) + "@" + version(app) : null;
        } catch (RuntimeException refused) {
            Log.w("Spleen", "Android does not say which photo this is", refused);
            return null;
        }
    }

    /**
     * Where the list has the photo in the phone's storage, or null if Android can't say. "" if the list has no photo with
     * this number, or was made anew since, and {@link #TRASH} if the person put it there. Android keeps that file under
     * another name or in a folder of its own. The list can be behind, so the photo may be somewhere else.
     */
    static String place(Context app, String number) {
        try {
            // Without access to all photos, a missing one says nothing.
            String missing = seesAll(app) ? "" : null;
            if (!number.endsWith("@" + version(app))) return missing;
            Bundle also = new Bundle();
            also.putInt(MediaStore.QUERY_ARG_MATCH_TRASHED, MediaStore.MATCH_INCLUDE);
            try (Cursor c = app.getContentResolver().query(uri(number), new String[] {MediaStore.Images.Media.DATA, MediaStore.Images.Media.IS_TRASHED}, also, null)) {
                if (c == null) return null;
                if (!c.moveToFirst()) return missing;
                if (c.getInt(1) != 0) return TRASH;
                String storage = Environment.getExternalStorageDirectory().getPath() + "/", path = c.getString(0);
                return path.startsWith(storage) ? path.substring(storage.length()) : null;
            }
        } catch (RuntimeException refused) {
            Log.w("Spleen", "Android does not say where a photo is", refused);
            return null;
        }
    }

    static boolean seesAll(Context app) { return app.checkSelfPermission(Manifest.permission.READ_MEDIA_IMAGES) == PackageManager.PERMISSION_GRANTED; }

    /** Whether the person chose some photos for Spleen. The answer about all photos is no then, because the manifest asks for both. */
    static boolean seesSome(Context app) { return app.checkSelfPermission(Manifest.permission.READ_MEDIA_VISUAL_USER_SELECTED) == PackageManager.PERMISSION_GRANTED; }

    static String version(Context app) { return MediaStore.getVersion(app, MediaStore.VOLUME_EXTERNAL_PRIMARY); }
}

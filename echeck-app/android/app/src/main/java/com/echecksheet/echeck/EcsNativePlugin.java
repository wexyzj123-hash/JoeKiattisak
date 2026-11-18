package com.echecksheet.echeck;

import android.content.Context;
import android.content.Intent;
import android.content.SharedPreferences;
import android.net.Uri;
import com.getcapacitor.JSArray;
import com.getcapacitor.JSObject;
import com.getcapacitor.Plugin;
import com.getcapacitor.PluginCall;
import com.getcapacitor.PluginMethod;
import com.getcapacitor.annotation.CapacitorPlugin;
import java.io.File;
import java.io.FileInputStream;
import java.io.FileOutputStream;
import java.io.InputStream;
import java.io.OutputStream;
import java.net.HttpURLConnection;
import java.net.URL;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import org.json.JSONArray;
import org.json.JSONObject;

/**
 * ปลั๊กอินของแอป E-Check
 *  queueOutbox / clearOutbox  ส่งผลตรวจที่ค้างในเบื้องหลัง (WorkManager: ทำเมื่อมีเครือข่าย แม้ปิดแอป/รีสตาร์ทเครื่อง)
 *  downloadBundle             ดาวน์โหลดหน้าจอเวอร์ชันใหม่จากเซิร์ฟเวอร์ (ตรวจ SHA-256 ทุกไฟล์ · ไฟล์ที่ไม่เปลี่ยนคัดลอกจากในเครื่อง)
 *  markBundle / bundleOk      กันแอปเปิดไม่ขึ้น: ชุดใหม่ไม่ยืนยันภายใน 2 ครั้งที่เปิด → กลับไปใช้ชุดในตัวแอป
 *  openUrl                    เปิดหน้าเว็บในเบราว์เซอร์ของเครื่อง
 *  openWeb                    v0.99.57 เปิดหน้าเว็บของเซิร์ฟเวอร์ในหน้าต่างของแอปเอง (WebActivity · ปุ่ม ✕ กลับมาแอป)
 */
@CapacitorPlugin(name = "EcsNative")
public class EcsNativePlugin extends Plugin {

    static final String PREFS = "EcsNative";
    static final String CAP_PREFS = "CapWebViewSettings";
    static final String CAP_PATH = "serverBasePath";

    static File outboxDir(Context ctx) {
        File d = new File(ctx.getFilesDir(), "outbox");
        if (!d.exists()) d.mkdirs();
        return d;
    }

    // ───────────── คิวส่งผลตรวจ ─────────────

    @PluginMethod
    public void queueOutbox(PluginCall call) {
        try {
            JSArray items = call.getArray("items", new JSArray());
            JSArray servers = call.getArray("servers", new JSArray());
            String token = call.getString("token", "");
            File dir = outboxDir(getContext());
            for (File f : dir.listFiles()) f.delete();
            JSONObject cfg = new JSONObject();
            cfg.put("servers", servers);
            cfg.put("token", token);
            write(new File(dir, "_config.json"), cfg.toString());
            int n = 0;
            for (int i = 0; i < items.length(); i++) {
                JSONObject it = items.getJSONObject(i);
                String uuid = it.optString("uuid", "").replaceAll("[^A-Za-z0-9-]", "");
                if (uuid.isEmpty()) continue;
                write(new File(dir, uuid + ".json"), it.toString());
                n++;
            }
            if (n > 0) OutboxWorker.enqueue(getContext());
            JSObject ret = new JSObject();
            ret.put("queued", n);
            call.resolve(ret);
        } catch (Exception e) {
            call.reject("queueOutbox: " + e.getMessage());
        }
    }

    @PluginMethod
    public void clearOutbox(PluginCall call) {
        File dir = outboxDir(getContext());
        for (File f : dir.listFiles()) f.delete();
        OutboxWorker.cancel(getContext());
        call.resolve();
    }

    // ───────────── อัปเดตหน้าจอ ─────────────

    @PluginMethod
    public void downloadBundle(PluginCall call) {
        new Thread(() -> {
            File target = null;
            try {
                String version = call.getString("version", "").replaceAll("[^A-Za-z0-9._-]", "");
                JSArray files = call.getArray("files", new JSArray());
                JSArray servers = call.getArray("servers", new JSArray());
                String token = call.getString("token", "");
                if (version.isEmpty() || files.length() == 0) throw new Exception("ไม่มีรายการไฟล์");
                File root = new File(getContext().getFilesDir(), "www");
                target = new File(root, version);
                if (target.exists()) deleteTree(target);
                target.mkdirs();
                String current = getBridge().getServerBasePath();
                for (int i = 0; i < files.length(); i++) {
                    JSONObject f = files.getJSONObject(i);
                    String path = f.getString("path");
                    String sha = f.getString("sha");
                    if (path.contains("..") || path.startsWith("/") || path.contains("\\")) throw new Exception("ชื่อไฟล์ไม่ถูกต้อง: " + path);
                    File out = new File(target, path);
                    out.getParentFile().mkdirs();
                    if (copyLocal(current, path, sha, out)) continue;
                    byte[] body = download(servers, "/api/app/bundle/" + path, token);
                    if (!sha.equals(sha256(body))) throw new Exception("ไฟล์เสียระหว่างดาวน์โหลด: " + path);
                    try (OutputStream os = new FileOutputStream(out)) { os.write(body); }
                }
                // ลบชุดเก่าที่ไม่ได้ใช้ (เก็บชุดที่ใช้อยู่ + ชุดใหม่)
                File[] old = root.listFiles();
                if (old != null) for (File d : old) {
                    if (!d.equals(target) && (current == null || !current.startsWith(d.getAbsolutePath()))) deleteTree(d);
                }
                JSObject ret = new JSObject();
                ret.put("path", target.getAbsolutePath());
                call.resolve(ret);
            } catch (Exception e) {
                if (target != null) deleteTree(target);
                call.reject("downloadBundle: " + e.getMessage());
            }
        }).start();
    }

    private boolean copyLocal(String current, String path, String sha, File out) {
        try {
            byte[] b = null;
            if (current != null && current.startsWith("/")) {
                File f = new File(current, path);
                if (f.exists()) b = readAll(new FileInputStream(f));
            }
            if (b == null || !sha.equals(sha256(b))) {
                try { b = readAll(getContext().getAssets().open("public/" + path)); } catch (Exception e) { b = null; }
            }
            if (b == null || !sha.equals(sha256(b))) return false;
            try (OutputStream os = new FileOutputStream(out)) { os.write(b); }
            return true;
        } catch (Exception e) {
            return false;
        }
    }

    @PluginMethod
    public void markBundle(PluginCall call) {
        prefs(getContext()).edit().putInt("trial", 1).putInt("fails", 0).putString("trial_version", call.getString("version", "")).apply();
        call.resolve();
    }

    @PluginMethod
    public void bundleOk(PluginCall call) {
        prefs(getContext()).edit().putInt("trial", 0).putInt("fails", 0).apply();
        call.resolve();
    }

    /** เรียกก่อน Bridge โหลดหน้าแรก: ชุดหน้าจอใหม่ที่ยังไม่ยืนยัน และเปิดไม่ขึ้นมาแล้ว 2 ครั้ง → ใช้ชุดในตัวแอป */
    static void bootCheck(Context ctx) {
        SharedPreferences p = prefs(ctx);
        if (p.getInt("trial", 0) != 1) return;
        int fails = p.getInt("fails", 0) + 1;
        if (fails >= 2) {
            ctx.getSharedPreferences(CAP_PREFS, Context.MODE_PRIVATE).edit().putString(CAP_PATH, "").apply();
            p.edit().putInt("trial", 0).putInt("fails", 0).putString("rolled_back", p.getString("trial_version", "")).apply();
        } else {
            p.edit().putInt("fails", fails).apply();
        }
    }

    @PluginMethod
    public void openUrl(PluginCall call) {
        try {
            Intent i = new Intent(Intent.ACTION_VIEW, Uri.parse(call.getString("url", "")));
            i.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
            getContext().startActivity(i);
            call.resolve();
        } catch (Exception e) {
            call.reject("openUrl: " + e.getMessage());
        }
    }

    @PluginMethod
    public void openWeb(PluginCall call) {
        try {
            String url = call.getString("url", "");
            Uri u = Uri.parse(url);
            if (u.getScheme() == null || !(u.getScheme().equals("http") || u.getScheme().equals("https"))) throw new Exception("ที่อยู่ไม่ถูกต้อง");
            java.util.ArrayList<String> hosts = new java.util.ArrayList<>();
            if (u.getHost() != null) hosts.add(u.getHost());
            JSArray servers = call.getArray("servers", new JSArray());
            for (int i = 0; i < servers.length(); i++) {
                String h = Uri.parse(servers.getString(i)).getHost();
                if (h != null && !hosts.contains(h)) hosts.add(h);
            }
            Intent i = new Intent(getContext(), WebActivity.class);
            i.putExtra(WebActivity.EXTRA_URL, url);
            i.putExtra(WebActivity.EXTRA_TITLE, call.getString("title", ""));
            i.putStringArrayListExtra(WebActivity.EXTRA_HOSTS, hosts);
            if (getActivity() != null) getActivity().startActivity(i);
            else { i.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK); getContext().startActivity(i); }
            call.resolve();
        } catch (Exception e) {
            call.reject("openWeb: " + e.getMessage());
        }
    }

    @PluginMethod
    public void info(PluginCall call) {
        JSObject ret = new JSObject();
        ret.put("shell", 2);
        ret.put("openWeb", true);
        ret.put("rolledBack", prefs(getContext()).getString("rolled_back", ""));
        ret.put("pending", outboxDir(getContext()).listFiles().length);
        try {
            ret.put("versionName", getContext().getPackageManager().getPackageInfo(getContext().getPackageName(), 0).versionName);
        } catch (Exception e) { /* */ }
        call.resolve(ret);
    }

    // ───────────── เครื่องมือ ─────────────

    static SharedPreferences prefs(Context ctx) {
        return ctx.getSharedPreferences(PREFS, Context.MODE_PRIVATE);
    }

    static byte[] download(JSONArray servers, String path, String token) throws Exception {
        Exception last = new Exception("ไม่มีเซิร์ฟเวอร์");
        for (int i = 0; i < servers.length(); i++) {
            HttpURLConnection c = null;
            try {
                c = (HttpURLConnection) new URL(servers.getString(i) + path).openConnection();
                c.setConnectTimeout(8000);
                c.setReadTimeout(60000);
                if (token != null && !token.isEmpty()) c.setRequestProperty("Authorization", "Bearer " + token);
                if (c.getResponseCode() != 200) throw new Exception("HTTP " + c.getResponseCode());
                return readAll(c.getInputStream());
            } catch (Exception e) {
                last = e;
            } finally {
                if (c != null) c.disconnect();
            }
        }
        throw last;
    }

    static byte[] readAll(InputStream in) throws Exception {
        try (InputStream is = in) {
            java.io.ByteArrayOutputStream bo = new java.io.ByteArrayOutputStream();
            byte[] buf = new byte[16384];
            int n;
            while ((n = is.read(buf)) > 0) bo.write(buf, 0, n);
            return bo.toByteArray();
        }
    }

    static String sha256(byte[] b) throws Exception {
        byte[] d = MessageDigest.getInstance("SHA-256").digest(b);
        StringBuilder sb = new StringBuilder();
        for (byte x : d) sb.append(String.format("%02x", x));
        return sb.toString();
    }

    static void write(File f, String s) throws Exception {
        try (OutputStream os = new FileOutputStream(f)) { os.write(s.getBytes(StandardCharsets.UTF_8)); }
    }

    static void deleteTree(File f) {
        File[] kids = f.listFiles();
        if (kids != null) for (File k : kids) deleteTree(k);
        f.delete();
    }
}

package com.echecksheet.echeck;

import android.content.Context;
import android.util.Base64;
import androidx.annotation.NonNull;
import androidx.work.BackoffPolicy;
import androidx.work.Constraints;
import androidx.work.ExistingWorkPolicy;
import androidx.work.NetworkType;
import androidx.work.OneTimeWorkRequest;
import androidx.work.WorkManager;
import androidx.work.Worker;
import androidx.work.WorkerParameters;
import java.io.File;
import java.io.FileInputStream;
import java.io.OutputStream;
import java.net.HttpURLConnection;
import java.net.URL;
import java.nio.charset.StandardCharsets;
import java.util.UUID;
import java.util.concurrent.TimeUnit;
import org.json.JSONArray;
import org.json.JSONObject;

/**
 * ส่งผลตรวจที่ค้างในเครื่องเมื่อมีเครือข่าย (แม้ผู้ใช้ปิดแอปแล้ว)
 * เซิร์ฟเวอร์กันบันทึกซ้ำด้วย client_uuid — แอปส่งซ้ำตอนเปิดครั้งถัดไปได้ปลอดภัย
 */
public class OutboxWorker extends Worker {

    static final String NAME = "ecs-outbox";

    public OutboxWorker(@NonNull Context ctx, @NonNull WorkerParameters params) {
        super(ctx, params);
    }

    static void enqueue(Context ctx) {
        Constraints c = new Constraints.Builder().setRequiredNetworkType(NetworkType.CONNECTED).build();
        OneTimeWorkRequest req = new OneTimeWorkRequest.Builder(OutboxWorker.class)
            .setConstraints(c)
            .setBackoffCriteria(BackoffPolicy.EXPONENTIAL, 30, TimeUnit.SECONDS)
            .build();
        WorkManager.getInstance(ctx).enqueueUniqueWork(NAME, ExistingWorkPolicy.REPLACE, req);
    }

    static void cancel(Context ctx) {
        WorkManager.getInstance(ctx).cancelUniqueWork(NAME);
    }

    @NonNull
    @Override
    public Result doWork() {
        File dir = EcsNativePlugin.outboxDir(getApplicationContext());
        try {
            File cfgFile = new File(dir, "_config.json");
            if (!cfgFile.exists()) return Result.success();
            JSONObject cfg = new JSONObject(new String(EcsNativePlugin.readAll(new FileInputStream(cfgFile)), StandardCharsets.UTF_8));
            JSONArray servers = cfg.optJSONArray("servers");
            String token = cfg.optString("token", "");
            if (servers == null || servers.length() == 0 || token.isEmpty()) return Result.success();
            boolean retry = false;
            File[] files = dir.listFiles();
            if (files == null) return Result.success();
            for (File f : files) {
                if (f.getName().startsWith("_") || !f.getName().endsWith(".json")) continue;
                JSONObject it = new JSONObject(new String(EcsNativePlugin.readAll(new FileInputStream(f)), StandardCharsets.UTF_8));
                int code = send(servers, token, it);
                if (code == 200 || code == 201 || code == 400 || code == 404 || code == 409 || code == 422) {
                    f.delete();               // ถึงเซิร์ฟเวอร์แล้ว (ผ่าน / ซ้ำ / ไม่ผ่าน — แอปแสดงผลเองตอนเปิดครั้งถัดไป)
                } else if (code == 401 || code == 403) {
                    return Result.failure();  // ต้องเข้าสู่ระบบใหม่ในแอป
                } else {
                    retry = true;             // ไม่มีสัญญาณ / เซิร์ฟเวอร์ขัดข้อง → ลองใหม่ภายหลัง
                }
            }
            return retry ? Result.retry() : Result.success();
        } catch (Exception e) {
            return Result.retry();
        }
    }

    private int send(JSONArray servers, String token, JSONObject it) {
        String path = it.optString("path", "/api/m/submissions");
        for (int i = 0; i < servers.length(); i++) {
            HttpURLConnection c = null;
            try {
                String boundary = "----ecs" + UUID.randomUUID().toString().replace("-", "");
                c = (HttpURLConnection) new URL(servers.getString(i) + path).openConnection();
                c.setConnectTimeout(8000);
                c.setReadTimeout(120000);
                c.setDoOutput(true);
                c.setRequestMethod("POST");
                c.setRequestProperty("Authorization", "Bearer " + token);
                c.setRequestProperty("Accept", "application/json");
                c.setRequestProperty("X-App-Version", "shell1/worker");
                c.setRequestProperty("Content-Type", "multipart/form-data; boundary=" + boundary);
                try (OutputStream os = c.getOutputStream()) {
                    part(os, boundary, "payload", null, it.optString("payload", "{}").getBytes(StandardCharsets.UTF_8));
                    JSONArray photos = it.optJSONArray("photos");
                    if (photos != null) for (int k = 0; k < photos.length(); k++) {
                        JSONObject p = photos.getJSONObject(k);
                        String name = p.optString("name", "photo" + k);
                        part(os, boundary, name, name + ".jpg", Base64.decode(p.optString("data", ""), Base64.DEFAULT));
                    }
                    os.write(("--" + boundary + "--\r\n").getBytes(StandardCharsets.UTF_8));
                }
                return c.getResponseCode();
            } catch (Exception e) {
                // ที่อยู่นี้ต่อไม่ได้ → ลองที่อยู่ถัดไป
            } finally {
                if (c != null) c.disconnect();
            }
        }
        return -1;
    }

    private static void part(OutputStream os, String boundary, String name, String filename, byte[] body) throws Exception {
        StringBuilder h = new StringBuilder("--").append(boundary).append("\r\n")
            .append("Content-Disposition: form-data; name=\"").append(name).append('"');
        if (filename != null) h.append("; filename=\"").append(filename).append("\"\r\nContent-Type: image/jpeg");
        h.append("\r\n\r\n");
        os.write(h.toString().getBytes(StandardCharsets.UTF_8));
        os.write(body);
        os.write("\r\n".getBytes(StandardCharsets.UTF_8));
    }
}

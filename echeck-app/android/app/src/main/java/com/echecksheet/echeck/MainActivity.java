package com.echecksheet.echeck;

import android.os.Bundle;
import android.os.SystemClock;
import android.webkit.WebView;
import android.widget.Toast;
import androidx.activity.OnBackPressedCallback;
import com.getcapacitor.BridgeActivity;

/** แอป E-Check: หน้าจออยู่ในตัวแอป (assets/public) — ปลั๊กอิน EcsNative ส่งผลตรวจเบื้องหลัง + อัปเดตหน้าจอจากเซิร์ฟเวอร์ */
public class MainActivity extends BridgeActivity {

    /** ขนาดตัวอักษรของระบบที่ยอมให้ขยายหน้าจอแอปได้สูงสุด (ตั้งตัวอักษรใหญ่มากแล้วหน้าจอล้น/ปุ่มตกขอบ) */
    static final float MAX_TEXT_SCALE = 1.1f;
    private long lastBack = 0;

    @Override
    public void onCreate(Bundle savedInstanceState) {
        registerPlugin(EcsNativePlugin.class);
        EcsNativePlugin.bootCheck(this); // ชุดหน้าจอใหม่เปิดไม่ขึ้นซ้ำ → ย้อนกลับชุดในตัวแอปก่อนโหลด
        super.onCreate(savedInstanceState);

        // v0.99.59 มือถือรุ่นใหม่ตั้งตัวอักษรใหญ่เป็นค่าเริ่มต้น → ขยายได้ไม่เกิน 110% (หน้าจอไม่ล้น)
        WebView wv = bridge != null ? bridge.getWebView() : null;
        if (wv != null) wv.getSettings().setTextZoom(textZoom(this));
        // v0.99.59 ขอบแถบสถานะ/ปุ่มนำทางที่แอปเว้นไว้ (Android 15+ วาดเต็มจอ) → สีเดียวกับแถบหัวของแอป (ไอคอนสีขาว: SystemBars style DARK)
        getWindow().getDecorView().setBackgroundColor(android.graphics.Color.parseColor("#0a1640"));

        // v0.99.59 ปุ่มย้อนกลับ: ปิดหน้าต่างซ้อน → ย้อนหน้า → กลับงานของฉัน → (หน้าแรก) กดซ้ำภายใน 2 วินาทีเพื่อออก
        // ใช้ OnBackPressedDispatcher (Android 13+ / predictive back ไม่เรียก onBackPressed / onKeyDown แล้ว)
        getOnBackPressedDispatcher().addCallback(this, new OnBackPressedCallback(true) {
            @Override
            public void handleOnBackPressed() {
                onBack();
            }
        });
    }

    static int textZoom(android.content.Context ctx) {
        float fs = ctx.getResources().getConfiguration().fontScale;
        return Math.round(100 * Math.max(0.85f, Math.min(fs, MAX_TEXT_SCALE)));
    }

    private void onBack() {
        final WebView wv = bridge != null ? bridge.getWebView() : null;
        if (wv == null) { exitOrWarn(); return; }
        final boolean canGoBack = wv.canGoBack();
        String js = "(function(){try{return (window.ECSApp&&ECSApp.back)?ECSApp.back(" + canGoBack + "):'none'}catch(e){return 'none'}})()";
        wv.evaluateJavascript(js, (res) -> {
            String r = res == null ? "" : res.replace("\"", "");
            if ("handled".equals(r)) return;
            if (("history".equals(r) || "none".equals(r) || "null".equals(r) || r.isEmpty()) && canGoBack) {
                wv.goBack();
                return;
            }
            exitOrWarn();
        });
    }

    private void exitOrWarn() {
        long now = SystemClock.elapsedRealtime();
        if (now - lastBack < 2000) {
            moveTaskToBack(true); // ออกจากแอป (ส่งผลตรวจเบื้องหลังต่อได้)
        } else {
            lastBack = now;
            Toast.makeText(this, "กดย้อนกลับอีกครั้งเพื่อออกจากแอป", Toast.LENGTH_SHORT).show();
        }
    }
}

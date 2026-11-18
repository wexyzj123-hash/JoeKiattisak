package com.echecksheet.echeck;

import android.Manifest;
import android.annotation.SuppressLint;
import android.app.DownloadManager;
import android.content.Intent;
import android.content.pm.PackageManager;
import android.graphics.Bitmap;
import android.graphics.Color;
import android.graphics.Typeface;
import android.net.Uri;
import android.os.Build;
import android.os.Bundle;
import android.os.Environment;
import android.print.PrintAttributes;
import android.print.PrintManager;
import android.util.TypedValue;
import android.view.Gravity;
import android.view.View;
import android.view.ViewGroup;
import android.view.WindowInsets;
import android.webkit.CookieManager;
import android.webkit.JavascriptInterface;
import android.webkit.URLUtil;
import android.webkit.ValueCallback;
import android.webkit.WebChromeClient;
import android.webkit.WebResourceError;
import android.webkit.WebResourceRequest;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.widget.FrameLayout;
import android.widget.LinearLayout;
import android.widget.ProgressBar;
import android.widget.TextView;
import android.widget.Toast;
import androidx.activity.OnBackPressedCallback;
import androidx.appcompat.app.AppCompatActivity;
import java.util.ArrayList;
import java.util.Locale;

/**
 * v0.99.57 หน้าต่างเว็บในแอป E-Check: เปิด Dashboard · รายงาน · หน้าพลังงาน ฯลฯ ของเซิร์ฟเวอร์โรงงาน โดยไม่ต้องออกไปเบราว์เซอร์
 *  - แถบบน: ✕ กลับมาแอป · ชื่อหน้า · ⟳ โหลดใหม่ · ปุ่มย้อนกลับของเครื่อง = ย้อนหน้าเว็บ (หน้าแรก → กลับแอป)
 *  - คุกกี้ล็อกอินจากลิงก์ใช้ครั้งเดียว (/app/sso/...) อยู่ในหน้าต่างนี้ · ลิงก์ออกนอกเซิร์ฟเวอร์ → เบราว์เซอร์
 *  - ลิงก์กลับโหมดตรวจ (/m/) → ปิดหน้าต่างกลับมาแอป
 *  - ดาวน์โหลด PDF / Excel (แนบคุกกี้) · พิมพ์ (window.print → ระบบพิมพ์ของ Android) · เลือกไฟล์/รูปในฟอร์มเว็บ
 */
public class WebActivity extends AppCompatActivity {

    static final String EXTRA_URL = "url";
    static final String EXTRA_TITLE = "title";
    static final String EXTRA_HOSTS = "hosts";
    private static final int REQ_FILE = 41;
    private static final int REQ_STORAGE = 42;
    private static final int NAVY = Color.parseColor("#142a75");

    private WebView web;
    private TextView title;
    private ProgressBar bar;
    private ArrayList<String> hosts = new ArrayList<>();
    private ValueCallback<Uri[]> fileCb;
    private String failedUrl;
    private String[] pendingDl;

    private int dp(float v) {
        return Math.round(TypedValue.applyDimension(TypedValue.COMPLEX_UNIT_DIP, v, getResources().getDisplayMetrics()));
    }

    private TextView barButton(String label, String desc) {
        TextView b = new TextView(this);
        b.setText(label);
        b.setContentDescription(desc);
        b.setTextColor(Color.WHITE);
        b.setTextSize(TypedValue.COMPLEX_UNIT_SP, 20);
        b.setGravity(Gravity.CENTER);
        b.setMinWidth(dp(52));
        b.setClickable(true);
        b.setFocusable(true);
        TypedValue tv = new TypedValue();
        if (getTheme().resolveAttribute(android.R.attr.selectableItemBackgroundBorderless, tv, true)) b.setBackgroundResource(tv.resourceId);
        return b;
    }

    @SuppressLint({"SetJavaScriptEnabled", "AddJavascriptInterface"})
    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        Intent in = getIntent();
        String url = in.getStringExtra(EXTRA_URL);
        ArrayList<String> h = in.getStringArrayListExtra(EXTRA_HOSTS);
        if (h != null) hosts = h;
        if (url == null || url.isEmpty()) { finish(); return; }
        Uri u0 = Uri.parse(url);
        if (u0.getHost() != null && !hosts.contains(u0.getHost())) hosts.add(u0.getHost());

        getWindow().setStatusBarColor(NAVY);

        LinearLayout root = new LinearLayout(this);
        root.setOrientation(LinearLayout.VERTICAL);
        root.setBackgroundColor(NAVY);

        LinearLayout top = new LinearLayout(this);
        top.setOrientation(LinearLayout.HORIZONTAL);
        top.setGravity(Gravity.CENTER_VERTICAL);
        top.setBackgroundColor(NAVY);
        TextView close = barButton("✕", "กลับไปที่แอป");
        close.setOnClickListener(v -> finish());
        title = new TextView(this);
        title.setTextColor(Color.WHITE);
        title.setTextSize(TypedValue.COMPLEX_UNIT_SP, 17);
        title.setTypeface(Typeface.DEFAULT_BOLD);
        title.setSingleLine(true);
        title.setEllipsize(android.text.TextUtils.TruncateAt.END);
        String t0 = in.getStringExtra(EXTRA_TITLE);
        title.setText(t0 != null && !t0.isEmpty() ? t0 : "กำลังเปิด…");
        TextView reload = barButton("⟳", "โหลดใหม่");
        reload.setOnClickListener(v -> {
            if (failedUrl != null) { String f = failedUrl; failedUrl = null; web.loadUrl(f); } else web.reload();
        });
        top.addView(close, new LinearLayout.LayoutParams(dp(52), dp(54)));
        top.addView(title, new LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f));
        top.addView(reload, new LinearLayout.LayoutParams(dp(52), dp(54)));
        root.addView(top, new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT));

        bar = new ProgressBar(this, null, android.R.attr.progressBarStyleHorizontal);
        bar.setMax(100);
        bar.setIndeterminate(false);
        root.addView(bar, new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, dp(3)));

        FrameLayout box = new FrameLayout(this);
        box.setBackgroundColor(Color.WHITE);
        web = new WebView(this);
        box.addView(web, new FrameLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT));
        root.addView(box, new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, 0, 1f));

        // Android 15+ วาดเต็มจอ → เว้นขอบแถบสถานะ/ปุ่มนำทาง
        root.setOnApplyWindowInsetsListener((v, ins) -> {
            int t, b, l, r;
            if (Build.VERSION.SDK_INT >= 30) {
                android.graphics.Insets s = ins.getInsets(WindowInsets.Type.systemBars() | WindowInsets.Type.ime());
                t = s.top; b = s.bottom; l = s.left; r = s.right;
            } else {
                t = ins.getSystemWindowInsetTop(); b = ins.getSystemWindowInsetBottom(); l = ins.getSystemWindowInsetLeft(); r = ins.getSystemWindowInsetRight();
            }
            v.setPadding(l, t, r, b);
            // v0.99.59 เว้นขอบให้แล้ว → ไม่ส่งต่อให้หน้าเว็บเว้นซ้ำ (WebView 140+ ใช้ค่า safe-area เอง)
            return Build.VERSION.SDK_INT >= 30 ? WindowInsets.CONSUMED : ins.consumeSystemWindowInsets();
        });
        setContentView(root);

        CookieManager cm = CookieManager.getInstance();
        cm.setAcceptCookie(true);
        WebSettings s = web.getSettings();
        s.setJavaScriptEnabled(true);
        s.setDomStorageEnabled(true);
        s.setDatabaseEnabled(true);
        s.setSupportMultipleWindows(false);                    // target=_blank เปิดในหน้าต่างเดียวกัน
        s.setJavaScriptCanOpenWindowsAutomatically(false);
        s.setLoadWithOverviewMode(true);
        s.setUseWideViewPort(true);
        s.setBuiltInZoomControls(true);
        s.setDisplayZoomControls(false);
        s.setMixedContentMode(WebSettings.MIXED_CONTENT_COMPATIBILITY_MODE);
        s.setUserAgentString(s.getUserAgentString() + " E-CheckApp");
        s.setTextZoom(MainActivity.textZoom(this));               // v0.99.59 ตัวอักษรระบบใหญ่มาก → ไม่ให้หน้าล้น
        web.addJavascriptInterface(new Bridge(), "EcsAndroid");

        web.setWebViewClient(new WebViewClient() {
            @Override
            public boolean shouldOverrideUrlLoading(WebView view, WebResourceRequest req) {
                return route(req.getUrl());
            }

            @Override
            public void onPageStarted(WebView view, String u, Bitmap fav) {
                bar.setVisibility(View.VISIBLE);
            }

            @Override
            public void onPageFinished(WebView view, String u) {
                bar.setVisibility(View.GONE);
                // window.print() → ระบบพิมพ์ของ Android (บันทึกเป็น PDF ได้)
                view.evaluateJavascript("(function(){if(window.EcsAndroid&&!window.__ecsPrint){window.__ecsPrint=1;window.print=function(){EcsAndroid.print(document.title||'')};}})();", null);
                CookieManager.getInstance().flush();
            }

            @Override
            public void onReceivedError(WebView view, WebResourceRequest req, WebResourceError err) {
                if (!req.isForMainFrame()) return;
                failedUrl = req.getUrl().toString();
                String html = "<html><head><meta name=viewport content='width=device-width,initial-scale=1'></head>"
                        + "<body style='font-family:sans-serif;padding:28px 20px;color:#1f2937;text-align:center'>"
                        + "<div style='font-size:44px'>📡</div><h2 style='margin:10px 0'>ต่อเซิร์ฟเวอร์ไม่ได้</h2>"
                        + "<p style='color:#6b7280;line-height:1.6'>หน้านี้ต้องต่อ Wi-Fi ของโรงงาน<br>แตะ ⟳ มุมขวาบนเพื่อลองใหม่ หรือ ✕ เพื่อกลับไปที่แอป<br>"
                        + "(ภาพรวมล่าสุดในแอปดูได้แม้ไม่มีสัญญาณ)</p></body></html>";
                view.loadDataWithBaseURL(null, html, "text/html", "utf-8", null);
            }
        });
        web.setWebChromeClient(new WebChromeClient() {
            @Override
            public void onProgressChanged(WebView view, int p) {
                bar.setProgress(p);
            }

            @Override
            public void onReceivedTitle(WebView view, String t) {
                if (t != null && !t.isEmpty() && !t.startsWith("http") && !t.startsWith("data:")) title.setText(t.replaceAll("\\s*·.*$", ""));
            }

            @Override
            public boolean onShowFileChooser(WebView view, ValueCallback<Uri[]> cb, FileChooserParams params) {
                if (fileCb != null) fileCb.onReceiveValue(null);
                fileCb = cb;
                try {
                    startActivityForResult(params.createIntent(), REQ_FILE);
                } catch (Exception e) {
                    fileCb = null;
                    return false;
                }
                return true;
            }
        });
        web.setDownloadListener((dlUrl, ua, cd, mime, len) -> download(dlUrl, ua, cd, mime));

        // v0.99.59 ปุ่มย้อนกลับ (Android 13+ / predictive back ไม่เรียก onKeyDown แล้ว): ย้อนหน้าเว็บ → หน้าแรก = กลับแอป
        getOnBackPressedDispatcher().addCallback(this, new OnBackPressedCallback(true) {
            @Override
            public void handleOnBackPressed() {
                if (web != null && web.canGoBack() && failedUrl == null) web.goBack();
                else finish();
            }
        });

        if (savedInstanceState != null) web.restoreState(savedInstanceState);
        else web.loadUrl(url);
    }

    /** true = จัดการเองแล้ว (ไม่โหลดในหน้าต่างนี้) */
    private boolean route(Uri u) {
        String scheme = u.getScheme() == null ? "" : u.getScheme().toLowerCase(Locale.ROOT);
        if (!scheme.equals("http") && !scheme.equals("https")) {
            openOutside(u);
            return true;
        }
        if (u.getHost() == null || !hosts.contains(u.getHost())) {
            openOutside(u);
            return true;
        }
        String p = u.getPath() == null ? "" : u.getPath();
        if (p.matches("^(/[^/]+)?/m/?$")) {                    // กลับหน้าโหมดตรวจ → ใช้หน้าในแอป
            finish();
            return true;
        }
        return false;
    }

    private void openOutside(Uri u) {
        try {
            startActivity(new Intent(Intent.ACTION_VIEW, u));
        } catch (Exception e) {
            Toast.makeText(this, "เปิดลิงก์นี้ไม่ได้", Toast.LENGTH_SHORT).show();
        }
    }

    private void download(String url, String ua, String cd, String mime) {
        if (Build.VERSION.SDK_INT < 29 && checkSelfPermission(Manifest.permission.WRITE_EXTERNAL_STORAGE) != PackageManager.PERMISSION_GRANTED) {
            pendingDl = new String[] {url, ua, cd, mime};
            requestPermissions(new String[] {Manifest.permission.WRITE_EXTERNAL_STORAGE}, REQ_STORAGE);
            return;
        }
        enqueue(url, ua, cd, mime, true);
    }

    private void enqueue(String url, String ua, String cd, String mime, boolean shared) {
        try {
            String name = URLUtil.guessFileName(url, cd, mime);
            DownloadManager.Request r = new DownloadManager.Request(Uri.parse(url));
            String ck = CookieManager.getInstance().getCookie(url);
            if (ck != null) r.addRequestHeader("Cookie", ck);
            if (ua != null) r.addRequestHeader("User-Agent", ua);
            if (mime != null) r.setMimeType(mime);
            r.setTitle(name);
            r.setNotificationVisibility(DownloadManager.Request.VISIBILITY_VISIBLE_NOTIFY_COMPLETED);
            if (shared) r.setDestinationInExternalPublicDir(Environment.DIRECTORY_DOWNLOADS, name);
            else r.setDestinationInExternalFilesDir(this, Environment.DIRECTORY_DOWNLOADS, name);
            ((DownloadManager) getSystemService(DOWNLOAD_SERVICE)).enqueue(r);
            Toast.makeText(this, "กำลังดาวน์โหลด " + name + " — แตะการแจ้งเตือนเพื่อเปิดไฟล์", Toast.LENGTH_LONG).show();
        } catch (Exception e) {
            Toast.makeText(this, "ดาวน์โหลดไม่สำเร็จ: " + e.getMessage(), Toast.LENGTH_LONG).show();
        }
    }

    @Override
    public void onRequestPermissionsResult(int code, String[] perms, int[] res) {
        super.onRequestPermissionsResult(code, perms, res);
        if (code == REQ_STORAGE && pendingDl != null) {
            boolean ok = res.length > 0 && res[0] == PackageManager.PERMISSION_GRANTED;
            String[] d = pendingDl;
            pendingDl = null;
            enqueue(d[0], d[1], d[2], d[3], ok);
        }
    }

    @Override
    protected void onActivityResult(int code, int result, Intent data) {
        super.onActivityResult(code, result, data);
        if (code == REQ_FILE && fileCb != null) {
            fileCb.onReceiveValue(WebChromeClient.FileChooserParams.parseResult(result, data));
            fileCb = null;
        }
    }

    private class Bridge {
        @JavascriptInterface
        public void print(String docTitle) {
            runOnUiThread(() -> {
                try {
                    String name = docTitle == null || docTitle.isEmpty() ? "E-Checksheet" : docTitle;
                    PrintManager pm = (PrintManager) getSystemService(PRINT_SERVICE);
                    pm.print(name, web.createPrintDocumentAdapter(name), new PrintAttributes.Builder().setMediaSize(PrintAttributes.MediaSize.ISO_A4).build());
                } catch (Exception e) {
                    Toast.makeText(WebActivity.this, "พิมพ์ไม่ได้: " + e.getMessage(), Toast.LENGTH_LONG).show();
                }
            });
        }
    }

    @Override
    protected void onSaveInstanceState(Bundle out) {
        super.onSaveInstanceState(out);
        if (web != null) web.saveState(out);
    }

    @Override
    protected void onPause() {
        super.onPause();
        CookieManager.getInstance().flush();
    }

    @Override
    protected void onDestroy() {
        if (web != null) {
            web.removeJavascriptInterface("EcsAndroid");
            web.destroy();
        }
        super.onDestroy();
    }
}

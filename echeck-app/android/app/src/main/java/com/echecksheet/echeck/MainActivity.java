package com.echecksheet.echeck;

import android.os.Bundle;
import com.getcapacitor.BridgeActivity;

/** แอป E-Check: หน้าจออยู่ในตัวแอป (assets/public) — ปลั๊กอิน EcsNative ส่งผลตรวจเบื้องหลัง + อัปเดตหน้าจอจากเซิร์ฟเวอร์ */
public class MainActivity extends BridgeActivity {

    @Override
    public void onCreate(Bundle savedInstanceState) {
        registerPlugin(EcsNativePlugin.class);
        EcsNativePlugin.bootCheck(this); // ชุดหน้าจอใหม่เปิดไม่ขึ้นซ้ำ → ย้อนกลับชุดในตัวแอปก่อนโหลด
        super.onCreate(savedInstanceState);
    }
}

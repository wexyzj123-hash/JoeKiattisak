"""envstore/flowgen.py — สร้างไฟล์ช่วยตั้งค่า Power Automate/Forms/SharePoint จากรายการอุปกรณ์ปัจจุบันในระบบ

ผลลัพธ์: (1) ตารางจับคู่ คำถาม Forms → คอลัมน์ SharePoint → นิพจน์ใน flow (2) นิยาม flow แบบ Logic Apps (JSON) ใช้อ่าน/ตรวจทานหรือคัดลอกเป็นฐานสร้างโฟลว์
ข้อควรระวัง: ไฟล์นี้ **ยังไม่ผ่านการนำเข้าจริงในเทนแนนต์** — ตารางจับคู่คือแหล่งอ้างอิงหลัก ดู docs/manual/envstore-powerautomate.md"""
from __future__ import annotations

import json

from .items import list_items

FORMS_API = "/providers/Microsoft.PowerApps/apis/shared_microsoftforms"
SP_API = "/providers/Microsoft.PowerApps/apis/shared_sharepointonline"
OUTLOOK_API = "/providers/Microsoft.PowerApps/apis/shared_office365"
CONSUMABLE_Q = "จำนวนที่สมบูรณ์ใช้งานได้ ({unit})"


def mapping(db) -> list[dict]:
    """แต่ละแถว: key (ชื่อคีย์ใน QuestionIds), column (ชื่อภายใน SharePoint), question (ข้อความคำถามใน Forms), forms_type, sp_type, expr_kind"""
    rows = [
        {"key": "EmployeeId", "column": "EmployeeId", "question": "รหัสพนักงาน", "forms_type": "ข้อความ (บังคับ)", "sp_type": "Single line of text", "kind": "text"},
        {"key": "FullName", "column": "FullName", "question": "ชื่อ-นามสกุล", "forms_type": "ข้อความ (บังคับ)", "sp_type": "Single line of text", "kind": "text"},
        {"key": "Unit", "column": "Unit", "question": "หน่วยงาน", "forms_type": "ตัวเลือกแบบเลื่อนลง (บังคับ)", "sp_type": "Single line of text", "kind": "text"},
        {"key": "CabinetCode", "column": "CabinetCode", "question": "ตู้ที่ตรวจ (เติมจาก QR)", "forms_type": "ข้อความ (บังคับ) — เติมล่วงหน้า {CAB}", "sp_type": "Single line of text", "kind": "text"},
        {"key": "QrToken", "column": "QrToken", "question": "รหัสยืนยันจาก QR (เติมจาก QR)", "forms_type": "ข้อความ (บังคับ) — เติมล่วงหน้า {TOKEN}", "sp_type": "Single line of text", "kind": "text"},
    ]
    for it in list_items(db):
        code = it["code"].replace("-", "_")
        rows.append({"key": f"Cnt_{code}", "column": f"Cnt_{code}", "question": f"{it['name_th'].split(' ')[0]} — {CONSUMABLE_Q.format(unit=it['unit'])}",
                     "forms_type": "ข้อความ (ตัวเลข ≥ 0, บังคับ)", "sp_type": "Single line of text", "kind": "text"})
        if not it["consumable"]:
            rows.append({"key": f"Cond_{code}", "column": f"Cond_{code}", "question": f"สภาพ {it['name_th'].split(' ')[0]}", "forms_type": "ตัวเลือกเดียว: ปกติ / ชำรุด / ไม่มีในตู้ (บังคับ)",
                         "sp_type": "Single line of text", "kind": "text"})
    rows += [
        {"key": "Checks", "column": "Checks", "question": "องค์ประกอบของตู้ที่เรียบร้อย", "forms_type": "หลายตัวเลือก (ติ๊กได้หลายข้อ)", "sp_type": "Multiple lines of text", "kind": "multi"},
        {"key": "Note", "column": "Note", "question": "หมายเหตุ/ปัญหาที่พบ", "forms_type": "ข้อความยาว (ไม่บังคับ)", "sp_type": "Multiple lines of text", "kind": "text"},
        {"key": "ResponseId", "column": "ResponseId", "question": "(ระบบ) Response ID ของ Forms", "forms_type": "— ไม่ใช่คำถาม: ใช้ค่า responseId จากทริกเกอร์", "sp_type": "Single line of text", "kind": "response_id"},
    ]
    return rows


def _expr(row: dict) -> str:
    q = f"parameters('QuestionIds')?['{row['key']}']"
    raw = f"outputs('Get_response_details')?[concat('body/', {q})]"
    if row["kind"] == "response_id":
        return "@{triggerOutputs()?['body/resourceData/responseId']}"
    if row["kind"] == "multi":
        return f"@{{if(empty({raw}), '', join(json(string({raw})), ';'))}}"
    return f"@{{coalesce({raw}, '')}}"


def flow_definition(db) -> dict:
    rows = mapping(db)
    item_fields = {"Title": "@{triggerOutputs()?['body/resourceData/responseId']}"}
    for r in rows:
        item_fields[r["column"]] = _expr(r)
    qids = {r["key"]: f"r_REPLACE_WITH_QUESTION_ID_{r['key']}" for r in rows if r["kind"] != "response_id"}
    return {
        "_readme": "นิยามอ้างอิงแบบ Logic Apps ของโฟลว์ EnvStore-Forms-to-SharePoint — ยังไม่ผ่านการนำเข้าจริง; ใช้ตรวจทาน/คัดลอกนิพจน์ ดู docs/manual/envstore-powerautomate.md",
        "properties": {
            "displayName": "EnvStore - Forms to SharePoint",
            "definition": {
                "$schema": "https://schema.management.azure.com/providers/Microsoft.Logic/schemas/2016-06-01/workflowdefinition.json#",
                "contentVersion": "1.0.0.0",
                "parameters": {
                    "FormId": {"type": "String", "defaultValue": "REPLACE_WITH_FORM_ID"},
                    "SiteUrl": {"type": "String", "defaultValue": "https://REPLACE.sharepoint.com/sites/REPLACE"},
                    "ListName": {"type": "String", "defaultValue": "EnvStoreInspections"},
                    "AlertEmail": {"type": "String", "defaultValue": "it-alert@REPLACE.example"},
                    "QuestionIds": {"type": "Object", "defaultValue": qids},
                },
                "triggers": {
                    "When_a_new_response_is_submitted": {
                        "type": "OpenApiConnectionWebhook",
                        "inputs": {"host": {"connectionName": "shared_microsoftforms", "operationId": "CreateFormWebhook", "apiId": FORMS_API},
                                   "parameters": {"form_id": "@parameters('FormId')"}, "authentication": "@parameters('$authentication')"},
                    }},
                "actions": {
                    "Process_response": {
                        "type": "Scope",
                        "actions": {
                            "Get_response_details": {
                                "type": "OpenApiConnection",
                                "inputs": {"host": {"connectionName": "shared_microsoftforms", "operationId": "GetFormResponseById", "apiId": FORMS_API},
                                           "parameters": {"form_id": "@parameters('FormId')", "response_id": "@triggerOutputs()?['body/resourceData/responseId']"},
                                           "authentication": "@parameters('$authentication')"}},
                            "Create_item": {
                                "type": "OpenApiConnection",
                                "runAfter": {"Get_response_details": ["Succeeded"]},
                                "inputs": {"host": {"connectionName": "shared_sharepointonline", "operationId": "PostItem", "apiId": SP_API},
                                           "parameters": {"dataset": "@parameters('SiteUrl')", "table": "@parameters('ListName')", "item": item_fields},
                                           "authentication": "@parameters('$authentication')"},
                                "runtimeConfiguration": {"retryPolicy": {"type": "exponential", "count": 4, "interval": "PT30S"}}},
                        }},
                    "Notify_IT_on_failure": {
                        "type": "OpenApiConnection",
                        "runAfter": {"Process_response": ["Failed", "TimedOut"]},
                        "inputs": {"host": {"connectionName": "shared_office365", "operationId": "SendEmailV2", "apiId": OUTLOOK_API},
                                   "parameters": {"emailMessage/To": "@parameters('AlertEmail')", "emailMessage/Subject": "[EnvStore] Power Automate flow failed",
                                                  "emailMessage/Body": "<p>Forms response @{triggerOutputs()?['body/resourceData/responseId']} was not written to SharePoint. Check flow run history; use Excel import on the intake page as fallback.</p>"},
                                   "authentication": "@parameters('$authentication')"}},
                },
            },
        },
    }


def mapping_csv_rows(db) -> list[list[str]]:
    out = [["Forms question", "Forms question type", "SharePoint column (internal name)", "SharePoint type", "Flow expression (Create item field)"]]
    for r in mapping(db):
        out.append([r["question"], r["forms_type"], r["column"], r["sp_type"], _expr(r)])
    return out


def list_template_csv(db) -> str:
    """CSV แม่แบบสำหรับ Microsoft Lists «นำเข้าจาก CSV»: แถวหัว = ชื่อคอลัมน์ (ชื่อภายใน) แถวที่สองเป็นตัวอย่าง — คอลัมน์แรก (Title) เก็บ Response ID"""
    import csv
    import io
    cols = [r["column"] for r in mapping(db)]
    head = ["Title"] + cols
    sample = ["EXAMPLE-DELETE-ME"] + ["" for _ in cols]
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(head)
    w.writerow(sample)
    return buf.getvalue()


def definition_json(db) -> str:
    return json.dumps(flow_definition(db), ensure_ascii=False, indent=2)

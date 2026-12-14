"""envstore/msgraph.py — ดึงรายการ SharePoint (ที่ Power Automate เขียนคำตอบ Forms ลงไว้) ผ่าน Microsoft Graph แบบ delta query

- ขาออกอย่างเดียวไปที่ login.microsoftonline.com และ graph.microsoft.com (https) — ลิงก์ nextLink/deltaLink ที่ชี้โฮสต์อื่นถูกปฏิเสธ (กัน SSRF)
- ใช้ client-credentials (แอปสิทธิ์อ่านอย่างเดียว Sites.Selected จำกัดไซต์เดียว); ความลับไม่เข้า log/ข้อความผิดพลาด
- delta: รอบแรกอ่านทั้งรายการ แล้วเก็บ deltaLink ไว้อ่านเฉพาะส่วนที่เปลี่ยน; token หมดอายุ (410) → เริ่มอ่านใหม่ทั้งรายการ (ตารางพักกันซ้ำด้วย external_id)
- 429/5xx ลองใหม่ตาม Retry-After (จำกัดจำนวนครั้งและเวลา)"""
from __future__ import annotations

import json
import time
import urllib.error
import urllib.parse
import urllib.request
from urllib.parse import urlsplit

GRAPH_HOST = "graph.microsoft.com"
LOGIN_HOST = "login.microsoftonline.com"
MAX_PAGES = 200
MAX_RETRIES = 4
MAX_WAIT = 30.0


class GraphError(Exception):
    def __init__(self, kind: str, status: int = 0):
        super().__init__(f"{kind}:{status}")          # ข้อความมีแค่ชนิด+รหัสสถานะ ไม่มีเนื้อหาจากเซิร์ฟเวอร์/ความลับ
        self.kind, self.status = kind, status


class GraphResync(GraphError):
    pass


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k):
        return None


def default_http(method: str, url: str, headers: dict, body: bytes | None, timeout: float = 20.0):
    req = urllib.request.Request(url, data=body, headers=headers, method=method)
    opener = urllib.request.build_opener(_NoRedirect)
    try:
        with opener.open(req, timeout=timeout) as r:                     # noqa: S310 — โฮสต์ตรวจก่อนเรียกแล้ว
            return r.status, dict(r.headers), r.read(5_000_000)
    except urllib.error.HTTPError as e:
        return e.code, dict(e.headers or {}), e.read(100_000)


def _host_ok(url: str, host: str) -> bool:
    try:
        p = urlsplit(url)
        return p.scheme == "https" and (p.hostname or "").lower() == host and not p.username and p.port in (None, 443)
    except ValueError:
        return False


class GraphClient:
    def __init__(self, tenant: str, client_id: str, client_secret: str, site_id: str, list_id: str, *, http=default_http, sleep=time.sleep, clock=time.time):
        self.tenant, self.client_id, self._secret, self.site_id, self.list_id = tenant, client_id, client_secret, site_id, list_id
        self._http, self._sleep, self._clock = http, sleep, clock
        self._token, self._exp = "", 0.0

    def token(self, force: bool = False) -> str:
        if self._token and not force and self._clock() < self._exp - 60:
            return self._token
        url = f"https://{LOGIN_HOST}/{urllib.parse.quote(self.tenant, safe='.-')}/oauth2/v2.0/token"
        body = urllib.parse.urlencode({"client_id": self.client_id, "client_secret": self._secret, "scope": f"https://{GRAPH_HOST}/.default", "grant_type": "client_credentials"}).encode()
        status, _h, data = self._http("POST", url, {"Content-Type": "application/x-www-form-urlencoded"}, body)
        if status != 200:
            raise GraphError("auth", status)
        try:
            j = json.loads(data)
            self._token, self._exp = j["access_token"], self._clock() + float(j.get("expires_in", 3600))
        except (ValueError, KeyError, TypeError):
            raise GraphError("auth_response", status)
        return self._token

    def _get(self, url: str) -> dict:
        if not _host_ok(url, GRAPH_HOST):
            raise GraphError("bad_host")
        refreshed = False
        for attempt in range(MAX_RETRIES + 1):
            status, headers, data = self._http("GET", url, {"Authorization": f"Bearer {self.token()}", "Accept": "application/json"}, None)
            if status == 200:
                try:
                    return json.loads(data)
                except ValueError:
                    raise GraphError("bad_json", status)
            if status == 401 and not refreshed:
                refreshed = True
                self.token(force=True)
                continue
            if status == 410:
                raise GraphResync("resync", status)
            if status in (429, 500, 502, 503, 504) and attempt < MAX_RETRIES:
                try:
                    wait = min(MAX_WAIT, float({k.lower(): v for k, v in headers.items()}.get("retry-after", 2 ** attempt)))
                except ValueError:
                    wait = 2.0 ** attempt
                self._sleep(max(0.0, wait))
                continue
            raise GraphError("http", status)
        raise GraphError("retries", 0)

    def _base(self) -> str:
        site = self.site_id
        if ":/" in site:                                                       # host:/sites/ชื่อ → host:/sites/ชื่อ:  (ต้องปิดด้วย : ก่อนต่อ /lists)
            site = site.rstrip(":") + ":"
            q = urllib.parse.quote(site, safe=",.-:/")
        else:
            q = urllib.parse.quote(site, safe=",.-")
        return f"https://{GRAPH_HOST}/v1.0/sites/{q}/lists/{urllib.parse.quote(self.list_id, safe='-')}"

    def column_names(self) -> dict[str, str]:
        """internal name → ชื่อที่แสดง ของคอลัมน์ในรายการ (รายการที่สร้างจาก CSV จะมีชื่อภายในเป็น field_1, field_2 ...)"""
        base = self._base()
        url, out = f"{base}/columns?$select=name,displayName&$top=200", {}
        for _ in range(10):
            page = self._get(url)
            for c in page.get("value", []):
                if isinstance(c, dict) and c.get("name") and c.get("displayName"):
                    out[str(c["name"])] = str(c["displayName"])
            nxt = page.get("@odata.nextLink")
            if not nxt:
                break
            if not _host_ok(nxt, GRAPH_HOST):
                raise GraphError("bad_host")
            url = nxt
        return out

    def delta_items(self, delta_link: str | None = None):
        """คืน (รายการ, deltaLink ใหม่) — รายการที่ถูกลบ (@removed) ไม่รวม"""
        base = self._base()
        url = delta_link or f"{base}/items/delta"
        items, link = [], None
        for _ in range(MAX_PAGES):
            page = self._get(url)
            items += [i for i in page.get("value", []) if isinstance(i, dict) and "@removed" not in i and "deleted" not in i]
            nxt = page.get("@odata.nextLink")
            if not nxt:
                link = page.get("@odata.deltaLink")
                break
            if not _host_ok(nxt, GRAPH_HOST):
                raise GraphError("bad_host")
            url = nxt
        else:
            raise GraphError("too_many_pages")
        if link is not None and not _host_ok(link, GRAPH_HOST):
            raise GraphError("bad_host")
        for it in items:                                                      # delta บางครั้งไม่แนบ fields — ดึงทีละรายการ
            if "fields" not in it and it.get("id"):
                try:
                    one = self._get(f"{base}/items/{urllib.parse.quote(str(it['id']), safe='')}?$expand=fields")
                except GraphError as exc:
                    if exc.status == 404:                                         # ถูกลบระหว่างทาง — ข้าม ไม่ให้ทั้งรอบล้ม
                        it["_skip"] = True
                        continue
                    raise
                it["fields"] = one.get("fields", {})
        return [i for i in items if not i.get("_skip")], link

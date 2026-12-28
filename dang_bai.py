"""Dang bai len WordPress tu goi JSON trong data/cho_dang/ (khong can dang nhap wp-admin). Anh Long dong y 24/12/2026.

Goi: {"ten": "ban-tin-2026-12-28", "thu": false, "viec": [ ... ]}   ("thu": true = chi kiem tra, khong ghi len web)
  - bai:   {"loai": "bai", "slug", "title", "content", "excerpt", "categories": [14, 16], "tags": [..], "status": "publish"|"draft",
            "anh": [{"ten": "x.jpg", "b64": "...", "alt": "..."}]}   trong content dung {{ANH:x.jpg}}; anh dau tien la anh dai dien
  - trang: {"loai": "trang", "id": 299, "dau": "<!-- gd:..:start -->\\n", "cuoi": "\\n<!-- gd:..:end -->", "html": "..."}
           hoac {"loai": "trang", "id": 111, "vung": "kn-111", "html": "..."} (doan khuyen nghi Vang Bac tren trang 111)
           trang cung nhan "anh" nhu bai (tu 28/12/2026), trong html dung {{ANH:x.jpg}}
  - ton_kho_rob: {"loai": "ton_kho_rob", "ngay": "2026-12-28", "lo": 6090, "nguon": "Barchart", "link": "https://..."}
           them 1 diem ton kho robusta ICE London (don vi lo) vao khoa "rob" trang du lieu 1884
  - ton_kho_ara: {"loai": "ton_kho_ara", "ngay": "2026-12-22", "bao": 450707, "nguon": "Safras e Mercado", "link": "https://..."}
           them 1 diem ton kho arabica ICE New York (bao 60 kg) vao khoa "ara" trang du lieu 1884
  - xk_ca_phe: {"loai": "xk_ca_phe", "xk": {...}} do xuat_khau_cp.py tao, ghi khoa "xk" trang du lieu 1884
Moi viec kiem tra rieng: viec loi thi bo qua va bao, cac viec khac van chay. Ket qua ghi data/cho_dang_kq/<ten>.json, goi da xong thi xoa.
Bai da dang cong khai khong bao gio bi keo ve nhap. Noi dung cu cua trang duoc luu trong data/backup.
"""
import os
import re
import sys
import json
import glob
import base64
import datetime
import wp

CHO, KQ = os.path.join("data", "cho_dang"), os.path.join("data", "cho_dang_kq")
TRANG_DUOC_SUA = {111, 299, 300, 301, 302, 1666}
CHUYEN_MUC_DUOC_DANG = {9, 14, 16}
CAM = ["undefined", "{{", "<script", "<style", "<iframe", "Trợ lý", "[object", "NaN"]


def kiem_noi_dung(html, ten, toi_thieu):
    if len(html) < toi_thieu:
        raise ValueError("%s qua ngan (%d ky tu)" % (ten, len(html)))
    for c in CAM:
        if c in html:
            raise ValueError("%s co chuoi khong duoc phep: %s" % (ten, c))
    if re.search(r"&(?!amp;|lt;|gt;|quot;|nbsp;|#\d+;|#x[0-9a-fA-F]+;)", html):
        raise ValueError("%s co ky tu & tran" % ten)
    for the in ("div", "section", "table", "ul", "figure"):
        mo, dong = len(re.findall(r"<%s[\s>]" % the, html)), html.count("</%s>" % the)
        if mo != dong:
            raise ValueError("%s lech the %s: mo %d, dong %d" % (ten, the, mo, dong))


def thay_vung(raw, v):
    """Tra ve noi dung trang sau khi thay. Moi moc phai co dung mot lan."""
    html = v["html"]
    if v.get("vung") == "kn-111":
        moc = "VÀNG (giá thế giới)"
        if raw.count(moc) != 1 or raw.count('id="g3"') != 1:
            raise ValueError("trang 111: moc khuyen nghi khong dung mot lan")
        a = raw.rfind("<!-- wp:heading", 0, raw.index(moc))
        b = raw.find("<!-- /wp:group -->", raw.index('id="g3"'))
        if a < 0 or b < a:
            raise ValueError("trang 111: khong xac dinh duoc doan khuyen nghi")
        b += len("<!-- /wp:group -->")
        if html.count(moc) != 1 or html.count('id="g3"') != 1:
            raise ValueError("trang 111: noi dung moi thieu tieu de VANG hoac nhom g3")
        if len(re.findall(r"<!-- wp:group[ {]", html)) != html.count("<!-- /wp:group -->"):
            raise ValueError("trang 111: lech khoi group")
        return raw[:a] + html + raw[b:]
    dau, cuoi = v["dau"], v["cuoi"]
    if "gd:" not in dau or "gd:" not in cuoi:
        raise ValueError("moc phai la vung gd:")
    if "gd:" in html:
        raise ValueError("noi dung moi khong duoc chua gd:")
    if raw.count(dau) != 1 or raw.count(cuoi) != 1:
        raise ValueError("moc khong xuat hien dung mot lan (%d, %d)" % (raw.count(dau), raw.count(cuoi)))
    a, b = raw.index(dau) + len(dau), raw.index(cuoi)
    if b < a:
        raise ValueError("moc cuoi nam truoc moc dau")
    return raw[:a] + html + raw[b:]


def _ok(r, viec):
    if r.status_code >= 400:
        raise RuntimeError("%s: WordPress tra %d %s" % (viec, r.status_code, r.text[:160].replace("\n", " ")))
    return r.json()


def _tai_anh(s, base, a, alt):
    """Tai 1 anh len thu vien, tra ve (id, link)."""
    m = _ok(s.post(base + "/media", data=base64.b64decode(a["b64"]), timeout=120,
                   headers={"Content-Type": "image/jpeg",
                            "Content-Disposition": 'attachment; filename="%s"' % a["ten"]}), "tai anh " + a["ten"])
    s.post("%s/media/%d" % (base, m["id"]), json={"alt_text": a.get("alt", alt)}, timeout=60)
    return m["id"], m["source_url"]


def lam_trang(v, thu):
    pid = int(v["id"])
    if pid not in TRANG_DUOC_SUA:
        raise ValueError("trang %d khong nam trong danh sach duoc sua" % pid)
    anh, thu_nd = v.get("anh") or [], v["html"]
    for a in anh:
        if "{{ANH:%s}}" % a["ten"] not in thu_nd:
            raise ValueError("anh %s khong duoc dung trong trang" % a["ten"])
        thu_nd = thu_nd.replace("{{ANH:%s}}" % a["ten"], "https://x/")
    kiem_noi_dung(thu_nd, "trang %d" % pid, 600)
    raw = wp.get_raw(pid)
    moi = thay_vung(raw, dict(v, html=thu_nd))
    if thu:
        return {"id": pid, "kq": "thu: hop le, %d -> %d ky tu" % (len(raw), len(moi))}
    if anh:  # chi tai anh sau khi noi dung va moc deu hop le
        s, html = wp._sess(), v["html"]
        for a in anh:
            html = html.replace("{{ANH:%s}}" % a["ten"], _tai_anh(s, wp._cfg()[0] + "/index.php/wp-json/wp/v2", a, "Bieu do")[1])
        v = dict(v, html=html)
        raw = wp.get_raw(pid)
        moi = thay_vung(raw, v)
    wp.backup_raw(pid, raw)
    doc_lai = wp.set_raw(pid, moi)
    if v["html"].strip()[:200] not in doc_lai:
        raise RuntimeError("doc lai trang %d khong thay noi dung moi" % pid)
    return {"id": pid, "kq": "da cap nhat"}


def lam_bai(v, thu):
    slug, title = v["slug"], v["title"].strip()
    if not re.fullmatch(r"[a-z0-9-]{8,190}", slug) or not title:
        raise ValueError("slug hoac tieu de khong hop le")
    cm = set(v["categories"])
    if not cm or not cm <= CHUYEN_MUC_DUOC_DANG:
        raise ValueError("chuyen muc khong duoc phep: %s" % sorted(cm))
    if v.get("status", "draft") not in ("publish", "draft"):
        raise ValueError("status khong hop le")
    content, anh = v["content"], v.get("anh") or []
    thu_nd = content
    for a in anh:
        if "{{ANH:%s}}" % a["ten"] not in content:
            raise ValueError("anh %s khong duoc dung trong bai" % a["ten"])
        thu_nd = thu_nd.replace("{{ANH:%s}}" % a["ten"], "https://x/")
    kiem_noi_dung(thu_nd, slug, 1500)
    base, s = wp._cfg()[0] + "/index.php/wp-json/wp/v2", wp._sess()
    cu = _ok(s.get(base + "/posts", params={"slug": slug, "status": "publish,draft,pending,future", "context": "edit",
                                             "_fields": "id,status,link"}, timeout=60), "tim " + slug)
    if thu:
        return {"slug": slug, "kq": "thu: hop le, %s" % ("cap nhat bai %d" % cu[0]["id"] if cu else "tao bai moi")}
    mid = 0
    for a in anh:
        i, link = _tai_anh(s, base, a, title)
        content = content.replace("{{ANH:%s}}" % a["ten"], link)
        mid = mid or i
    body = {"title": title, "content": content, "categories": sorted(cm), "status": v.get("status", "draft")}
    if v.get("excerpt"):
        body["excerpt"] = v["excerpt"]
    if v.get("tags"):
        body["tags"] = v["tags"]
    if mid:
        body["featured_media"] = mid
    if cu:
        if cu[0]["status"] == "publish":
            body["status"] = "publish"
        p = _ok(s.post("%s/posts/%d" % (base, cu[0]["id"]), json=body, timeout=90), "cap nhat " + slug)
    else:
        body["slug"] = slug
        p = _ok(s.post(base + "/posts", json=body, timeout=90), "tao " + slug)
    return {"slug": slug, "id": p["id"], "status": p["status"], "link": p["link"], "kq": "cap nhat" if cu else "tao moi"}


def lam_ton_kho_rob(v, thu):
    ngay, lo, link = datetime.date.fromisoformat(v["ngay"]), v["lo"], v["link"]
    if isinstance(lo, bool) or not isinstance(lo, int) or not 500 <= lo <= 60000:
        raise ValueError("so lo khong hop le: %s" % lo)
    if not 0 <= (datetime.date.today() - ngay).days <= 10 or ngay.weekday() > 4:
        raise ValueError("ngay ton kho khong hop le: %s" % ngay)
    if not link.startswith("https://") or not v["nguon"].strip():
        raise ValueError("thieu nguon hoac link")
    obj = wp.load(1884)
    rob = obj.setdefault("rob", [])
    tat_ca = rob + (obj.get("ice_rob") or [])
    if any(x[0] == v["ngay"] for x in tat_ca):
        return {"ngay": v["ngay"], "kq": "da co so ngay nay, khong ghi"}
    cu = max((x[:2] for x in tat_ca), default=None)
    if cu and abs(lo - cu[1]) > 0.25 * cu[1]:
        raise ValueError("lech qua 25%% so voi %s (%s lo), can xem lai" % (cu[0], cu[1]))
    if not thu:
        rob.append([v["ngay"], lo, v["nguon"].strip(), link])
        rob.sort(key=lambda x: x[0])
        wp.save(1884, obj)
    return {"ngay": v["ngay"], "lo": lo, "kq": "thu: hop le" if thu else "da ghi"}


def lam_ton_kho_ara(v, thu):
    ngay, bao, link = datetime.date.fromisoformat(v["ngay"]), v["bao"], v["link"]
    if isinstance(bao, bool) or not isinstance(bao, int) or not 50000 <= bao <= 3000000:
        raise ValueError("so bao khong hop le: %s" % bao)
    if not 0 <= (datetime.date.today() - ngay).days <= 14 or ngay.weekday() > 4:
        raise ValueError("ngay ton kho khong hop le: %s" % ngay)
    if not link.startswith("https://") or not v["nguon"].strip():
        raise ValueError("thieu nguon hoac link")
    obj = wp.load(1884)
    ara = obj.setdefault("ara", [])
    if any(x[0] == v["ngay"] for x in ara):
        return {"ngay": v["ngay"], "kq": "da co so ngay nay, khong ghi"}
    # so sanh voi diem gan nhat truoc do; so tuan cua I and M Smith (im.ara) co khi ghi tre 1 phien
    cu = max((x[:2] for x in ara + ((obj.get("im") or {}).get("ara") or []) if x[0] < v["ngay"]), default=None)
    if cu:
        cach = (ngay - datetime.date.fromisoformat(cu[0])).days
        nguong = 0.25 if cach <= 4 else 0.5
        if abs(bao - cu[1]) > nguong * cu[1]:
            raise ValueError("lech qua %d%% so voi %s (%s bao), can xem lai" % (nguong * 100, cu[0], cu[1]))
    if not thu:
        ara.append([v["ngay"], bao, v["nguon"].strip(), link])
        ara.sort(key=lambda x: x[0])
        wp.save(1884, obj)
    return {"ngay": v["ngay"], "bao": bao, "kq": "thu: hop le" if thu else "da ghi"}


def lam_xk_ca_phe(v, thu):
    """Xuat khau ca phe Viet Nam theo thang (xuat_khau_cp.py tao goi tren may anh Long) -> khoa "xk" trang du lieu 1884."""
    x, t = v["xk"], v["xk"]["thang"]
    if len(t) < 24 or x["nguon"][:27] != "https://www.customs.gov.vn/":
        raise ValueError("goi xuat khau thieu du lieu")
    so = lambda th: int(th[:4]) * 12 + int(th[5:])  # noqa
    for i, r in enumerate(t):
        if so(r[0]) != so(t[0][0]) + i or r[3] not in ("CT", "DC", "SB"):
            raise ValueError("thang khong lien tuc hoac sai trang thai: %s" % r)
        if not (3000 <= r[1] <= 400000 and 1000 <= r[2] / r[1] <= 12000):
            raise ValueError("so bat thuong: %s" % r)
    if t[-1][0] >= datetime.date.today().isoformat()[:7]:
        raise ValueError("thang chua ket thuc: %s" % t[-1][0])
    ky = x.get("ky")
    if ky and not (so(ky["thang"]) == so(t[-1][0]) + 1 and 1000 <= ky["tan"] <= 300000 and 1000 <= ky["usd"] / ky["tan"] <= 12000):
        raise ValueError("ky 1 khong hop le: %s" % ky)
    obj = wp.load(1884)
    cu = (obj.get("xk") or {}).get("thang") or []
    if len(t) < len(cu):
        raise ValueError("it thang hon ban dang co (%d < %d)" % (len(t), len(cu)))
    moi = {r[0]: r for r in t}
    for r in cu:
        if r[0] not in moi or abs(moi[r[0]][1] - r[1]) > 0.15 * r[1]:
            raise ValueError("thang %s lech qua 15%% hoac bi mat so voi ban dang co" % r[0])
    if obj.get("xk") == x:
        return {"thang": t[-1][0], "kq": "khong doi"}
    if not thu:
        obj["xk"] = x
        wp.save(1884, obj)
    return {"thang": t[-1][0], "tan": t[-1][1], "ky": ky, "kq": "thu: hop le" if thu else "da ghi"}


def chay_goi(path):
    goi = json.load(open(path, encoding="utf-8"))
    ten = re.sub(r"[^a-z0-9-]", "-", goi.get("ten") or os.path.splitext(os.path.basename(path))[0])
    thu, kq, loi = bool(goi.get("thu")), [], 0
    for i, v in enumerate(goi["viec"]):
        nhan = v.get("slug") or v.get("id") or v.get("loai")
        try:
            r = {"bai": lam_bai, "trang": lam_trang, "ton_kho_rob": lam_ton_kho_rob,
                 "ton_kho_ara": lam_ton_kho_ara, "xk_ca_phe": lam_xk_ca_phe}[v["loai"]](v, thu)
        except Exception as e:  # mot viec loi khong chan cac viec khac
            loi += 1
            r = {"viec": nhan, "loi": "%s: %s" % (type(e).__name__, str(e)[:300])}
        kq.append(r)
        print(i + 1, json.dumps(r, ensure_ascii=False))
    os.makedirs(KQ, exist_ok=True)
    json.dump({"ten": ten, "thu": thu, "luc": datetime.datetime.utcnow().isoformat(timespec="seconds") + "Z", "loi": loi, "viec": kq},
              open(os.path.join(KQ, ten + ".json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    os.remove(path)
    return loi


def run():
    ds = sorted(glob.glob(os.path.join(CHO, "*.json")))
    if not ds:
        print("khong co goi cho dang")
        return 0
    if not wp.enabled():
        raise RuntimeError("Thieu WP_URL/WP_USER/WP_APP_PASSWORD")
    loi = 0
    for p in ds:
        print("==", p)
        try:
            loi += chay_goi(p)
        except Exception as e:  # goi hong (JSON sai) thi giu lai file va bao loi
            loi += 1
            print("goi loi:", type(e).__name__, str(e)[:300])
    return loi


if __name__ == "__main__":
    sys.exit(1 if run() else 0)

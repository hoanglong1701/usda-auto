"""Chi so kinh te My (CPI, CPI loi, PCE, NFP...) -> trang du lieu an slug du-lieu-chi-so-kinh-te.

Trang hien thi: /kim-loai-quy/chi-so-kinh-te/ (con cua trang 111).

Khoa:
  s    : {ma: {"t": "YYYY-MM" thang dau, "v": [gia tri hoac null]}}  chuoi thang da dieu chinh mua vu (FRED)
         thang khong co so (vd 10/2025 do chinh phu My dong cua) giu null, khong noi suy
  asof : ngay chay
  cuoi : {ma: "YYYY-MM"} thang co so moi nhat cua tung chuoi
"""
import os
import io
import csv
import datetime
import requests
import wp

SLUG = "du-lieu-chi-so-kinh-te"
TU = "1959-01"
FRED_API = "https://api.stlouisfed.org/fred/series/observations"
FRED_CSV = "https://fred.stlouisfed.org/graph/fredgraph.csv?id=%s"
CHUOI = [
    "CPIAUCSL",         # CPI toan bo
    "CPILFESL",         # CPI loi (tru thuc pham, nang luong)
    "CPIUFDSL",         # CPI thuc pham
    "CPIENGSL",         # CPI nang luong
    "CUSR0000SAH1",     # CPI nha o (shelter)
    "CUSR0000SASLE",    # CPI dich vu tru nang luong
    "CUSR0000SACL1E",   # CPI hang hoa tru thuc pham, nang luong
    "PCEPI",            # PCE
    "PCEPILFE",         # PCE loi
    "PAYEMS",           # viec lam phi nong nghiep (nghin nguoi)
    "UNRATE",           # ty le that nghiep
    "CES0500000003",    # thu nhap binh quan theo gio
]


def fred(sid):
    """[(YYYY-MM, float hoac None)]"""
    key = os.environ.get("FRED_API_KEY", "").strip()
    out = []
    if key:
        r = requests.get(FRED_API, params={"series_id": sid, "api_key": key, "file_type": "json",
                                           "observation_start": TU + "-01"},
                         headers={"User-Agent": "gdhh247-chiso/1.0"}, timeout=60)
        r.raise_for_status()
        for o in r.json()["observations"]:
            out.append((o["date"][:7], None if o["value"] in (".", "") else float(o["value"])))
    else:
        for lan in range(3):
            try:
                r = requests.get(FRED_CSV % sid, headers={"User-Agent": "curl/8.0"}, timeout=60)
                r.raise_for_status()
                break
            except requests.RequestException:
                if lan == 2:
                    raise
        for row in list(csv.reader(io.StringIO(r.text)))[1:]:
            if len(row) == 2 and row[0][:7] >= TU:
                out.append((row[0][:7], None if row[1] in (".", "") else float(row[1])))
    if not any(v is not None for _, v in out):
        raise RuntimeError("FRED %s rong" % sid)
    return out


def lien_tuc(chuoi):
    """{"t", "v"} theo thang lien tuc, thang thieu = None; bo cac thang None o cuoi."""
    m = dict(chuoi)
    co = sorted(k for k, v in m.items() if v is not None)
    y, mo = int(co[0][:4]), int(co[0][5:])
    v = []
    while "%04d-%02d" % (y, mo) <= co[-1]:
        x = m.get("%04d-%02d" % (y, mo))
        v.append(None if x is None else round(x, 3))
        mo += 1
        if mo > 12:
            y, mo = y + 1, 1
    return {"t": co[0], "v": v}, co[-1]


NC_URL = "https://www.clevelandfed.org/-/media/files/webcharts/inflationnowcasting/nowcast_%s.json?sc_lang=en"
NC_TEN = ["CPI Inflation", "Core CPI Inflation", "PCE Inflation", "Core PCE Inflation"]


def nowcast():
    """Du bao tuc thoi (nowcast) cua Fed Cleveland cho cac ky chua cong bo.
    {"asof", "m": [[thang, cpi, cpi loi, pce, pce loi] % so thang truoc], "y": [... % so cung ky],
     "q": [[quy, ...] % quy quy nam]}; o null = so thuc te da cong bo."""
    out = {}
    for k, f in (("m", "month"), ("y", "year"), ("q", "quarter")):
        r = requests.get(NC_URL % f, headers={"User-Agent": wp.UA}, timeout=120)
        r.raise_for_status()
        charts = r.json()
        rows = []
        for c in charts[-3:]:
            ds = {d.get("seriesname"): [x.get("value") for x in d.get("data", []) if x.get("value") not in ("", None)]
                  for d in c.get("dataset", [])}
            row, co = [c["chart"].get("subcaption", "")], False
            for ten in NC_TEN:
                if ds.get("Actual " + ten) or not ds.get(ten):
                    row.append(None)
                else:
                    row.append(round(float(ds[ten][-1]), 2))
                    co = True
            if co:
                rows.append(row)
            out["asof"] = c["chart"].get("_comment", "")[:10]
        out[k] = rows
    return out


KV_CLE = ["EXPINF%dYR" % n for n in range(1, 11)]   # Fed Cleveland: lam phat ky vong binh quan n nam toi
KV_TT = ["T5YIE", "T10YIE", "T5YIFR"]               # lam phat hoa von TIPS 5 nam, 10 nam, ky han 5 nam sau 5 nam


def cuoi_cung(sid):
    """(YYYY-MM-DD hoac YYYY-MM, gia tri) moi nhat khac null."""
    x = [(t, v) for t, v in fred_ngay(sid) if v is not None]
    return x[-1]


def fred_ngay(sid):
    """Nhu fred() nhung giu ngay day du, chi lay tu 2024 de nhe."""
    key = os.environ.get("FRED_API_KEY", "").strip()
    if key:
        r = requests.get(FRED_API, params={"series_id": sid, "api_key": key, "file_type": "json",
                                           "observation_start": "2024-01-01"},
                         headers={"User-Agent": "gdhh247-chiso/1.0"}, timeout=60)
        r.raise_for_status()
        return [(o["date"], None if o["value"] in (".", "") else float(o["value"])) for o in r.json()["observations"]]
    for lan in range(3):
        try:
            r = requests.get(FRED_CSV % sid + "&cosd=2024-01-01", headers={"User-Agent": "curl/8.0"}, timeout=60)
            r.raise_for_status()
            break
        except requests.RequestException:
            if lan == 2:
                raise
    return [(row[0], None if row[1] in (".", "") else float(row[1]))
            for row in list(csv.reader(io.StringIO(r.text)))[1:] if len(row) == 2]


def ky_vong():
    """{"cle": {"t": thang, "v": [k1..k10]}, "tt": {ma: [ngay, gia tri]}}"""
    cle = [cuoi_cung(s) for s in KV_CLE]
    return {"cle": {"t": cle[0][0][:7], "v": [round(v, 3) for _, v in cle]},
            "tt": {s: list(cuoi_cung(s)) for s in KV_TT}}


def dung():
    s, cuoi = {}, {}
    for sid in CHUOI:
        s[sid], cuoi[sid] = lien_tuc(fred(sid))
    obj = {"s": s, "cuoi": cuoi, "asof": datetime.date.today().isoformat()}
    try:
        obj["kv"] = ky_vong()
    except Exception as e:      # loi thi giu ky vong cu
        print("ky vong loi:", e)
        cu = doc_cu()
        if cu.get("kv"):
            obj["kv"] = cu["kv"]
    try:
        obj["nc"] = nowcast()
    except Exception as e:      # Fed Cleveland loi thi van ghi so FRED, trang giu nowcast cu
        print("nowcast loi:", e)
        cu = doc_cu()
        if cu.get("nc"):
            obj["nc"] = cu["nc"]
    return obj


def doc_cu():
    try:
        r = requests.get(wp._cfg()[0] + "/index.php/wp-json/wp/v2/pages", params={"slug": SLUG, "_fields": "content"},
                         headers={"User-Agent": wp.UA}, timeout=60)
        h = r.json()[0]["content"]["rendered"]
        import re
        import html
        import json
        m = re.search(r'<pre id="gd-data"[^>]*>(.*?)</pre>', h, re.S)
        return json.loads(html.unescape(m.group(1))) if m else {}
    except Exception:
        return {}


def tim_trang(sess):
    base = wp._cfg()[0] + "/index.php/wp-json/wp/v2/pages"
    r = sess.get(base, params={"slug": SLUG, "status": "publish,draft", "context": "edit", "_fields": "id"}, timeout=60)
    r.raise_for_status()
    if r.json():
        return r.json()[0]["id"]
    c = sess.post(base, json={"title": "Dữ liệu chỉ số kinh tế", "slug": SLUG, "status": "publish",
                              "content": '<!-- wp:html -->\n<pre id="gd-data" style="display:none">{}</pre>\n<!-- /wp:html -->'},
                  timeout=60)
    if c.status_code >= 400:
        raise RuntimeError("Tao trang du lieu chi so loi %d: %s" % (c.status_code, c.text[:200]))
    return c.json()["id"]


def run(dry=False):
    obj = dung()
    c = obj["cuoi"]
    msg = "CPI %s, PCE %s, NFP %s, %d chuoi" % (c["CPIAUCSL"], c["PCEPI"], c["PAYEMS"], len(obj["s"]))
    if dry:
        return "(thu) " + msg
    if not wp.enabled():
        raise RuntimeError("Thieu WP_URL/WP_USER/WP_APP_PASSWORD")
    pid = tim_trang(wp._sess())
    wp.save(pid, obj)
    return "da ghi trang %d: %s" % (pid, msg)


def run_dry():
    return run(dry=True)

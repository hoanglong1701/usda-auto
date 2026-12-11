"""Lai suat Fed (EFFR) va lich su cac ky hop FOMC -> trang du lieu an slug du-lieu-lai-suat-fed.

Khoa:
  m    : lai suat quy lien bang hieu dung binh quan thang (FRED FEDFUNDS), {"t": "YYYY-MM" dau tien, "v": [...]}
  t    : muc tieu lai suat cuoi thang (FRED DFEDTAR 1982-2008, DFEDTARU tu 12/2008), {"t", "v"}
  e    : EFFR ngay moi nhat [ngay, gia tri] (FRED EFFR)
  ev   : cac ky cong bo [ngay, loai, can duoi, can tren, thay doi bp]
         loai: "h" hop dinh ky, "b" hop bat thuong / hop truc tuyen co doi lai suat,
               "d" dieu chinh muc tieu 1982-1993 (Fed chua cong bo quyet dinh, ngay theo FRED)
  asof : ngay chay

Lich hop: 1994-2020 o data/fomc_hop_1994_2020.json (lay tu federalreserve.gov/monetarypolicy/fomchistoricalYYYY.htm);
tu 2021 doc truc tiep federalreserve.gov/monetarypolicy/fomccalendars.htm moi lan chay, nen ky hop moi tu them vao.
Chu tich Fed, Tong thong, dang cam quyen gan o phia trang hien thi (theo ngay).
"""
import os
import io
import re
import csv
import json
import datetime
import requests
import wp

SLUG = "du-lieu-lai-suat-fed"
UA = {"User-Agent": wp.UA}
FRED_API = "https://api.stlouisfed.org/fred/series/observations"
FRED_CSV = "https://fred.stlouisfed.org/graph/fredgraph.csv?id=%s"
CAL = "https://www.federalreserve.gov/monetarypolicy/fomccalendars.htm"
HOP_CU = os.path.join("data", "fomc_hop_1994_2020.json")
# ky hop khong ra quyet dinh lai suat (chi thao luan chien luoc)
KHONG_QD = {"2027-10-27"}
THANG = {m: i + 1 for i, m in enumerate(["January", "February", "March", "April", "May", "June", "July",
                                         "August", "September", "October", "November", "December"])}
TAT = {"Jan": 1, "Feb": 2, "Mar": 3, "Apr": 4, "May": 5, "Jun": 6, "Jul": 7, "Aug": 8, "Sep": 9, "Oct": 10,
       "Nov": 11, "Dec": 12}


def D(s):
    return datetime.date.fromisoformat(s)


def fred(sid):
    """[(date, float)] bo o trong."""
    key = os.environ.get("FRED_API_KEY", "").strip()
    out = []
    if key:
        r = requests.get(FRED_API, params={"series_id": sid, "api_key": key, "file_type": "json"},
                         headers={"User-Agent": "gdhh247-laisuat/1.0"}, timeout=60)
        r.raise_for_status()
        for o in r.json()["observations"]:
            if o["value"] not in (".", ""):
                out.append((D(o["date"]), float(o["value"])))
    else:
        # fredgraph (khong can khoa) hay treo: thu lai 3 lan
        for lan in range(3):
            try:
                r = requests.get(FRED_CSV % sid, headers={"User-Agent": "curl/8.0"}, timeout=60)
                r.raise_for_status()
                break
            except requests.RequestException:
                if lan == 2:
                    raise
        for row in list(csv.reader(io.StringIO(r.text)))[1:]:
            if len(row) == 2 and row[1] not in (".", ""):
                out.append((D(row[0]), float(row[1])))
    if not out:
        raise RuntimeError("FRED %s rong" % sid)
    return out


def thang_cuoi(chuoi):
    """gia tri cuoi moi thang -> {"t": "YYYY-MM", "v": [...]} lien tuc."""
    m = {}
    for d, v in chuoi:
        m[d.strftime("%Y-%m")] = v
    ks = sorted(m)
    y, mo = int(ks[0][:4]), int(ks[0][5:])
    v, cur = [], None
    while "%04d-%02d" % (y, mo) <= ks[-1]:
        k = "%04d-%02d" % (y, mo)
        cur = m.get(k, cur)
        v.append(cur)
        mo += 1
        if mo > 12:
            y, mo = y + 1, 1
    return {"t": ks[0], "v": v}


def hop_tu_2021():
    """[(ngay ket thuc hop, bat thuong)] tu trang lich FOMC."""
    t = requests.get(CAL, headers=UA, timeout=60).text
    out = []
    phan = re.split(r'<h4><a id="\d+">(\d{4}) FOMC Meetings</a></h4>', t)
    for i in range(1, len(phan), 2):
        nam = int(phan[i])
        for mm, dd in re.findall(r'fomc-meeting__month[^>]*><strong>([^<]+)</strong></div>\s*'
                                 r'<div class="fomc-meeting__date[^>]*>([^<]+)</div>', phan[i + 1]):
            mm, dd = mm.strip(), dd.strip()
            if "cancel" in dd.lower():
                continue
            ngay = [int(x) for x in re.findall(r"\d+", dd)]
            if not ngay:
                continue
            thang = mm.split("/")[-1].strip()
            m = THANG.get(thang) or TAT.get(thang[:3])
            if not m:
                continue
            dl = dd.lower()
            out.append((datetime.date(nam, m, ngay[-1]), "unscheduled" in dl or "notation" in dl))
    return out


def phan_so(s):
    """'3-3/4' -> 3.75, '4' -> 4.0, '1/4' -> 0.25"""
    s = s.strip()
    m = re.match(r"^(\d+)-(\d)/(\d)$", s)
    if m:
        return int(m.group(1)) + int(m.group(2)) / int(m.group(3))
    m = re.match(r"^(\d)/(\d)$", s)
    if m:
        return int(m.group(1)) / int(m.group(2))
    return float(s)


def tu_thong_cao(d):
    """(can duoi, can tren) doc tu thong cao FOMC ngay d, khi FRED chua cap nhat."""
    r = requests.get("https://www.federalreserve.gov/newsevents/pressreleases/monetary%sa.htm" % d.strftime("%Y%m%d"),
                     headers=UA, timeout=60)
    if r.status_code != 200:
        return None
    r.encoding = "utf-8"
    t = re.sub(r"<[^>]+>|\s+", " ", r.text)
    # "maintain the target range ... at 3-3/4 to 4 percent" / "raise the target range ... by 1/4 percentage point to 4 to 4-1/4 percent"
    m = re.search(r"target range for the federal funds rate[^.]*?\b(?:at|to) ([\d\-/]+) to ([\d\-/]+)\W{0,3}percent", t)
    if not m:
        return None
    return phan_so(m.group(1)), phan_so(m.group(2))


def tren_hoac_truoc(chuoi, d):
    v = None
    for x, y in chuoi:
        if x > d:
            break
        v = y
    return v


def dung():
    ff = fred("FEDFUNDS")
    tar = fred("DFEDTAR")
    up = fred("DFEDTARU")
    lo = fred("DFEDTARL")
    effr = fred("EFFR")
    # muc tieu thong nhat: can tren (truoc 16/12/2008 la muc tieu don)
    cut = up[0][0]
    tren = [x for x in tar if x[0] < cut] + up
    duoi = [(d, None) for d, _ in tar if d < cut] + lo
    hom_nay = datetime.date.today()
    cuoi_du_lieu = tren[-1][0]

    hop = [(D(d), b == 1) for d, b in json.load(open(HOP_CU, encoding="utf-8"))]
    hop += [h for h in hop_tu_2021() if h[0].year >= 2021]
    hop = sorted(set(hop))
    ev = []
    for d, bat in hop:
        if d.isoformat() in KHONG_QD or d > hom_nay:
            continue
        a = tren_hoac_truoc(tren, d - datetime.timedelta(days=1))
        if d + datetime.timedelta(days=1) > cuoi_du_lieu:
            # FRED chua ghi muc moi (co hieu luc ngay hom sau): doc thong cao cua Fed
            if bat:
                continue
            tc = tu_thong_cao(d)
            if not tc or a is None:
                continue
            ev.append([d.isoformat(), "h", tc[0], tc[1], int(round((tc[1] - a) * 100))])
            continue
        b = tren_hoac_truoc(tren, d + datetime.timedelta(days=2))
        if a is None or b is None:
            continue
        bp = int(round((b - a) * 100))
        if bat and bp == 0:
            continue    # hop truc tuyen / bo phieu khong doi lai suat: bo qua
        ev.append([d.isoformat(), "b" if bat else "h", tren_hoac_truoc(duoi, d + datetime.timedelta(days=2)), b, bp])
    # thay doi muc tieu khong khop ky hop nao (truoc 1994: Fed chua cong bo)
    co = [D(e[0]) for e in ev]
    for i in range(1, len(tren)):
        d, v = tren[i]
        if v == tren[i - 1][1]:
            continue
        if any(0 <= (d - c).days <= 2 for c in co):
            continue
        bp = int(round((v - tren[i - 1][1]) * 100))
        ev.append([d.isoformat(), "d" if d.year < 1994 else "b", tren_hoac_truoc(duoi, d), v, bp])
    ev.sort()
    t = thang_cuoi(tren)
    if ev and ev[-1][0][:7] >= tren[-1][0].strftime("%Y-%m") and ev[-1][3] != t["v"][-1]:
        # quyet dinh moi lay tu thong cao, FRED chua co: noi vao thang hien tai
        if ev[-1][0][:7] > tren[-1][0].strftime("%Y-%m"):
            t["v"].append(ev[-1][3])
        else:
            t["v"][-1] = ev[-1][3]
    return {"m": thang_cuoi(ff), "t": t, "e": [effr[-1][0].isoformat(), effr[-1][1]],
            "ev": ev, "asof": hom_nay.isoformat()}


def tim_trang(s):
    base = wp._cfg()[0] + "/index.php/wp-json/wp/v2/pages"
    r = s.get(base, params={"slug": SLUG, "status": "publish,draft", "context": "edit", "_fields": "id"}, timeout=60)
    r.raise_for_status()
    if r.json():
        return r.json()[0]["id"]
    c = s.post(base, json={"title": "Dữ liệu lãi suất Fed", "slug": SLUG, "status": "publish",
                           "content": '<!-- wp:html -->\n<pre id="gd-data" style="display:none">{}</pre>\n<!-- /wp:html -->'},
               timeout=60)
    if c.status_code >= 400:
        raise RuntimeError("Tao trang du lieu lai suat loi %d: %s" % (c.status_code, c.text[:200]))
    return c.json()["id"]


def run(dry=False):
    obj = dung()
    cuoi = obj["ev"][-1]
    msg = "%d ky, cuoi %s %s%+d bp, muc tieu %s; EFFR %s %s" % (len(obj["ev"]), cuoi[0], cuoi[1], cuoi[4], cuoi[3],
                                                             obj["e"][0], obj["e"][1])
    if dry:
        return "(thu) " + msg
    if not wp.enabled():
        raise RuntimeError("Thieu WP_URL/WP_USER/WP_APP_PASSWORD")
    pid = tim_trang(wp._sess())
    wp.save(pid, obj)
    return "da ghi trang %d: %s" % (pid, msg)


def run_dry():
    return run(dry=True)

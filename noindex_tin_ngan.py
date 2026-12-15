"""Dat noindex (Rank Math) cho tin ngan da qua 7 ngay, de Google danh gia chat luong ca trang tot hon.

Quy tac (anh Long dong y 15/12/2026):
  - bai (post) co phan chu < NGUONG ky tu, dang tu 7 ngay tro len (xet cua so 7..CUA_SO ngay de chay lai an toan)
  - bo qua chuyen muc khuyen nghi (9) va ban tin (16), va cac bai trong GIU (da co luot nhap tu Google)
  - noindex, follow: bai van hien cho nguoi doc, link van duoc theo; Rank Math tu bo khoi sitemap
Muon bo: dat rank_math_robots ["index","follow"] cho bai do (hoac sua trong trinh soan bai).
"""
import re
import html
import datetime
import wp

NGUONG = 1200
CUA_SO = 10  # job chay T2-T6 nen can phu khoang trong cuoi tuan (3 ngay)
CM_BO_QUA = {9, 16}
GIU = {761, 860, 873, 1100, 1132, 1230, 1677, 1685, 1756, 1939, 2025, 2183, 2200, 2304, 2463, 2853,
       2955, 3283, 5222, 5719, 5805}


def do_dai(h):
    t = re.sub(r"<(script|style)[^>]*>.*?</\1>", " ", h, flags=re.S | re.I)
    t = html.unescape(re.sub(r"<[^>]+>", " ", t))
    return len(re.sub(r"\s+", " ", t).strip())


def run(dry=False):
    if not wp.enabled():
        raise RuntimeError("Thieu WP_URL/WP_USER/WP_APP_PASSWORD")
    s = wp._sess()
    base = wp._cfg()[0] + "/index.php/wp-json"
    now = datetime.datetime.utcnow()
    tu = (now - datetime.timedelta(days=CUA_SO)).strftime("%Y-%m-%dT%H:%M:%S")
    den = (now - datetime.timedelta(days=7)).strftime("%Y-%m-%dT%H:%M:%S")
    bai, trang = [], 1
    while True:
        r = s.get(base + "/wp/v2/posts", params={"after": tu, "before": den, "per_page": 100, "page": trang,
                                                  "_fields": "id,categories,content"}, timeout=90)
        if r.status_code == 400:
            break
        r.raise_for_status()
        j = r.json()
        bai += j
        if len(j) < 100:
            break
        trang += 1
    dat = []
    for p in bai:
        if p["id"] in GIU or CM_BO_QUA.intersection(p.get("categories", [])):
            continue
        if do_dai(p["content"]["rendered"]) < NGUONG:
            dat.append(p["id"])
    if dry:
        return "(thu) %d bai trong cua so, %d se noindex" % (len(bai), len(dat))
    loi = 0
    for pid in dat:
        r = s.post(base + "/rankmath/v1/updateMeta", json={"objectType": "post", "objectID": pid,
                                                            "meta": {"rank_math_robots": ["noindex", "follow"]}},
                   timeout=60)
        if r.status_code >= 400:
            loi += 1
    msg = "%d bai trong cua so %s..%s, noindex %d, loi %d" % (len(bai), tu[:10], den[:10], len(dat) - loi, loi)
    if loi:
        raise RuntimeError(msg)
    return msg


def run_dry():
    return run(dry=True)

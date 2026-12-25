"""Xuat khau ca phe Viet Nam theo thang (luong tan, tri gia USD) tu bang thong ke cua Cuc Hai quan.

Danh sach bao cao: trang "So lieu dinh ky" cua customs.gov.vn (chi lat trang, khong dung o tra cuu).
  - "Xuat khau hang hoa thang MM/YYYY"  -> bieu 2X: luong va tri gia trong thang, cong don tu dau nam
  - "Xuat khau hang hoa tu ngay 01/.. den het ngay 15/.." -> bieu 1X: ky 1 cua thang dang chay
CHAY TREN MAY ANH LONG (Hai quan khong nhan ket noi tu may GitHub o nuoc ngoai):
  python xuat_khau_cp.py <thu muc ghi goi>   roi dua goi len data/cho_dang/ (dang_bai.py, viec "xk_ca_phe").
Moi thang lay ban moi nhat: chinh thuc > dieu chinh > so bo. Goi ghi khoa "xk" cua trang du lieu 1884:
  {"thang": [["yyyy-mm", tan, usd, "CT|DC|SB"]...], "ky": {"thang", "tan", "usd"} hoac null,
   "cd": {"yyyy-mm": [tan, usd]}, "file": {"yyyy-mm": url}, "cap": "yyyy-mm-dd"}
"""
import datetime
import io
import json
import os
import re
import sys
import time

import requests
from pypdf import PdfReader

import wp

NHO = os.path.join(os.path.dirname(os.path.abspath(__file__)), "xk_ca_phe_nho.json")
DAU = "2023-09"
API = "https://www.customs.gov.vn/bridge?url=/customs/api/GetTKHQInfo"
NGUON = "https://www.customs.gov.vn/index.jsp?pageId=4901&group=undefined&category=S%E1%BB%91%20li%E1%BB%87u%20%C4%91%E1%BB%8Bnh%20k%E1%BB%B3"
SO = r"(\d{1,3}(?:\.\d{3})+)"
M2X = re.compile(r"Cà phê\s+Tấn\s+" + r"\s+".join([SO] * 4))
M1X = re.compile(SO + r"\s+" + SO + r"\s+" + SO + r"\s*Tấn\s*\d+\s*Cà phê\s+" + SO)
T_THANG = re.compile(r"^\s*Xuất khẩu hàng hóa tháng\s*(\d{1,2})/(\d{4})\s*$", re.I)
T_KY1 = re.compile(r"^\s*Xuất khẩu hàng hóa từ ngày 0?1/(\d{1,2})/(\d{4}) đến hết ngày 15/", re.I)


def _n(s):
    return int(s.replace(".", ""))


def _goi(method, url, **k):
    loi = None
    for i in range(3):
        try:
            r = requests.request(method, url, timeout=45, **k)
            if r.status_code == 200:
                return r
            loi = "HTTP %d" % r.status_code
        except requests.RequestException as e:
            loi = type(e).__name__
        time.sleep(4 * (i + 1))
    raise RuntimeError("Hai quan khong tra loi (%s): %s" % (loi, url[:90]))


def danh_sach(toi):
    """{thang: (loai, url)}, {thang: url ky 1}. Buoc 10 dong tren trang 20 dong vi thu tu cac bao cao cung ngay khong co dinh."""
    thang, ky = {}, {}
    for skip in range(0, toi, 10):
        r = _goi("POST", API, headers={"User-Agent": wp.UA, "X-Requested-With": "XMLHttpRequest", "Referer": NGUON,
                                        "Content-Type": "application/x-www-form-urlencoded; charset=UTF-8"},
                 data=('{"skip":"%d","take":20,"ky":"","textSearch":"","the_loai":"0","thoigianCongBo":"",'
                       '"typeName":"GetListSoLieu","language":"TIENG_VIET"}' % skip).encode())
        ds = r.json().get("arr") or []
        if not ds:
            break
        for x in ds:
            td = x.get("TIEU_DE") or ""
            f = [(l, x.get(k)) for l, k in (("CT", "FILE_CHINH_THUC"), ("DC", "FILE_DIEU_CHINH"), ("SB", "FILE_SO_BO"))]
            f = [(l, u) for l, u in f if u and u.startswith("https://files.customs.gov.vn/")]
            if not f:
                continue
            m, k = T_THANG.match(td), T_KY1.match(td)
            if m:
                thang["%s-%02d" % (m.group(2), int(m.group(1)))] = f[0]
            elif k:
                ky["%s-%02d" % (k.group(2), int(k.group(1)))] = f[0][1]
        time.sleep(0.4)
    return thang, ky


def doc(url, th, ky1=False):
    """(luong, tri gia, luong cong don, tri gia cong don) dong Ca phe; kiem tra dung thang ghi trong bieu."""
    t = "\n".join(p.extract_text() or "" for p in PdfReader(io.BytesIO(_goi("GET", url, headers={"User-Agent": wp.UA}).content)).pages)
    y, m = th.split("-")
    if not re.search(r"tháng\s+0?%d\s+năm\s+%s" % (int(m), y), t, re.I):
        raise RuntimeError("Bieu khong phai thang %s: %s" % (th, url))
    if ky1:
        g = M1X.search(t)
        q = g and (_n(g.group(4)), _n(g.group(3)), _n(g.group(2)), _n(g.group(1)))
    else:
        g = M2X.search(t)
        q = g and tuple(_n(x) for x in g.groups())
    if not q:
        raise RuntimeError("Khong thay dong Ca phe %s: %s" % (th, url))
    if not (3000 <= q[0] <= 400000 and 1000 <= q[1] / q[0] <= 12000 and q[0] <= q[2] and q[1] <= q[3]):
        raise RuntimeError("So ca phe bat thuong %s: %s" % (th, q))
    return q


def cac_thang(a, b):
    y, m = map(int, a.split("-"))
    while "%d-%02d" % (y, m) <= b:
        yield "%d-%02d" % (y, m)
        y, m = (y, m + 1) if m < 12 else (y + 1, 1)


def cap_nhat(cu):
    so = {x[0]: list(x[1:]) for x in cu.get("thang") or []}
    cd, file = dict(cu.get("cd") or {}), dict(cu.get("file") or {})
    so = {k: v for k, v in so.items() if k in file}  # thang suy ra thi tinh lai, phong khi thang ben canh duoc dieu chinh
    ds, dsky = danh_sach(240 if so else 480)
    if not ds:
        raise RuntimeError("Danh sach bao cao Hai quan khong con dung dinh dang")
    loi = []
    for th in sorted(ds):
        if th < DAU or file.get(th) == ds[th][1]:
            continue
        try:
            q = doc(ds[th][1], th)
        except Exception as e:  # noqa  1 bieu loi thi giu so cu, bao loi o cuoi
            loi.append(str(e)[:160])
            continue
        so[th], cd[th], file[th] = [q[0], q[1], ds[th][0]], [q[2], q[3]], ds[th][1]
    # thang khong co bieu rieng: suy tu cong don cua thang ke tiep tru cong don thang truoc
    for th in cac_thang(DAU, max(so)):
        if th in so:
            continue
        y, m = map(int, th.split("-"))
        truoc, sau = "%d-%02d" % (y, m - 1), "%d-%02d" % (y, m + 1)
        if m < 12 and sau in cd and (m == 1 or truoc in cd):
            p = cd[truoc] if m > 1 else [0, 0]
            so[th] = [cd[sau][0] - so[sau][0] - p[0], cd[sau][1] - so[sau][1] - p[1], so[sau][2]]
            cd[th] = [cd[sau][0] - so[sau][0], cd[sau][1] - so[sau][1]]
        else:
            loi.append("thieu thang " + th)
    cuoi, ky = max(so), None
    kmoi = max(dsky) if dsky else ""
    if kmoi > cuoi:
        try:
            q = doc(dsky[kmoi], kmoi, True)
            ky = {"thang": kmoi, "tan": q[0], "usd": q[1]}
        except Exception as e:  # noqa
            loi.append(str(e)[:160])
    if len(so) < 24:
        raise RuntimeError("Chi doc duoc %d thang; %s" % (len(so), loi))
    return {"thang": [[t] + list(so[t]) for t in sorted(so)], "ky": ky, "cd": cd, "file": file, "nguon": NGUON}, loi


def main(thu_muc):
    """Doc Hai quan, neu co so moi thi viet goi JSON vao thu_muc va luu ban nho. In "KHONG DOI" hoac "GOI: <duong dan>"."""
    cu = json.load(open(NHO, encoding="utf-8")) if os.path.exists(NHO) else {}
    moi, loi = cap_nhat(cu)
    print("%d thang, moi nhat: %s; ky 1: %s" % (len(moi["thang"]), moi["thang"][-1], moi["ky"]))
    for x in loi:
        print("LOI:", x)
    if {k: v for k, v in cu.items() if k != "cap"} == moi:
        print("KHONG DOI")
        return 1 if loi else 0
    ngay = datetime.date.today().isoformat()
    moi["cap"] = ngay
    goi = os.path.join(thu_muc, "xuat-khau-ca-phe-%s.json" % ngay)
    ten = os.path.splitext(os.path.basename(goi))[0]
    json.dump({"ten": ten, "thu": False, "viec": [{"loai": "xk_ca_phe", "xk": moi}]}, open(goi, "w", encoding="utf-8"), ensure_ascii=False)
    json.dump(moi, open(NHO, "w", encoding="utf-8"), ensure_ascii=False)
    print("GOI:", goi)
    return 1 if loi else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))

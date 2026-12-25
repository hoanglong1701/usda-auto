"""Gia ca phe noi dia theo vung + Robusta London, Arabica New York, ghi vao trang du lieu an
"du-lieu-gia-ca-phe" de trang "Gia ca phe" hien thi.

Nguon chinh: trang cong cu gia ca phe cua Bao Ha Tinh (co gia trong ngay, lich su 30 ngay, bang ky han).
Du phong: ban tin "Gia ca phe hom nay" cua Bao Van Hoa (baovanhoa.vn): tim bai moi nhat qua RSS trang chu,
doc bang gia theo vung (co dong Dak Lak) va bang gia the gioi (co dong Robusta/Arabica).
Khoa "sg" (tu 25/12/2026): [ngay, gia trung binh trong nuoc, gia dong cua Robusta London gan nhat, ty gia, ky han]
moi ngay (tru Chu Nhat) de ve bieu do chenh lech voi gia the gioi.
Tu 25/12/2026: gia 4 vung lay Bao Lam Dong, roi Vietnambiz, vi trang Bao Ha Tinh tung dung so (22-25/12/2026) ma van
ghi ngay moi. Bang ky han van lay Bao Ha Tinh. Lich su 30 ngay cua Bao Lam Dong dung de sua lai cac ngay truoc.
Khoa "ar" (tu 25/12/2026): [phien, Arabica New York cent/lb, Robusta London USD/tan, ky han Arabica, ky han Robusta]
moi phien ca hai san cung mo, de ve chenh lech Arabica - Robusta. Arabica lay tung ky han tren Yahoo, doi chieu bang
ky han Bao Ha Tinh; Robusta lay tu khoa "sg".
Giu lich su gia trung binh 4 vung 400 ngay. Khong co so moi hon thi giu nguyen du lieu cu.
"""
import re
import html
import datetime
from html.parser import HTMLParser
import requests
import wp
import gia_vn

SLUG = "du-lieu-gia-ca-phe"
RSS = "https://baovanhoa.vn/rss/home.rss"
BHT = "https://baohatinh.vn/cong-cu/gia-ca-phe-hom-nay"
BLD = "https://baolamdong.vn/gia-ca-phe/"
VNB = "https://vietnambiz.vn"
UA = {"User-Agent": wp.UA}
TEN = [("dl", "Đắk Lắk"), ("ld", "Lâm Đồng"), ("gl", "Gia Lai"), ("dn", "Đắk Nông")]
PHIEN = 2  # tang khi doi cach doc bai de doc lai bai hien tai
LINK = re.compile(r"https://baovanhoa\.vn/[\w/-]*gia-ca-phe-hom-nay-(\d{2,8})[\w-]*\.html")


def ngay_tu_so(g):
    """'28102026' -> 28/10/2026, '2872026' -> 28/7/2026, '2910' -> 29/10 nam nay (tu 29/10/2026 bao bo nam khoi
    dia chi). Thu moi cach tach ngay, thang; lay ngay hop le gan nhat, khong qua ngay mai."""
    hom_nay = datetime.date.today()
    if len(g) >= 5:
        cap = [(int(g[-4:]), g[:-4])]
    else:
        cap = [(hom_nay.year, g), (hom_nay.year - 1, g)]
    hop_le = []
    for nam, dm in cap:
        for i in (1, 2):
            d, m = dm[:i], dm[i:]
            if 1 <= len(m) <= 2:
                try:
                    hop_le.append(datetime.date(nam, int(m), int(d)))
                except ValueError:
                    pass
    hop_le = [x for x in hop_le if x <= hom_nay + datetime.timedelta(days=1)]
    return max(hop_le) if hop_le else None


class Bang(HTMLParser):
    """Lay moi bang trong trang thanh danh sach dong, moi dong la danh sach chu cua tung o."""

    def __init__(self):
        super().__init__()
        self.bang, self.dong, self.o = [], None, None

    def handle_starttag(self, tag, attrs):
        if tag == "table":
            self.bang.append([])
        elif tag == "tr" and self.bang:
            self.dong = []
        elif tag in ("td", "th") and self.dong is not None:
            self.o = []

    def handle_endtag(self, tag):
        if tag in ("td", "th") and self.o is not None:
            self.dong.append(" ".join("".join(self.o).split()))
            self.o = None
        elif tag == "tr" and self.dong is not None:
            if self.dong:
                self.bang[-1].append(self.dong)
            self.dong = None

    def handle_data(self, data):
        if self.o is not None:
            self.o.append(data)


def so(t):
    """'88.800' -> 88800; '−700' -> -700; khong doc duoc -> None."""
    t = t.replace("−", "-").replace("–", "-").replace(".", "").replace(" ", "")
    m = re.match(r"^([+-]?\d+)", t)
    return int(m.group(1)) if m else None


def bai_moi_nhat():
    r = requests.get(RSS, headers=UA, timeout=60)
    r.raise_for_status()
    ds = {}
    for m in LINK.finditer(r.text):
        d = ngay_tu_so(m.group(1))
        if d:
            ds[m.group(0)] = d
    if not ds:
        return None, None
    url = max(ds, key=lambda u: ds[u])
    return url, ds[url]


def doc_bai(url):
    r = requests.get(url, headers=UA, timeout=60)
    r.raise_for_status()
    p = Bang()
    p.feed(r.text)
    vung, tg, ngay_gia = [], [], ""
    for b in p.bang:
        chu = " ".join(" ".join(d) for d in b)
        if "Đắk Lắk" in chu and not vung:
            m = re.search(r"Giá ngày (\d{1,2}[./]\d{1,2})", " ".join(b[0]))
            ngay_gia = m.group(1).replace(".", "/") if m else ""
            # tu 29/10/2026 bang co them cot gia hom truoc: tim cot "Thay doi" theo dong tieu de
            ci = next((i for i, x in enumerate(b[0]) if "Thay đổi" in x), 2)
            for d in b[1:]:
                if len(d) >= 2 and so(d[1]):
                    vung.append([d[0], so(d[1]), so(d[ci]) if len(d) > ci else None])
        elif ("Robusta" in chu or "Arabica" in chu) and not tg:
            for d in b[1:]:
                if len(d) >= 3 and ("Robusta" in d[0] or "Arabica" in d[0]):
                    tg.append(d[:4])
    return vung, tg, ngay_gia


def vn(x, nd=0):
    return ("{:,.%df}" % nd).format(x).replace(",", "#").replace(".", ",").replace("#", ".")


def doi(t):
    """'▼ 1.000' -> -1000, '▲ 200' -> 200, '—' -> 0."""
    m = re.search(r"\d[\d.]*", t)
    v = int(m.group(0).replace(".", "")) if m else 0
    return -v if "▼" in t else v


def hop_dong(b, ten, dv, nd):
    """Bang ky han -> 2 ky han gan nhat chua dao han: [san, 'Thang 11.2026', gia, thay doi] nhu bang Bao Van Hoa."""
    t = datetime.date.today()
    out = []
    for d in b[1:]:
        m = re.match(r"(\d{2})/(\d{2})$", d[1]) if len(d) >= 5 else None
        if not m or (2000 + int(m.group(2)), int(m.group(1))) < (t.year, t.month):
            continue
        gia = float(d[2].replace(",", ""))
        tang = float(re.sub(r"[^\d.]", "", d[3]) or 0)
        pt = float(re.sub(r"[^\d.]", "", d[4]) or 0)
        dau = "−" if "▼" in d[3] else ("+" if tang else "")
        out.append([ten, "Tháng %s.20%s" % (m.group(1), m.group(2)), "%s %s" % (vn(gia, nd), dv),
                    "%s%s %s; %s%s%%" % (dau, vn(tang, nd), dv.split("/")[0], dau, vn(pt, 2))])
        if len(out) == 2:
            break
    return out


def ky_han_chinh(b, truoc=""):
    """Bang ky han Robusta -> [gia, 'mm/yy'] cua ky han co khoi luong lon nhat, khong lui ve ky han truoc `truoc`."""
    khoa = lambda k: (int(k[3:]), int(k[:2]))  # noqa: E731
    ds = []
    for d in b[1:]:
        if len(d) >= 8 and re.match(r"\d{2}/\d{2}$", d[1]) and (not truoc or khoa(d[1]) >= khoa(truoc)):
            ds.append((so(d[7]) or 0, float(d[2].replace(",", "")), d[1]))
    if not ds or max(ds)[0] <= 0:
        return None
    return [round(max(ds)[1]), max(ds)[2]]


def ghep_sg(obj, vung, ngay, b_rm):
    """Them/cap nhat dong so sanh cua ngay `ngay`. Gia trong nuoc sang nay theo phien London dem qua, nen gia London chi
    lay khi san dang dong: 1h den 15h gio Viet Nam cua chinh ngay do. Sau 15h chi sua gia trong nuoc."""
    now = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=7)))
    sg = [list(x) for x in obj.get("sg", [])]
    if ngay != now.date().isoformat() or now.weekday() == 6:
        return sg
    tb = round(sum(v[1] for v in vung) / len(vung))
    cu = next((x for x in sg if x[0] == ngay), None)
    if cu:
        cu[1] = tb
    if not 1 <= now.hour < 15:
        return sg
    kh = ky_han_chinh(b_rm, sg[-1][4] if sg else "")
    if not kh or not 500 <= kh[0] <= 20000:
        return sg
    try:
        r = gia_vn.vcb()
        tg = round((r["buy"] + r["sell"]) / 2)
    except Exception as e:  # noqa  VCB gioi han 1 lan / 5 phut: lay ty gia job gia_vn vua ghi o trang 178
        print("VCB loi:", str(e)[:100])
        try:
            tg = int(wp.load(gia_vn.PAGE)["r"])
        except Exception:  # noqa
            tg = sg[-1][3] if sg else 0
    if not 20000 < tg < 40000 or abs(tb / (kh[0] * tg / 1000) - 1) > 0.4:
        print("Chenh lech bat thuong, bo qua:", tb, kh, tg)
        return sg
    sg = [x for x in sg if x[0] != ngay] + [[ngay, tb, kh[0], tg, kh[1]]]
    return sorted(sg)[-400:]


def phien_truoc(ngay):
    """Ngay trong tuan lien truoc `ngay`: phien ma dong "sg" cua ngay do dang dung."""
    d = datetime.date.fromisoformat(ngay) - datetime.timedelta(days=1)
    while d.weekday() > 4:
        d -= datetime.timedelta(days=1)
    return d.isoformat()


def kh_arabica(kh):
    """Ky han Robusta 'mm/yy' -> cac ky han Arabica gan nhat (Arabica khong co thang 11 va thang 1)."""
    m, y = int(kh[:2]), int(kh[3:])
    if m == 11:
        return ["12/%02d" % y]
    if m == 1:
        return ["12/%02d" % (y - 1), "03/%02d" % y]
    return [kh]


def gia_kc(kh):
    """Yahoo, dung ky han 'mm/yy' -> {ngay phien: (gia dong cua, khoi luong)} trong 1 thang."""
    ma = "KC%s%s.NYB" % ({3: "H", 5: "K", 7: "N", 9: "U", 12: "Z"}[int(kh[:2])], kh[3:])
    r = requests.get("https://query1.finance.yahoo.com/v8/finance/chart/" + ma, params={"range": "1mo", "interval": "1d"},
                     headers={"User-Agent": "Mozilla/5.0"}, timeout=30)
    r.raise_for_status()
    j = r.json()["chart"]["result"][0]
    q = j["indicators"]["quote"][0]
    return {datetime.datetime.fromtimestamp(a, datetime.timezone.utc).date().isoformat(): (round(c, 2), v or 0)
            for a, c, v in zip(j["timestamp"], q["close"], q["volume"]) if c}


def ghep_ar(obj, sg, b_kc, now=None, lay=gia_kc):
    """Bo sung cac phien trong 10 ngay gan nhat vao khoa "ar". Nguon loi thi giu nguyen, hom sau tu bu."""
    cu = [list(x) for x in obj.get("ar", [])]
    if not cu:
        return cu
    try:
        now = now or datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=7)))
        hom_nay, tu = now.date().isoformat(), (now.date() - datetime.timedelta(days=10)).isoformat()
        gop = {x[0]: x for x in cu}
        khoa = lambda k: (int(k[3:]), int(k[:2]))  # noqa: E731
        kho, truoc, xong = {}, None, set()
        for g in sg:
            p = phien_truoc(g[0])
            if p in xong:
                continue
            xong.add(p)
            lap = truoc is not None and truoc[2] == g[2] and truoc[4] == g[4]  # gia y nguyen: San London nghi
            truoc = g
            if g[0] < tu or lap or (g[0] == hom_nay and now.hour < 2):
                continue
            tr = [x for x in gop.values() if x[0] < p]
            kt = max(tr)[3] if tr else "01/00"
            ds = [gop[p][3]] if p in gop else [k for k in kh_arabica(g[4]) if khoa(k) >= khoa(kt)]
            for k in ds:
                if k not in kho:
                    kho[k] = lay(k)
            co = [(kho[k][p][1], k) for k in ds if p in kho[k]]
            if not co:  # San New York nghi
                continue
            k = max(co)[1]
            gia = kho[k][p][0]
            if g[0] == hom_nay and now.hour < 15:  # bang ky han sang nay phai cung mot gia
                bang = next((float(d[2].replace(",", "")) for d in b_kc[1:] if len(d) > 2 and d[1] == k), None)
                if bang is not None and abs(bang - gia) > 1:
                    print("Arabica hai nguon lech, cho hom sau:", p, k, gia, bang)
                    continue
            if not 50 <= gia <= 900 or not 0.7 <= gia * 22.0462 / g[2] <= 6:
                print("Arabica bat thuong, bo qua:", p, k, gia, g[2])
                continue
            gop[p] = [p, gia, g[2], k, g[4]]
        return sorted(gop.values())[-400:]
    except Exception as e:  # noqa
        print("Chenh lech Arabica loi:", str(e)[:120])
        return cu


def doc_bht():
    """Trang Bao Ha Tinh -> (vung, tg, ls moi nhat truoc): vung [[ten, gia, thay doi]], ls [[ngay, trung binh, cao nhat]]."""
    r = requests.get(BHT, headers=UA, timeout=60)
    r.raise_for_status()
    p = Bang()
    p.feed(r.text)
    vung, tg, ls, b_rm, b_kc = [], [], [], [], []
    for b in p.bang:
        dau = b[0][0] if b and b[0] else ""
        if dau == "Vùng":
            for d in b[1:]:
                if len(d) >= 4 and "Trung bình" not in d[0] and so(d[2]):
                    vung.append([d[0], so(d[2]), doi(d[3])])
        elif dau == "Ngày":
            for d in b[1:]:
                m = re.match(r"(\d{2})/(\d{2})/(\d{4})$", d[0])
                gia = [so(x) for x in d[2:6]]
                if m and len(gia) == 4 and all(gia):
                    ls.append(["%s-%s-%s" % (m.group(3), m.group(2), m.group(1)), round(sum(gia) / 4), max(gia)])
        elif dau == "Hợp đồng" and len(b) > 1 and len(b[1]) > 1:
            if b[1][0].startswith("RM"):
                b_rm = b
                tg += hop_dong(b, "Robusta London", "USD/tấn", 0)
            elif b[1][0].startswith("KC"):
                b_kc = b
                tg += hop_dong(b, "Arabica New York", "cent/lb", 2)
    return vung, tg, sorted(ls, reverse=True), b_rm, b_kc


def hop_ly(gia):
    return len(gia) == 4 and all(40000 <= x <= 200000 for x in gia)


def doc_bld():
    """Bao Lam Dong -> (ngay, vung, {ngay: [gia 4 vung]}) tu chuoi 30 ngay cua bieu do; loi thi (None, [], {})."""
    try:
        r = requests.get(BLD, headers=UA, timeout=60)
        r.raise_for_status()
        k = re.search(r"GCF\.dom\s*=\s*\{([\s\S]*?)\n\s*\};", r.text).group(1)
        cuoi = datetime.date.fromisoformat(re.search(r"end:\s*'(\d{4}-\d\d-\d\d)'", k).group(1))
        c = {m.group(1): [int(x) for x in m.group(2).split(",")]
             for m in re.finditer(r"key:\s*'(\w\w)'[^\[\]]*data:\s*\[([\d,\s]+)\]", k)}
        c = [c[a] for a, _ in TEN]
        n = len(c[0])
        if n < 2 or any(len(x) != n for x in c):
            raise ValueError("chuoi khong deu")
        ls = {(cuoi - datetime.timedelta(days=n - 1 - i)).isoformat(): [x[i] for x in c] for i in range(n)}
        if not all(hop_ly(g) for g in ls.values()):
            raise ValueError("gia bat thuong")
        return cuoi.isoformat(), [[t, x[-1], x[-1] - x[-2]] for (_, t), x in zip(TEN, c)], ls
    except Exception as e:  # noqa
        print("Bao Lam Dong loi:", str(e)[:120])
        return None, [], {}


def doc_vnb(ngay):
    """Bai "Gia ca phe hom nay" cua Vietnambiz dung ngay `ngay` -> (url, vung); chua co bai hoac loi thi (None, [])."""
    try:
        r = requests.get(VNB + "/gia-ca-phe.html", headers=UA, timeout=60)
        r.raise_for_status()
        d = datetime.date.fromisoformat(ngay)
        m = re.search(r"/gia-ca-phe-hom-nay-0?%d0?%d-[a-z0-9-]*-%d\d+\.htm" % (d.day, d.month, d.year), r.text)
        if not m:
            return None, []
        url = VNB + m.group(0)
        r = requests.get(url, headers=UA, timeout=60)
        r.raise_for_status()
        if not re.search(r'"datePublished":\s*"%s' % ngay, r.text):
            return None, []
        p = Bang()
        p.feed(r.text)
        gom = {}
        for b in p.bang:
            for o in b:
                ten = next((t for _, t in TEN if html.unescape(o[0]).startswith(t)), None)
                if ten and len(o) >= 3 and ten not in gom:
                    gom[ten] = [ten, so(o[1]), so(o[2]) or 0]
        vung = [gom[t] for _, t in TEN if t in gom and gom[t][1]]
        gia = [v[1] for v in vung]
        # o gia bi go nham tung co (25/8/2026 Dak Nong 99.700, dung la 97.700): cac vung khong lech nhau qua 2.000
        if not hop_ly(gia) or max(gia) - min(gia) > 2000:
            return None, []
        return url, vung
    except Exception as e:  # noqa
        print("Vietnambiz loi:", str(e)[:120])
        return None, []


def ghi_bht(pid, obj):
    """Tra ve thong bao neu dung duoc nguon Bao Ha Tinh, None neu nguon nay khong dung duoc (chuyen sang du phong)."""
    try:
        vung, tg, ls, b_rm, b_kc = doc_bht()
    except Exception as e:  # noqa  loi nguon chinh thi chuyen du phong
        print("Bao Ha Tinh loi:", str(e)[:120])
        return None
    hom_nay = datetime.date.today()
    if len(vung) < 3 or not ls or ls[0][0] < (hom_nay - datetime.timedelta(days=3)).isoformat():
        print("Bao Ha Tinh thieu so:", len(vung), ls[:1])
        return None
    if not all(40000 <= v[1] <= 200000 for v in vung):  # 25/11/2026 Lam Dong 69.500 la gia that
        raise RuntimeError("Gia Bao Ha Tinh bat thuong: %s" % vung)
    ngay = ls[0][0]
    if obj.get("bai", "") > ngay:
        return None
    tg = tg or obj.get("tg", [])
    url, nguon = BHT, "Báo Hà Tĩnh"
    n_ld, v_ld, ls_ld = doc_bld()
    if n_ld == ngay:
        url, nguon, vung = BLD, "Báo Lâm Đồng", v_ld
    else:
        u, v = doc_vnb(ngay)
        if u:
            url, nguon, vung = u, "Vietnambiz", v
    gop = {x[0]: x for x in obj.get("ls", [])}
    for x in ls:  # lich su da co thi giu, chi bo sung ngay thieu
        gop.setdefault(x[0], x)
    for d, g in ls_ld.items():
        if d < ngay:
            gop[d] = [d, round(sum(g) / 4), max(g)]
    gop[ngay] = [ngay, round(sum(v[1] for v in vung) / len(vung)), max(v[1] for v in vung)]
    sg = ghep_sg(obj, vung, ngay, b_rm)
    for x in sg:
        if x[0] in ls_ld and x[0] < ngay:
            x[1] = gop[x[0]][1]
    ls_moi = sorted(gop.values())[-400:]
    ar = ghep_ar(obj, sg, b_kc)
    if ls_moi == obj.get("ls") and sg == obj.get("sg", []) and ar == obj.get("ar", []) and obj.get("url") == url and obj.get("bai") == ngay and obj.get("vung") == vung and obj.get("tg") == tg:
        return "Gia ca phe khong doi (%s)" % ngay
    obj.update({
        "asof": hom_nay.isoformat(),
        "bai": ngay,
        "ngay_gia": "%s/%s" % (ngay[8:10], ngay[5:7]),
        "url": url,
        "nguon": nguon,
        "phien": PHIEN,
        "vung": vung,
        "tg": tg,
        "sg": sg,
        "ar": ar,
        "tb": round(sum(v[1] for v in vung) / len(vung)),
        "ls": ls_moi,
    })
    wp.save(pid, obj)
    return "Gia ca phe %s (%s): %d vung, TB %s d/kg, %d dong the gioi" % (ngay, nguon, len(vung), format(obj["tb"], ","), len(tg))


def run():
    if not wp.enabled():
        raise RuntimeError("Thieu WP_URL/WP_USER/WP_APP_PASSWORD")
    s = wp._sess()
    base = wp._cfg()[0] + "/index.php/wp-json/wp/v2/pages"
    r = s.get(base, params={"slug": SLUG, "context": "edit", "_fields": "id"}, timeout=60)
    r.raise_for_status()
    if not r.json():
        raise RuntimeError("Chua co trang du lieu %s" % SLUG)
    pid = r.json()[0]["id"]
    obj = wp.load(pid) or {}

    msg = ghi_bht(pid, obj)
    if msg:
        return msg

    url, ngay_bai = bai_moi_nhat()
    if not url:
        return "RSS khong co bai gia ca phe, giu du lieu %s" % obj.get("bai", "-")
    if obj.get("url") == url and obj.get("phien") == PHIEN:
        return "Chua co bai moi (%s)" % ngay_bai.isoformat()
    if obj.get("bai", "") >= ngay_bai.isoformat():  # du lieu dang co moi hon bai nay
        return "Bai %s khong moi hon du lieu %s" % (ngay_bai.isoformat(), obj.get("bai"))
    vung, tg, ngay_gia = doc_bai(url)
    if len(vung) < 3:
        raise RuntimeError("Bai %s: chi doc duoc %d vung" % (url, len(vung)))

    tb = round(sum(v[1] for v in vung) / len(vung))
    ls = [x for x in obj.get("ls", []) if x[0] != ngay_bai.isoformat()]
    ls.append([ngay_bai.isoformat(), tb, max(v[1] for v in vung)])
    ls = sorted(ls)[-400:]
    obj.update({
        "asof": datetime.date.today().isoformat(),
        "bai": ngay_bai.isoformat(),
        "ngay_gia": ngay_gia,
        "url": url,
        "nguon": "Báo Văn Hóa",
        "phien": PHIEN,
        "vung": vung,
        "tg": tg,
        "tb": tb,
        "ls": ls,
    })
    wp.save(pid, obj)
    return "Gia ca phe %s: %d vung, TB %s d/kg, %d dong the gioi" % (ngay_bai.isoformat(), len(vung), format(tb, ","), len(tg))

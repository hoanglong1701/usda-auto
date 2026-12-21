"""Tin nhanh Facebook sau giờ Mỹ công bố dữ liệu (CPI, NFP, PCE, GDP, Fed).

Chạy trên GitHub Actions (máy anh Long tắt vẫn chạy). Anh Long cho phép tự đăng tin nhanh từ 25/11/2026.

- Lịch: data/lich_du_lieu_my.csv (bản sao của MKT/bai_viet/lich_du_lieu_my.csv), giờ Việt Nam.
- Số liệu: FRED API (secret FRED_API_KEY) cho CPI/NFP/PCE/GDP; thông cáo Fed (RSS federalreserve.gov) cho lãi suất.
  Chỉ dùng số khi bản quan sát mới nhất có realtime_start = ngày công bố (đã cập nhật đúng đợt), không đoán.
- Giá vàng bạc: Yahoo Finance chart API (GC=F, SI=F).
- Đăng: Meta Graph API POST /{page-id}/feed với secret FB_PAGE_TOKEN.
  Chỉ đăng thật khi biến FB_TU_DANG=1 VÀ có token VÀ qua kiểm tra tuân thủ; nếu không thì lưu nháp
  data/tin_nhanh_nhap/*.md và in ra Job summary.
- Trạng thái: data/tin_nhanh_trang_thai.json (mỗi sự kiện chỉ đăng 1 lần).

Chạy thử (không đăng, bỏ kiểm tra giờ và kiểm tra "đã cập nhật"):
  python tin_nhanh_fb.py --thu 2026-11-25
"""
import csv
import datetime as dt
import json
import os
import random
import re
import sys
import urllib.parse
import urllib.request
import urllib.error

GOC = os.path.dirname(os.path.abspath(__file__))
LICH = os.path.join(GOC, "data", "lich_du_lieu_my.csv")
TRANG_THAI = os.path.join(GOC, "data", "tin_nhanh_trang_thai.json")
THU_MUC_NHAP = os.path.join(GOC, "data", "tin_nhanh_nhap")
VN = dt.timezone(dt.timedelta(hours=7))
UA = {"User-Agent": "Mozilla/5.0 (gdhh247 tin-nhanh)"}
TEN_PAGE = "Kim Loại Quý"   # từ 18/12/2026 đăng lên Page "GDHH247 Kim Loại Quý" (Page cũ "Đầu tư hàng hóa 24/7" ngừng)
GRAPH = "https://graph.facebook.com/v21.0"
CUA_SO_PHUT = 150          # chỉ đăng trong 2,5 giờ sau giờ công bố
GIO_CHOT = 23              # tối: quá 23h thì thôi; bài Fed buổi sáng: quá 10h thì thôi
RAO = chr(96) * 3          # rào khối code markdown cho Job summary

# Chữ ký Page Kim Loại Quý, anh Long chốt 14/12/2026: chỉ nhóm Zalo + website + tên, không disclaimer.
# 21/12/2026 anh thấy icon không đẹp: tin nhanh bỏ icon.
CHU_KY = """Nhóm Zalo cập nhật mỗi ngày (miễn phí): https://zalo.me/g/ljowni188
Website: https://giaodichhanghoa247.vn/kim-loai-quy/

Hoàng Long - Chuyên viên tư vấn cao cấp về hàng hóa CTCP Saigon Futures"""
TU_CAM = ["vùng giá", "cắt lỗ", "chốt lời", "điểm vào", "nên mua", "nên bán", "cơ hội mua", "cơ hội bán",
          "chắc chắn tăng", "chắc chắn giảm", "cam kết lãi", "mình ", "tôi "]


# ---------------- tiện ích ----------------
def lay(url, timeout=25):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read().decode("utf-8", "ignore")


def so(x, nd=1):
    """Định dạng số kiểu Việt Nam: 3.660,1"""
    s = f"{x:,.{nd}f}"
    return s.replace(",", "_").replace(".", ",").replace("_", ".")


def dau(x, nd=1):
    return ("+" if x > 0 else "") + so(x, nd)


def ghi(msg):
    print(msg, flush=True)


# Chọn câu ngẫu nhiên cho bài đọc tự nhiên, không lặp khuôn. Seed theo sự kiện (main) để các lần chạy lại
# của cùng một sự kiện ra đúng một bài, giúp kiểm tra trùng trên Page hoạt động.
R = random.Random()


def chon(*cau):
    return R.choice(cau)


def chu_tang(x, nd=1, dv="%"):
    """'tăng 0,7%' / 'giảm 0,3%' / 'gần như đi ngang'"""
    if x is None:
        return ""
    if round(x, nd) == 0:
        return "gần như đi ngang"
    return ("tăng " if x > 0 else "giảm ") + so(abs(x), nd) + dv


# ---------------- FRED ----------------
def fred(series, n=16):
    key = os.environ.get("FRED_API_KEY")
    if not key:
        raise RuntimeError("Thiếu FRED_API_KEY")
    url = ("https://api.stlouisfed.org/fred/series/observations?series_id=%s&api_key=%s&file_type=json"
           "&sort_order=desc&limit=%d" % (series, key, n))
    d = json.loads(lay(url))
    out = []
    for o in d.get("observations", []):
        v = None if o["value"] in (".", "") else float(o["value"])
        out.append({"ngay": o["date"], "gt": v, "rt": o.get("realtime_start")})
    return out  # mới nhất trước


def thang_truoc(ngay, k=1):
    y, m = int(ngay[:4]), int(ngay[5:7])
    m -= k
    while m <= 0:
        m += 12
        y -= 1
    return f"{y:04d}-{m:02d}-01"


def tra(obs, ngay):
    for o in obs:
        if o["ngay"] == ngay:
            return o["gt"]
    return None


def kiem_moi(obs, ngay_cong_bo_my, thu):
    """Bản mới nhất phải được FRED cập nhật đúng ngày công bố (giờ Mỹ)."""
    if thu:
        return True
    return bool(obs) and obs[0]["rt"] == ngay_cong_bo_my


def pct(a, b):
    if a is None or b is None or b == 0:
        return None
    return (a / b - 1) * 100


# ---------------- giá vàng bạc ----------------
def gia_yahoo(ma):
    url = "https://query1.finance.yahoo.com/v8/finance/chart/%s?interval=1d&range=5d" % urllib.parse.quote(ma)
    d = json.loads(lay(url))["chart"]["result"][0]["meta"]
    p, pc = d.get("regularMarketPrice"), d.get("chartPreviousClose") or d.get("previousClose")
    return p, pct(p, pc)


def dong_gia():
    try:
        g, gp = gia_yahoo("GC=F")
        s, sp = gia_yahoo("SI=F")
        luc = dt.datetime.now(VN).strftime("%H:%M")
        return chon(
            f"Lúc {luc}, vàng COMEX đang ở quanh {so(g, 1)} USD/oz, {chu_tang(gp)} trong ngày. "
            f"Bạc quanh {so(s, 2)} USD/oz, {chu_tang(sp)}.",
            f"Giá lúc {luc}: vàng COMEX quanh {so(g, 1)} USD/oz ({chu_tang(gp)} trong ngày), "
            f"bạc quanh {so(s, 2)} USD/oz ({chu_tang(sp)}).",
        ), luc
    except Exception as e:  # noqa
        ghi("Không lấy được giá vàng bạc: %s" % e)
        return None, None


# ---------------- từng loại sự kiện ----------------
# Mỗi bai_* trả về: anh = (dòng lớn, dòng nhỏ) để vẽ ảnh; doan = các đoạn văn; y = nhận xét của Admin; nguon.
# Giọng văn: như người viết, xưng Admin/Page, không icon, không gạch đầu dòng.
def y_nghia_lam_phat(cao_hon):
    if cao_hon is None:
        return None
    if cao_hon > 0:
        return chon(
            "Admin nhận thấy lạm phát chưa chịu hạ. Fed vì thế khó nới lãi suất sớm, "
            "và với vàng bạc đây thường là tin không thuận.",
            "Lạm phát nóng lên thì Fed khó hạ lãi suất sớm. Theo Admin, vàng bạc thường chịu áp lực "
            "trong những lúc như vậy.",
        )
    if cao_hon < 0:
        return chon(
            "Admin nhận thấy lạm phát đang dịu đi. Áp lực giữ lãi suất cao vì thế nhẹ bớt, "
            "điều thường có lợi cho vàng bạc.",
            "Lạm phát hạ nhiệt là tin vàng bạc thường chờ, vì Fed bớt lý do giữ lãi suất cao.",
        )
    return chon(
        "Lạm phát gần như đứng yên so với tháng trước, nên Admin chưa thấy số này làm thay đổi nhiều "
        "kỳ vọng về lãi suất của Fed.",
        "Số lần này không khác tháng trước là mấy. Theo Admin, thị trường sẽ chờ thêm dữ liệu khác.",
    )


def so_sanh_chu(a, b):
    if a is None or b is None:
        return None
    a, b = round(a, 1), round(b, 1)
    return 1 if a > b else (-1 if a < b else 0)


def chu_ss(c):
    return {1: "cao hơn", -1: "thấp hơn", 0: "bằng"}.get(c, "")


def ky_tu_su_kien(su_kien, ngay_vn):
    m = re.search(r"tháng (\d{1,2})", su_kien)
    if not m:
        return None
    th = int(m.group(1))
    y = ngay_vn.year if th <= ngay_vn.month else ngay_vn.year - 1
    return f"{y:04d}-{th:02d}-01"


def bai_cpi(ky, ngay_my, thu):
    a, c = fred("CPIAUCSL"), fred("CPILFESL")
    if not (kiem_moi(a, ngay_my, thu) and kiem_moi(c, ngay_my, thu)):
        return None, "FRED chưa cập nhật CPI"
    ky = ky or a[0]["ngay"]
    k1, k2, k12 = thang_truoc(ky), thang_truoc(ky, 2), thang_truoc(ky, 12)
    mm, mm_t = pct(tra(a, ky), tra(a, k1)), pct(tra(a, k1), tra(a, k2))
    cm, cm_t = pct(tra(c, ky), tra(c, k1)), pct(tra(c, k1), tra(c, k2))
    a12, c12 = fred("CPIAUCSL", 30), fred("CPILFESL", 30)
    yy, cy = pct(tra(a12, ky), tra(a12, k12)), pct(tra(c12, ky), tra(c12, k12))
    if mm is None or cm is None:
        return None, "Thiếu số CPI kỳ %s" % ky
    th = int(ky[5:7])
    ss = so_sanh_chu(cm, cm_t)
    d1 = chon(
        f"Mỹ vừa công bố CPI tháng {th}. Giá tiêu dùng {chu_tang(mm)} so với tháng trước",
        f"CPI tháng {th} của Mỹ vừa ra: giá tiêu dùng {chu_tang(mm)} so với tháng trước",
    ) + (f" (tháng trước {so(mm_t)}%)" if mm_t is not None else "") \
        + (f", so với cùng kỳ năm ngoái {chu_tang(yy)}." if yy is not None else ".")
    d2 = (f"Phần lõi, đã bỏ thực phẩm và năng lượng, {chu_tang(cm)}, {chu_ss(ss)} mức {so(cm_t)}% "
          f"của tháng trước" + (f". Tính theo năm là {so(cy)}%." if cy is not None else "."))
    return {"anh": (f"CPI Mỹ tháng {th} {chu_tang(mm)}", f"CPI lõi {chu_tang(cm)}, {chu_ss(ss)} tháng trước"),
            "doan": [d1, d2], "y": y_nghia_lam_phat(ss), "nguon": "BLS qua FRED",
            "nhom": "lam_phat", "chu_de": "Lạm phát Mỹ"}, None


def bai_pce(ky, ngay_my, thu):
    a, c = fred("PCEPI", 30), fred("PCEPILFE", 30)
    if not (kiem_moi(a, ngay_my, thu) and kiem_moi(c, ngay_my, thu)):
        return None, "FRED chưa cập nhật PCE"
    ky = ky or c[0]["ngay"]
    k1, k12, k13 = thang_truoc(ky), thang_truoc(ky, 12), thang_truoc(ky, 13)
    cy, cy_t = pct(tra(c, ky), tra(c, k12)), pct(tra(c, k1), tra(c, k13))
    ay = pct(tra(a, ky), tra(a, k12))
    cm = pct(tra(c, ky), tra(c, k1))
    if cy is None or cm is None:
        return None, "Thiếu số PCE kỳ %s" % ky
    th = int(ky[5:7])
    ss = so_sanh_chu(cy, cy_t)
    d1 = chon(
        f"Số PCE tháng {th} của Mỹ vừa ra. PCE lõi, thước đo lạm phát Fed theo dõi sát nhất, "
        f"{chu_tang(cy)} so với cùng kỳ, {chu_ss(ss)} mức {so(cy_t)}% của tháng trước.",
        f"Mỹ vừa công bố PCE tháng {th}. Phần lõi, thước đo lạm phát Fed hay nhìn nhất, "
        f"{chu_tang(cy)} so với cùng kỳ. Tháng trước con số này là {so(cy_t)}%.",
    )
    d2 = f"Tính riêng trong tháng, PCE lõi {chu_tang(cm)}." + (
        f" PCE chung {chu_tang(ay)} so với cùng kỳ." if ay is not None else "")
    return {"anh": (f"PCE lõi tháng {th} {chu_tang(cy)}", f"{chu_ss(ss).capitalize()} tháng trước ({so(cy_t)}%)"),
            "doan": [d1, d2], "y": y_nghia_lam_phat(ss), "nguon": "BEA qua FRED",
            "nhom": "lam_phat", "chu_de": "Lạm phát Mỹ"}, None


def bai_gdp(ngay_my, thu):
    g = fred("A191RL1Q225SBEA", 4)
    if not kiem_moi(g, ngay_my, thu):
        return None, "FRED chưa cập nhật GDP"
    q = (int(g[0]["ngay"][5:7]) - 1) // 3 + 1
    d = chon(
        f"Cùng lúc, số GDP quý {q} ra ở mức {chu_tang(g[0]['gt'])} (năm hóa), quý trước là {so(g[1]['gt'])}%.",
        f"GDP quý {q} cũng vừa được cập nhật: {chu_tang(g[0]['gt'])} theo năm hóa, quý trước {so(g[1]['gt'])}%.",
    )
    return {"anh": (f"GDP Mỹ quý {q} {chu_tang(g[0]['gt'])}", f"Quý trước {so(g[1]['gt'])}%"),
            "doan": [d], "nguon": "BEA qua FRED", "nhom": "gdp", "chu_de": "Tăng trưởng Mỹ"}, None


def bai_nfp(ky, ngay_my, thu):
    p, u = fred("PAYEMS"), fred("UNRATE")
    if not (kiem_moi(p, ngay_my, thu) and kiem_moi(u, ngay_my, thu)):
        return None, "FRED chưa cập nhật báo cáo việc làm"
    ky = ky or p[0]["ngay"]
    k1, k2 = thang_truoc(ky), thang_truoc(ky, 2)
    if None in (tra(p, ky), tra(p, k1), tra(p, k2), tra(u, ky)):
        return None, "Thiếu số việc làm kỳ %s" % ky
    d, d_t = tra(p, ky) - tra(p, k1), tra(p, k1) - tra(p, k2)
    ur, ur_t = tra(u, ky), tra(u, k1)
    th = int(ky[5:7])
    manh = (d > d_t) and (ur_t is None or ur <= ur_t)
    yeu = (d < d_t) and (ur_t is None or ur >= ur_t)

    def viec(x):
        return ("thêm " if x >= 0 else "mất ") + so(abs(x), 0) + " nghìn"
    d1 = chon(
        f"Báo cáo việc làm tháng {th} của Mỹ vừa ra. Khu vực ngoài nông nghiệp {viec(d)} việc làm, "
        f"tháng trước {viec(d_t)}.",
        f"Mỹ vừa công bố số việc làm tháng {th}: kinh tế {viec(d)} việc làm ngoài nông nghiệp, "
        f"trong khi tháng trước {viec(d_t)}.",
    )
    d2 = f"Tỷ lệ thất nghiệp ở mức {so(ur)}%" + (f", tháng trước {so(ur_t)}%." if ur_t is not None else ".")
    if manh:
        y = chon("Admin nhận thấy thị trường lao động khỏe hơn tháng trước. Fed có thêm lý do giữ lãi suất cao, "
                 "thường không thuận cho vàng bạc.",
                 "Việc làm tốt lên thì Fed càng ít lý do hạ lãi suất. Theo Admin, vàng bạc thường chịu áp lực từ tin này.")
    elif yeu:
        y = chon("Admin nhận thấy thị trường lao động đang yếu đi. Kỳ vọng Fed giữ lãi suất cao có thể giảm bớt, "
                 "thường hỗ trợ vàng bạc.",
                 "Việc làm chậm lại là tin vàng bạc thường thích, vì Fed có thêm lý do nới tay.")
    else:
        y = chon("Số liệu lần này trái chiều nhau, nên Admin chưa thấy kỳ vọng về lãi suất Fed thay đổi nhiều.",
                 "Hai con số đi hai hướng khác nhau. Theo Admin, thị trường khó rút ra kết luận rõ ràng từ báo cáo này.")
    return {"anh": (f"Mỹ {viec(d)} việc làm tháng {th}", f"Tỷ lệ thất nghiệp {so(ur)}%"),
            "doan": [d1, d2], "y": y, "nguon": "BLS qua FRED",
            "nhom": "viec_lam", "chu_de": "Việc làm Mỹ"}, None


def phan_so(s):
    s = s.strip()
    m = re.match(r"(\d+)(?:-(\d+)/(\d+))?$", s)
    if not m:
        return None
    v = float(m.group(1))
    if m.group(2):
        v += float(m.group(2)) / float(m.group(3))
    return v


def bai_fed(ngay_my, thu):
    rss = lay("https://www.federalreserve.gov/feeds/press_monetary.xml")
    rss = re.sub(r"<!\[CDATA\[(.*?)\]\]>", r"\1", rss, flags=re.S)
    items = re.findall(r"<item>(.*?)</item>", rss, re.S)
    for it in items:
        tieu = re.search(r"<title>(.*?)</title>", it, re.S).group(1)
        link = re.search(r"<link>(.*?)</link>", it, re.S).group(1).strip()
        if "FOMC statement" not in tieu:
            continue
        html = lay(link)
        mngay = re.search(r"(\w+ \d{1,2}, \d{4})", html)
        if not thu and mngay:
            d = dt.datetime.strptime(mngay.group(1), "%B %d, %Y").date().isoformat()
            if d != ngay_my:
                return None, "Thông cáo Fed mới nhất chưa phải hôm nay"
        txt = re.sub(r"<[^>]+>", " ", html).replace("&nbsp;", " ").replace("&#8239;", " ")
        # Ví dụ 9/12/2026: "raise the target range for the federal funds rate by 1/4 percentage point to 4 to 4-1/4 percent"
        m = re.search(r"(raise|lower|maintain)\s+the\s+target\s+range\s+for\s+the\s+federal\s+funds\s+rate\s+"
                      r"(?:by\s+[\d\-/]+\s+percentage\s+points?\s+)?"
                      r"(?:at|to)\s+([\d\-/]+)\s+to\s+([\d\-/]+)\s+percent", txt)
        if not m:
            return None, "Không đọc được mức lãi suất trong thông cáo Fed"
        lo, hi = phan_so(m.group(2)), phan_so(m.group(3))
        hd = {"raise": "tăng", "lower": "giảm", "maintain": "giữ nguyên"}[m.group(1)]
        muc = f"{so(lo, 2)}–{so(hi, 2)}%"
        if hd == "giữ nguyên":
            anh = (f"Fed giữ nguyên lãi suất", f"Biên độ mục tiêu {muc}")
            d1 = chon(f"Rạng sáng nay giờ Việt Nam, Fed quyết định giữ nguyên lãi suất, biên độ mục tiêu vẫn ở {muc}.",
                      f"Fed vừa kết thúc cuộc họp và giữ nguyên lãi suất ở {muc}.")
            y = chon("Khi lãi suất đứng yên, Admin nghĩ thị trường sẽ soi kỹ thông cáo và họp báo để đoán bước tiếp theo của Fed.",
                     "Quyết định lần này đúng như nhiều người chờ. Theo Admin, điều đáng nghe hơn là ông chủ tịch Fed nói gì về các cuộc họp tới.")
        else:
            anh = (f"Fed {hd} lãi suất", f"Biên độ mục tiêu mới {muc}")
            d1 = chon(f"Rạng sáng nay giờ Việt Nam, Fed quyết định {hd} lãi suất, đưa biên độ mục tiêu về {muc}.",
                      f"Fed vừa {hd} lãi suất. Biên độ mục tiêu mới là {muc}.")
            if hd == "tăng":
                y = chon("Lãi suất cao hơn khiến giữ vàng bạc kém hấp dẫn, USD cũng hay mạnh lên. "
                         "Theo Admin, đây thường là tin không thuận cho vàng bạc.",
                         "Admin nhận thấy tiền gửi USD giờ có lãi cao hơn, nên giữ vàng bạc (vốn không sinh lãi) kém hấp dẫn đi.")
            else:
                y = chon("Lãi suất thấp hơn thì giữ vàng bạc đỡ thiệt hơn so với gửi tiền. "
                         "Theo Admin, đây thường là tin hỗ trợ vàng bạc.",
                         "Admin nhận thấy Fed đã bắt đầu nới tay, điều vàng bạc thường được hưởng lợi.")
        return {"anh": anh, "doan": [d1], "y": y, "nguon": "thông cáo FOMC của Fed",
                "nhom": "fed", "chu_de": "Lãi suất Fed"}, None
    return None, "Không thấy thông cáo FOMC trong RSS"


# ---------------- ráp bài, kiểm tra, đăng ----------------
def rap_bai(phan, gia, luc, ngay_vn):
    doan = list(phan["doan"])
    if phan.get("y"):
        doan.append(phan["y"])
    if gia:
        doan.append(gia)
    nguon = f"Nguồn: {phan['nguon']}, công bố {ngay_vn.strftime('%d/%m/%Y')}" + ("; giá COMEX theo Yahoo Finance" if gia else "")
    return "\n\n".join(doan) + "\n\n" + CHU_KY + "\n\n" + nguon + ".\n\n#GDHH247 #tinnhanh #giavang #giabac"


# ---------------- ảnh kèm bài ----------------
# Thẻ ảnh 1080x1080: ảnh vĩ mô phủ kín (anh_nen/<nhóm>, public domain/CC0, xem NGUON_ANH.txt), lớp tối dần
# xuống dưới, nhãn chủ đề màu vàng, tiêu đề in hoa, QR vào nhóm Zalo. Không có ảnh thì dùng nền xanh đậm.
FONT_DAM = [os.path.join(GOC, "fonts", "BeVietnamPro-Bold.ttf"),
            "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", "C:/Windows/Fonts/segoeuib.ttf"]
FONT_VUA = [os.path.join(GOC, "fonts", "BeVietnamPro-Medium.ttf"),
            "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", "C:/Windows/Fonts/segoeui.ttf"]
MAU_NEN, MAU_VANG, MAU_CHU, MAU_PHU, MAU_DO = (21, 33, 61), (232, 184, 76), (255, 255, 255), (214, 220, 232), (128, 20, 36)
THU_MUC_ANH = os.path.join(GOC, "anh_nen")
NHOM_ANH = {"fed": ["fed"], "lam_phat": ["lam_phat", "nang_luong"], "gdp": ["gdp"], "viec_lam": ["viec_lam", "usd"]}
# chinh_sach (Quốc hội, Nhà Trắng) và vang_bac để dành cho loại tin sau này
LINK_QR = "https://zalo.me/g/ljowni188"


def _font(ds, co):
    from PIL import ImageFont
    for p in ds:
        if os.path.exists(p):
            return ImageFont.truetype(p, co)
    return ImageFont.load_default()


def _xuong_dong(ve, chu, font, rong):
    dong, hien = [], ""
    for tu in chu.split():
        thu = (hien + " " + tu).strip()
        if ve.textlength(thu, font=font) <= rong:
            hien = thu
        else:
            dong.append(hien)
            hien = tu
    dong.append(hien)
    if len(dong) == 2:  # chia 2 dòng cho cân, tránh dòng sau chỉ còn một chữ
        tu = chu.split()
        cach = [(" ".join(tu[:i]), " ".join(tu[i:])) for i in range(1, len(tu))]
        cach = [c for c in cach if max(ve.textlength(x, font=font) for x in c) <= rong]
        if cach:
            dong = list(min(cach, key=lambda c: max(ve.textlength(x, font=font) for x in c)))
    return dong


def _chon_anh(nhom):
    ds = []
    for th in NHOM_ANH.get(nhom, []):
        d = os.path.join(THU_MUC_ANH, th)
        if os.path.isdir(d):
            ds += sorted(os.path.join(d, f) for f in os.listdir(d) if f.lower().endswith(".jpg"))
    return R.choice(ds) if ds else None


def ve_anh(phan, ngay_vn, ra):
    """Vẽ thẻ ảnh kèm bài. Lỗi thì trả None (bài vẫn đăng dạng chữ)."""
    try:
        from PIL import Image, ImageDraw
        W = 1080
        nen = _chon_anh(phan.get("nhom"))
        if nen:
            a = Image.open(nen).convert("RGB")
            tl = max(W / a.width, W / a.height)
            a = a.resize((int(a.width * tl) + 1, int(a.height * tl) + 1))
            l, t = (a.width - W) // 2, (a.height - W) // 2
            img = a.crop((l, t, l + W, t + W))
            phu = Image.new("RGBA", (W, W))
            pv = ImageDraw.Draw(phu)
            for y in range(W):  # lớp tối: nhẹ ở trên, đậm dần xuống dưới để chữ dễ đọc
                k = y / W
                al = int(70 + 185 * max(0.0, (k - 0.25) / 0.75) ** 1.2) if k > 0.25 else 70
                if y < 200:  # dải tối phía trên cho ngày và logo
                    al = max(al, int(190 - 120 * y / 200))
                pv.line([(0, y), (W, y)], fill=MAU_NEN + (min(al, 245),))
            img = Image.alpha_composite(img.convert("RGBA"), phu).convert("RGB")
        else:
            img = Image.new("RGB", (W, W), MAU_NEN)
        ve = ImageDraw.Draw(img)
        # đầu thẻ: nhãn "Tin nhanh" + ngày, logo chữ
        f_nhan = _font(FONT_DAM, 30)
        ve.rounded_rectangle((60, 60, 60 + ve.textlength("TIN NHANH", font=f_nhan) + 44, 112), radius=26, fill=MAU_DO)
        ve.text((82, 86), "TIN NHANH", font=f_nhan, fill=MAU_CHU, anchor="lm")
        ve.text((60 + ve.textlength("TIN NHANH", font=f_nhan) + 64, 86), ngay_vn.strftime("%d/%m/%Y"),
                font=_font(FONT_VUA, 30), fill=MAU_CHU, anchor="lm")
        ve.text((W - 60, 70), "GDHH247", font=_font(FONT_DAM, 40), fill=MAU_CHU, anchor="ra")
        ve.text((W - 60, 118), "Kim Loại Quý", font=_font(FONT_VUA, 26), fill=MAU_VANG, anchor="ra")
        # khối chữ dưới
        lon, nho = phan["anh"]
        f_lon = _font(FONT_DAM, 62)
        d_lon = _xuong_dong(ve, lon.upper(), f_lon, 700)[:3]
        f_nho = _font(FONT_VUA, 36)
        y = 1080 - 120 - len(d_lon) * 78 - 60 - 60
        ve.text((60, y), phan.get("chu_de", "Vĩ mô Mỹ"), font=_font(FONT_DAM, 30), fill=MAU_VANG)
        ve.rectangle((60, y + 46, 150, y + 51), fill=MAU_VANG)
        y += 74
        for d in d_lon:
            ve.text((60, y), d, font=f_lon, fill=MAU_CHU)
            y += 78
        if nho:
            ve.text((60, y + 12), nho, font=f_nho, fill=MAU_PHU)
        # QR vào nhóm Zalo
        try:
            import qrcode
            q = qrcode.QRCode(border=1, box_size=8)
            q.add_data(LINK_QR)
            q.make(fit=True)
            qi = q.make_image(fill_color="black", back_color="white").convert("RGB").resize((170, 170))
            ve.rounded_rectangle((W - 60 - 186, W - 60 - 230, W - 60, W - 60 - 44), radius=14, fill=MAU_CHU)
            img.paste(qi, (W - 60 - 178, W - 60 - 222))
            ve.text((W - 60 - 93, W - 60 - 14), "Nhóm Zalo miễn phí", font=_font(FONT_VUA, 22), fill=MAU_PHU, anchor="mm")
        except Exception as e:  # noqa
            ghi("Không vẽ được QR: %s" % e)
        img.save(ra, "PNG")
        return ra
    except Exception as e:  # noqa
        ghi("Không vẽ được ảnh, sẽ đăng bài chữ: %s" % e)
        return None


def kiem_tra(bai):
    loi = []
    thap = bai.lower()
    for t in TU_CAM:
        if t in thap:
            loi.append("có từ cấm: " + t.strip())
    if "[" in bai or re.search(r"\b(nan|none|null)\b", thap):
        loi.append("còn chỗ trống hoặc số lỗi")
    if "kyqzog937" in bai or "Nhóm đi lệnh" in bai:
        loi.append("có link nhóm đi lệnh (Page Kim Loại Quý không dẫn sang phái sinh)")
    if "Nguồn:" not in bai:
        loi.append("thiếu nguồn")
    for dong in bai.split("\n"):
        if len(dong) > 12 and dong.upper() == dong and any(ch.isalpha() for ch in dong) and "http" not in dong:
            loi.append("dòng IN HOA: " + dong[:30])
    return loi


def lay_token():
    """Lấy token từ secret, bỏ ngoặc kép, dấu cách, xuống dòng, chữ thừa phía trước (vd "access_token": )."""
    tho = os.environ.get("FB_PAGE_TOKEN") or ""
    m = re.search(r"EAA[A-Za-z0-9]+", tho)
    return (m.group(0) if m else tho.strip().strip('"').strip("'")), tho


def chan_doan_token(tho):
    """Mô tả chuỗi trong secret mà không lộ token."""
    return ("dài %d ký tự; bắt đầu bằng EAA: %s; có ngoặc kép: %s; có dấu cách/xuống dòng: %s"
            % (len(tho), "có" if tho.strip().strip('"').startswith("EAA") else "không",
               "có" if '"' in tho or "'" in tho else "không",
               "có" if re.search(r"\s", tho) else "không"))


def kiem_token():
    """Chỉ đọc: token có quản lý đúng Page không. Không đăng gì."""
    tok, tho = lay_token()
    if not tho:
        return "chưa có FB_PAGE_TOKEN"
    ghi("Chẩn đoán secret: " + chan_doan_token(tho))
    try:
        me = json.loads(lay(GRAPH + "/me?fields=id,name&access_token=" + urllib.parse.quote(tok)))
        if TEN_PAGE in me.get("name", ""):
            return "OK, token của Page %s" % me["name"]
        acc = json.loads(lay(GRAPH + "/me/accounts?fields=name&limit=100&access_token=" + urllib.parse.quote(tok)))
        ten = [p.get("name", "") for p in acc.get("data", [])]
        if any(TEN_PAGE in t for t in ten):
            return "OK, token người dùng %s quản lý Page %s" % (me.get("name"), TEN_PAGE)
        return "LỖI: token không quản lý Page %s (thấy: %s)" % (TEN_PAGE, ", ".join(ten) or me.get("name"))
    except urllib.error.HTTPError as e:
        return "LỖI token: HTTP %s %s (secret %s)" % (e.code, e.read()[:200].decode("utf-8", "ignore"),
                                                        chan_doan_token(tho))
    except Exception as e:  # noqa
        return "LỖI token: %s" % e


def _gui_anh(page_id, tok, bai, anh):
    """POST /{page}/photos dạng multipart: ảnh + chữ trong cùng một bài."""
    ranh = "----gdhh247" + str(random.randint(10 ** 8, 10 ** 9))
    phan = []
    for k, v in (("message", bai), ("access_token", tok)):
        phan.append(("--%s\r\nContent-Disposition: form-data; name=\"%s\"\r\n\r\n%s\r\n" % (ranh, k, v)).encode("utf-8"))
    with open(anh, "rb") as f:
        du_lieu = f.read()
    phan.append(("--%s\r\nContent-Disposition: form-data; name=\"source\"; filename=\"tin_nhanh.png\"\r\n"
                 "Content-Type: image/png\r\n\r\n" % ranh).encode("utf-8") + du_lieu + b"\r\n")
    phan.append(("--%s--\r\n" % ranh).encode("utf-8"))
    h = dict(UA)
    h["Content-Type"] = "multipart/form-data; boundary=" + ranh
    req = urllib.request.Request(GRAPH + "/%s/photos" % page_id, data=b"".join(phan), headers=h)
    with urllib.request.urlopen(req, timeout=60) as r:
        res = json.loads(r.read().decode())
    return res.get("post_id") or ("%s_%s" % (page_id, res.get("id", "")))


def dang_fb(bai, anh=None):
    tok, _ = lay_token()
    me = json.loads(lay(GRAPH + "/me?fields=id,name&access_token=" + urllib.parse.quote(tok)))
    if TEN_PAGE not in me.get("name", ""):
        # Token của người dùng hệ thống: đổi sang token của Page qua /me/accounts
        acc = json.loads(lay(GRAPH + "/me/accounts?fields=id,name,access_token&limit=100&access_token="
                             + urllib.parse.quote(tok)))
        trang = [p for p in acc.get("data", []) if TEN_PAGE in p.get("name", "")]
        if not trang:
            raise RuntimeError("Token không quản lý Page %s (token của: %s)" % (TEN_PAGE, me.get("name")))
        me, tok = {"id": trang[0]["id"], "name": trang[0]["name"]}, trang[0]["access_token"]
    # Chống đăng trùng (lỗi 4/12 và 10/12/2026): nếu 15 bài gần nhất đã có bài cùng tiêu đề thì không đăng nữa
    tieu = bai.split("\n", 1)[0].strip()
    gan = json.loads(lay(GRAPH + "/%s/posts?fields=id,message&limit=15&access_token=%s"
                         % (me["id"], urllib.parse.quote(tok))))
    for p in gan.get("data", []):
        if (p.get("message") or "").split("\n", 1)[0].strip() == tieu:
            pid = p.get("id", "")
            ghi("Bài cùng tiêu đề đã có trên Page, không đăng lại.")
            return pid, "https://www.facebook.com/" + pid.replace("_", "/posts/")
    pid = ""
    if anh:
        try:
            pid = _gui_anh(me["id"], tok, bai, anh)
        except Exception as e:  # noqa
            ghi("Đăng kèm ảnh lỗi (%s), đăng bài chữ." % e)
    if not pid:
        data = urllib.parse.urlencode({"message": bai, "access_token": tok}).encode()
        req = urllib.request.Request(GRAPH + "/%s/feed" % me["id"], data=data, headers=UA)
        with urllib.request.urlopen(req, timeout=30) as r:
            res = json.loads(r.read().decode())
        pid = res.get("id", "")
    return pid, "https://www.facebook.com/" + pid.replace("_", "/posts/") if pid else ""


def tom_tat_job(txt):
    p = os.environ.get("GITHUB_STEP_SUMMARY")
    if p:
        with open(p, "a", encoding="utf-8") as f:
            f.write(txt + "\n")


def doc_lich():
    with open(LICH, encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def chon_su_kien(lich, bay_gio, thu_ngay):
    for r in lich:
        if r.get("muc_do") != "cao":
            continue
        if thu_ngay:
            if r["ngay_vn"] == thu_ngay:
                return r
            continue
        if r["ngay_vn"] != bay_gio.strftime("%Y-%m-%d"):
            continue
        h, m = map(int, r["gio_vn"].split(":"))
        bd = bay_gio.replace(hour=h, minute=m, second=0, microsecond=0)
        het = min(bd + dt.timedelta(minutes=CUA_SO_PHUT),
                  bay_gio.replace(hour=GIO_CHOT if h >= 12 else 10, minute=0, second=0, microsecond=0))
        if bd <= bay_gio <= het:
            return r
    return None


def main():
    thu_ngay = None
    if "--thu" in sys.argv:
        thu_ngay = sys.argv[sys.argv.index("--thu") + 1]
    thu_ngay = thu_ngay or os.environ.get("TIN_NHANH_THU") or None
    bay_gio = dt.datetime.now(VN)
    if thu_ngay:
        kt = kiem_token()
        ghi("Kiểm tra token: " + kt)
        tom_tat_job("**Kiểm tra token Facebook (chỉ đọc, không đăng):** " + kt + "\n")
    ev = chon_su_kien(doc_lich(), bay_gio, thu_ngay)
    if not ev:
        ghi("Không có sự kiện trong khung giờ này, dừng.")
        return 0
    khoa = ev["ngay_vn"] + "_" + ev["gio_vn"].replace(":", "")
    tt = {}
    if os.path.exists(TRANG_THAI):
        with open(TRANG_THAI, encoding="utf-8") as f:
            tt = json.load(f)
    if not thu_ngay and tt.get(khoa, {}).get("trang_thai") == "da_dang":
        ghi("Sự kiện %s đã đăng rồi, dừng." % khoa)
        return 0
    ngay_vn = dt.date.fromisoformat(ev["ngay_vn"])
    # Mỹ công bố 8:30 ET = tối cùng ngày ở VN; Fed 14:00 ET = sáng hôm sau ở VN
    ngay_my = (ngay_vn - dt.timedelta(days=1)).isoformat() if ev["gio_vn"] < "12:00" else ngay_vn.isoformat()
    sk = ev["su_kien"]
    ky = ky_tu_su_kien(sk, ngay_vn)
    thu = bool(thu_ngay)
    R.seed(khoa)  # cùng sự kiện thì cùng câu chữ: lần chạy lại ra đúng bài cũ, kiểm tra trùng mới bắt được
    phan, ly_do = None, None
    try:
        if "Fed" in sk and "lãi suất" in sk:
            phan, ly_do = bai_fed(ngay_my, thu)
        elif "PCE" in sk:
            phan, ly_do = bai_pce(ky_tu_su_kien(sk.split("PCE", 1)[1], ngay_vn), ngay_my, thu)
            if phan and "GDP" in sk:
                g, _ = bai_gdp(ngay_my, thu)
                if g:
                    phan["doan"] += g["doan"]
        elif "CPI" in sk:
            phan, ly_do = bai_cpi(ky, ngay_my, thu)
        elif "việc làm" in sk or "NFP" in sk:
            phan, ly_do = bai_nfp(ky, ngay_my, thu)
        elif "GDP" in sk:
            g, ly_do = bai_gdp(ngay_my, thu)
            if g:
                phan = g
        else:
            ly_do = "Chưa hỗ trợ loại sự kiện: " + sk
    except Exception as e:  # noqa
        ly_do = "Lỗi lấy số liệu: %s" % e
    if not phan:
        ghi("Chưa soạn được (%s). Lần chạy sau sẽ thử lại." % ly_do)
        tom_tat_job("**Tin nhanh %s chưa soạn được:** %s" % (sk, ly_do))
        return 0
    gia, luc = dong_gia()
    bai = rap_bai(phan, gia, luc, ngay_vn)
    loi = kiem_tra(bai)
    import tempfile
    anh = ve_anh(phan, ngay_vn, os.environ.get("TIN_NHANH_ANH") or os.path.join(tempfile.gettempdir(), khoa + ".png"))
    if anh:
        ghi("Ảnh kèm bài: " + anh)
    tu_dang = os.environ.get("FB_TU_DANG") == "1" and bool(os.environ.get("FB_PAGE_TOKEN")) and not thu
    ket = {"su_kien": sk, "luc": bay_gio.isoformat(timespec="minutes")}
    if tu_dang and not loi:
        try:
            pid, link = dang_fb(bai, anh)
        except Exception as e:  # noqa  (ví dụ token còn của Page cũ): lưu nháp, không đăng
            loi = ["không đăng được: %s" % e]
    if tu_dang and not loi:
        ket.update({"trang_thai": "da_dang", "id": pid, "link": link})
        ghi("ĐÃ ĐĂNG: " + link)
        tom_tat_job("**Đã đăng tin nhanh %s:** %s\n\n%s\n%s\n%s" % (sk, link, RAO, bai, RAO))
    else:
        os.makedirs(THU_MUC_NHAP, exist_ok=True)
        ten = os.path.join(THU_MUC_NHAP, khoa + ".md")
        with open(ten, "w", encoding="utf-8") as f:
            f.write(bai + "\n")
        ly = "; ".join(loi) if loi else ("chạy thử" if thu else "chế độ nháp (chưa bật FB_TU_DANG hoặc chưa có token)")
        ket.update({"trang_thai": "nhap", "ly_do": ly})
        ghi("NHÁP (%s):\n%s" % (ly, bai))
        tom_tat_job("**Tin nhanh %s – nháp (%s):**\n\n%s\n%s\n%s" % (sk, ly, RAO, bai, RAO))
    if not thu:
        tt[khoa] = ket
        with open(TRANG_THAI, "w", encoding="utf-8") as f:
            json.dump(tt, f, ensure_ascii=False, indent=1)
    return 0


if __name__ == "__main__":
    sys.exit(main())

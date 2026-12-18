"""Bao cao COT (Commitments of Traders, CFTC), ban Disaggregated Futures Only, hang tuan.

Nguon: tep lich su theo nam cua CFTC (cftc.gov/files/dea/history/fut_disagg_txt_<nam>.zip) + tep tuan moi nhat.
Ghi vao trang du lieu an "du-lieu-cot" (tu tao neu chua co), 104 tuan gan nhat cho moi hop dong.
Lan dau (va khi thieu) chen khoi bieu do COT vao trang hien thi cua tung nhom.
Tu 16/12/2026 CFTC cong bo 2 ky/tuan (15h30 gio My): thu Tu (so lieu chot thu Hai) va thu Sau (chot thu Tu).
Truoc do 1 ky/tuan, chot thu Ba. Giu moi ky trong 2 nam gan nhat (NGAY_GIU) thay vi dem so tuan.
Rieng robusta London khong co o CFTC: lay tep COT cua ICE Futures Europe (ice.com/publicdocs/futures/COTHist<nam>.csv),
dong Combined (tuong lai + quyen chon), anh Long quyet dinh dung va chiu trach nhiem (02/11/2026); tren web ghi dung nguon ICE.
ICE ngung cap nhat tep tu 06/11/2026: cac tuan sau lay vi the rong quy dau co tu I&M Smith (trang 1884, khoa im.cot).
"""
import io
import csv
import zipfile
import datetime
import requests
import wp

SLUG = "du-lieu-cot"
UA = {"User-Agent": wp.UA}
TUAN = 104          # so ky toi thieu giu lai (nguon 1 ky/tuan)
NGAY_GIU = 731      # giu moi ky trong 2 nam gan nhat (CFTC 2 ky/tuan tu 16/12/2026)
# ma CFTC, khoa, ten, nhom
SP = [
    ("002602", "ngo", "Ngô (CBOT)", "ns"), ("005602", "dau_tuong", "Đậu tương (CBOT)", "ns"),
    ("001602", "lua_mi", "Lúa mì SRW (CBOT)", "ns"), ("001612", "lua_mi_hrw", "Lúa mì HRW (KC)", "ns"),
    ("026603", "kho_dau", "Khô đậu tương (CBOT)", "ns"), ("007601", "dau_dau", "Dầu đậu tương (CBOT)", "ns"),
    ("039601", "gao", "Gạo thô (CBOT)", "ns"),
    ("083731", "arabica", "Cà phê arabica (ICE US)", "nlcn"), ("080732", "duong", "Đường 11 (ICE US)", "nlcn"),
    ("033661", "bong", "Bông (ICE US)", "nlcn"), ("073732", "ca_cao", "Ca cao (ICE US)", "nlcn"),
    ("085692", "dong", "Đồng (COMEX)", "kl"),
    ("LME_CA", "dong_lme", "Đồng (LME)", "kl"), ("LME_AH", "nhom_lme", "Nhôm (LME)", "kl"), ("LME_ZS", "kem_lme", "Kẽm (LME)", "kl"),
    ("LME_NI", "niken_lme", "Niken (LME)", "kl"), ("LME_PB", "chi_lme", "Chì (LME)", "kl"), ("LME_SN", "thiec_lme", "Thiếc (LME)", "kl"),
    ("076651", "bach_kim", "Bạch kim (NYMEX)", "kl"), ("075651", "paladi", "Palađi (NYMEX)", "kl"),
    ("088691", "vang", "Vàng (COMEX)", "vb"), ("084691", "bac", "Bạc (COMEX)", "vb"),
    ("067651", "wti", "Dầu thô WTI (NYMEX)", "nl"), ("ICE_B", "brent", "Dầu Brent (ICE Europe)", "nl"),
    ("023651", "khi", "Khí tự nhiên Henry Hub (NYMEX)", "nl"),
    ("ICE_RC", "robusta", "Cà phê robusta (ICE London)", "cp"),
]
# Nguon ngoai CFTC: ICE Futures Europe (robusta Combined, Brent chi tuong lai), LME (MiFID II COTR, tuong lai + quyen chon quy delta)
SRC = {"ICE_RC": "icer", "ICE_B": "ice"}
# LME Commitments of Traders: tep xlsx moi tuan, vi the chot thu Sau, cong bo thu Ba (le thi thu Tu).
# Duong dan: /-/media/files/data/cotrs/<thu muc>/mifid-weekly-cotr-report--<ma>--<DDMMYYYY ngay cong bo>.xlsx
# (trang danh sach lme.com bi Cloudflare chan script, nhung tep xlsx tai thang duoc). Mau tep tuan hien tai co tu 2026.
LME_KIM = {"LME_CA": ("ca-copper", "ca"), "LME_AH": ("ah-aluminium", "ah"), "LME_ZS": ("zs-zinc", "zs"),
           "LME_NI": ("ni-nickel", "ni"), "LME_PB": ("pb-lead", "pb"), "LME_SN": ("sn-tin", "sn")}
LME_URL = "https://www.lme.com/-/media/files/data/cotrs/%s/mifid-weekly-cotr-report--%s--%s.xlsx"
LME_TUAN = 30
ICE_URL = "https://www.ice.com/publicdocs/futures/COTHist%d.csv"
# Tu 11/2026 ICE dua tep nam hien tai sang thu muc cot_report/automated (tep cu ngung o 03/11/2026).
# Doc ca 2 duong dan, duong dan moi doc sau nen ghi de khi trung tuan.
ICE_URLS = [ICE_URL, "https://www.ice.com/publicdocs/cot_report/automated/COTHist%d.csv"]
COT_ICE = {"oi": "Open_Interest_All", "pml": "Prod_Merc_Positions_Long_All", "pms": "Prod_Merc_Positions_Short_All",
           "swl": "Swap_Positions_Long_All", "sws": "Swap_Positions_Short_All", "mml": "M_Money_Positions_Long_All",
           "mms": "M_Money_Positions_Short_All", "orl": "Other_Rept_Positions_Long_All", "ors": "Other_Rept_Positions_Short_All",
           "nrl": "NonRept_Positions_Long_All", "nrs": "NonRept_Positions_Short_All"}
# cot trong tep CFTC (khong tieu de): 2 ngay, 3 ma HD, 7 OI, 8-9 nha SX long/short, 10-11 swap long/short,
# 13-14 quy dau co long/short, 16-17 to chuc khac long/short, 21-22 nho le long/short
COL = {"oi": 7, "pml": 8, "pms": 9, "swl": 10, "sws": 11, "mml": 13, "mms": 14, "orl": 16, "ors": 17, "nrl": 21, "nrs": 22}
# trang hien thi cua tung nhom
TRANG = {"ns": 299, "kl": 300, "nlcn": 301, "vb": 111, "nl": 302}
TEN_NHOM = {"ns": "nông sản", "kl": "kim loại", "nlcn": "nguyên liệu công nghiệp", "vb": "vàng, bạc", "nl": "năng lượng"}


def _rows(text):
    for r in csv.reader(io.StringIO(text)):
        if len(r) > 22 and r[3].strip()[:1].isdigit():
            yield r


def tai(old=None):
    """{ma: {ngay: {truong: so}}}; old = doi tuong da ghi lan truoc (de noi tiep chuoi LME)."""
    ma = {c for c, *_ in SP}
    out = {}
    nam = datetime.date.today().year
    nguon = []
    for y in (nam - 2, nam - 1, nam):
        try:
            r = requests.get("https://www.cftc.gov/files/dea/history/fut_disagg_txt_%d.zip" % y, headers=UA, timeout=180)
            r.raise_for_status()
            z = zipfile.ZipFile(io.BytesIO(r.content))
            nguon.append(z.read(z.namelist()[0]).decode("latin-1"))
        except Exception:  # noqa  nam hien tai co the chua co tep dau nam
            if y != nam:
                raise
    r = requests.get("https://www.cftc.gov/dea/newcot/f_disagg.txt", headers=UA, timeout=120)
    r.raise_for_status()
    nguon.append(r.content.decode("latin-1"))
    for text in nguon:
        for r in _rows(text):
            c = r[3].strip()
            if c not in ma:
                continue
            d = r[2].strip()[:10]
            try:
                out.setdefault(c, {})[d] = {k: int(float(r[i].strip() or 0)) for k, i in COL.items()}
            except ValueError:
                continue
    rc, brent = {}, {}
    try:
        rc, brent = ice_tai()
    except Exception as e:  # noqa  ICE loi thi van ghi phan CFTC
        print("ICE loi:", str(e)[:150])
    try:
        them_iandm(rc)
    except Exception as e:  # noqa
        print("I&M robusta loi:", str(e)[:150])
    if rc:
        out["ICE_RC"] = rc
    if brent:
        out["ICE_B"] = brent
    try:
        out.update(lme_tai(old))
    except Exception as e:  # noqa  LME loi thi van ghi phan con lai
        print("LME loi:", str(e)[:150])
    return out


def ice_tai():
    """(robusta, brent): {ngay: {truong: so}}.
    Robusta London: Futures and Options (Combined), cung chuan voi so I&M Smith.
    Brent: chi hop dong tuong lai (FutOnly), cung chuan voi WTI cua CFTC (Futures Only)."""
    rc, br = {}, {}
    nam = datetime.date.today().year
    for url in [u % y for y in (nam - 2, nam - 1, nam) for u in ICE_URLS]:
        r = requests.get(url, headers=UA, timeout=120)
        if r.status_code != 200:
            continue
        dong = list(csv.reader(io.StringIO(r.text)))
        if not dong or "FutOnly_or_Combined" not in [x.strip() for x in dong[0]]:
            continue
        cot = {x.strip(): i for i, x in enumerate(dong[0])}
        for x in dong[1:]:
            if len(x) < len(cot):
                continue
            loai = x[cot["FutOnly_or_Combined"]].strip()
            if "Robusta Coffee" in x[0] and loai == "Combined":
                dich = rc
            elif x[0].strip().startswith("ICE Brent Crude Futures -") and loai == "FutOnly":
                dich = br
            else:
                continue
            d = datetime.datetime.strptime(x[cot["As_of_Date_Form_MM/DD/YYYY"]].strip(), "%m/%d/%Y").date().isoformat()
            dich[d] = {k: int(float(x[cot[t]].strip() or 0)) for k, t in COT_ICE.items()}
    return rc, br


def lme_doc(data):
    """Doc 1 tep COTR LME (xlsx) -> (ngay chot, {truong: so}).
    Nhom MiFID: quy dau tu (Investment Funds) ~ quy dau co; doanh nghiep thuong mai (Commercial Undertakings)
    ~ nha san xuat, thuong mai; cong ty dau tu, ngan hang (Investment Firms or credit institutions) dat o o swap;
    to chuc tai chinh khac + doanh nghiep co nghia vu phat thai dat o o to chuc khac. Khong co nhom nho le."""
    import openpyxl
    # read_only=True chi doc duoc cot A (tep LME khai bao sai kich thuoc bang)
    ws = openpyxl.load_workbook(io.BytesIO(data), data_only=True).worksheets[0]
    hang = [list(r) for r in ws.iter_rows(values_only=True)]
    ngay = None
    for r in hang[:6]:
        v = r[0] if r else None
        if isinstance(v, datetime.datetime):
            ngay = v.date().isoformat()
        elif isinstance(v, str) and len(v) == 10 and v[4] == "-" and v[7] == "-":
            ngay = v
        if ngay:
            break
    tong = None
    for r in hang:
        if len(r) > 12 and r[2] == "Total" and isinstance(r[3], (int, float)):
            tong = r
            break
    if not ngay or not tong:
        raise RuntimeError("tep LME khong dung mau")
    n = [float(x or 0) for x in tong[3:13]]
    v = {"swl": n[0], "sws": n[1], "mml": n[2], "mms": n[3], "orl": n[4] + n[8], "ors": n[5] + n[9],
         "pml": n[6], "pms": n[7]}
    v = {k: int(round(x)) for k, x in v.items()}
    v["oi"] = int(round(n[0] + n[2] + n[4] + n[6] + n[8]))
    v["nrl"] = v["nrs"] = None
    return ngay, v


def lme_tai(old=None):
    """{LME_xx: {ngay: {truong: so}}}: noi tiep chuoi da luu (old) va tai cac tuan con thieu, toi da LME_TUAN tuan."""
    out = {c: {} for c in LME_KIM}
    od = (old or {}).get("d") or {}
    khoa = {c: k for c, k, *_ in SP}
    truong = ("oi", "mml", "mms", "pml", "pms", "swl", "sws", "orl", "ors", "nrl", "nrs")
    for c in LME_KIM:
        x = od.get(khoa[c]) or {}
        for i, d in enumerate(x.get("d") or []):
            out[c][d] = {f: (x.get(f) or [None] * (i + 1))[i] for f in truong}
    hom_nay = datetime.date.today()
    thu6 = hom_nay - datetime.timedelta(days=(hom_nay.weekday() - 4) % 7)
    cu = max((max(v) for v in out.values() if v), default="")
    tuan = [thu6 - datetime.timedelta(weeks=w) for w in range(LME_TUAN)]
    tuan = [f for f in tuan if f.isoformat() > cu and f + datetime.timedelta(days=4) <= hom_nay]
    for f in sorted(tuan):
        for lech in (4, 5, 3, 6, 7):          # thu Ba, thu Tu, thu Hai, thu Nam, thu Sau tuan sau
            p = f + datetime.timedelta(days=lech)
            if p > hom_nay:
                break
            ds = p.strftime("%d%m%Y")
            r = requests.get(LME_URL % (LME_KIM["LME_CA"][0], "ca", ds), headers=UA, timeout=60)
            if r.status_code != 200 or not r.content.startswith(b"PK"):
                continue
            for c, (tm, m) in LME_KIM.items():
                rr = r if c == "LME_CA" else requests.get(LME_URL % (tm, m, ds), headers=UA, timeout=60)
                if rr.status_code != 200 or not rr.content.startswith(b"PK"):
                    continue
                try:
                    d, v = lme_doc(rr.content)
                    out[c][d] = v
                except Exception as e:  # noqa
                    print("LME", c, ds, str(e)[:100])
            break
    return {c: v for c, v in out.items() if v}


TRANG_TK = 1884  # du-lieu-ton-kho-ca-phe, khoa im.cot do job iandm_ca_phe ghi (I&M Smith cho phep 30/10/2026)


def them_iandm(rc):
    """ICE ngung cap nhat tep COTHist tu 06/11/2026: cac tuan sau tuan ICE cuoi cung lay vi the rong
    quy dau co tu bao cao I&M Smith (chi co so rong, cac nhom khac de None)."""
    im = (wp.load(TRANG_TK).get("im") or {}).get("cot") or []
    cuoi = max(rc) if rc else ""
    for p in im:
        if len(p) >= 3 and p[2] == "mm" and p[0] > cuoi:
            rc[p[0]] = {"mm": int(p[1]), "nguon": "im"}


def dung(raw):
    obj = {"asof": "", "sp": [], "d": {}}
    for c, k, ten, nhom in SP:
        s = raw.get(c)
        if not s:
            continue
        ds = sorted(s)
        moc = (datetime.date.fromisoformat(ds[-1]) - datetime.timedelta(days=NGAY_GIU)).isoformat()
        ds = ds[-TUAN:] if len(ds) > TUAN and ds[-TUAN] < moc else [d for d in ds if d >= moc]
        g = lambda f: [s[d].get(f) for d in ds]  # noqa
        obj["sp"].append([k, ten, nhom])
        obj["d"][k] = {"d": ds, "oi": g("oi"), "mml": g("mml"), "mms": g("mms"), "pml": g("pml"), "pms": g("pms"),
                       "swl": g("swl"), "sws": g("sws"), "orl": g("orl"), "ors": g("ors"), "nrl": g("nrl"), "nrs": g("nrs")}
        if c == "ICE_RC":
            # vi the rong quy dau co cho moi tuan (ICE hoac I&M) + danh sach tuan lay tu I&M Smith
            obj["d"][k]["mm"] = [s[d]["mm"] if "mm" in s[d] else s[d]["mml"] - s[d]["mms"] for d in ds]
            obj["d"][k]["im"] = [d for d in ds if s[d].get("nguon") == "im"]
        if c in SRC or c in LME_KIM:
            obj["d"][k]["src"] = SRC.get(c, "lme")
        if c[0].isdigit():   # ngay chot CFTC (thu Ba); LME chot thu Sau nen khong tinh vao asof
            obj["asof"] = max(obj["asof"], ds[-1])
    cftc = [c for c, *_ in SP if c[0].isdigit()]
    co = [c for c, *_ in SP if c[0].isdigit() and raw.get(c)]
    if len(co) < len(cftc) - 3:
        raise RuntimeError("COT thieu nhieu hop dong CFTC (%d/%d)" % (len(co), len(cftc)))
    return obj


def tim_trang(s):
    base = wp._cfg()[0] + "/index.php/wp-json/wp/v2/pages"
    r = s.get(base, params={"slug": SLUG, "status": "publish,draft", "context": "edit", "_fields": "id"}, timeout=60)
    r.raise_for_status()
    if r.json():
        return r.json()[0]["id"], False
    c = s.post(base, json={"title": "Dữ liệu COT", "slug": SLUG, "status": "publish",
                           "content": '<!-- wp:html -->\n<pre id="gd-data" style="display:none">{}</pre>\n<!-- /wp:html -->'}, timeout=60)
    if c.status_code >= 400:
        raise RuntimeError("Tao trang du lieu COT loi %d: %s" % (c.status_code, c.text[:200]))
    return c.json()["id"], True


def khoi(nhom):
    """Khoi HTML+JS hien thi COT cho mot nhom (khong dung ky tu va)."""
    nguon = {"kl": "CFTC, LME", "nl": "CFTC, ICE"}.get(nhom, "CFTC")
    return KHOI.replace("Vị thế COT (CFTC)", "Vị thế COT (%s)" % nguon).replace("__NHOM__", nhom).replace("__TEN__", TEN_NHOM[nhom])


def chen_khoi(notes):
    for nhom, pid in TRANG.items():
        raw = wp.get_raw(pid)
        if 'id="gdcot-%s"' % nhom in raw:
            continue
        wp.backup_raw(pid, raw)
        wp.set_raw(pid, raw.rstrip() + "\n\n" + khoi(nhom))
        notes.append("chen khoi COT trang %d" % pid)


def run(dry=False):
    if not wp.enabled():
        raise RuntimeError("Thieu WP_URL/WP_USER/WP_APP_PASSWORD")
    pid, moi = tim_trang(wp._sess())
    old = {}
    if not moi:
        try:
            old = wp.load(pid)
        except RuntimeError:
            old = {}
    obj = dung(tai(old))
    lme_d = (obj["d"].get("dong_lme") or {}).get("d") or ["-"]
    notes = ["COT tuan %s, %d hop dong, LME %s" % (obj["asof"], len(obj["sp"]), lme_d[-1])]
    if dry:
        return "(thu) " + notes[0]
    if old == obj:
        notes.append("khong doi")
        chen_khoi(notes)
        return "; ".join(notes)
    wp.save(pid, obj)
    notes.append("ghi trang %d%s" % (pid, " (moi tao)" if moi else ""))
    chen_khoi(notes)
    return "; ".join(notes)


def run_dry():
    return run(dry=True)


KHOI = r'''<!-- wp:heading -->
<h2 class="wp-block-heading" id="cot-__NHOM__">Vị thế COT (CFTC): __TEN__</h2>
<!-- /wp:heading -->

<!-- wp:html -->
<style>
.gdcot{font-family:inherit;color:#222;margin:8px 0 24px}
.gdcot .c-sub{font-size:13px;color:#666;margin:0 0 10px;line-height:1.5}
.gdcot .c-box{border:1px solid #e6dede;border-radius:10px;padding:14px;background:#fff}
.gdcot .c-row{display:flex;flex-wrap:wrap;gap:8px;margin:0 0 10px}
.gdcot .c-row button{border:1px solid #d9d2d2;background:#fff;color:#222;border-radius:999px;padding:6px 13px;font-size:14px;cursor:pointer;font-family:inherit}
.gdcot .c-row button.on{background:#c00000;border-color:#c00000;color:#fff;font-weight:600}
.gdcot .c-sum{font-size:14px;line-height:1.6;margin:6px 0 10px}
.gdcot svg{width:100%;height:auto;display:block}
.gdcot .c-lg{display:flex;flex-wrap:wrap;gap:6px 14px;font-size:13px;margin:6px 0}
.gdcot .c-lg b{width:11px;height:11px;border-radius:3px;display:inline-block;margin-right:5px;vertical-align:-1px}
.gdcot .c-tw{overflow-x:auto}
.gdcot table{border-collapse:collapse;width:100%;font-size:14px;min-width:560px}
.gdcot th,.gdcot td{padding:6px 8px;border-bottom:1px solid #eee;text-align:right;white-space:nowrap}
.gdcot th:first-child,.gdcot td:first-child{text-align:left}
.gdcot th{background:#faf7f7;font-weight:600;color:#444}
.gdcot .up{color:#0a7a3d}.gdcot .dn{color:#c00000}
.gdcot .c-note{font-size:13px;color:#666;margin:8px 0 0;line-height:1.55}
</style>
<div class="gdcot" id="gdcot-__NHOM__">
<p class="c-sub" data-r="sub">Báo cáo Commitments of Traders của Ủy ban Giao dịch Hàng hóa Tương lai Mỹ (CFTC). Từ 16/12/2026 CFTC công bố 2 kỳ mỗi tuần: số liệu chốt thứ Hai công bố tối thứ Tư, số liệu chốt thứ Tư công bố tối thứ Sáu (giờ Mỹ, tức sáng thứ Năm và sáng thứ Bảy giờ Việt Nam). Vị thế ròng = mua trừ bán, đơn vị hợp đồng.</p>
<div class="c-box">
<div class="c-row" data-r="btn"></div>
<p class="c-sum" data-r="sum">Đang tải số liệu…</p>
<div data-r="ch"></div>
<div class="c-lg" data-r="lg"><span><b style="background:#2f6db3"></b>Quỹ đầu cơ (Managed Money) ròng</span><span><b style="background:#8a8080"></b>Nhà sản xuất, thương mại ròng</span><span><b style="background:#e0a100"></b>Swap dealer ròng</span></div>
<div class="c-tw" data-r="tb"></div>
<p class="c-note" data-r="note">Quỹ đầu cơ (Managed Money): quỹ đầu tư, CTA, thường theo xu hướng giá. Nhà sản xuất, thương mại: doanh nghiệp sản xuất, chế biến, kinh doanh hàng thật, thường bán để phòng hộ. Vị thế ròng của quỹ đầu cơ ở mức cực trị (rất cao hoặc rất thấp so với 2 năm) thường đi kèm rủi ro đảo chiều.</p>
</div>
</div>
<script>
(function(){
var NH="__NHOM__",K=null,R=document.getElementById("gdcot-"+NH);if(!R){return}
function Q(k){return R.querySelector('[data-r="'+k+'"]')}
function nf(n){return Number(n).toLocaleString("vi-VN")}
function sg(n){return (n>0?"+":"")+nf(n)}
function cl(n){return n>0?"up":(n<0?"dn":"")}
function dm(s){return s.slice(8,10)+"/"+s.slice(5,7)+"/"+s.slice(0,4)}
function df(a,b){return a.map(function(v,k){return (v==null||b[k]==null)?null:v-b[k]})}
function nn(a){return a.filter(function(v){return v!=null})}
var IMS="I"+String.fromCharCode(38)+"M Smith";
fetch("/index.php/wp-json/wp/v2/pages?slug=du-lieu-cot").then(function(r){return r.json()}).then(function(a){
var doc=new DOMParser().parseFromString(a[0].content.rendered,"text/html");var D=JSON.parse(doc.getElementById("gd-data").textContent);
var SP=D.sp.filter(function(s){return K?K.indexOf(s[0])>=0:s[2]===NH});
if(K){SP.sort(function(p,q){return K.indexOf(p[0])-K.indexOf(q[0])})}
if(!SP.length){Q("sum").textContent="Chưa có số liệu COT cho nhóm này.";return}
var cur=SP[0][0],SUB=Q("sub").innerHTML,NOTE=Q("note").innerHTML;
var SUBR="Cà phê robusta: báo cáo Commitments of Traders của ICE Futures Europe (gồm hợp đồng tương lai và quyền chọn), số liệu chốt thứ Ba, công bố tối thứ Sáu (sáng thứ Bảy giờ Việt Nam). Vị thế ròng = mua trừ bán, đơn vị lô 10 tấn.";
var NOTER=NOTE+' Nguồn: <a href="https://www.ice.com/report/122" target="_blank" rel="noopener">ICE Futures Europe, Commitments of Traders</a>. Các tuần ICE chưa công bố: vị thế ròng quỹ đầu cơ theo báo cáo thị trường cà phê của <a href="https://www.iandmsmith.com/" target="_blank" rel="noopener">'+IMS+'</a>.';
var SUBB="Dầu Brent: báo cáo Commitments of Traders của ICE Futures Europe (chỉ hợp đồng tương lai, cùng chuẩn với WTI của CFTC), số liệu chốt thứ Ba, công bố tối thứ Sáu (sáng thứ Bảy giờ Việt Nam). Vị thế ròng = mua trừ bán, đơn vị lô 1.000 thùng.";
var NOTEB=NOTE+' Nguồn: <a href="https://www.ice.com/report/122" target="_blank" rel="noopener">ICE Futures Europe, Commitments of Traders</a>.';
var SUBL="Kim loại LME: báo cáo Commitments of Traders của Sở Giao dịch Kim loại London (LME) theo quy định MiFID II, gồm hợp đồng tương lai và quyền chọn (quy đổi delta), số liệu chốt thứ Sáu, công bố thứ Ba tuần sau. Vị thế ròng = mua trừ bán, đơn vị lô (đồng, nhôm, kẽm, chì 25 tấn; niken 6 tấn; thiếc 5 tấn).";
var NOTEL='Nhóm theo MiFID II, khác cách chia của CFTC: quỹ đầu tư (Investment Funds) gần với quỹ đầu cơ; doanh nghiệp thương mại (Commercial Undertakings) là nhà sản xuất, chế biến, kinh doanh kim loại; công ty đầu tư, ngân hàng (Investment Firms, Credit Institutions) gồm cả bên tạo lập thị trường. LME không có nhóm nhỏ lẻ. Vị thế ròng của quỹ ở mức cực trị thường đi kèm rủi ro đảo chiều. Nguồn: <a href="https://www.lme.com/market-data/reports-and-data/commitments-of-traders" target="_blank" rel="noopener">LME Commitments of Traders Report</a>.';
var LG=Q("lg").innerHTML,LGL='<span><b style="background:#2f6db3"></b>Quỹ đầu tư ròng</span><span><b style="background:#8a8080"></b>Doanh nghiệp thương mại ròng</span><span><b style="background:#e0a100"></b>Công ty đầu tư, ngân hàng ròng</span>';
function btn(){var b=Q("btn");b.innerHTML="";SP.forEach(function(s){var e=document.createElement("button");e.type="button";e.textContent=s[1];if(s[0]===cur){e.className="on"}e.onclick=function(){cur=s[0];btn();ve()};b.appendChild(e)})}
function ve(){
var x=D.d[cur],sr=x.src||(cur==="robusta"?"icer":""),lme=sr==="lme",dv=lme?"lô":"hợp đồng",qd=lme?"quỹ đầu tư":"quỹ đầu cơ";
Q("sub").innerHTML=sr==="icer"?SUBR:(sr==="ice"?SUBB:(lme?SUBL:SUB));Q("note").innerHTML=sr==="icer"?NOTER:(sr==="ice"?NOTEB:(lme?NOTEL:NOTE));Q("lg").innerHTML=lme?LGL:LG;
var n=x.d.length,i=n-1,t=SP.filter(function(s){return s[0]===cur})[0][1],IM=x.im||[];
var mm=x.mm||df(x.mml,x.mms),pm=df(x.pml,x.pms),sw=df(x.swl,x.sws);
var j=i;while(j>0){if(x.oi[j]!=null){break}j--}
var j0=j-1;while(j0>0){if(x.oi[j0]!=null){break}j0--}
var mmn=nn(mm),mx=Math.max.apply(null,mmn),mn=Math.min.apply(null,mmn),pct=mx===mn?50:Math.round((mm[i]-mn)/(mx-mn)*100);
var s="Số liệu chốt "+dm(x.d[i])+": "+qd+" "+(mm[i]>=0?"mua ròng ":"bán ròng ")+nf(Math.abs(mm[i]))+" "+dv+" "+t+(i>0?" (kỳ trước "+sg(mm[i]-mm[i-1])+")":"");
s+=", nằm ở mức "+pct+"% trong biên độ "+(n>=100?"2 năm":n+" tuần có số liệu")+" (0% là thấp nhất, 100% là cao nhất).";
if(IM.indexOf(x.d[i])>=0){s+=" Số tuần này theo "+IMS+", chỉ có vị thế ròng của quỹ đầu cơ; bảng chi tiết các nhóm bên dưới là tuần ICE gần nhất "+dm(x.d[j])+"."}
else{s+=(lme?" Doanh nghiệp thương mại ròng ":" Nhà sản xuất, thương mại ròng ")+sg(pm[i])+". Tổng "+(lme?"vị thế mở ":"hợp đồng mở ")+nf(x.oi[i])+(i>0?" ("+sg(x.oi[i]-x.oi[i-1])+")":"")+"."}
Q("sum").textContent=s;
var W=Q("ch").getBoundingClientRect().width||700;if(W>860){W=860}var H=W<600?220:280,L=W<600?50:62,Rr=8,T=10,B=26,pw=W-L-Rr,ph=H-T-B;
var all=nn(mm.concat(pm,sw)),hi=Math.max.apply(null,all),lo=Math.min.apply(null,all);if(lo>0){lo=0}if(hi<0){hi=0}
var sp=(hi-lo)/4,p=Math.pow(10,Math.floor(Math.log(sp)/Math.LN10)),st=Math.ceil(sp/p)*p;hi=Math.ceil(hi/st)*st;lo=Math.floor(lo/st)*st;
function Y(v){return T+(hi-v)/(hi-lo)*ph}function X(k){return L+(k+0.5)/n*pw}
var o='<svg viewBox="0 0 '+W+' '+H+'" xmlns="http://www.w3.org/2000/svg" font-size="11" fill="#555">';
for(var g=lo;g<=hi+st/2;g+=st){o+='<line x1="'+L+'" x2="'+(W-Rr)+'" y1="'+Y(g).toFixed(1)+'" y2="'+Y(g).toFixed(1)+'" stroke="'+(g===0?"#999":"#eee")+'"/><text x="'+(L-5)+'" y="'+(Y(g)+4).toFixed(1)+'" text-anchor="end">'+(Math.abs(g)>=1000?nf(Math.round(g/1000))+"K":nf(g))+'</text>'}
var bw=Math.max(1,pw/n-1);mm.forEach(function(v,k){if(v==null){return}var y1=Y(Math.max(v,0)),y2=Y(Math.min(v,0));o+='<rect x="'+(X(k)-bw/2).toFixed(1)+'" y="'+y1.toFixed(1)+'" width="'+bw.toFixed(1)+'" height="'+Math.max(0.5,y2-y1).toFixed(1)+'" fill="#2f6db3" opacity="0.85"><title>'+dm(x.d[k])+": "+sg(v)+(IM.indexOf(x.d[k])>=0?" ("+IMS+")":"")+'</title></rect>'});
function ln(a,c){var d="",up=true;a.forEach(function(v,k){if(v==null){up=true;return}d+=(up?"M":"L")+X(k).toFixed(1)+" "+Y(v).toFixed(1)+" ";up=false});return '<path d="'+d+'" fill="none" stroke="'+c+'" stroke-width="1.6"/>'}
o+=ln(pm,"#8a8080")+ln(sw,"#e0a100");
[0,Math.floor(n/2),n-1].forEach(function(k){o+='<text x="'+X(k).toFixed(1)+'" y="'+(H-8)+'" text-anchor="'+(k===0?"start":(k===n-1?"end":"middle"))+'">'+dm(x.d[k])+'</text>'});
Q("ch").innerHTML=o+"</svg>";
var rows=lme?[["Quỹ đầu tư (Investment Funds)",x.mml,x.mms],["Doanh nghiệp thương mại",x.pml,x.pms],["Công ty đầu tư, ngân hàng",x.swl,x.sws],["Tổ chức tài chính khác",x.orl,x.ors]]:[["Quỹ đầu cơ (Managed Money)",x.mml,x.mms],["Nhà sản xuất, thương mại",x.pml,x.pms],["Swap dealer",x.swl,x.sws],["Tổ chức khác",x.orl,x.ors],["Nhỏ lẻ (không báo cáo)",x.nrl,x.nrs]];
rows=rows.filter(function(r){return r[1][j]!=null});
var h=j<i?'<p class="c-note" style="margin:4px 0 6px">Chi tiết theo nhóm, tuần ICE gần nhất '+dm(x.d[j])+':</p>':'';
h+='<table><tr><th>Nhóm</th><th>Mua</th><th>Bán</th><th>Ròng</th><th>Thay đổi ròng so với kỳ trước</th><th>% hợp đồng mở</th></tr>';
rows.forEach(function(r){var nt=r[1][j]-r[2][j],nt0=r[1][j0]-r[2][j0];h+="<tr><td>"+r[0]+"</td><td>"+nf(r[1][j])+"</td><td>"+nf(r[2][j])+'</td><td class="'+cl(nt)+'">'+sg(nt)+'</td><td class="'+cl(nt-nt0)+'">'+sg(nt-nt0)+"</td><td>"+(x.oi[j]?Math.round((r[1][j]+r[2][j])/2/x.oi[j]*100):0)+"%</td></tr>"});
Q("tb").innerHTML=h+"</table>"}
btn();ve();var rz;window.addEventListener("resize",function(){clearTimeout(rz);rz=setTimeout(ve,150)})
}).catch(function(){Q("sum").textContent="Chưa tải được số liệu COT, bạn vui lòng tải lại trang."})})();
</script>
<!-- /wp:html -->
'''

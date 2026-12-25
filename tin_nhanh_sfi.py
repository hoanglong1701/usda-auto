"""Tin nhanh tu Telegram SFI (Saigon Futures) len web GDHH247.

Chay 15 phut/lan tren GitHub Actions (workflow tin-nhanh-sfi.yml). Doc tin moi trong 2 nhom Telegram
cua anh Long ("SFI Thong tin FA", "SFI - Bao cao hang hoa"; SFI cho phep dung tu 27/11/2026),
loc tin hang hoa va vi mo quan trong, gop moi chuyen muc thanh 1 bai cho moi luot va dang ngay.

Secrets can co: TG_API_ID, TG_API_HASH, TG_SESSION (StringSession tao bang tao_session_telegram.py tren may
anh Long), WP_URL, WP_USER, WP_APP_PASSWORD. Thieu TG_* thi thoat binh thuong, khong bao loi.
Chi DOC Telegram: khong gui tin, khong danh dau gi them.
"""
import os
import re
import json
import html
import asyncio
import hashlib
import datetime

import requests

import wp

STATE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "tin_nhanh_sfi.json")
# ten nhom (so khop theo phan dau ten). 30/11/2026 them nhom "SFI Thông tin Nông sản + NLCN".
NHOM = ["SFI Thông tin FA", "SFI - Báo cáo hàng hóa", "SFI Thông tin Nông sản"]
VN = datetime.timezone(datetime.timedelta(hours=7))
NGUON = "SFI (Saigon Futures)"

CAT = {"Kim loại": 4, "Nông sản": 5, "Năng lượng": 6, "Nguyên liệu công nghiệp": 13, "NLCN": 13,
       "Nguyên liệu CN": 13, "USDA Flash Sales": 5}
TEN_CAT = {4: "Kim loại", 5: "Nông sản", 6: "Năng lượng", 7: "Vĩ mô", 13: "Nguyên liệu công nghiệp"}
TAG = re.compile(r"\[([^\[\]]{2,40})\]\s*")

def _kw(s):
    """tu khoa nguyen tu (khong khop giua tu: 'ngô' khong khop 'ngôn', 'đường' khong khop 'con đường' van khop -> chap nhan)."""
    return re.compile(r"(?<!\w)(?:%s)(?!\w)" % s, re.I)


KW_NL = _kw(r"dầu(?! cọ| đậu| hướng dương)|dầu thô|khí đốt|khí tự nhiên|LNG|lọc dầu|Hormuz|OPEC\+?|tàu chở dầu|xăng|diesel|nhiên liệu")
KW_NS = _kw(r"ngũ cốc|lúa mì|ngô|đậu tương|khô đậu|Biển Đen|Odesa|gạo|phân bón|lúa gạo|kiều mạch|lúa mạch|yến mạch|"
            r"cải dầu|hướng dương|thu hoạch|vụ mùa|mùa vụ|cây trồng|thức ăn chăn nuôi|gia súc|USDA")
KW_KL = _kw(r"vàng|bạc|giá đồng|quặng đồng|mỏ đồng|sản lượng đồng|đồng LME|đồng COMEX|kim loại|nhôm|niken|thiếc|kẽm|quặng|"
            r"thép|quặng sắt|lithium")
KW_NLCN = _kw(r"cà phê|Arabica|Robusta|giá đường|đường thô|mía|bông|ca cao|dầu cọ|cao su")
KW_VM = _kw(r"Fed|FOMC|lãi suất|lạm phát|CPI|PCE|PMI|GDP|việc làm|thuế quan|thuế|Trung Quốc|USD|đồng đô la|"
            r"trái phiếu|Kho bạc|ECB|BOJ|BoJ|PBOC|Nhân dân tệ|suy thoái|ngân hàng trung ương")


def doc_state():
    try:
        with open(STATE, encoding="utf-8") as f:
            return json.load(f)
    except Exception:  # noqa
        return {}


def ghi_state(st):
    os.makedirs(os.path.dirname(STATE), exist_ok=True)
    with open(STATE, "w", encoding="utf-8") as f:
        json.dump(st, f, ensure_ascii=False, indent=1)


def so_vn(t):
    """89,270 -> 89.270 ; 0.31% -> 0,31% (SFI hay viet so kieu Anh)."""
    t = re.sub(r"(?<![\d.,])(\d{1,3}(?:,\d{3})+)(?![\d,])", lambda m: m.group(1).replace(",", "#"), t)
    t = re.sub(r"(?<![\d.])(\d+)\.(\d+)(?![\d.])", r"\1,\2", t)
    return t.replace("#", ".")


GEO = _kw(r"Iran|Israel|Ukraine|Nga|quân sự|tấn công|Bộ Ngoại giao|chiến tranh|Kashmir|Starlink|UAV|tên lửa|khủng bố")


def phan_loai(tag, text):
    if tag in CAT:
        # nhom Nong san + NLCN co luc gan nhan hang hoa cho tin chinh tri thuan tuy -> bo qua
        if GEO.search(text) and not any(k.search(text) for k in (KW_NS, KW_NLCN, KW_KL, KW_NL)):
            return None
        if CAT[tag] == 6 and KW_NLCN.search(text) and not re.search(r"dầu thô|Brent|WTI", text):
            return 13  # dau co gan nhan Nang luong
        return CAT[tag]
    if tag == "Vĩ mô" or tag == "Hàng hóa":
        for kw, c in ((KW_NLCN, 13), (KW_NS, 5), (KW_KL, 4)):
            if kw.search(text) and not KW_VM.search(text[:60]):
                return c
        return 7 if KW_VM.search(text) else None
    if tag == "Địa chính trị":
        if KW_NLCN.search(text):
            return 13
        if KW_NL.search(text):
            return 6
        if KW_NS.search(text):
            return 5
        return None
    # khong co nhan hoac nhan la (Viet Nam...): doan theo tu khoa
    for kw, c in ((KW_NLCN, 13), (KW_NL, 6), (KW_NS, 5), (KW_KL, 4)):
        if kw.search(text):
            return c
    return 7 if (tag and KW_VM.search(text)) else None


def tach(text):
    """Mot tin co the chua nhieu nhan '[A] ... [B] ...' -> [(nhan, noi dung)]."""
    text = text.strip()
    ms = list(TAG.finditer(text))
    if not ms:
        return [("", text)]
    out = []
    if ms[0].start() > 0 and text[:ms[0].start()].strip():
        out.append(("", text[:ms[0].start()].strip()))
    for i, m in enumerate(ms):
        end = ms[i + 1].start() if i + 1 < len(ms) else len(text)
        out.append((m.group(1).strip(), text[m.end():end].strip()))
    return out


SP_TAM = "§SP§"  # giu cho S&P qua cac buoc lam sach, cuoi cung thanh S&amp;P


def sach(t):
    t = so_vn(t)
    t = re.sub(r"S\s*&\s*P", SP_TAM, t)
    t = t.replace("&", " và ").replace("gd:", "gd :")
    t = re.sub(r"[ \t]+", " ", t)
    return t.strip()


BULLET = re.compile(r"^\s*(?:[•●▪◦*]\s*|[-–]\s+)")


def tieu_de(t):
    """Noi dung 1 tin -> (tieu de, [dong noi dung]). Dong dau ket thuc bang ':' (vd 'Ueda (BoJ):',
    'Bo truong ... cho biet:') thi ghep voi y dau tien phia sau de tieu de co nghia."""
    dong = [x.strip() for x in t.split("\n") if x.strip()]
    if not dong:
        return "", []
    # tin 1 dong co nhieu y '•' -> tach thanh nhieu dong
    if len(dong) == 1 and dong[0].count("•") >= 2:
        p = [x.strip() for x in dong[0].split("•")]
        dong = [p[0]] + ["• " + x for x in p[1:] if x]
    dong = [re.sub(r":\s*\.$", ":", x) for x in dong if x]
    dau, than = dong[0], dong[1:]
    if dau.endswith(":") and than:
        y = BULLET.sub("", than[0])
        m = re.match(r"(.{20,150}?[.;!?])(\s|$)", y)
        td = dau.rstrip(" :") + ": " + (m.group(1) if m else y)
    elif len(dau) > 170:
        m = re.match(r"(.{40,170}?[.;:!?])\s", dau)
        td = m.group(1) if m else dau
        if m:
            than = [dau[m.end():].strip()] + than
            dau = m.group(1)
    else:
        td = dau
    td = cat_ngan(td.rstrip(" .:;"), 160)
    return td, [dau] + than


def cat_ngan(t, n):
    if len(t) <= n:
        return t
    t = t[:n]
    return t[:t.rfind(" ")].rstrip(",;:") + "…"


async def lay_tin(st):
    from telethon import TelegramClient
    from telethon.sessions import StringSession

    api_id = int(os.environ["TG_API_ID"])
    # bo khoang trang, xuong dong, dau nhay lo dinh khi copy tu PowerShell (chuoi bi ngat dong)
    ses = re.sub(r"[\s\"'`=]+", "", os.environ["TG_SESSION"])
    ses += "=" * (-(len(ses) - 1) % 4)
    print("Do dai TG_SESSION:", len(ses), "(chuan ~353, bat dau bang 1:", ses[:1] == "1", ")")
    client = TelegramClient(StringSession(ses), api_id, os.environ["TG_API_HASH"].strip())
    await client.connect()
    if not await client.is_user_authorized():
        raise RuntimeError("TG_SESSION het han hoac bi thu hoi: tao lai bang tao_session_telegram.py")
    ids = st.setdefault("chat", {})
    if not all(n in ids for n in NHOM):
        async for d in client.iter_dialogs():
            for n in NHOM:
                if (d.name or "").startswith(n) and n not in ids:
                    ids[n] = d.id
    moi = []
    bay_gio = datetime.datetime.now(datetime.timezone.utc)
    for ten in NHOM:
        cid = ids.get(ten)
        if cid is None:
            print("Khong thay nhom:", ten)
            continue
        last = st.setdefault("last", {}).get(ten)
        kw = {"min_id": last, "reverse": True, "limit": 400} if last else {"limit": 60}
        top = last or 0
        async for m in client.iter_messages(cid, **kw):
            top = max(top, m.id)
            if not last and (bay_gio - m.date).total_seconds() > 3600:
                continue  # lan dau chi lay 60 phut gan nhat, tranh dang don
            if m.message:
                moi.append((ten, m.id, m.date, m.message))
        st["last"][ten] = top
    await client.disconnect()
    moi.sort(key=lambda x: x[2])
    return moi


def e(t):
    """escape HTML, khong de lai '&' nao ngoai S&amp;P."""
    t = html.escape(t, quote=False).replace("&amp;", " và ").replace("&lt;", "dưới ").replace("&gt;", "trên ")
    return re.sub(r"\s{2,}", " ", t).replace(SP_TAM, "S&amp;P")


def noi_dung_tin(v, dong):
    """v: datetime gio VN; dong: [dong dau, cac dong sau] -> HTML khoi Gutenberg (1 tin)."""
    noi = ['<!-- wp:paragraph -->\n<p><strong>Thời gian tin: %s (giờ VN)</strong> · Nguồn: %s</p>\n<!-- /wp:paragraph -->'
           % (v.strftime("%H:%M %d/%m/%Y"), NGUON)]
    ds, doan = [], []
    for x in dong:
        if BULLET.match(x):
            ds.append(BULLET.sub("", x))
        else:
            if ds:
                doan.append(("ul", ds)); ds = []
            doan.append(("p", x))
    if ds:
        doan.append(("ul", ds))
    for loai, x in doan:
        if loai == "p":
            noi.append("<!-- wp:paragraph -->\n<p>%s</p>\n<!-- /wp:paragraph -->" % e(cat_ngan(x, 1500)))
        else:
            li = "\n".join("<!-- wp:list-item -->\n<li>%s</li>\n<!-- /wp:list-item -->" % e(cat_ngan(y, 600)) for y in x)
            noi.append('<!-- wp:list -->\n<ul class="wp-block-list">' + li + "</ul>\n<!-- /wp:list -->")
    return "\n\n".join(noi)


def dang(cat, v, td, dong):
    """Dang 1 tin thanh 1 bai, ngay dang = gio tin."""
    s = wp._sess()
    base = wp._cfg()[0] + "/index.php/wp-json/wp/v2/posts"
    # chan dang trung: bai cung thoi diem (toi giay) va cung tieu de da co thi bo qua
    t = v.astimezone(datetime.timezone.utc)
    try:
        q = s.get(base, params={"after": (t - datetime.timedelta(seconds=2)).strftime("%Y-%m-%dT%H:%M:%SZ"),
                                "before": (t + datetime.timedelta(seconds=2)).strftime("%Y-%m-%dT%H:%M:%SZ"),
                                "per_page": 50, "_fields": "id,title", "status": "publish"}, timeout=30)
        if q.ok:
            k = lambda x: re.sub(r"\W+", "", html.unescape(re.sub(r"<[^>]+>", "", x)).lower())  # noqa: E731
            for b in q.json():
                if k(b["title"]["rendered"]) == k(html.unescape(e(td))):
                    print("Bo qua tin da co tren web:", b["id"], td[:60])
                    return b["id"]
    except Exception as ex:  # noqa: BLE001
        print("Khong kiem tra duoc trung:", ex)
    r = s.post(base, json={"title": e(td), "content": noi_dung_tin(v, dong), "status": "publish", "categories": [cat],
                           # web dat mui gio UTC: gui date_gmt (UTC), gui gio VN se thanh bai hen gio (future) +7h
                           "date_gmt": v.astimezone(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%S")}, timeout=60)
    r.raise_for_status()
    return r.json().get("id")


def main():
    if not all(os.environ.get(k) for k in ("TG_API_ID", "TG_API_HASH", "TG_SESSION")):
        print("Chua co TG_API_ID/TG_API_HASH/TG_SESSION: bo qua")
        return
    if not wp.enabled():
        raise RuntimeError("Thieu WP_URL/WP_USER/WP_APP_PASSWORD")
    st = doc_state()
    cu = dict(st.get("last", {}))
    tin = asyncio.run(lay_tin(st))
    da = list(st.get("hash", []))
    tap = set(da)
    ket = []
    try:
        for ten, mid, d, text in tin:
            v = d.astimezone(VN)
            for tag, nd in tach(text):
                nd = sach(nd)
                if len(nd) < 25:
                    continue
                c = phan_loai(tag, nd)
                if not c:
                    continue
                h = hashlib.md5(re.sub(r"\W+", "", nd.lower())[:200].encode()).hexdigest()[:12]
                if h in tap:
                    continue  # tin trung (nhieu nhom dang lai cung 1 tin)
                td, dong = tieu_de(nd)
                if not td:
                    continue
                pid = dang(c, v, td, dong)
                tap.add(h); da.append(h)
                ket.append("%s %s %s: %s" % (v.strftime("%H:%M"), TEN_CAT[c], pid, td))
                st["hash"] = da[-3000:]
                ghi_state(st)  # luu ngay sau moi bai: loi giua chung cung khong dang trung
    except Exception:
        st["last"] = cu  # chua dang het -> doc lai tu moc cu o luot sau (hash chan trung)
        st["hash"] = da[-3000:]
        ghi_state(st)
        raise
    st["hash"] = da[-3000:]
    st["luot"] = datetime.datetime.now(VN).strftime("%Y-%m-%d %H:%M")
    st["bai"] = (st.get("bai", []) + ket)[-200:]
    ghi_state(st)
    print("\n".join(ket) if ket else "Khong co tin moi can dang (%d tin doc)" % len(tin))


if __name__ == "__main__":
    main()

"""Cac mau khung anh bo sung (5-22) cho Ban tin hang ngay; ban_tin_anh.py goi qua PA_MOI.
Moi ham nhan (c, nen, lg) nhu pa1-pa4: c = thong so bt-anh, nen = anh nen Pexels, lg = logo. Tra ve anh RGB 1200x630.
5 con so lon; 6 dai tin truyen hinh; 7 bang gia ben trai; 8 khung vien giua anh; 9 anh tron; 10 trang bao;
11 o gia lon; 12 anh the nghieng; 13 duong cong; 14 dai anh xeo; 15 bang tin do; 16 the trang noi; 17 cat cheo;
18 bieu do thanh; 19 to lich; 20 den va anh kim; 21 anh bo goc hai cot; 22 luc giac.
"""
import glob
import math
import os
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageOps

import ban_tin_anh as b

W, H = 1200, 630
DO, DO_SAM, XANH, NAVY, XAM = b.DO, b.DO_SAM, b.XANH, b.NAVY, b.XAM
KEM, DEM = (250, 246, 240), (13, 20, 38)
XANH_SANG, DO_SANG = (74, 222, 128), (255, 120, 110)
_F = {}


def f(size, dam=True):
    """Be Vietnam Pro trong thu muc fonts/ (co du dau tieng Viet); thieu thi dung font cua ban_tin_anh."""
    k = (size, dam)
    if k not in _F:
        ten = "BeVietnamPro-%s.ttf" % ("Bold" if dam else "Medium")
        g = glob.glob(os.path.join(os.path.dirname(os.path.abspath(__file__)), "fonts", ten))
        _F[k] = ImageFont.truetype(g[0], size) if g else b.font(dam, size)
    return _F[k]


def vua(d, text, maxw, maxl, sizes):
    """Chon co chu lon nhat vua so dong; het co thi cat o dau cau gan nhat hoac them dau ba cham."""
    for s in sizes:
        ls = b.wrap(d, text, f(s), maxw)
        if len(ls) <= maxl:
            return f(s), s, ls
    ls = ls[:maxl]
    while ls[-1] and d.textlength(ls[-1] + "\u2026", font=f(s)) > maxw:
        ls[-1] = ls[-1].rsplit(" ", 1)[0]
    ls[-1] = ls[-1].rstrip(",;: ") + "\u2026"
    return f(s), s, ls


def viet(d, ls, ft, s, x, y, mau, giua=None, gian=1.26):
    for ln in ls:
        d.text((giua - d.textlength(ln, font=ft) / 2 if giua is not None else x, y), ln, font=ft, fill=mau)
        y += int(s * gian)
    return y


def pct(p, le=1):
    return ("%+.*f" % (le, p)).replace(".", ",").replace("-", "\u2212") + "%"


def tam_giac(d, x, y, k, p, mau):
    """Mui ten tang/giam ve bang hinh, khong phu thuoc font."""
    if p > 0:
        d.polygon([(x, y + k), (x + k, y + k), (x + k / 2, y)], fill=mau)
    elif p < 0:
        d.polygon([(x, y), (x + k, y), (x + k / 2, y + k)], fill=mau)
    else:
        d.rectangle((x, y + k * .4, x + k, y + k * .6), fill=mau)


def mau(p, sang=False):
    if p > 0:
        return XANH_SANG if sang else XANH
    return (DO_SANG if sang else DO) if p < 0 else ((210, 210, 210) if sang else XAM)


def logo(img, d, lg, x, y, r=0.38, phai=False, nen=True):
    l2 = lg.resize((int(lg.width * r / .62), int(lg.height * r / .62)), Image.LANCZOS)
    if phai:
        x -= l2.width
    if nen:
        d.rounded_rectangle((x - 12, y - 8, x + l2.width + 12, y + l2.height + 8), radius=10, fill=(255, 255, 255, 250))
    img.paste(l2, (int(x), int(y)))
    return l2


def phu(img, m, mau_phu):
    return Image.composite(Image.new("RGB", img.size, mau_phu), img, m)


def doc(w, h, ham):
    g = Image.new("L", (1, h))
    for y in range(h):
        g.putpixel((0, y), max(0, min(255, int(ham(y / h)))))
    return g.resize((w, h))


def ngang(w, h, ham):
    g = Image.new("L", (w, 1))
    for x in range(w):
        g.putpixel((x, 0), max(0, min(255, int(ham(x / w)))))
    return g.resize((w, h))


def day_gia(d, o, x, y, maxw, sang=True, co=24):
    """Hang gia mot dong: Ten  mui ten  %, tu thu nho cho vua."""
    for s in range(co, 13, -2):
        w = [d.textlength(t, font=f(s, False)) + s * 1.35 + d.textlength(pct(p), font=f(s)) + s * 1.5 for t, p in o]
        if sum(w) - s * 1.5 <= maxw:
            break
    for (t, p), cw in zip(o, w):
        d.text((x, y), t, font=f(s, False), fill="white" if sang else NAVY)
        x1 = x + d.textlength(t, font=f(s, False)) + s * .4
        tam_giac(d, x1, y + s * .42, s * .58, p, mau(p, sang))
        d.text((x1 + s * .85, y), pct(p), font=f(s), fill=mau(p, sang))
        x += cw


def pa5(c, nen, lg):
    """Con so lon: % cua mat hang chinh la tieu diem."""
    img = phu(b.cover(nen, W, H), ngang(W, H, lambda t: 238 - 170 * max(0, t - .35) / .65), DEM)
    img = phu(img, doc(W, H, lambda t: 150 * max(0, t - .7) / .3), DEM)
    d = ImageDraw.Draw(img, "RGBA")
    o = b.norm_o(c.get("o"))
    ten, p = o[0] if o else (c.get("nhom", ""), 0)
    logo(img, d, lg, W - 52, 40, phai=True)
    d.rectangle((0, 0, 12, H), fill=DO)
    d.text((64, 44), (c.get("nhom", "") + "  \u00b7  " + c.get("ngay", "")).upper(), font=f(23), fill=(255, 205, 170))
    d.text((64, 92), ten, font=f(44), fill="white")
    so = pct(p)
    tam_giac(d, 68, 194, 78, p, mau(p, True))
    d.text((172, 138), so, font=f(136), fill=mau(p, True))
    ft, s, ls = vua(d, c["tieu_de"], 960, 3, (39, 36, 33, 30))
    viet(d, ls, ft, s, 64, 338, "white")
    d.rectangle((64, H - 96, W - 64, H - 94), fill=(255, 255, 255, 90))
    day_gia(d, o[1:], 64, H - 74, W - 128)
    return img


def pa6(c, nen, lg):
    """Dai tin truyen hinh: anh ro phia tren, hai dai chu phia duoi."""
    img = b.cover(nen, W, H)
    img = phu(img, doc(W, H, lambda t: 130 * max(0, t - .3) / .7), (0, 0, 0))
    d = ImageDraw.Draw(img, "RGBA")
    logo(img, d, lg, 52, 38)
    ft, s, ls = vua(d, c["tieu_de"], W - 150, 3, (40, 37, 34, 31))
    cao = len(ls) * int(s * 1.26) + 44
    y1 = H - 62
    y0 = y1 - cao
    tag = "BẢN TIN " + c.get("nhom", "").upper()
    tw = d.textlength(tag, font=f(25))
    ng = c.get("ngay", "")
    d.polygon([(0, y0 - 54), (tw + 96, y0 - 54), (tw + 70, y0), (0, y0)], fill=DO)
    d.text((52, y0 - 46), tag, font=f(25), fill="white")
    nw = d.textlength(ng, font=f(23))
    d.polygon([(tw + 100, y0 - 54), (tw + nw + 164, y0 - 54), (tw + nw + 138, y0), (tw + 74, y0)], fill=(255, 255, 255, 240))
    d.text((tw + 116, y0 - 44), ng, font=f(23), fill=NAVY)
    d.rectangle((0, y0, W, y1), fill=(255, 255, 255, 246))
    d.rectangle((0, y0, 14, y1), fill=DO)
    viet(d, ls, ft, s, 52, y0 + 20, NAVY)
    d.rectangle((0, y1, W, H), fill=NAVY + (255,))
    day_gia(d, b.norm_o(c.get("o")), 52, y1 + 15, W - 104)
    return img


def pa7(c, nen, lg):
    """Bang gia: cot trang ben trai liet ke gia, anh va tieu de ben phai."""
    pw = 400
    img = b.cover(nen, W, H)
    img = phu(img, doc(W, H, lambda t: 40 + 200 * max(0, t - .25) / .75), (8, 12, 24))
    d = ImageDraw.Draw(img, "RGBA")
    d.rectangle((0, 0, pw, H), fill=(255, 255, 255, 255))
    d.rectangle((pw, 0, pw + 8, H), fill=DO)
    logo(img, d, lg, 40, 34, r=.42, nen=False)
    y = 156
    d.text((40, y), "BIẾN ĐỘNG TRONG PHIÊN", font=f(19), fill=XAM)
    o = b.norm_o(c.get("o"))
    y += 40
    ch = min(84, (H - y - 24) // max(1, len(o)))
    for i, (t, p) in enumerate(o):
        if i:
            d.line((40, y, pw - 40, y), fill=(226, 226, 226), width=2)
        st = 27
        while d.textlength(t, font=f(st, False)) > pw - 80 - 150 and st > 16:
            st -= 1
        d.text((40, y + ch / 2 - st * .72), t, font=f(st, False), fill=NAVY)
        tw = d.textlength(pct(p), font=f(29))
        d.text((pw - 40 - tw, y + ch / 2 - 21), pct(p), font=f(29), fill=mau(p))
        tam_giac(d, pw - 40 - tw - 28, y + ch / 2 - 8, 18, p, mau(p))
        y += ch
    x0 = pw + 56
    ft, s, ls = vua(d, c["tieu_de"], W - x0 - 48, 5, (42, 39, 36, 33, 30))
    y = H - 52 - len(ls) * int(s * 1.26)
    viet(d, ls, ft, s, x0, y, "white")
    tag = (c.get("nhom", "") + "  \u00b7  " + c.get("ngay", "")).upper()
    d.rounded_rectangle((x0, y - 60, x0 + d.textlength(tag, font=f(21)) + 36, y - 18), radius=6, fill=DO)
    d.text((x0 + 18, y - 54), tag, font=f(21), fill="white")
    return img


def pa8(c, nen, lg):
    """Khung vien: anh phu xanh than, chu canh giua trong khung manh."""
    img = ImageOps.colorize(ImageOps.grayscale(b.cover(nen, W, H)), (6, 12, 32), (190, 205, 235), mid=(38, 62, 118))
    img = phu(img, doc(W, H, lambda t: 105), (6, 12, 32))
    d = ImageDraw.Draw(img, "RGBA")
    d.rectangle((34, 34, W - 34, H - 34), outline=(255, 255, 255, 230), width=3)
    l2w = int(lg.width * .42 / .62)
    logo(img, d, lg, (W - l2w) / 2, 22, r=.42)
    ft, s, ls = vua(d, c["tieu_de"], W - 230, 4, (47, 43, 40, 37, 34, 31))
    cao = len(ls) * int(s * 1.28)
    y = 330 - cao / 2
    tag = c["nhan"].rstrip(":").upper()
    d.text(((W - d.textlength(tag, font=f(24))) / 2, y - 62), tag, font=f(24), fill=(255, 196, 120))
    y = viet(d, ls, ft, s, 0, y, "white", giua=W / 2, gian=1.28)
    d.rectangle((W / 2 - 50, y + 14, W / 2 + 50, y + 19), fill=DO)
    o = b.norm_o(c.get("o"))
    s = 24
    tong = W
    while s > 14:
        w = [d.textlength(t, font=f(s, False)) + s * 1.35 + d.textlength(pct(p), font=f(s)) + s * 1.5 for t, p in o]
        tong = sum(w) - s * 1.5
        if tong <= W - 150:
            break
        s -= 2
    day_gia(d, o, (W - tong) / 2, H - 92, W - 150, co=s)
    return img


def pa9(c, nen, lg):
    """Anh tron tren nen kem, vong cung do."""
    k = 3
    img = Image.new("RGB", (W, H), KEM)
    lop = Image.new("RGB", (W * k // 2, H * k // 2), KEM)
    q = ImageDraw.Draw(lop)
    r2 = lambda *a: tuple(v * k / 2 for v in a)
    q.ellipse(r2(690, -70, 1350, 590 + 70), fill=(243, 224, 214))
    q.ellipse(r2(728, -20, 1300, 552), fill=DO)
    img = lop.resize((W, H), Image.LANCZOS)
    dk = 540
    m = Image.new("L", (dk * k, dk * k), 0)
    ImageDraw.Draw(m).ellipse((0, 0, dk * k - 1, dk * k - 1), fill=255)
    img.paste(b.cover(nen, dk, dk), (758, 12), m.resize((dk, dk), Image.LANCZOS))
    d = ImageDraw.Draw(img, "RGBA")
    logo(img, d, lg, 64, 44, r=.40)
    d.text((60, 152), (c.get("nhom", "") + "  \u00b7  " + c.get("ngay", "")).upper(), font=f(22), fill=DO)
    ft, s, ls = vua(d, c["tieu_de"], 650, 6, (43, 40, 37, 34, 31, 28))
    viet(d, ls, ft, s, 60, 196, NAVY)
    d.rectangle((0, H - 74, W, H), fill=NAVY + (255,))
    d.rectangle((0, H - 80, W, H - 74), fill=DO)
    day_gia(d, b.norm_o(c.get("o")), 60, H - 55, W - 120)
    return img


def pa10(c, nen, lg):
    """Trang bao: dau bao, duong ke, anh va tieu de hai cot."""
    img = Image.new("RGB", (W, H), (252, 250, 245))
    d = ImageDraw.Draw(img, "RGBA")
    logo(img, d, lg, 60, 30, r=.40)
    t = "BẢN TIN " + c.get("nhom", "").upper()
    s = 36
    while d.textlength(t, font=f(s)) > 640 and s > 22:
        s -= 2
    d.text((W - 60 - d.textlength(t, font=f(s)), 28), t, font=f(s), fill=NAVY)
    ng = "Ngày " + c.get("ngay", "")
    d.text((W - 60 - d.textlength(ng, font=f(21, False)), 76), ng, font=f(21, False), fill=XAM)
    d.rectangle((60, 118, W - 60, 123), fill=NAVY + (255,))
    d.rectangle((60, 127, W - 60, 128), fill=NAVY + (255,))
    ph = b.cover(nen, 500, 372)
    img.paste(ph, (W - 560, 152))
    d.rectangle((W - 560, 152, W - 61, 523), outline=NAVY + (255,), width=2)
    ft, s, ls = vua(d, c["tieu_de"], 540, 7, (44, 41, 38, 35, 32, 29, 26))
    while len(ls) * int(s * 1.26) > 365 and s > 26:
        ft, s, ls = vua(d, c["tieu_de"], 540, 7, range(s - 2, 25, -2))
    cao = len(ls) * int(s * 1.26)
    viet(d, ls, ft, s, 60, 150 + (372 - cao) / 2, DEM)
    d.rectangle((60, 548, W - 60, 550), fill=DO)
    day_gia(d, b.norm_o(c.get("o")), 60, 566, W - 120, sang=False)
    return img


def pa11(c, nen, lg):
    """O gia lon: tieu de tren anh, hang o vuong gia mau xanh/do phia duoi."""
    img = b.cover(nen, W, H)
    img = phu(img, doc(W, H, lambda t: 175 + 45 * t), DEM)
    d = ImageDraw.Draw(img, "RGBA")
    logo(img, d, lg, 64, 42)
    tag = (c.get("nhom", "") + "  \u00b7  " + c.get("ngay", "")).upper()
    d.text((W - 60 - d.textlength(tag, font=f(23)), 56), tag, font=f(23), fill=(255, 205, 170))
    ft, s, ls = vua(d, c["tieu_de"], W - 120, 4, (47, 43, 40, 37, 34))
    cao = len(ls) * int(s * 1.27)
    viet(d, ls, ft, s, 60, 138 + max(0, (270 - cao) / 2), "white", gian=1.27)
    o = b.norm_o(c.get("o"))
    n = max(1, len(o))
    kc = 16
    ow = (W - 120 - kc * (n - 1)) / n
    y0, y1 = 432, H - 44
    for i, (t, p) in enumerate(o):
        x = 60 + i * (ow + kc)
        nen_o = XANH if p > 0 else (DO if p < 0 else XAM)
        d.rounded_rectangle((x, y0, x + ow, y1), radius=14, fill=nen_o)
        st = 24
        while d.textlength(t, font=f(st, False)) > ow - 28 and st > 14:
            st -= 1
        d.text((x + (ow - d.textlength(t, font=f(st, False))) / 2, y0 + 22), t, font=f(st, False), fill="white")
        sp = 44
        while d.textlength(pct(p), font=f(sp)) > ow - 28 and sp > 22:
            sp -= 2
        d.text((x + (ow - d.textlength(pct(p), font=f(sp))) / 2, y0 + 66), pct(p), font=f(sp), fill="white")
    return img


def pa12(c, nen, lg):
    """Anh the nghieng tren nen do sam co hoa tiet."""
    img = phu(Image.new("RGB", (W, H), DO_SAM), ngang(W, H, lambda t: 150 * t), (60, 4, 10))
    d = ImageDraw.Draw(img, "RGBA")
    for i in range(-H, W, 46):
        d.line((i, H, i + H, 0), fill=(255, 255, 255, 10), width=14)
    k = 2
    aw, ah = 470, 400
    the = Image.new("RGBA", ((aw + 32) * k, (ah + 70) * k), (255, 255, 255, 255))
    the.paste(b.cover(nen, aw * k, ah * k), (16 * k, 16 * k))
    q = ImageDraw.Draw(the)
    t = c.get("ngay", "")
    q.text((((aw + 32) * k - q.textlength(t, font=f(25 * k))) / 2, (ah + 20) * k), t, font=f(25 * k), fill=NAVY)
    the = the.rotate(-4, expand=True, resample=Image.BICUBIC)
    the = the.resize((the.width // k, the.height // k), Image.LANCZOS)
    vt = (W - the.width - 34, (H - the.height) // 2 - 8)
    bong = Image.new("L", (W, H), 0)
    bong.paste(the.getchannel("A").point(lambda v: v * 150 // 255), (vt[0] + 10, vt[1] + 14))
    img = phu(img, bong.filter(ImageFilter.GaussianBlur(14)), (20, 0, 4))
    img.paste(the.convert("RGB"), vt, the.getchannel("A"))
    d = ImageDraw.Draw(img, "RGBA")
    logo(img, d, lg, 64, 46)
    d.text((60, 146), ("Bản tin " + c.get("nhom", "")).upper(), font=f(23), fill=(255, 205, 170))
    ft, s, ls = vua(d, c["tieu_de"], 550, 7, (40, 37, 34, 31, 28, 26))
    viet(d, ls, ft, s, 60, 188, "white")
    o = b.norm_o(c.get("o"))[:4]
    d.rectangle((60, H - 128, 610, H - 126), fill=(255, 255, 255, 70))
    hai_hang(d, o, 60, H - 110, 550, co=25, cach=44, sang=True, n=2)
    return img


VANG_KIM, DEN = (222, 184, 108), (14, 14, 16)


def bang_gia(d, o, x, y, w, ch, co=25, sang=False):
    """Danh sach gia doc: ten ben trai, % ben phai, duong ke giua cac dong."""
    for i, (t, p) in enumerate(o):
        if i:
            d.line((x, y, x + w, y), fill=(255, 255, 255, 60) if sang else (222, 222, 226, 255), width=2)
        tw = d.textlength(pct(p), font=f(co))
        st = co - 1
        while d.textlength(t, font=f(st, False)) > w - tw - 40 and st > 13:
            st -= 1
        d.text((x, y + ch / 2 - st * .7), t, font=f(st, False), fill="white" if sang else NAVY)
        d.text((x + w - tw, y + ch / 2 - co * .7), pct(p), font=f(co), fill=mau(p, sang))
        tam_giac(d, x + w - tw - co, y + ch / 2 - co * .27, int(co * .62), p, mau(p, sang))
        y += ch


def hai_hang(d, o, x, y, maxw, co=24, cach=42, sang=False, n=3):
    """Gia xep hai hang, cung mot co chu."""
    def rong(h, s):
        return sum(d.textlength(t, font=f(s, False)) + d.textlength(pct(p), font=f(s)) + s * 2.85 for t, p in h) - s * 1.5
    h1, h2 = o[:n], o[n:]
    while co > 14 and max(rong(h1, co), rong(h2, co) if h2 else 0) > maxw:
        co -= 1
    day_gia(d, h1, x, y, 9999, sang=sang, co=co)
    day_gia(d, h2, x, y + cach, 9999, sang=sang, co=co)


def nhan_ngay(c):
    return (c.get("nhom", "") + "  \u00b7  " + c.get("ngay", "")).upper()


def mat_na(w, h, ve_hinh, k=3):
    """Mat na khu rang cua: ve_hinh(draw, k) ve o ti le k lan."""
    m = Image.new("L", (w * k, h * k), 0)
    ve_hinh(ImageDraw.Draw(m), k)
    return m.resize((w, h), Image.LANCZOS)


def vua_cao(d, text, maxw, cao, sizes, gian=1.26, nho=24):
    """Nhu vua() nhung gioi han theo chieu cao khung chu."""
    for s in list(sizes) + list(range(min(sizes) - 2, nho - 1, -2)):
        ls = b.wrap(d, text, f(s), maxw)
        if len(ls) * int(s * gian) <= cao:
            return f(s), s, ls
    return vua(d, text, maxw, max(1, cao // int(s * gian)), (s,))


def pa13(c, nen, lg):
    """Duong cong: tieu de tren nen xanh than, anh phia duoi, ranh gioi luon song."""
    img = b.cover(nen, W, H)

    def song(lech):
        return lambda q, k: q.polygon([(0, 0), (W * k, 0)] + [
            (x * k, (366 + lech + 34 * math.sin(x / W * math.pi * 1.7 + .5)) * k) for x in range(W, -1, -8)], fill=255)
    img.paste(DO, (0, 0), mat_na(W, H, song(12), 2))
    img.paste(DEM, (0, 0), mat_na(W, H, song(0), 2))
    img = phu(img, doc(W, H, lambda t: 190 * max(0, t - .76) / .24), (0, 0, 0))
    d = ImageDraw.Draw(img, "RGBA")
    logo(img, d, lg, W - 60, 38, phai=True)
    d.text((60, 54), nhan_ngay(c), font=f(23), fill=(255, 205, 170))
    ft, s, ls = vua_cao(d, c["tieu_de"], W - 130, 212, (44, 41, 38, 35, 32))
    viet(d, ls, ft, s, 60, 122 + (212 - len(ls) * int(s * 1.26)) / 2, "white")
    day_gia(d, b.norm_o(c.get("o")), 60, H - 54, W - 120, co=26)
    return img


def pa14(c, nen, lg):
    """Ba dai anh xeo ben phai, chu ben trai nen trang."""
    img = Image.new("RGB", (W, H), "white")

    def dai(q, k):
        for i in range(3):
            x = 130 + i * 168
            q.polygon([((x + 90) * k, 0), ((x + 242) * k, 0), ((x + 112) * k, H * k), ((x - 40) * k, H * k)], fill=255)
    img.paste(b.cover(nen, 620, H), (W - 620, 0), mat_na(620, H, dai, 2))
    d = ImageDraw.Draw(img, "RGBA")
    logo(img, d, lg, 60, 40, r=.42, nen=False)
    d.rectangle((60, 134, 130, 140), fill=DO)
    d.text((60, 156), nhan_ngay(c), font=f(21), fill=XAM)
    ft, s, ls = vua_cao(d, c["tieu_de"], 560, 310, (43, 40, 37, 34, 31, 28))
    viet(d, ls, ft, s, 60, 196, NAVY)
    o = b.norm_o(c.get("o"))
    hai_hang(d, o, 60, H - 100, 540)
    return img


def pa15(c, nen, lg):
    """Bang tin nong: dai do lon giua anh."""
    img = phu(b.cover(nen, W, H), doc(W, H, lambda t: 60 + 130 * abs(t - .5)), (0, 0, 0))
    d = ImageDraw.Draw(img, "RGBA")
    ft, s, ls = vua(d, c["tieu_de"], W - 150, 4, (46, 43, 40, 37, 34))
    cao = len(ls) * int(s * 1.27) + 56
    y0 = 330 - cao / 2
    d.rectangle((0, y0, W, y0 + cao), fill=(176, 4, 10, 238))
    d.rectangle((0, y0 - 8, W, y0 - 4), fill=(255, 255, 255, 235))
    d.rectangle((0, y0 + cao + 4, W, y0 + cao + 8), fill=(255, 255, 255, 235))
    viet(d, ls, ft, s, 0, y0 + 24, "white", giua=W / 2, gian=1.27)
    logo(img, d, lg, 56, 38)
    t = nhan_ngay(c)
    tw = d.textlength(t, font=f(22))
    d.rounded_rectangle((W - tw - 92, 42, W - 52, 86), radius=22, fill=(0, 0, 0, 165))
    d.text((W - tw - 72, 48), t, font=f(22), fill="white")
    d.rectangle((0, H - 66, W, H), fill=(0, 0, 0, 185))
    day_gia(d, b.norm_o(c.get("o")), 56, H - 49, W - 112)
    return img


def pa16(c, nen, lg):
    """The trang noi ben trai tren anh day mau."""
    img = b.cover(nen, W, H)
    kh = (56, 56, 706, H - 56)
    bong = Image.new("L", (W, H), 0)
    ImageDraw.Draw(bong).rounded_rectangle((kh[0] + 6, kh[1] + 12, kh[2] + 6, kh[3] + 12), radius=24, fill=170)
    img = phu(img, bong.filter(ImageFilter.GaussianBlur(18)), (0, 0, 0))
    d = ImageDraw.Draw(img, "RGBA")
    d.rounded_rectangle(kh, radius=24, fill=(255, 255, 255, 255))
    logo(img, d, lg, 92, 84, r=.40, nen=False)
    t = c.get("ngay", "")
    tw = d.textlength(t, font=f(20))
    d.rounded_rectangle((670 - tw - 28, 92, 670, 130), radius=19, fill=DO)
    d.text((670 - tw - 14, 97), t, font=f(20), fill="white")
    d.text((92, 164), ("Bản tin " + c.get("nhom", "")).upper(), font=f(21), fill=DO)
    ft, s, ls = vua_cao(d, c["tieu_de"], 574, 262, (39, 36, 33, 30, 28, 26))
    viet(d, ls, ft, s, 92, 200, NAVY)
    o = b.norm_o(c.get("o"))
    d.rectangle((92, H - 158, 670, H - 156), fill=(226, 226, 230))
    hai_hang(d, o, 92, H - 142, 574, co=22, cach=40)
    return img


def pa17(c, nen, lg):
    """Cat cheo: anh phia tren, mang do va xanh than phia duoi."""
    img = b.cover(nen, W, H)
    img.paste(DO, (0, 0), mat_na(W, H, lambda q, k: q.polygon([(0, 300 * k), (W * k, 190 * k), (W * k, H * k), (0, H * k)], fill=255), 2))
    img.paste(DEM, (0, 0), mat_na(W, H, lambda q, k: q.polygon([(0, 322 * k), (W * k, 206 * k), (W * k, H * k), (0, H * k)], fill=255), 2))
    d = ImageDraw.Draw(img, "RGBA")
    logo(img, d, lg, 56, 38)
    t = nhan_ngay(c)
    d.text((W - 60 - d.textlength(t, font=f(22)), 262), t, font=f(22), fill=(255, 205, 170))
    ft, s, ls = vua_cao(d, c["tieu_de"], W - 130, 184, (42, 39, 36, 33, 30))
    viet(d, ls, ft, s, 60, 342 + (184 - len(ls) * int(s * 1.26)) / 2, "white")
    d.rectangle((60, H - 82, W - 60, H - 80), fill=(255, 255, 255, 70))
    day_gia(d, b.norm_o(c.get("o")), 60, H - 62, W - 120)
    return img


def pa18(c, nen, lg):
    """Bieu do thanh: do dai thanh theo % thay doi."""
    img = Image.new("RGB", (W, H), (247, 248, 250))
    img.paste(phu(b.cover(nen, W, 250), ngang(W, 250, lambda t: 225 - 120 * t), DEM), (0, 0))
    d = ImageDraw.Draw(img, "RGBA")
    d.text((60, 34), nhan_ngay(c), font=f(21), fill=(255, 205, 170))
    ft, s, ls = vua_cao(d, c["tieu_de"], W - 330, 160, (38, 35, 32, 29, 27))
    viet(d, ls, ft, s, 60, 74, "white")
    logo(img, d, lg, W - 60, 34, phai=True)
    d.rectangle((0, 250, W, 256), fill=DO)
    o = b.norm_o(c.get("o"))
    d.text((60, 270), "Thay đổi so với phiên trước (%)", font=f(19, False), fill=XAM)
    m = max([abs(p) for _, p in o] + [.01])
    y0 = 306
    ch = min(70, (H - 20 - y0) / max(1, len(o)))
    st = 24
    while max([d.textlength(t, font=f(st, False)) for t, _ in o] + [0]) > 210 and st > 14:
        st -= 1
    am, duong = any(p < 0 for _, p in o), any(p >= 0 for _, p in o)
    x0, x9 = 290 + 110 * am, W - 60 - 110 * duong
    lon_am = max([-p for _, p in o if p < 0] + [0])
    lon_duong = max([p for _, p in o if p >= 0] + [0])
    dv = (x9 - x0) / max(.01, lon_am + lon_duong)
    truc = x0 + lon_am * dv
    for i, (t, p) in enumerate(o):
        y = y0 + i * ch
        d.text((60, y + ch / 2 - st * .7), t, font=f(st, False), fill=NAVY)
        dai = max(5, abs(p) * dv)
        x1, x2 = (truc, truc + dai) if p >= 0 else (truc - dai, truc)
        bh = min(32, ch * .62)
        d.rectangle((x1, y + ch / 2 - bh / 2, x2, y + ch / 2 + bh / 2), fill=mau(p))
        tw = d.textlength(pct(p), font=f(22))
        d.text((x2 + 12 if p >= 0 else x1 - 12 - tw, y + ch / 2 - 16), pct(p), font=f(22), fill=mau(p))
    d.line((truc, y0, truc, y0 + ch * len(o)), fill=(120, 126, 138), width=2)
    return img


def pa19(c, nen, lg):
    """To lich: khoi ngay lon mau do ben trai, anh va tieu de ben phai."""
    img = Image.new("RGB", (W, H), "white")
    cw = 300
    img.paste(b.cover(nen, W - cw, 300), (cw, 0))
    d = ImageDraw.Draw(img, "RGBA")
    d.rectangle((0, 0, cw, H), fill=DO)
    ng, th, na = (c.get("ngay", "") + "//").split("/")[:3]

    def giua(t, y, ft, m):
        d.text(((cw - d.textlength(t, font=ft)) / 2, y), t, font=ft, fill=m)
    giua("BẢN TIN NGÀY", 48, f(23), (255, 220, 205))
    giua(ng, 66, f(150), "white")
    giua("THÁNG " + th.lstrip("0"), 262, f(33), "white")
    giua(na, 308, f(25, False), (255, 220, 205))
    d.rectangle((50, 362, cw - 50, 364), fill=(255, 255, 255, 120))
    for i, t in enumerate(b.wrap(d, c.get("nhom", "").upper(), f(24), cw - 50)):
        giua(t, 384 + i * 32, f(24), "white")
    logo(img, d, lg, (cw - int(lg.width * .38 / .62)) / 2, H - 92)
    ft, s, ls = vua_cao(d, c["tieu_de"], W - cw - 100, 218, (40, 37, 34, 31, 29, 27))
    viet(d, ls, ft, s, cw + 50, 318 + (222 - len(ls) * int(s * 1.26)) / 2, NAVY)
    d.rectangle((cw + 50, H - 76, W - 50, H - 74), fill=(222, 222, 226))
    day_gia(d, b.norm_o(c.get("o")), cw + 50, H - 58, W - cw - 100, sang=False)
    return img


def pa20(c, nen, lg):
    """Den va anh kim: vien anh kim, anh mo dan ben phai."""
    img = Image.new("RGB", (W, H), DEN)
    img.paste(b.cover(nen, 700, H), (W - 700, 0), ngang(700, H, lambda t: 235 * min(1, t / .75)))
    img = phu(img, doc(W, H, lambda t: 235 * max(0, t - .68) / .32), DEN)
    d = ImageDraw.Draw(img, "RGBA")
    d.rectangle((26, 26, W - 26, H - 26), outline=VANG_KIM, width=2)
    for x, y, a, q in ((26, 26, 1, 1), (W - 26, 26, -1, 1), (26, H - 26, 1, -1), (W - 26, H - 26, -1, -1)):
        d.line((x, y, x + 60 * a, y), fill=VANG_KIM, width=8)
        d.line((x, y, x, y + 60 * q), fill=VANG_KIM, width=8)
    logo(img, d, lg, 76, 66)
    d.text((72, 160), nhan_ngay(c), font=f(22), fill=VANG_KIM)
    ft, s, ls = vua_cao(d, c["tieu_de"], 640, 296, (45, 42, 39, 36, 33, 30, 28), gian=1.27)
    viet(d, ls, ft, s, 72, 202 + (300 - len(ls) * int(s * 1.27)) / 2, "white", gian=1.27)
    day_gia(d, b.norm_o(c.get("o")), 72, H - 92, W - 150)
    return img


def pa21(c, nen, lg):
    """Anh bo goc phia tren, phia duoi chia hai cot: tieu de va danh sach gia."""
    img = Image.new("RGB", (W, H), (238, 241, 246))
    img.paste(b.cover(nen, W - 72, 268), (36, 36),
              mat_na(W - 72, 268, lambda q, k: q.rounded_rectangle((0, 0, (W - 72) * k, 268 * k), radius=26 * k, fill=255)))
    d = ImageDraw.Draw(img, "RGBA")
    logo(img, d, lg, 72, 62)
    t = nhan_ngay(c)
    tw = d.textlength(t, font=f(22))
    d.rounded_rectangle((60, 280, 60 + tw + 48, 328), radius=24, fill=DO)
    d.text((84, 288), t, font=f(22), fill="white")
    ft, s, ls = vua_cao(d, c["tieu_de"], 680, 244, (42, 39, 36, 33, 30, 28))
    viet(d, ls, ft, s, 60, 344 + (250 - len(ls) * int(s * 1.26)) / 2, NAVY)
    o = b.norm_o(c.get("o"))
    d.rounded_rectangle((784, 328, W - 36, H - 30), radius=22, fill=(255, 255, 255, 255))
    ch = min(56, (H - 30 - 328 - 20) / max(1, len(o)))
    bang_gia(d, o, 812, 328 + (H - 30 - 328 - ch * len(o)) / 2, W - 36 - 28 - 812, ch, co=24)
    return img


def pa22(c, nen, lg):
    """Anh luc giac tren nen xanh than co hoa tiet to ong."""
    img = phu(Image.new("RGB", (W, H), (24, 44, 92)), ngang(W, H, lambda t: 200 - 150 * t), DEM)
    d = ImageDraw.Draw(img, "RGBA")

    def lg6(cx, cy, r, k=1):
        return [((cx + r * math.sin(a * math.pi / 3)) * k, (cy + r * math.cos(a * math.pi / 3)) * k) for a in range(6)]
    for cx, cy, r in ((690, 60, 62), (640, 590, 80), (1165, 40, 90), (730, 500, 34), (800, 28, 30)):
        d.line(lg6(cx, cy, r) + lg6(cx, cy, r)[:1], fill=(255, 255, 255, 46), width=3)
    img.paste(DO, (0, 0), mat_na(W, H, lambda q, k: q.polygon(lg6(930, 282, 272, k), fill=255), 2))
    img.paste((255, 255, 255), (0, 0), mat_na(W, H, lambda q, k: q.polygon(lg6(930, 282, 256, k), fill=255), 2))
    ph = Image.new("RGB", (W, H))
    ph.paste(b.cover(nen, 520, 520), (670, 22))
    img.paste(ph, (0, 0), mat_na(W, H, lambda q, k: q.polygon(lg6(930, 282, 246, k), fill=255), 2))
    d = ImageDraw.Draw(img, "RGBA")
    logo(img, d, lg, 64, 44)
    d.text((60, 142), nhan_ngay(c), font=f(21), fill=(255, 205, 170))
    ft, s, ls = vua_cao(d, c["tieu_de"], 590, 350, (42, 39, 36, 33, 30, 28))
    viet(d, ls, ft, s, 60, 184, "white")
    d.rectangle((0, H - 66, W, H), fill=(8, 13, 28, 235))
    day_gia(d, b.norm_o(c.get("o")), 60, H - 49, W - 120)
    return img


PA_MOI = {i: globals()["pa%d" % i] for i in range(5, 23)}

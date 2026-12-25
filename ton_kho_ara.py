"""Tim so ton kho Arabica chung nhan tren san ICE trong cac bai Safras e Mercado 12 ngay gan nhat.

Chay tren may anh Long trong tac vu 6h:  python -X utf8 ton_kho_ara.py
Chi doc, in ra cac viec JSON {"loai": "ton_kho_ara", ...} de dan vao goi Boi canh; dang_bai.py kiem tra lai truoc khi ghi.
Hai kieu cau: "na posicao de 22 de dezembro de 2026 estao em 450.707 sacas ..., com queda de 16.044 sacas" (cho ca so hom truoc)
va "estoques ... atingiram 452.281 sacas ... na quarta-feira".
"""
import datetime
import html
import json
import re
import requests

API = "https://safras.com.br/wp-json/wp/v2/posts"
THANG = {m: i + 1 for i, m in enumerate(
    "janeiro fevereiro março abril maio junho julho agosto setembro outubro novembro dezembro".split())}
THU = {"segunda": 0, "terça": 1, "quarta": 2, "quinta": 3, "sexta": 4}
SO = r"(\d{2,3}\.\d{3}|\d\.\d{3}\.\d{3})"
BANG = re.compile(r"posição de (\d{1,2})\S? de (\w+) de (\d{4}) estão em " + SO + r" sacas(?: de 60 quilos)?"
                  r"(?:, com (queda|baixa|recuo|alta|aumento|avanço|elevação) de ([\d.]+) sacas)?", re.I)
CAU = re.compile(r"estoques(?P<g>[^.]*?)(?:atingi\w+|subiram para|caíram para|recuaram para|chegaram a|somavam apenas|somavam|estão em)"
                 r" (?:apenas )?" + SO + r" sacas(?: de 60 quilos)?,? na (segunda|terça|quarta|quinta|sexta)-feira", re.I)


def so(t):
    return int(t.replace(".", ""))


def phien_truoc(d):
    d -= datetime.timedelta(days=1)
    while d.weekday() > 4:
        d -= datetime.timedelta(days=1)
    return d


def doc(chu, dang):
    """Noi dung bai (chu thuan) + ngay dang -> [(ngay ton kho, so bao)]."""
    ra = []
    for m in BANG.finditer(chu):
        try:
            d = datetime.date(int(m.group(3)), THANG[m.group(2).lower()], int(m.group(1)))
        except (KeyError, ValueError):
            continue
        v = so(m.group(4))
        ra.append((d, v))
        if m.group(5):
            dau = 1 if m.group(5).lower() in ("queda", "baixa", "recuo") else -1
            ra.append((phien_truoc(d), v + dau * so(m.group(6))))
    for m in CAU.finditer(chu):
        if "origem" in m.group("g"):  # chi rieng ca phe Brazil trong kho
            continue
        lui = (dang.weekday() - THU[m.group(3).lower()]) % 7
        ra.append((dang - datetime.timedelta(days=lui), so(m.group(2))))
    return [(d, v) for d, v in ra if d.weekday() < 5 and 0 <= (dang - d).days <= 7 and 50000 <= v <= 3000000]


def lay(hom_nay=None):
    hom_nay = hom_nay or datetime.date.today()
    tu = (hom_nay - datetime.timedelta(days=12)).isoformat() + "T00:00:00"
    r = requests.get(API, timeout=30, headers={"User-Agent": "Mozilla/5.0"},
                     params={"search": "café", "per_page": 100, "after": tu, "_fields": "date,link,content"})
    r.raise_for_status()
    co = {}
    for x in r.json():
        chu = " ".join(html.unescape(re.sub(r"<[^>]+>", " ", x["content"]["rendered"])).split())
        for d, v in doc(chu, datetime.date.fromisoformat(x["date"][:10])):
            co.setdefault(d.isoformat(), {}).setdefault(v, x["link"])
    viec = []
    for d in sorted(co):
        if len(co[d]) > 1:
            print("BO QUA %s: hai so khac nhau %s" % (d, sorted(co[d])))
            continue
        v, link = next(iter(co[d].items()))
        viec.append({"loai": "ton_kho_ara", "ngay": d, "bao": v, "nguon": "Safras e Mercado", "link": link})
    return viec


if __name__ == "__main__":
    try:
        ds = lay()
        print("CO %d SO" % len(ds) if ds else "KHONG CO SO MOI")
        for v in ds:
            print(json.dumps(v, ensure_ascii=False))
    except Exception as e:  # noqa
        print("LOI SAFRAS: %s" % str(e)[:200])

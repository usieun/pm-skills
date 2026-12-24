#!/usr/bin/env python3
"""spec.json -> 화면설계서 SVG (A4 가로 비율 1403x992, 한 장 = 파일 하나. 표가 길면 _2, _3으로 이어진다)
사용: python3 build_spec.py spec.json [출력폴더]"""
import base64, glob, json, os, re, shutil, struct, subprocess, sys
from html import escape

FONT = "Pretendard, 'Noto Sans KR', 'Noto Sans CJK KR', sans-serif"
INK, GRAY, RED, YELLOW, WHITE, GRID = "#111111", "#808080", "#D63B3B", "#F5BE2E", "#FFFFFF", "#555555"
PW, PH = 1403, 992
BX, BY, BW, BH = 42, 174, 594, 760               # 왼쪽 화면 영역
TX, TOP, BOTTOM = 660, 168, 934                  # 오른쪽 표 영역
COLS = (54, 360, 114, 174)                       # No / Description / Type / Display Condition
HEADS = ("No", "Description", "Type", "Display Condition")
TW, PAD, NAME, BODY = sum(COLS), 10, 16, 15      # 표 폭, 안쪽 여백, 항목 이름·본문 글자 크기
HEAD_H, TITLE_H, GAP, BADGE = 30, 42, 22, 24
warn = []


def die(m): sys.exit("오류: " + m)


# --- 글자 ---
def width(s, size, bold=False):
    """글자 폭 추정(px). SVG는 자동 줄바꿈이 없어 직접 나눈다."""
    w = 0
    for ch in s:
        if ord(ch) > 0x1100: w += .93
        elif ch in "MWmw@%": w += .92
        elif ch.isupper(): w += .69
        elif ch.isdigit(): w += .59
        elif ch in " .,:;'|!il()[]": w += .32
        else: w += .57
    return w * size * (1.04 if bold else 1)


def wrap(s, w, size, bold=False):
    out = []
    for para in str(s).split("\n"):
        cur = ""
        for word in para.split(" "):
            t = f"{cur} {word}" if cur else word
            if width(t, size, bold) <= w: cur = t; continue
            if cur: out.append(cur)
            cur = ""
            for ch in word:                       # 한 단어가 칸보다 길 때만 글자 단위로 나눈다
                if cur and width(cur + ch, size, bold) > w: out.append(cur); cur = ""
                cur += ch
        out.append(cur)
    return out


def text(x, y, s, size, bold=False, c=INK, anchor="start"):
    """y는 글자의 세로 중심."""
    return (f'<text x="{x:g}" y="{y + size * .35:.1f}" font-family="{FONT}" font-size="{size}" '
            f'font-weight="{700 if bold else 400}" fill="{c}" text-anchor="{anchor}">{escape(str(s))}</text>')


def rect(x, y, w, h, fill="none", stroke="none", name=""):
    i = f' id="{escape(name)}"' if name else ""
    return f'<rect{i} x="{x:g}" y="{y:g}" width="{w:g}" height="{h:g}" fill="{fill}" stroke="{stroke}"/>'


def line(x1, y1, x2, y2, c=INK, w=1):
    return f'<line x1="{x1:g}" y1="{y1:g}" x2="{x2:g}" y2="{y2:g}" stroke="{c}" stroke-width="{w}"/>'


def fit(s, w, size, what):
    if width(s, size, True) > w: warn.append(f"{what}이(가) 칸보다 깁니다. 줄이세요: {s}")
    return s


# --- 표 ---
def parts(r):
    """행 하나의 칸별 (글자, 크기, 굵기) 줄 목록과 높이"""
    n = [(t, NAME, True) for t in wrap(r["name"], COLS[1] - PAD * 2, NAME, True)]
    if r.get("detail"): n += [(t, BODY, False) for t in wrap(r["detail"], COLS[1] - PAD * 2, BODY)]
    cells = [[(str(r["no"]), BODY, False)], n] + [[(t, BODY, False) for t in wrap(r[k], COLS[i] - PAD * 2, BODY)]
                                                  for k, i in (("type", 2), ("cond", 3))]
    return cells, max(sum(z * 1.34 for _, z, _ in c) for c in cells) + 11


def height(r): return parts(r)[1]


def table(y, title, rows):
    o = [f'<g id="{title}">', text(TX, y + 16, title, 25, True)]
    y += TITLE_H; top = y
    o.append(rect(TX, y, TW, HEAD_H, INK)); x = TX
    for h, w in zip(HEADS, COLS): o.append(text(x + w / 2, y + HEAD_H / 2, h, 15, True, WHITE, "middle")); x += w
    y += HEAD_H
    for r in rows:
        cells, h = parts(r); x = TX
        o.append(f'<g id="{escape(str(r["no"]) + " " + r["name"])}">')
        for i, (c, w) in enumerate(zip(cells, COLS)):
            ty = y + (h - sum(z * 1.34 for _, z, _ in c)) / 2
            for t, z, b in c:
                o.append(text(x + PAD if i == 1 else x + w / 2, ty + z * .67, t, z, b, INK, "start" if i == 1 else "middle")); ty += z * 1.34
            x += w
        o.append("</g>"); y += h; o.append(line(TX, y, TX + TW, y, GRID))
    x = TX
    for w in (0,) + COLS: x += w; o.append(line(x, top, x, y, GRID))
    return "".join(o) + "</g>", y + GAP


def paginate(v):
    pages, cur, y, base = [], [], TOP, TITLE_H + HEAD_H
    for title, key in (("Information", "info"), ("Control", "control")):
        rest = list(v.get(key, []))
        while rest:
            if cur and y + base + height(rest[0]) > BOTTOM: pages.append(cur); cur, y = [], TOP
            take, h = [], base
            while rest and (not take or y + h + height(rest[0]) <= BOTTOM): h += height(rest[0]); take.append(rest.pop(0))
            cur.append((title, take)); y += h + GAP
    return pages + [cur]


# --- 화면 이미지 ---
def load(path, uid):
    """(폭, 높이, k배로 (x, y)에 놓는 함수). SVG는 풀어 넣어 피그마에서 편집할 수 있게 한다."""
    if path.lower().endswith(".svg"):
        s = open(path, encoding="utf-8").read()
        tag = re.search(r"<svg[^>]*>", s) or die(f"{path}: SVG가 아닙니다")
        m = re.search(r"\bviewBox=[\"']([^\"']+)", tag[0]) or die(f"{path}: viewBox가 없습니다")
        x0, y0, w, h = map(float, re.split(r"[ ,]+", m[1].strip()))
        inner = re.sub(r"</svg>\s*$", "", s[tag.end():])
        # 여러 화면을 합칠 때 그라데이션·클립의 id가 섞이지 않게 한다
        for i in set(re.findall(r"url\([\"']?#([^)\"']+)", inner) + re.findall(r"href=[\"']#([^\"']+)", inner)):
            e = re.escape(i)
            inner = re.sub(rf"(\bid=[\"']){e}([\"'])", rf"\g<1>{uid}-{i}\2", inner)
            inner = re.sub(rf"(url\([\"']?#){e}(?=[)\"'])", rf"\g<1>{uid}-{i}", inner)
            inner = re.sub(rf"(href=[\"']#){e}([\"'])", rf"\g<1>{uid}-{i}\2", inner)
        fill = re.search(r'\bfill="[^"]*"', tag[0])
        return w, h, lambda x, y, k, n: (f'<g id="{escape(n)}" {fill[0] if fill else ""} transform="translate({x - x0 * k:g} {y - y0 * k:g}) scale({k:.5f})">{inner}</g>')
    b = open(path, "rb").read()
    if b[:4] != b"\x89PNG": die(f"{path}: PNG 또는 SVG만 지원합니다")
    w, h = struct.unpack(">II", b[16:24]); d = base64.b64encode(b).decode()
    return w, h, lambda x, y, k, n: (f'<image id="{escape(n)}" x="{x:g}" y="{y:g}" width="{w * k:g}" height="{h * k:g}" href="data:image/png;base64,{d}"/>'
                                     + rect(x, y, w * k, h * k, "none", GRAY))


def badge(vid, r, control, x, y, placed):
    d = BADGE
    for px, py, pn in placed:
        if abs(px - x) < d and abs(py - y) < d: warn.append(f"{vid}: 번호 {pn}와(과) {r['no']}이(가) 겹칩니다. side나 dx·dy로 옮기세요")
    placed.append((x, y, r["no"]))
    shape = rect(x - d / 2, y - d / 2, d, d, YELLOW) if control else f'<circle cx="{x:g}" cy="{y:g}" r="{d / 2:g}" fill="{RED}"/>'
    return f'<g id="번호 {r["no"]}">{shape}{text(x, y, r["no"], 13, True, INK if control else WHITE, "middle")}</g>'


def screens(v, base):
    """왼쪽 영역: 화면은 왼쪽, 이 뷰에서 뜨는 팝업은 오른쪽 여백에 세로로. 넘치면 같은 비율로 줄인다."""
    pops, fw = v.get("popups", []), v.get("frame_width", 375)
    items = []                                    # (id, 이름, 기준 폭, 기준 높이, 원본 폭, 그리는 함수)
    for i, q in enumerate([v] + pops):
        w, h, draw = load(os.path.join(base, q["image"]), f"s{i}")
        f = q.get("frame_width", fw) if i else fw
        items.append((q["id"] if i else None, q["name"], f, f * h / w, w, draw))
    pad, gap, first = 36, 42, items[0]
    k = (BH - 48) / first[3]
    if pops:
        k = min(k, (BW - pad * 2 - gap) / (first[2] + max(i[2] for i in items[1:])),
                (BH - 48 - 48 * len(pops)) / sum(i[3] for i in items[1:]))
    else: k = min(k, (BW - pad * 2) / first[2])
    if first[2] * k < 200: warn.append(f"{v['id']}: 화면이 너무 작게 들어갑니다. 팝업 수를 줄이세요")
    x, y = (BX + pad if pops else BX + (BW - first[2] * k) / 2), BY + 24
    pos, o = {None: (x, y)}, [first[5](x, y, k * first[2] / first[4], first[1])]
    px, py = x + first[2] * k + gap, y
    for i in items[1:]:
        o.append(text(px, py + 8, i[1], 13, c=GRAY)); pos[i[0]] = (px, py + 26)
        o.append(i[5](px, py + 26, k * i[2] / i[4], i[1])); py += i[3] * k + 48
    placed = []; o.append('<g id="번호">')
    for key, ctl in (("info", False), ("control", True)):
        for r in v.get(key, []):
            if "box" not in r: warn.append(f"{v['id']} {r['no']} {r['name']}: box가 없어 화면에 번호를 못 붙였습니다"); continue
            if r.get("on") not in pos: die(f"{v['id']} {r['no']}: '{r['on']}' 팝업이 popups에 없습니다")
            ox, oy = pos[r.get("on")]; bx, by, w, h = r["box"]; g = (BADGE / 2 + 4) / k
            cx, cy = {"l": (bx - g, by + h / 2), "r": (bx + w + g, by + h / 2), "t": (bx + w / 2, by - g), "b": (bx + w / 2, by + h + g),
                      "tl": (bx, by), "tr": (bx + w, by)}[r.get("side", "r" if ctl else "l")]
            o.append(badge(v["id"], r, ctl, ox + (cx + r.get("dx", 0)) * k, oy + (cy + r.get("dy", 0)) * k, placed))
    return "".join(o) + "</g>"


def main():
    if len(sys.argv) < 2: die("사용법: build_spec.py spec.json [출력폴더]")
    out = sys.argv[2] if len(sys.argv) > 2 else "화면설계서"
    spec, base = json.load(open(sys.argv[1], encoding="utf-8")), os.path.dirname(os.path.abspath(sys.argv[1]))
    if os.path.isdir(out) and glob.glob(f"{out}/*.svg"): warn.append(f"{out}에 이전 SVG가 있었습니다. 지금 만든 목록에 없는 파일은 이전 결과입니다")
    os.makedirs(f"{out}/미리보기", exist_ok=True)
    no, ids, made = spec.get("start_page", 1), set(), []
    for v in spec["views"]:
        if v["id"] in ids: die(f"Screen ID가 겹칩니다: {v['id']}")
        ids.add(v["id"])
        for i, r in enumerate(v.get("info", [])): r["no"] = i + 1
        for i, r in enumerate(v.get("control", [])):
            if i > 25: die(f"{v['id']}: Control이 26개를 넘습니다. 뷰를 나누세요")
            r["no"] = chr(65 + i)
        pages, left = paginate(v), screens(v, base)
        for n, tabs in enumerate(pages):
            more = f" ({n + 1}/{len(pages)})" if len(pages) > 1 else ""
            o = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{PW}" height="{PH}" viewBox="0 0 {PW} {PH}">', rect(0, 0, PW, PH, WHITE, name="배경"),
                 '<g id="제목">', text(48, 45, fit(f"{v['section']}.  {v['name']}{more}", 1300, 36, "제목"), 36, True), line(48, 84, 258, 84, w=3), "</g>",
                 '<g id="화면 정보">'] + [line(12, y, PW - 12, y) for y in (102, 136)] + [line(x, 102, x, 136) for x in (186, 444, 654)]
            o += [text(99, 119, "Screen ID", 17, anchor="middle"), text(196, 119, fit(v["id"], 240, 17, "Screen ID"), 17, True),
                  text(549, 119, "Screen Path", 17, anchor="middle"), text(672, 119, fit(v["path"], 715, 17, "Screen Path"), 17), "</g>",
                  '<g id="화면">', rect(BX, BY, BW, BH, WHITE, INK, "화면 영역"), left, "</g>"]
            y = TOP
            for title, rows in tabs: t, y = table(y, title, rows); o.append(t)
            if y - GAP > BOTTOM + 1: warn.append(f"{v['id']}: 한 행이 너무 길어 표가 넘칩니다")
            if spec.get("footer"): o.append(text(1284, 962, spec["footer"], 15, c=GRAY, anchor="end"))
            o += [text(TX + TW, 962, no, 20, anchor="end"), "</svg>"]; no += 1
            name = re.sub(r'[\\/:*?"<>|\s]', "_", v["id"]) + (f"_{n + 1}" if n else "")
            open(f"{out}/{name}.svg", "w", encoding="utf-8").write("".join(o)); made.append(name)
    for name in made:
        if shutil.which("rsvg-convert"):
            subprocess.run(["rsvg-convert", "--unlimited", f"{out}/{name}.svg", "-o", f"{out}/미리보기/{name}.png"], check=True)
    if not shutil.which("rsvg-convert"): warn.append("rsvg-convert가 없어 미리보기를 만들지 못했습니다")
    print(f"뷰 {len(spec['views'])}개, {len(made)}장: " + ", ".join(n + ".svg" for n in made))
    for m in dict.fromkeys(warn): print("확인:", m)


if __name__ == "__main__":
    main()

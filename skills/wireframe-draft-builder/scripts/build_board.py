#!/usr/bin/env python3
"""시안과 피그마 보드를 같은 board.json으로 만든다. (wireframe-draft-builder와 wireframe-figma-builder가 같은 파일을 쓴다)
사용: python3 build_board.py board.json 출력폴더 --draft   -> 기능별 시안 PNG (화면 아래에 배치 의도와 확인할 점 표시)
      python3 build_board.py board.json 출력폴더           -> board.svg, board.png, figma-plugin.zip"""
import base64, json, os, re, shutil, struct, subprocess, sys
from collections import defaultdict
from html import escape

FONT = "Pretendard, 'Noto Sans KR', 'Noto Sans CJK KR', sans-serif"
NEAR, FAR = 100, 180          # 같은 묶음 / 다른 묶음 사이 가로 간격
POP_GAP, ROW_GAP, HEAD = 72, 200, 170   # 화면-팝업, 줄 사이, 줄 제목 높이
MARGIN, LINE = 240, "#D92D20"
NOTE, NOTE_H = 17, 24          # 시안 메모 글자 크기, 줄 높이
ASK, ASK_BG = "#F08C00", "#FFE8A3"   # 확인할 점 표시 색
DRAFT = "--draft" in sys.argv
if DRAFT: HEAD = 230           # 다른 줄로 가는 표시를 놓을 자리


def die(m): sys.exit("오류: " + m)


def wrap(v, w):
    out, cur = [], ""
    for word in v.split(" "):
        t = f"{cur} {word}".strip()
        if cur and sum(.95 if ord(c) > 0x1100 else .58 for c in t) * NOTE > w: out.append(cur); cur = word
        else: cur = t
    return out + [cur]


def add_notes(s, top, count):
    """화면 아래 메모. '?'로 시작하면 확인할 점, '?[요소]'면 화면 속 그 요소에도 같은 번호를 표시한다. 끝나는 y를 돌려준다."""
    chain, y = [s] + s.get("popups", []), top + 34
    s["memo"], s["asks"] = [], []
    for n in s["notes"]:
        if not n.startswith("?"):
            ls = wrap(n, s["colw"]); s["memo"].append((y, ls, 0)); y += NOTE_H * len(ls) + 12; continue
        count[0] += 1
        m = re.match(r"\?\s*(?:\[([^\]]+)\])?\s*(.*)", n, re.S)
        if m[1]:
            hit = next((c for c in chain if m[1] in c["els"]), None) or die(f"{s['id']} 메모: '{m[1]}' 요소가 없습니다")
            bx, by, bw, bh = hit["els"][m[1]]; s["asks"].append((hit["x"] + bx, hit["y"] + by, bw, bh, count[0]))
        ls = wrap(m[2], s["colw"] - 104); s["memo"].append((y, ls, count[0])); y += NOTE_H * len(ls) + 20 + 12
    return y - 12


def load(node, base):
    """화면·팝업 파일을 읽어 크기와 요소 위치를 붙인다."""
    if "svg" in node:
        p = os.path.join(base, node["svg"])
        s = open(p, encoding="utf-8").read()
        m = re.search(r"<svg[^>]*?\bviewBox=[\"']([^\"']+)", s) or die(f"{p}: viewBox가 없습니다")
        _, _, node["w"], node["h"] = map(float, re.split(r"[ ,]+", m[1].strip()))
        node["els"] = {}
        for tag in re.findall(r"<g [^>]*data-box=[^>]*>", s):
            i, b = re.search(r'\bid="([^"]+)"', tag), re.search(r'data-box="([^"]+)"', tag)
            node["els"][i[1]] = list(map(float, b[1].split()))
        node["data"] = s
    elif "image" in node:      # 이미 디자인된 화면의 PNG
        p = os.path.join(base, node["image"])
        b = open(p, "rb").read()
        if b[:4] != b"\x89PNG": die(f"{p}: PNG만 지원합니다")
        pw, ph = struct.unpack(">II", b[16:24])
        node["w"] = float(node.get("width", 375)); node["h"] = round(node["w"] * ph / pw, 1)
        node["els"] = {k: list(map(float, v)) for k, v in node.get("els", {}).items()}
        node["b64"] = base64.b64encode(b).decode()
    else:
        die(f"{node['id']}: svg 또는 image가 필요합니다")


def layout(board, base):
    N, y, count = {}, 0, [0]
    for r, row in enumerate(board["rows"]):
        row["y"], x, bottom, prev = y, 0, 0, None
        for c, s in enumerate(row["screens"]):
            if c: x += NEAR if s.get("group") and s.get("group") == prev else FAR
            prev = s.get("group")
            load(s, base)
            s.update(x=x, y=y + HEAD, row=r, col=c, kind="screen")
            py, colw = s["y"] + s["h"] + POP_GAP, s["w"]
            chain = [s]
            for p in s.get("popups", []):
                load(p, base)
                p.update(x=x, y=py, row=r, col=c, kind="popup", parent=s["id"])
                py += p["h"] + POP_GAP; colw = max(colw, p["w"]); chain.append(p)
            for n in chain:
                if n["id"] in N: die(f"ID가 겹칩니다: {n['id']}")
                n["colx"], n["colw"] = x, colw; N[n["id"]] = n
            if DRAFT and s.get("notes"):
                py = add_notes(s, py - POP_GAP + 18, count) + POP_GAP
            x += colw; bottom = max(bottom, py - POP_GAP)
        row["w"], row["bottom"] = x, bottom
        y = bottom + ROW_GAP
    return N


def route(board, N):
    """직각 화살표. 화면 위를 지나지 않고 화면 사이 통로와 줄 위 여백만 쓴다."""
    gut, lane, inp, margin, stub = defaultdict(int), defaultdict(int), defaultdict(int), [0], defaultdict(int)
    rows, out, warn, used = board["rows"], [], [], set()

    def right(n):              # n 열 오른쪽 통로
        k = (n["row"], n["col"]); gut[k] += 1
        return n["colx"] + n["colw"] + 14 + 9 * ((gut[k] - 1) % 8)

    def left(n):               # n 열 왼쪽 통로. 앞 열의 오른쪽 통로와 같은 공간
        if n["col"]: return right(rows[n["row"]]["screens"][n["col"] - 1])
        k = (n["row"], -1); gut[k] += 1
        return n["colx"] - 24 - 9 * ((gut[k] - 1) % 8)

    def above(r):
        lane[r] += 1
        return rows[r]["y"] + HEAD - 46 - 9 * ((lane[r] - 1) % 7)

    for L in board.get("links", []):
        a = N.get(L["from"]) or die(f"연결의 from이 없는 화면입니다: {L['from']}")
        if L.get("el") not in a["els"]:
            die(f"{L['from']}에 '{L.get('el')}' 요소가 없습니다. 있는 요소: {', '.join(a['els']) or '없음'}")
        key = (a["id"], L["el"]); L["proto"] = key not in used
        if not L["proto"]: warn.append(f"{a['id']} {L['el']}: 갈래가 여러 개라 첫 연결만 프로토타입으로 이어집니다")
        used.add(key)
        if L["to"] in ("@back", "@close"): continue
        b = N.get(L["to"]) or die(f"연결의 to가 없는 화면입니다: {L['to']}")
        ex, ey, ew, eh = a["els"][L["el"]]
        ex += a["x"]; ey += a["y"]
        cy = ey + eh / 2
        blocked = L["el"].startswith("tab-") or any(k != L["el"] and v[0] + a["x"] >= ex + ew - 1 and v[1] + a["y"] < cy < v[1] + v[3] + a["y"]
                      for k, v in a["els"].items())
        own = b["kind"] == "popup" and b.get("parent") in (a["id"], a.get("parent"))
        gx = right(a)
        if blocked:            # 오른쪽에 다른 버튼이 있으면 아래로 빠져나온다
            down = a["y"] + a["h"] + (14 if a["kind"] == "popup" else 20)
            P = [(ex + ew / 2, ey + eh), (ex + ew / 2, down), (gx, down)]
        else:
            P = [(ex + ew, cy), (gx, cy)]
        L["row"] = a["row"]
        if DRAFT and b["row"] != a["row"]:   # 시안은 줄마다 이미지가 나뉘므로 도착 화면 이름만 적는다
            k = (a["row"], a["col"]); sy = rows[a["row"]]["y"] + HEAD - 48 - 28 * stub[k]; stub[k] += 1
            L["pts"] = [(round(x, 1), round(y, 1)) for x, y in P + [(gx, sy), (gx - 24, sy)]]
            L["label"] = f'{b["id"]} {b["name"]}'; L["stub"] = True
            out.append(L); continue
        i = inp[b["id"]]; inp[b["id"]] += 1
        ty = b["y"] + (min(b["h"] / 2, 34) if b["kind"] == "popup" else 140) + 22 * i
        ty = min(ty, b["y"] + b["h"] - 8)
        if own:                # 자기 화면의 팝업: 오른쪽 통로로 내려가 오른쪽 변으로
            P += [(gx, ty), (b["x"] + b["w"], ty)]
        elif b["row"] == a["row"] and b["col"] == a["col"] + 1:
            P += [(gx, ty), (b["x"], ty)]
        else:
            la, lx = above(a["row"]), left(b)
            P += [(gx, la)]
            if b["row"] != a["row"]:
                margin[0] += 1
                mx, lb = -70 - 9 * margin[0], above(b["row"])
                P += [(mx, la), (mx, lb), (lx, lb)]
            else:
                P += [(lx, la)]
            P += [(lx, ty), (b["x"], ty)]
        L["pts"] = [(round(x, 1), round(y, 1)) for x, y in P]
        out.append(L)
    return out, warn


def arrow_svg(L, ox=0, oy=0):
    p = [(x - ox, y - oy) for x, y in L["pts"]]
    d = "M" + " L".join(f"{x:g} {y:g}" for x, y in p)
    (x0, y0), (x1, _), (x2, y2) = p[0], p[-2], p[-1]
    k = 11 if x2 > x1 else -11
    s = (f'<g id="{escape(L["from"] + " → " + L["to"])}"><path d="{d}" fill="none" stroke="{LINE}" stroke-width="2"/>'
         f'<circle cx="{x0:g}" cy="{y0:g}" r="5" fill="{LINE}"/>'
         f'<path d="M{x2:g} {y2:g} l{-k} -6 v12 z" fill="{LINE}"/>')
    if L.get("label"):
        w = len(L["label"]) * 13 + 12
        lx = x2 - w if L.get("stub") else x2 - 14 - w if k > 0 else x2 + 14
        s += (f'<rect x="{lx:g}" y="{y2 - 11:g}" width="{w}" height="22" fill="#FFFFFF" stroke="{LINE}"/>'
              f'<text x="{lx + w / 2:g}" y="{y2 + 4.5:g}" font-family="{FONT}" font-size="13" text-anchor="middle" fill="{LINE}">{escape(L["label"])}</text>')
    return s + "</g>"


def picture(path, rows, nodes, links, box, warn):
    x0, y0, w, h = box
    s = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{w:g}" height="{h:g}" viewBox="{x0:g} {y0:g} {w:g} {h:g}">'
         f'<rect x="{x0:g}" y="{y0:g}" width="{w:g}" height="{h:g}" fill="#E4E4E4"/>']
    def t(x, y, v, size, c="#333333", bold=False):
        s.append(f'<text x="{x:g}" y="{y:g}" font-family="{FONT}" font-size="{size}" font-weight="{700 if bold else 400}" fill="{c}">{escape(v)}</text>')
    for r in rows:
        t(0, r["y"] + 34, r["name"], 34, "#111111", True)
        if r.get("desc"): t(0, r["y"] + 64, r["desc"], 18, "#555555")
    for n in nodes:
        t(n["x"], n["y"] - 12, n["id"] + " " + n["name"], 16)
        if "data" in n:
            inner = re.sub(r"^.*?<svg[^>]*>|</svg>\s*$", "", n["data"], flags=re.S)
            s.append(f'<g transform="translate({n["x"]:g} {n["y"]:g})">{inner}</g>')
        else:
            s.append(f'<image x="{n["x"]:g}" y="{n["y"]:g}" width="{n["w"]:g}" height="{n["h"]:g}" href="data:image/png;base64,{n["b64"]}"/>')
    s += [arrow_svg(L) for L in links]
    for n in nodes:                      # 확인할 점은 선보다 위에 그린다
        for y, ls, no in n.get("memo", []):
            if no:
                s.append(f'<rect x="{n["x"]:g}" y="{y:g}" width="{n["colw"]:g}" height="{NOTE_H * len(ls) + 20}" rx="6" fill="{ASK_BG}" stroke="{ASK}" stroke-width="2"/>'
                         f'<rect x="{n["x"] + 10:g}" y="{y + 9:g}" width="68" height="26" rx="4" fill="{ASK}"/>')
                t(n["x"] + 18, y + 28, f"확인 {no}", 16, "#FFFFFF", True)
            for i, v in enumerate(ls): t(n["x"] + (90 if no else 0), y + (28 if no else 18) + NOTE_H * i, v, NOTE, "#111111" if no else "#444444", bool(no))
        for x, y, bw, bh, no in n.get("asks", []):
            s.append(f'<rect x="{x - 5:g}" y="{y - 5:g}" width="{bw + 10:g}" height="{bh + 10:g}" rx="8" fill="none" stroke="{ASK}" stroke-width="4"/>'
                     f'<rect x="{x - 5:g}" y="{y - 31:g}" width="68" height="26" rx="4" fill="{ASK}"/>')
            t(x + 3, y - 12, f"확인 {no}", 16, "#FFFFFF", True)
    s.append("</svg>")
    open(f"{path}.svg", "w", encoding="utf-8").write("".join(s))
    if shutil.which("rsvg-convert"):
        subprocess.run(["rsvg-convert", "--unlimited", "-w", str(int(min(w, 6000))), f"{path}.svg", "-o", f"{path}.png"], check=True)
        if DRAFT: os.remove(f"{path}.svg")
    else: warn.append("rsvg-convert가 없어 PNG를 만들지 못했습니다")


def main():
    args = [a for a in sys.argv[1:] if a != "--draft"]
    if not args: die("사용법: build_board.py board.json [출력폴더] [--draft]")
    src, out = args[0], args[1] if len(args) > 1 else "out"
    board = json.load(open(src, encoding="utf-8"))
    N = layout(board, os.path.dirname(os.path.abspath(src)))
    links, warn = route(board, N)
    linked = {L["to"] for L in links}
    first = {r["screens"][0]["id"] for r in board["rows"]}
    warn += [f"{i}: 들어오는 연결이 없습니다" for i in N if i not in linked | first]
    W, H = max(r["w"] for r in board["rows"]), board["rows"][-1]["bottom"]
    os.makedirs(out, exist_ok=True)
    if DRAFT:
        for i, r in enumerate(board["rows"]):
            picture(f'{out}/시안_{i + 1}_{re.sub(r"[^0-9A-Za-z가-힣]+", "_", r["name"]).strip("_")}', [r], [n for n in N.values() if n["row"] == i],
                    [L for L in links if L["row"] == i], (-80, r["y"] - 40, r["w"] + 200, r["bottom"] - r["y"] + 100), warn)
    else:
        picture(f"{out}/board", board["rows"], N.values(), links, (-MARGIN, -80, W + MARGIN * 2, H + 160), warn)
        plugin(board, N, links, out)
    print(f"화면 {sum(n['kind'] == 'screen' for n in N.values())}개, 팝업 {sum(n['kind'] == 'popup' for n in N.values())}개, 연결 {len(board.get('links', []))}개")
    for m in warn: print("확인:", m)


def plugin(board, N, links, out):
    data = {"rows": [{"name": r["name"], "desc": r.get("desc", ""), "y": r["y"], "first": r["screens"][0]["id"]} for r in board["rows"]],
            "nodes": [{k: n[k] for k in ("id", "name", "kind", "x", "y", "w", "h", "els") if k in n}
                      | ({"svg": n["data"]} if "data" in n else {"png": n["b64"]}) for n in N.values()],
            "links": [{k: L[k] for k in ("from", "el", "to")} for L in board.get("links", []) if L["proto"]], "arrows": []}
    for L in links:
        xs, ys = zip(*L["pts"]); ax, ay = min(xs) - 120, min(ys) - 20
        aw, ah = max(xs) - ax + 120, max(ys) - ay + 20
        data["arrows"].append({"name": f'{L["from"]} → {L["to"]}', "x": ax, "y": ay,
            "svg": f'<svg xmlns="http://www.w3.org/2000/svg" width="{aw:g}" height="{ah:g}" viewBox="0 0 {aw:g} {ah:g}">{arrow_svg(L, ax, ay)}</svg>'})
    here, pd = os.path.dirname(os.path.abspath(__file__)), f"{out}/figma-plugin"
    os.makedirs(pd, exist_ok=True)
    code = open(f"{here}/figma_plugin.js", encoding="utf-8").read()
    open(f"{pd}/code.js", "w", encoding="utf-8").write("const DATA = " + json.dumps(data, ensure_ascii=False) + ";\n" + code)
    json.dump({"name": f'와이어프레임 보드 - {board.get("title", "")}', "id": "local-wireframe-flow-board", "api": "1.0.0",
               "main": "code.js", "editorType": ["figma"], "documentAccess": "dynamic-page", "networkAccess": {"allowedDomains": ["none"]},
               "menu": [{"name": "화면 + 프로토타입 연결", "command": "proto"},
                        {"name": "화면 + 프로토타입 연결 + 화살표", "command": "arrows"}]},
              open(f"{pd}/manifest.json", "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    shutil.make_archive(f"{out}/figma-plugin", "zip", out, "figma-plugin")


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""시안과 피그마 보드를 같은 board.json으로 만든다. (wireframe-draft-builder와 wireframe-figma-builder가 같은 파일을 쓴다)
사용: python3 build_board.py board.json 출력폴더 --draft   -> 기능별 시안 + 전체 시안 PNG (화면 아래에 배치 의도와 확인할 점 표시)
      python3 build_board.py board.json 출력폴더           -> board.svg, board.png, figma-plugin.zip"""
import base64, copy, json, os, re, shutil, struct, subprocess, sys
from collections import defaultdict
from html import escape

FONT = "Pretendard, 'Noto Sans KR', 'Noto Sans CJK KR', sans-serif"
NEAR, FAR = 100, 180          # 같은 묶음 / 다른 묶음 사이 가로 간격
POP_GAP, ROW_GAP, HEAD = 72, 200, 170   # 화면-팝업, 줄 사이, 줄 제목 높이
LINES = ["#D92D20", "#1565C0", "#2E7D32", "#7B1FA2", "#00838F", "#C2185B", "#5D4037", "#3949AB"]   # 도착 화면마다 다른 선 색
GHOST = .5                     # 기능별 시안에서 다른 기능 화면을 줄여 그리는 비율
NOTE, NOTE_H = 17, 24          # 시안 메모 글자 크기, 줄 높이
ASK, ASK_BG = "#F08C00", "#FFE8A3"   # 확인할 점 표시 색
DRAFT = "--draft" in sys.argv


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
        node["data"], node["texts"] = s, []      # 글자 위치. 선이 글자 위를 지나지 않게 쓴다
        for tag, v in re.findall(r"<text ([^>]*)>([^<]*)", s):
            at = dict(re.findall(r'([\w-]+)="([^"]*)"', tag))
            try: tx, by, fs = float(at["x"]), float(at["y"]), float(at.get("font-size", 15))
            except (KeyError, ValueError): continue
            tw = sum(.95 if ord(c) > 0x1100 else .58 for c in v) * fs
            tx -= tw * {"middle": .5, "end": 1}.get(at.get("text-anchor"), 0)
            node["texts"].append([tx, by - fs * .9, tw, fs * 1.1])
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


def add_ghosts(board):
    """기능별 시안은 이미지가 나뉘므로, 다른 기능의 도착 화면을 줄 끝에 작게 한 번 더 놓고 화살표를 거기에 잇는다."""
    where, node = {}, {}
    for r, row in enumerate(board["rows"]):
        for s in row["screens"]:
            for n in [s] + s.get("popups", []): where[n["id"]], node[n["id"]] = r, n
    for L in board.get("links", []):
        r, to = where.get(L["from"]), L["to"]
        if r is None or to not in where or where[to] == r or L.get("hide"): continue
        g = board["rows"][r].setdefault("ghosts", {})
        if to not in g:
            g[to] = {k: v for k, v in node[to].items() if k not in ("popups", "notes")} | {"id": f"{r}>{to}", "show": to, "ghost": True}
        L["goto"] = f"{r}>{to}"


def layout(board, base, need):
    """화면 자리를 정한다. need는 통로마다 지나는 선의 수로, 선이 많은 통로는 그만큼 넓힌다."""
    N, y, count = {}, 0, [0]
    for r, row in enumerate(board["rows"]):
        head = max(HEAD, 136 + 9 * need["lane", r])
        row["y"], row["head"], row["cols"] = y, head, []
        x, bottom, prev = 0, 0, None
        ghosts = list(row.get("ghosts", {}).values())
        cols = [[s] + s.get("popups", []) for s in row["screens"]] + [ghosts[i:i + 2] for i in range(0, len(ghosts), 2)]
        for c, chain in enumerate(cols):
            s = chain[0]
            if c:
                near = s.get("group") and s.get("group") == prev and not s.get("ghost")
                x += max(NEAR if near else FAR, 44 + 9 * need["gut", r, c - 1])
            prev, py, colw = s.get("group"), y + head, 0
            for i, n in enumerate(chain):
                load(n, base)
                if n.get("ghost"): n["w"], n["h"], n["els"] = n["w"] * GHOST, n["h"] * GHOST, {}
                n.update(x=x, y=py, row=r, col=c, kind="popup" if i and not n.get("ghost") else "screen")
                if n["kind"] == "popup": n["parent"] = s["id"]
                if n["id"] in N: die(f"ID가 겹칩니다: {n['id']}")
                N[n["id"]] = n
                py += n["h"] + POP_GAP + 8 * max(0, need["down", n["id"]] - 4); colw = max(colw, n["w"], 9 + 13 * len(n["show"] + n["name"]) if n.get("ghost") else 0)   # 화면 이름을 선이 가리지 않게
            for n in chain: n["colx"], n["colw"] = x, colw
            if DRAFT and s.get("notes"): py = add_notes(s, py - POP_GAP + 18, count) + POP_GAP
            row["cols"].append((x, colw))
            x += colw; bottom = max(bottom, py - POP_GAP)
        row["w"], row["bottom"] = x + 14 + 9 * need["gut", r, len(cols) - 1], bottom
        y = bottom + ROW_GAP
    return N


def route(board, N):
    """직각 화살표. 모든 선은 실제 도착 화면에서 끝난다. 화면 사이 통로와 줄 위 여백으로 다니고, 같은 화면으로 가는 선은 하나로 합친다."""
    slots, bands = defaultdict(list), defaultdict(list)
    rows, out, warn, used, order, hidden = board["rows"], [], [], set(), [], []

    def slot(*k, key):         # 통로 k에서 key가 쓰는 자리 번호. key가 같으면 같은 자리
        if key not in slots[k]: slots[k].append(key)
        return slots[k].index(key)

    def gutter(r, c, key):     # r줄 c열 오른쪽 통로. c가 -1이면 첫 화면 왼쪽
        i = slot("gut", r, c, key=key)
        return sum(rows[r]["cols"][c]) + 14 + 9 * i if c >= 0 else -24 - 9 * i

    def above(r, key):
        return rows[r]["y"] + rows[r]["head"] - 46 - 9 * slot("lane", r, key=key)

    def leave(a, el, to):
        """누르는 요소에서 화면 오른쪽 변까지. 오른쪽에 다른 버튼이 있으면 가장 가까운 빈 높이로 비켜 간다."""
        x, y, w, h = a["els"][el]
        side = [v for k, v in a["els"].items() if k != el and v[0] >= x + w - 1]
        words = [t for t in a.get("texts", []) if t[0] >= x + w - 1]
        free = lambda v, walls: (0 < v < a["h"] and not any(b[1] - 2 < v < b[1] + b[3] + 2 for b in walls)
                          and all(t == to or abs(v - u) >= 5 for u, t in bands[a["id"]]))
        cy = y + h / 2
        if not el.startswith("tab-"):
            near = [cy] + [v for d in range(4, 64, 2) for v in (y + h + d, y - d)]
            tries = [v for v in near if free(v, side + words)] or [v for v in near if free(v, side)]
            if tries:
                v = tries[0]; bands[a["id"]].append((v, to))
                if v == cy: return [(a["x"] + x + w, a["y"] + cy)]
                return [(a["x"] + x + w / 2, a["y"] + (y + h if v > cy else y)), (a["x"] + x + w / 2, a["y"] + v)]
        v = a["h"] + 12 + 8 * slot("down", a["id"], key=to)
        return [(a["x"] + x + w / 2, a["y"] + y + h), (a["x"] + x + w / 2, a["y"] + v)]

    for L in board.get("links", []):
        a = N.get(L["from"]) or die(f"연결의 from이 없는 화면입니다: {L['from']}")
        if L.get("el") not in a["els"]:
            die(f"{L['from']}에 '{L.get('el')}' 요소가 없습니다. 있는 요소: {', '.join(a['els']) or '없음'}")
        key = (a["id"], L["el"]); L["proto"] = key not in used
        if not L["proto"]: warn.append(f"{a['id']} {L['el']}: 갈래가 여러 개라 첫 연결만 프로토타입으로 이어집니다")
        used.add(key)
        if L["to"] in ("@back", "@close"): continue
        b = N.get(L.get("goto", L["to"])) or die(f"연결의 to가 없는 화면입니다: {L['to']}")
        if L.get("hide"):
            hidden.append(f"{a['id']} {L['el']}"); continue
        if L["to"] not in order: order.append(L["to"])
        to, ar, br = b["id"], a["row"], b["row"]
        L["row"], L["color"] = ar, LINES[order.index(L["to"]) % len(LINES)]
        P = leave(a, L["el"], to)
        ty = b["y"] + min(b["h"] / 2, 34 if b["kind"] == "popup" else 140 * (GHOST if b.get("ghost") else 1))
        if br == ar and b["col"] == a["col"]:      # 같은 열(화면과 그 팝업): 오른쪽 통로로 내려가거나 올라간다
            gx = gutter(ar, a["col"], ("own", to))
            P += [(gx, P[-1][1]), (gx, ty), (b["x"] + b["w"], ty)]
        else:
            gx = gutter(ar, a["col"], to)
            P += [(gx, P[-1][1])]
            if br != ar or b["col"] != a["col"] + 1:
                la, lx = above(ar, to), gutter(br, b["col"] - 1, to)
                P += [(gx, la)]
                if br != ar:
                    mx, lb = ("margin", slot("margin", key=to)), above(br, to)
                    P += [(mx, la), (mx, lb), (lx, lb)]
                else: P += [(lx, la)]
                P += [(lx, ty)]
            else: P += [(gx, ty)]
            P += [(b["x"], ty)]
        if L.get("label"): L["stack"] = slot("label", to, key=L["label"])
        L["pts"] = P; out.append(L)
    if hidden: warn.append(f"hide로 화살표를 생략한 연결 {len(hidden)}개: {', '.join(hidden)}")
    left_gut = max([len(v) for k, v in slots.items() if k[0] == "gut" and k[2] == -1] or [0])
    for L in out:              # 줄 사이를 오가는 세로선은 가장 왼쪽 여백에 모은다
        L["pts"] = [(round(-54 - 9 * (left_gut + x[1]) if isinstance(x, tuple) else x, 1), round(y, 1)) for x, y in L["pts"]]
    return out, warn, defaultdict(int, {k: len(v) for k, v in slots.items()})


def arrange(board, base):
    """한 번 이어 보고 통로마다 선이 몇 개인지 센 다음, 그만큼 자리를 넓혀 다시 놓는다."""
    trial = copy.deepcopy(board)
    need = route(trial, layout(trial, base, defaultdict(int)))[2]
    N = layout(board, base, need)
    links, warn, _ = route(board, N)
    return N, links, warn


def arrow_svg(L, ox=0, oy=0):
    p, c = [(x - ox, y - oy) for x, y in L["pts"]], L["color"]
    d = "M" + " L".join(f"{x:g} {y:g}" for x, y in p)
    (x0, y0), (x1, _), (x2, y2) = p[0], p[-2], p[-1]
    k = 11 if x2 > x1 else -11
    return (f'<g id="{escape(L["from"] + " → " + L["to"])}"><path d="{d}" fill="none" stroke="{c}" stroke-width="2" stroke-linejoin="round"/>'
            f'<circle cx="{x0:g}" cy="{y0:g}" r="5" fill="{c}"/>'
            f'<path d="M{x2:g} {y2:g} l{-k} -6 v12 z" fill="{c}"/></g>')


def label_svg(L, ox=0, oy=0):
    """갈래 조건(예: 비로그인). 같은 화면에 조건이 여럿이면 위로 쌓는다."""
    if not L.get("label"): return ""
    (x1, _), (x2, y2) = L["pts"][-2], L["pts"][-1]
    w, y = len(L["label"]) * 13 + 12, y2 - oy - 26 * L["stack"]
    x = (x2 - 14 - w if x2 > x1 else x2 + 14) - ox
    return (f'<rect x="{x:g}" y="{y - 11:g}" width="{w}" height="22" fill="#FFFFFF" stroke="{L["color"]}"/>'
            f'<text x="{x + w / 2:g}" y="{y + 4.5:g}" font-family="{FONT}" font-size="13" text-anchor="middle" fill="{L["color"]}">{escape(L["label"])}</text>')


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
        t(n["x"], n["y"] - 12, n.get("show", n["id"]) + " " + n["name"], 16)
        k = GHOST if n.get("ghost") else 1
        if "data" in n:
            inner = re.sub(r"^.*?<svg[^>]*>|</svg>\s*$", "", n["data"], flags=re.S)
            s.append(f'<g transform="translate({n["x"]:g} {n["y"]:g}) scale({k})">{inner}</g>')
        else:
            s.append(f'<image x="{n["x"]:g}" y="{n["y"]:g}" width="{n["w"]:g}" height="{n["h"]:g}" href="data:image/png;base64,{n["b64"]}"/>')
    s += [arrow_svg(L) for L in links] + [label_svg(L) for L in links]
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
    base = os.path.dirname(os.path.abspath(src))
    os.makedirs(out, exist_ok=True)
    parts = copy.deepcopy(board)
    N, links, warn = arrange(board, base)
    linked = {L["to"] for L in links}
    first = {r["screens"][0]["id"] for r in board["rows"]}
    warn += [f"{i}: 들어오는 연결이 없습니다" for i in N if i not in linked | first]

    def box(rows, lines):      # 선까지 모두 들어가는 그림 크기
        xs = [x for L in lines for x, _ in L["pts"]] + [L["pts"][-1][0] - 26 - 13 * len(L.get("label") or "") for L in lines] + [0]
        x, y = min(xs) - 60, rows[0]["y"] - 40
        return x, y, max(r["w"] for r in rows) + 60 - x, rows[-1]["bottom"] + 60 - y

    if DRAFT:
        if len(board["rows"]) > 1:
            picture(f"{out}/시안_전체", board["rows"], N.values(), links, box(board["rows"], links), warn)
        add_ghosts(parts)
        M, some, _ = arrange(parts, base)
        for i, r in enumerate(parts["rows"]):
            mine = [L for L in some if L["row"] == i]
            picture(f'{out}/시안_{i + 1}_{re.sub(r"[^0-9A-Za-z가-힣]+", "_", r["name"]).strip("_")}', [r], [n for n in M.values() if n["row"] == i],
                    mine, box([r], mine), warn)
    else:
        picture(f"{out}/board", board["rows"], N.values(), links, box(board["rows"], links), warn)
        plugin(board, N, links, out)
    print(f"화면 {sum(n['kind'] == 'screen' for n in N.values())}개, 팝업 {sum(n['kind'] == 'popup' for n in N.values())}개, "
          f"연결 {len(board.get('links', []))}개, 화살표 {len(links)}개")
    for m in dict.fromkeys(warn): print("확인:", m)


def plugin(board, N, links, out):
    data = {"rows": [{"name": r["name"], "desc": r.get("desc", ""), "y": r["y"], "first": r["screens"][0]["id"]} for r in board["rows"]],
            "nodes": [{k: n[k] for k in ("id", "name", "kind", "x", "y", "w", "h", "els") if k in n}
                      | ({"svg": n["data"]} if "data" in n else {"png": n["b64"]}) for n in N.values()],
            "links": [{k: L[k] for k in ("from", "el", "to")} for L in board.get("links", []) if L["proto"]], "arrows": []}
    for L in links:
        xs, ys = zip(*L["pts"]); ax, ay = min(xs) - 120, min(ys) - 20
        aw, ah = max(xs) - ax + 120, max(ys) - ay + 20
        data["arrows"].append({"name": f'{L["from"]} → {L["to"]}', "x": ax, "y": ay,
            "svg": f'<svg xmlns="http://www.w3.org/2000/svg" width="{aw:g}" height="{ah:g}" viewBox="0 0 {aw:g} {ah:g}">{arrow_svg(L, ax, ay)}{label_svg(L, ax, ay)}</svg>'})
    here, pd = os.path.dirname(os.path.abspath(__file__)), f"{out}/figma-plugin"
    os.makedirs(pd, exist_ok=True)
    code = open(f"{here}/figma_plugin.js", encoding="utf-8").read()
    open(f"{pd}/code.js", "w", encoding="utf-8").write("const DATA = " + json.dumps(data, ensure_ascii=False) + ";\n" + code)
    json.dump({"name": f'와이어프레임 보드 - {board.get("title", "")}', "id": "local-wireframe-flow-board", "api": "1.0.0",
               "main": "code.js", "editorType": ["figma"], "documentAccess": "dynamic-page", "networkAccess": {"allowedDomains": ["none"]},
               "menu": [{"name": "화면 + 화살표 + 프로토타입 연결", "command": "arrows"},
                        {"name": "화면 + 프로토타입 연결 (화살표 없음)", "command": "proto"}]},
              open(f"{pd}/manifest.json", "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    shutil.make_archive(f"{out}/figma-plugin", "zip", out, "figma-plugin")


if __name__ == "__main__":
    main()

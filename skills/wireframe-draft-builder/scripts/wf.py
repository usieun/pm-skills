"""로우파이 화면·팝업을 그리는 부품. 화면 하나 = SVG 파일 하나.
눌리는 요소에 el="이름"을 주면 <g id data-box>로 남아 연결의 출발점이 된다."""
import os
from html import escape

FONT = "Pretendard, 'Noto Sans KR', 'Noto Sans CJK KR', sans-serif"
INK, G1, G2, G3, WHITE = "#111111", "#767676", "#C4C4C4", "#F0F0F0", "#FFFFFF"


class Screen:
    def __init__(self, id, w=375, h=812, radius=0):
        self.id, self.w, self.h, self.r, self.o = id, w, h, radius, []

    # --- 기본 도형 ---
    def rect(self, x, y, w, h, fill=WHITE, stroke=INK, sw=1, r=0):
        self.o.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}" fill="{fill}" stroke="{stroke}" stroke-width="{sw}"/>')

    def line(self, x1, y1, x2, y2, c=G2, sw=1):
        self.o.append(f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{c}" stroke-width="{sw}"/>')

    def text(self, x, y, s, size=15, bold=False, c=INK, anchor="start"):
        """y는 글자의 세로 중심."""
        self.o.append(f'<text x="{x}" y="{y + size * .35:.1f}" font-family="{FONT}" font-size="{size}" '
                      f'font-weight="{700 if bold else 400}" fill="{c}" text-anchor="{anchor}">{escape(s)}</text>')

    def begin(self, el, x, y, w, h):
        self.o.append(f'<g id="{escape(el)}" data-box="{x} {y} {w} {h}">')

    def end(self):
        self.o.append("</g>")

    # --- 부품 ---
    def button(self, x, y, w, label, el=None, primary=False, h=48):
        if el: self.begin(el, x, y, w, h)
        self.rect(x, y, w, h, INK if primary else WHITE, r=8)
        self.text(x + w / 2, y + h / 2, label, 15, True, WHITE if primary else INK, "middle")
        if el: self.end()

    def header(self, title="", back=False, right=None, right_el=None):
        if back:
            self.begin("btn-back", 8, 52, 40, 40)
            self.rect(8, 52, 40, 40, WHITE, WHITE)
            self.o.append(f'<path d="M31 63 L22 72 L31 81" fill="none" stroke="{INK}" stroke-width="2"/>')
            self.end()
        self.text(self.w / 2 if back else 20, 72, title, 18, True, anchor="middle" if back else "start")
        if right:
            if right_el: self.begin(right_el, self.w - 76, 56, 60, 32)
            self.rect(self.w - 76, 56, 60, 32, r=16)
            self.text(self.w - 46, 72, right, 13, anchor="middle")
            if right_el: self.end()

    def search(self, y, hint, el=None, x=20, w=None):
        w = w or self.w - 40
        if el: self.begin(el, x, y, w, 44)
        self.rect(x, y, w, 44, G3, G2, r=8)
        self.o.append(f'<circle cx="{x + 20}" cy="{y + 22}" r="7" fill="none" stroke="{G1}" stroke-width="2"/>')
        self.text(x + 38, y + 22, hint, 15, c=G1)
        if el: self.end()

    def field(self, y, label, value, el=None, x=20, w=None):
        w = w or self.w - 40
        self.text(x, y + 8, label, 13, c=G1)
        if el: self.begin(el, x, y + 22, w, 48)
        self.rect(x, y + 22, w, 48, r=8)
        self.text(x + 14, y + 46, value, 15)
        if el: self.end()

    def image(self, x, y, w, h, label="", el=None):
        if el: self.begin(el, x, y, w, h)
        self.rect(x, y, w, h, G3, G2)
        self.line(x, y, x + w, y + h); self.line(x + w, y, x, y + h)
        if label:
            tw = len(label) * 13 + 12
            self.rect(x + w / 2 - tw / 2, y + h / 2 - 11, tw, 22, G3, G3)
            self.text(x + w / 2, y + h / 2, label, 13, c=G1, anchor="middle")
        if el: self.end()

    def row(self, y, title, sub="", el=None, right="", thumb=True, x=20, w=None, h=72):
        w = w or self.w - 40
        if el: self.begin(el, x, y, w, h)
        self.rect(x, y, w, h, WHITE, WHITE)
        tx = x
        if thumb:
            self.image(x, y + 14, 44, 44); tx = x + 58
        self.text(tx, y + (26 if sub else h / 2), title, 15, True)
        if sub: self.text(tx, y + 48, sub, 13, c=G1)
        if right: self.text(x + w, y + h / 2, right, 13, c=G1, anchor="end")
        self.line(x, y + h, x + w, y + h)
        if el: self.end()

    def tabbar(self, names, active=0, els=None):
        y, n = self.h - 76, len(names)
        self.rect(0, y, self.w, 76, WHITE, G2)
        for i, s in enumerate(names):
            cw = self.w / n; cx = cw * (i + .5); on = i == active
            if els and els[i]: self.begin(els[i], round(cw * i), y, round(cw), 60)
            self.rect(cx - 10, y + 12, 20, 20, INK if on else WHITE, INK if on else G1, r=4)
            self.text(cx, y + 46, s, 12, on, INK if on else G1, "middle")
            if els and els[i]: self.end()

    def svg(self):
        return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{self.w}" height="{self.h}" viewBox="0 0 {self.w} {self.h}">'
                f'<rect id="bg" x="0.5" y="0.5" width="{self.w - 1}" height="{self.h - 1}" rx="{self.r}" fill="{WHITE}" stroke="{INK}"/>'
                + "".join(self.o) + "</svg>")

    def save(self, d="screens"):
        os.makedirs(d, exist_ok=True)
        with open(f"{d}/{self.id}.svg", "w", encoding="utf-8") as f:
            f.write(self.svg())


class Popup(Screen):
    """바텀시트·다이얼로그. 닫기 버튼은 btn-close로 남는다."""
    def __init__(self, id, title="", w=375, h=300, close=True):
        super().__init__(id, w, h, 16)
        if title: self.text(20, 34, title, 17, True)
        if close:
            self.begin("btn-close", w - 52, 14, 40, 40)
            self.rect(w - 52, 14, 40, 40, WHITE, WHITE)
            self.o.append(f'<path d="M{w-38} 28 l12 12 m0 -12 l-12 12" stroke="{INK}" stroke-width="2"/>')
            self.end()


class Toast(Screen):
    def __init__(self, id, msg, action=None, w=335):
        super().__init__(id, w, 48, 8)
        self.rect(0, 0, w, 48, INK, r=8)
        self.text(16, 24, msg, 14, c=WHITE)
        if action:
            self.begin("btn-action", w - 90, 0, 90, 48)
            self.rect(w - 90, 4, 84, 40, INK, INK)
            self.text(w - 16, 24, action, 14, True, WHITE, "end"); self.end()

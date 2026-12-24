// 화면마다 최상위 프레임을 만들고, 버튼에 프로토타입 연결을 건다. DATA는 build_board.py가 위에 붙인다.
async function run() {
  await figma.loadFontAsync({ family: "Inter", style: "Regular" });
  await figma.loadFontAsync({ family: "Inter", style: "Bold" });
  const page = figma.currentPage;
  // 이미 있는 작업과 겹치지 않게 오른쪽 빈 곳에 놓는다
  const OX = page.children.length ? Math.max(...page.children.map(n => n.x + n.width)) + 400 : 0;
  const label = (s, x, y, size, bold) => {
    const t = figma.createText();
    t.fontName = { family: "Inter", style: bold ? "Bold" : "Regular" };
    t.fontSize = size; t.characters = s; t.x = OX + x; t.y = y;
  };
  for (const r of DATA.rows) {
    label(r.name, 0, r.y, 34, true);
    if (r.desc) label(r.desc, 0, r.y + 46, 18, false);
  }
  const made = {}, meta = {};
  for (const n of DATA.nodes) {
    let f;
    if (n.svg) f = figma.createNodeFromSvg(n.svg);
    else {
      f = figma.createFrame(); f.resize(n.w, n.h);
      f.fills = [{ type: "IMAGE", scaleMode: "FILL", imageHash: figma.createImage(figma.base64Decode(n.png)).hash }];
    }
    f.name = n.id + " " + n.name; f.x = OX + n.x; f.y = n.y;
    page.appendChild(f); made[n.id] = f; meta[n.id] = n;
  }
  let ok = 0; const fail = [];
  for (const l of DATA.links) {
    const f = made[l.from];
    let src = f.findOne(c => c.name === l.el);
    if (!src || !("setReactionsAsync" in src)) {   // 이미지 화면은 투명한 클릭 영역을 얹는다
      const b = meta[l.from].els[l.el];
      src = figma.createFrame(); src.name = l.el; src.fills = [];
      src.resize(b[2], b[3]); f.appendChild(src); src.x = b[0]; src.y = b[1];
    }
    const action = l.to === "@back" ? { type: "BACK" } : l.to === "@close" ? { type: "CLOSE" }
      : { type: "NODE", destinationId: made[l.to].id, navigation: meta[l.to].kind === "popup" ? "OVERLAY" : "NAVIGATE",
          transition: null, resetScrollPosition: true };
    try { await src.setReactionsAsync([{ trigger: { type: "ON_CLICK" }, actions: [action] }]); ok++; }
    catch (e) { fail.push(l.from + "/" + l.el); console.error(l, e); }
  }
  page.flowStartingPoints = page.flowStartingPoints.concat(DATA.rows.map(r => ({ nodeId: made[r.first].id, name: r.name })));
  if (figma.command === "arrows") for (const a of DATA.arrows) {
    const v = figma.createNodeFromSvg(a.svg);
    v.name = "화살표 " + a.name; v.x = OX + a.x; v.y = a.y; v.locked = true; page.appendChild(v);
  }
  figma.viewport.scrollAndZoomIntoView(Object.values(made));
  figma.closePlugin(`화면 ${DATA.nodes.length}개, 연결 ${ok}개 완료` + (fail.length ? ` / 실패: ${fail.join(", ")}` : ""));
}
run().catch(e => { console.error(e); figma.closePlugin("오류: " + e.message); });

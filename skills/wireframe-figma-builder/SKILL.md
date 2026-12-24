---
name: wireframe-figma-builder
description: 확정한 와이어프레임 시안이나 이미 디자인한 화면(PNG·SVG)을 피그마로 옮길 때 사용. 화면별 프레임, 기능별 한 줄 배치, 버튼과 다음 화면의 프로토타입 연결을 만든다. 아직 시안이 없으면 wireframe-draft-builder를 먼저 쓴다.
---

# 와이어프레임 피그마 옮기기

이 스킬의 목적은 **확정한 화면을 피그마에서 이어서 작업할 수 있게 옮기는 것**이다. 화면을 새로 설계하거나 고치는 일은 `wireframe-draft-builder`에서 한다. 대화는 한국어로 한다.

## 1. 시작 전 확인

| 가지고 있는 것 | 할 일 |
|---|---|
| 이 대화에서 확정한 시안, 또는 첨부한 `board.json` + `screens/` | 다시 그리지 않고 바로 3으로 간다 |
| 이미 디자인한 화면(PNG·SVG) | 2에서 `board.json`을 만든다 |
| 시안이 있지만 아직 확정 전 | 확정 여부를 먼저 묻는다 |
| PRD나 기능 목록만 있음 | `wireframe-draft-builder`로 시안을 먼저 만들어 확인받는다. 사용자가 시안을 건너뛰자고 하면 그 스킬의 규칙으로 그린 뒤 바로 옮긴다 |

옮기는 중 화면을 바꿔야 하면 임의로 고치지 않고 알린다.

## 2. 이미 디자인한 화면 배치하기

- **기능 하나 = 한 줄.** 기능이 바뀔 때만 줄을 바꾸고, 화면이 많아도 줄을 접지 않는다
- 팝업·바텀시트·토스트·키보드는 그것이 뜨는 화면 바로 아래에 놓는다
- 선은 누르는 요소에서 출발한다. 팝업 안 버튼도 마찬가지다. 뒤로는 `@back`, 닫기는 `@close`
- 번호 주석, 설명 표, 정책 문구는 넣지 않는다. 그것은 `screen-spec-builder`의 일이다

```json
{"title": "서비스명", "rows": [{"name": "위치 찾기", "desc": "상품 위치를 찾아요", "screens": [
  {"id": "LC-03", "name": "위치 안내", "image": "a.png", "width": 375, "els": {"btn-open": [20, 730, 335, 48]}, "group": "a",
   "popups": [{"id": "LC-03-P1", "name": "위치 상세", "image": "b.png", "els": {"btn-close": [323, 14, 40, 40]}}]}]}],
 "links": [{"from": "LC-03", "el": "btn-open", "to": "LC-03-P1"}, {"from": "LC-03-P1", "el": "btn-close", "to": "@close"}]}
```

`els`는 누르는 요소의 `[x, y, 폭, 높이]`이며 `width` 기준 좌표다. 이미지를 직접 보고 잡는다. 화면과 연결을 추측한 부분은 만들기 전에 표로 확인받는다. SVG 화면은 `"svg": "파일"`로 넣고, 누르는 요소에 `<g id="btn-open" data-box="20 730 335 48">`이 있어야 한다. 없으면 PNG로 바꿔 넣는다.

## 3. 제작

```bash
python3 <이 스킬 폴더>/scripts/build_board.py board.json out
```

`out/figma-plugin.zip`(피그마용), `out/board.png`, `out/board.svg`가 나온다. 시안의 메모는 자동으로 빠진다.

## 4. 검수

1. 스크립트의 "확인:" 항목을 고치거나 이유를 알린다
2. `board.png`를 직접 본다. 화면을 가리는 선, 잘못된 도착지가 없는지
3. 확정한 시안과 화면·문구가 같은지, 이동 버튼이 빠짐없이 연결됐는지

## 5. 전달

`figma-plugin.zip`과 `board.png`를 전달하고 옮기는 순서를 안내한다.

1. zip을 풀고 **피그마 데스크톱 앱**에서 디자인 파일을 연다
2. Plugins → Development → Import plugin from manifest… → `manifest.json` 선택
3. Plugins → Development에서 메뉴를 고른다
   - **화면 + 프로토타입 연결:** 선은 Prototype 탭에서 보인다
   - **화면 + 프로토타입 연결 + 화살표:** 캔버스에 늘 보이는 화살표도 그린다. 화면을 옮겨도 화살표는 따라오지 않는다
4. 바텀시트는 프레임을 고르고 Prototype 탭에서 오버레이 위치를 Bottom center로 바꾼다. 플러그인으로는 바꿀 수 없다

SVG 보드를 통째로 끌어다 놓으면 프레임 하나가 되어 화면끼리 연결할 수 없다. 화살표를 직접 그어야 하면 메뉴 첫 번째로 만든 뒤 커넥터 플러그인을 쓴다: https://www.figma.com/community/plugin/751007211632768205

피그마에서 다시 실행하면 기존 화면 오른쪽에 새로 만들어지고, 이전 화면은 지워지지 않는다. 다음 단계로 `screen-spec-builder`를 제안한다.

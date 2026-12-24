# pm-skills

PRD부터 화면설계서, 프로토타입까지 기획 문서를 순서대로 만드는 Claude 스킬 8개입니다.

![와이어프레임 시안 예시](examples/wireframe-draft.svg)
<sub>`wireframe-draft-builder`의 스크립트로 만든 시안. 가상의 서비스 "동네책장"입니다.</sub>

## 이런 점을 신경 썼어요

- **없는 내용을 지어내지 않아요.** PRD에는 `[근거]`, `[가정]`, `[미정]`을 표시해서 무엇을 더 정해야 하는지 보여요.
- **문서끼리 이어져요.** IA에서 정한 화면 ID와 이름을 플로우차트와 와이어프레임에서 그대로 써요.
- **피그마로 옮길 수 있어요.** 와이어프레임을 화면별 프레임과 프로토타입 연결로 바꾸는 플러그인 파일을 만들어요.
- **전달하기 전에 검수해요.** 스킬마다 검수 목록이 있고, 확인하지 못한 항목은 "미검수"로 알리거나 따로 적어요.

## 스킬 목록

| 순서 | 스킬 | 하는 일 | 결과물 |
|---|---|---|---|
| 1 | [prd-writer](skills/prd-writer/SKILL.md) | 신규 서비스나 기능 개선의 PRD를 써요 | PRD 문서 |
| 2 | [ia-builder](skills/ia-builder/SKILL.md) | 메뉴와 화면 구조를 정리해요 | IA 표, 트리 도식(SVG) |
| 3 | [flowchart-builder](skills/flowchart-builder/SKILL.md) | 사용자 흐름과 조건 분기를 그려요 | 플로우차트(SVG) |
| 4 | [wireframe-draft-builder](skills/wireframe-draft-builder/SKILL.md) | 화면 시안을 그려 배치와 흐름을 확인받아요 | 기능별 시안 이미지 |
| 5 | [wireframe-figma-builder](skills/wireframe-figma-builder/SKILL.md) | 확정한 시안을 피그마로 옮겨요 | 피그마 플러그인 파일(zip) |
| 6 | [screen-spec-builder](skills/screen-spec-builder/SKILL.md) | 화면마다 정보와 동작을 표로 정리해요 | 화면설계서(SVG) |
| 7 | [design-system-builder](skills/design-system-builder/SKILL.md) | 레퍼런스를 규칙으로 바꿔 디자인 시스템을 만들어요 | 브랜드·파운데이션·컴포넌트·패턴 시트(SVG) |
| 8 | [prototype-builder](skills/prototype-builder/SKILL.md) | 눌러볼 수 있는 프로토타입을 만들어요 | HTML 파일 |

필요한 스킬만 골라 써도 됩니다.

## 설치

### Claude Code

```bash
git clone https://github.com/usieun/pm-skills.git
mkdir -p ~/.claude/skills
cp -R pm-skills/skills/* ~/.claude/skills/
```

같은 이름의 스킬이 이미 있으면 덮어쓰니 먼저 확인해 주세요. 설치한 뒤 새 세션을 열면 됩니다.

### Claude 앱

1. 이 페이지에서 **Code → Download ZIP**을 눌러 받고 압축을 풀어요.
2. `skills` 안에서 쓸 스킬 폴더를 하나씩 zip으로 압축해요.
3. Claude 설정의 스킬 메뉴에서 zip을 업로드해요.

### 필요한 것

- 와이어프레임과 화면설계서 스크립트는 Python 3으로 실행돼요. 따로 설치할 패키지는 없어요.
- PNG 미리보기까지 만들려면 `rsvg-convert`가 필요해요. 없으면 SVG만 나와요. macOS에서는 `brew install librsvg`로 설치해요.
- 피그마로 옮길 때는 피그마 데스크톱 앱이 필요해요.

## 사용 예시

평소처럼 말하면 맞는 스킬이 실행돼요.

```
이 아이디어로 PRD 써줘
이 PRD로 IA 만들어줘
서비스 전체 플로우차트 그려줘
와이어프레임 만들어줘
이 시안 피그마로 옮겨줘
화면설계서 만들어줘
```

## 화면설계서 예시

![화면설계서 예시](examples/screen-spec.svg)

## 의견

써보고 불편하거나 이상한 점이 있으면 Issues에 남겨 주세요. 도움이 됐다면 스타를 눌러 주세요!

## 라이선스

[MIT](LICENSE)

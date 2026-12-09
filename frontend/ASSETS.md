# 에셋 출처 (ASSETS)

SPEC §10: 라이선스가 확인된 에셋만 사용하고 출처를 여기에 기록한다.

## 픽셀 아트 — 자체 제작
| 파일 | 내용 | 원본 |
|---|---|---|
| `public/assets/raccoons.png` | 너구리 교관 5종 + guest, 24×24 프레임 29개 | `art/raccoon.mjs` |
| `public/assets/tiles.png` | 바닥·카펫·벽·창문 타일 16×16 | `art/props.mjs` |
| `public/assets/fx.png` | Zzz, 통과/반려 도장 16×16 | `art/props.mjs` |
| `public/assets/desk*.png`, `bookshelf.png`, `locker.png`, `blackboard.png` | 가구 | `art/props.mjs` |

- 이 프로젝트에서 코드로 직접 그린 그림이다(픽셀 격자 + 절차적 도형). 외부 이미지를 쓰지 않았다.
- 다시 만들기: `npm run sprites` → PNG와 `src/generated/sprites.json`이 다시 생성된다(난수 시드 고정이라 결과가 같다).
- 외부 에셋 팩으로 바꿀 때는 `src/generated/sprites.json`의 프레임 이름·순서(에이전트별 한 줄, 24×24)를 맞추면 된다.

## 폰트 — 갈무리 (Galmuri)
- 패키지: npm `galmuri` 2.40.3, 제작 Lee Minseo (quiple), https://github.com/quiple/galmuri
- 라이선스: **SIL Open Font License 1.1** (OFL-1.1). 상업·비상업 사용, 웹 번들 포함 허용. 폰트 파일 단독 판매는 금지.
- 사용처: 캔버스 글자(이름표, 말풍선, 칠판)와 사이드 패널 (`Galmuri11`, `Galmuri9`).

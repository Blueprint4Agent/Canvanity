# Canvanity 브랜드 자산과 테마

라이트·다크 테마는 배경이 투명한 [파란 C 마크](canvanity-mark.png)를 함께 사용한다.
[project.json](../../project.json)의 `logo`가 이 파일을 가리킨다. 루트에서 `make project-brand`를 실행하면
`src/frontend/project.local.json`과 `src/frontend/public/project-brand/logo.png`가 생성된다.
헤더·사이드바·인증 화면·브라우저 파비콘과 공유 메타데이터에서 이 로고를 사용한다.
네이티브 PNG·ICO·ICNS는 같은 마크에서 Tauri 도구로 생성한다.

## 색상

공통 색상은 src/frontend/src/styles/app.css의 기존 토큰이 소유한다. 명시적 다크와 OS 자동 다크는 같은 색상값을 사용한다.

| 용도 | 라이트 | 다크 |
| --- | --- | --- |
| 바탕 | #f8fbff | #0d1420 |
| 사이드바 | #eef5ff | #121e2e |
| 본문 | #142033 | #eaf2ff |
| 강조 | #2672d8 | #8cbcff |
| 기본 버튼 / 글자 | #2368c7 / #ffffff | #8abaff / #0c203a |
| 버튼 hover | #1b58ac | #a6cbff |

밝은 파랑은 표면·선택·포커스·정보 상태에 사용한다. 작은 텍스트와 버튼은 대비를 확보하고 오류·경고·성공의 의미 색상을 유지한다.

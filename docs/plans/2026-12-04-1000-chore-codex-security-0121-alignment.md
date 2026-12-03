---
title: codex-security npm 0.12.1 정합 — 스킬 변경 없이 기준 버전만 올린 기록
type: chore
date: 2026-12-04
status: done
---

# codex-security npm 0.12.1 정합

상류 `openai/codex-security` 태그 `npm-v0.12.1`(커밋 `ae56ef0606`)에 스킬을 맞춘 기록이다. 기준선은 npm 0.12.0(v0.12.0 릴리즈)이었다.
지난 기록은 `2026-12-03-1200-chore-codex-security-0120-alignment.md`다. 0.12.1은 2026-12-03 06:46Z에 npm에 게시됐고, 게시본을 격리 설치해 검증했다.

## 1. 상류 변경 (0.12.0 → 0.12.1, 4 커밋)

| 커밋 | 내용 | 스킬 영향 |
| --- | --- | --- |
| #2919 | hosted 스캔 초안을 실행 스레드에 묶는다. `prepare-scan-draft` 워크벤치 명령 추가, `set-scan-thread`가 hosted 초안의 기존 소유자를 바꾸지 않는다 | 없음. 스킬은 이 명령을 쓰지 않는다 |
| #2925 (breaking) | 의존성 취약점 조사를 한 흐름으로 합쳤다 | 없음. 감싸지 않는 기능이다 |
| #2928 | 0.12.0의 기본 모델 변경을 되돌렸다(`gpt-5.6-sol`·`xhigh`) | 없음. 스킬은 상류 모델을 부르지 않는다 |
| #2931 | 릴리즈 | — |

- 번들 플러그인에서 바뀐 파일은 `scripts/workbench/handoff.py`·`workbench_cli.py`·`workbench_db.py`·`workbench_source_scopes.py`와
  `mcp/server.mjs.br`뿐이다(게시본 0.12.0과 0.12.1 비교). 상류 스킬 문서·참조 문서·스키마는 같다.
- 매니페스트는 0.1.95 그대로다. `scripts/workbench_schema.py`가 같으므로 상태 DB 마이그레이션도 74 그대로다.
- SDK 소스에서 바뀐 파일은 `exploitability/` 아래와 `api.ts`·`cli.ts`·`config.ts`·`index.ts`·`project-config-schema.ts`다.
  고정 리터럴의 원본(`scan-comparison.ts`·`severity-review.ts`·`remediation.ts`·`security-policy.ts` 등)은 바뀌지 않았다.
- 스킬이 `loadUpstream`으로 쓰는 `dist` 함수 33개가 0.12.1에도 모두 있다.
- `codex-security skills add`는 0.12.1에도 있다.

## 2. 반영

스킬 동작은 바꾸지 않았다. 기준 버전 표기만 0.12.1로 올렸다.

- 각 스킬의 "기준 실측 버전", 스캔 스킬의 `npmVersion` 경고 기준, "npm 0.1.26~0.12.1은 모두 매니페스트 0.1.95" 같은 범위 표기.
- README·매뉴얼의 검증된 조합, 설치 권장 버전, 릴리즈 링크, 마이그레이션 안내(0.12.1은 더하지 않음).
- 매뉴얼에 "npm 0.12.1 변경" 절을 더했다. `docs/releasing.md` 재대조 태그와 결과 표를 갱신했다.
- "npm 0.12.0이 무엇을 바꿨다"는 이력 문장은 그대로 두었다.

## 3. 검증

수정 전 스킬(v0.12.0)이 0.12.1 게시본에서 그대로 통과했다(`repro-u4` 95·`repro-u1` 96·`repro-u7` 73·`repro-u5` 714·`repro-u8` 336,
`repro-u3` 관측 S5 0·S6 0·S9 1·S9b 0). 표기를 바꾼 뒤의 결과는 `docs/verification/phase0-results.md` 마지막 부록에 적었다.

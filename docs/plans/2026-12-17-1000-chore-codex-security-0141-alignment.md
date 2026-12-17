---
title: codex-security npm 0.14.1 정합 — policy 가이던스 조립 위치 이동, validationAssessments, diff·경로 스캔 finding 범위 대응 기록
type: chore
date: 2026-12-17
status: done
---

# codex-security npm 0.14.1 정합

상류 `openai/codex-security` 태그 `npm-v0.14.1`(커밋 `f2de46bd27`)에 스킬을 맞춘 기록이다. 기준선은 npm 0.12.1(v0.12.1 릴리즈)이었다.
그 사이에 0.13.0(`582429da47`, 2026-12-10 게시)과 0.14.0(`1a9a7881a3`, 2026-12-16 게시)이 있다. 0.12.1 → 0.14.1은 커밋 734개다.
지난 기록은 `2026-12-04-1000-chore-codex-security-0121-alignment.md`다. 네 버전(0.14.1·0.13.0·0.12.1·0.10.1) 모두 npm 게시본을 격리 설치해 검증했다.

## 1. 결론 요약

- 매니페스트는 0.1.95 그대로다. 상태 DB 마이그레이션은 0.13.0이 75번째(상류 `version` 83, handoff 전용 issue receipt 구분)를 더했다.
- 스킬이 `loadUpstream`으로 쓰는 `dist` 함수 33개는 모두 남았다.
- 고정 리터럴: scan-match 판정 문장, classify-severity 지시 9문단과 기본 루브릭, validate 단독 프롬프트, policy 세 단계 프롬프트 문장은 같다.
  바뀐 것은 remediation의 호스트 평가 머리 문장 하나다(아래 2.2).
- 수정 전 스킬(v0.12.1)은 0.14.1에서 `repro-u8`만 실패했다(P4g 3건, P11 1건). 원인은 2.1이다.
- 전체 인벤토리 헬퍼 결과는 0.12.1과 바이트 단위로 같았다(이 저장소 74개, 상류 저장소 1499개). 로컬 패치 인벤토리도 같았다. 커밋 diff 인벤토리는
  이름 바뀐 파일의 원래 경로가 하나 늘었다(npm-v0.12.1..npm-v0.14.1, 1460 → 1461).

## 2. 상류 변경과 반영

### 2.1 policy 가이던스 조립 위치 이동 (0.13.0, `d34b89424b` #3496)

- 하위·보고 SECURITY.md 절(`## SECURITY.md source: …`)을 붙이는 일을 `resolveSecurityPolicyGuidance`에서 `runSecurityPolicyStages` 안
  (`readGuidance()`)으로 옮겼다. 이 스킬은 앞 함수만 불러서 0.13.0 이상에서 하위 정책 절이 빠진 프롬프트를 만들었다. 크기 사전 검사도 하위 정책
  크기를 보지 못했다.
- 같은 커밋은 마무리 전에 하위·보고 정책 절을 다시 읽어 바뀌면 멈추고, policy 단계가 `blockedReason`으로 멈춰도 문서가 있으면 매니페스트를
  `blocked`로 다시 쓴다.
- 반영: `policy_draft.mjs`
  - `prepare`: 상류 `runSecurityPolicyStages`를 가짜 `run()`으로 불러 첫 프롬프트의 가이던스 JSON을 꺼낸다. 절을 읽는 `readPolicyEvidence`(링크·
    범위·Git 메타데이터 검사)는 export 되지 않아서 상류 코드를 그대로 쓰려면 이 방법뿐이다. 모델은 부르지 않고, 상류가 쓰는 임시 출력 디렉터리는 바로 지운다.
    0.12.x 이하는 `resolveSecurityPolicyGuidance` 결과를 그대로 쓴다(함수 본문으로 판별).
  - `finish`: 0.13.0 이상이면 같은 방법으로 가이던스를 다시 만들어 처음 값과 다르면 상류 문구로 멈춘다. 다시 읽기를 상류가 거부하면
    `recheck-failed` 구조로 멈춘다(`repro-u8` P8f2).
  - `save-stage`: 0.13.0 이상에서 policy 단계 blocked면 매니페스트를 `blocked`로 다시 쓴다.
- `repro-u8`에 P8f(하위 정책 변경 → 0.13.0+ 실패, 0.12.x 성공), P8g(policy 단계 blocked 매니페스트)를 더했다.

### 2.2 호스트 평가 필드 이름 (0.14.0, `dd8c0ce6ac` #3594) 외 remediation

- `continuumAssessment` → `validationAssessments`, 공급자에 Tenzai 추가. 사용자 JSON에서는 두 키를 모두 지운다. 머리 문장이
  "No host validation assessment was supplied. …"로 바뀌었다.
- 0.13.0(`b3ad0e7be3` #3598): 구조화 패치 결과 지시에 `List only files changed for this finding in "files".`를 더했다.
- 반영: patch·verify-fix SKILL.md에 버전별 머리 문장과 새 필드를 적었다. patch는 결과 보고의 변경 파일 목록에 같은 기준을 쓴다.

### 2.3 diff·경로 스캔 finding 범위 (0.13.0, `cda9b4a91d` #3560)

- 워크벤치 `complete-scan`이 diff 스캔은 등록 때 고정한 diff 인벤토리, 경로 스캔은 등록 경로로 finding 범위를 본다(0.12.x 이하는 deep만).
  이미 봉인한 번들에 범위 밖 finding이 있으면 "The sealed scan contains findings outside its requested scope"로 거부한다.
- 이 스킬은 finalizer CLI로 먼저 봉인한 뒤 `complete-scan`을 부르므로 이 거부가 곧 종결 실패다. `repro-u7`에 I17s(diff, 변경 파일 location →
  성공, 변경 안 된 파일만 → 0.13.0+ 거부)와 I17t(경로 스캔, 범위 밖 → 0.13.0+ 거부)를 더해 실측했다. 0.12.1은 두 경우 모두 종결한다.
- 반영: diff-scan SKILL.md에 finding마다 변경 파일 location을 하나 이상 두라고 적었다(상류 security-diff-scan 2단계와 같음). scan SKILL.md
  워크벤치 절에 경로 스캔 규칙을 적었다.

### 2.4 그 밖의 반영

- diff 인벤토리: 이름 바뀐 파일의 원래 경로 포함(0.14.0부터. 0.13.0 인벤토리는 0.12.1과 같은 1460개 — 실측), untracked 중첩 저장소 포함(0.13.0 #3466). diff-scan SKILL.md에 적었다.
- 보고서·SARIF: `scan.review.deferredCount`(#3220), SARIF 스캔 ID 위치(`runs[].properties.codexSecurityScanId`, #2667 breaking). scan SKILL.md에 적었다.
- 정책 헬퍼: `skill-runtime` `policy-resolve`가 `--scope='…'` 등호 형태를 쓴다. `-`로 시작하는 디렉터리는 공백 형태면 "argument is ambiguous"로
  실패하고 등호 형태면 0.10.1·0.14.1 모두 정책을 해결했다(실측). scan SKILL.md에 그렇게 적었다.
- validate: CLI `cs validate` 통합(#3842)과 기본 요약 출력은 CLI 렌더링 변경이라 절차는 같다고 적었다.

### 2.5 반영하지 않은 상류 변경

`cs validate`의 CVE·패키지 검증, 의존성 경보 SARIF 내보내기(#3711), encryption·PQC 감사 스킬(#3693), 컨테이너 최적화 스킬(#3586), Tenzai 런타임 테스트,
저장된 스캔 비교의 모델 호출 생략(#2646), Daybreak Blue 기본 모델(#2439), deep 스캔 `returnScanIdEarly`.

## 3. 검증 환경 메모

- 그룹 쓰기가 가능한 임시 디렉터리(예: 권한 775) 아래에 두면 상류 워크벤치가 "Scan output parent must not be group- or world-writable without the
  sticky bit."로 등록을 거부해 `repro-u7`·`repro-u8`·`repro-u5`·`repro-u3`이 대량 실패한다. 이 검사는 npm 0.1.5(상류 #118)부터 있어 버전과 무관하다. 자기채점의 `TMPDIR`은 소유자 전용(700)
  디렉터리로 준다. 사용자 스캔 디렉터리도 같은 조건이 필요하다(매뉴얼 "npm 0.13.0~0.14.1 변경" 절).

## 4. 검증

결과는 `docs/verification/phase0-results.md` 마지막 부록과 `docs/releasing.md` 7절 표에 적었다.

- 자기채점 6종: 네 버전 모두 exit 0, FAIL·SKIP·NOTE 0(u8은 0.13.0 이상 350, 그 아래 343).
- 종단간 스모크: policy 스킬만 0.14.1에서 돌렸다(정상 흐름 completed, 보고 정책 수정 시 finish 거부).
- 독립 리뷰: `policy_draft.mjs` 변경에서 심각도 낮은 1건만 나왔다. finish 재확인이 상류처럼 절 배열이 아니라 이어 붙인 문자열을 비교한다. 한 파일에 다른 절의 머리글과 본문을 옮겨 넣고 그 파일을 비우는 경우에만 결과가 다르다. 코드 주석에 한계로 적었다.

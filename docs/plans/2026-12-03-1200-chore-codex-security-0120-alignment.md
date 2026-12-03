---
title: codex-security npm 0.12.0 정합 — sealedAt 삭제, 상류 스킬 문서의 런타임 분리, 네이티브 애드온 삭제 대응 기록
type: chore
date: 2026-12-03
status: done
---

# codex-security npm 0.12.0 정합

상류 `openai/codex-security` 태그 `npm-v0.12.0`(커밋 `1d4e251dc5`)에 스킬을 맞춘 기록이다. 기준선은 npm 0.11.0(v0.11.0 릴리즈)이었다.
지난 기록은 `2026-11-24-1500-chore-codex-security-0110-alignment.md`다.

## 0. 레지스트리 사정

- 작업 초기에 이 PC에 설정된 npm 레지스트리에 한동안 연결할 수 없었다(ENOTFOUND). 그동안 `npm view`는 캐시된 메타데이터로 0.10.1까지만
  보여 줬다. 연결이 복구된 뒤에는 0.11.0·0.12.0이 바로 보였다.
- **교훈:** `npm view`가 성공해도 캐시에서 답했을 수 있다. "아직 게시되지 않았다"고 결론 내리기 전에 레지스트리에 실제로 연결되는지 먼저 확인한다.
- v0.11.0 릴리즈(2026-11-24 08:24Z)의 "0.11.0은 아직 npm에 없다"는 당시 사실이었다. 상류는 같은 날 18:46Z에 0.11.0을 게시했다. 지금은
  게시됐으므로 이번 릴리즈에서 README·매뉴얼의 "게시 전에는 0.10.1" 안내를 지웠다.
- 연결이 안 되는 동안은 상류 체크아웃의 태그 소스(플러그인 Python 스크립트·문서)와 전역 0.10.1로 검증했고, 복구 뒤 0.12.0·0.11.0 게시본으로
  다시 검증했다. 다른 레지스트리로 우회해 설치하는 것은 자동 모드 분류기가 막아서 하지 않았다.

## 1. 결론 요약 (소스 기준)

- 0.11.0 → 0.12.0은 49 커밋이다. 매니페스트는 0.1.95 그대로다. 상태 DB 마이그레이션이 72개에서 74개로 늘었다(73 native investigation
  time allowance, 74 completed scan history evidence).
- 스킬이 `loadUpstream`으로 쓰는 `runtime.js` 함수는 모두 남았다. `runtime.ts`에서 빠진 export는 Windows·자격증명 관련 함수뿐이다.
  `classify-severity`·`severity-review`·`severity-store`·`security-policy`·`scan-comparison`·`finding-catalogue`·`default-severity-rubric`
  소스는 바뀌지 않았다.
- 스킬이 직접 부르는 Node 헬퍼 명령(`generate-in-scope-files`·`make-diff-rank-input`·`make-repo-scope-input`·`bind-repo-scopes`·
  `copy-deep-review-input`·`normalize-candidates`·`resolve-security-md`)은 모두 남았다. 상류 `skill-runtime` POSIX 템플릿도 같은 헬퍼·인자다.

## 2. 상류 변경과 반영

### 2.1 `sealedAt` 삭제 (#2733, breaking)

- finalizer가 `scan.sealedAt`을 쓰지 않고 매니페스트 스키마에서도 지웠다. coverage.json 형식은 계속 봉인한다(`repro-u4` H3:
  artifacts `coverage.json`·`findings.json`).
- 0.11.0 소스 finalizer로 봉인해 `sealedAt`이 남은 번들을 0.12.0 검증기가 통과시켰다(옛 스캔을 읽는 scan-match·classify-severity 호환).
- 반영: `repro-u4`(A 블록 출력, H3)와 `repro-u3`(출력)이 사본 스키마로 `sealedAt` 유무를 골라 단언한다. 스캔 스킬 R6 문단에 적었다.

### 2.2 상류 스킬 문서의 런타임 분리 (#2296 `256cddf5eb`)

- fix-finding: 모드별 검증 절차를 `skills/fix-finding/references/verification-standard.md`·`references/verification-static.md`로, 출력 항목을
  `skills/fix-finding/references/summary.md`로 옮겼다. `## Workbench Remediation Stages`는 `references/skill-runtime.md` 워크벤치 주제로 갔다.
- verify-fix: 같은 방식으로 `skills/verify-fix/references/verification-standard.md`·`json-result.md`로 옮겼다. SKILL.md에서
  `verificationMode: static` 문구가 사라졌다.
- `remediation.ts`: `STATIC_VERIFICATION_INSTRUCTIONS` 상수를 지우고, 모드와 관계없이 선택한 검증 방법 파일 원문을 finding 앞에 넣는다
  (`verificationMethod()`). 검증 지시 머리말(동적·정적)과 `Custom patch validation instructions (JSON string):`는 같다.
- validation·attack-path: `## Scan integration`·`### Compact Workbench Diff`·`### Other phase-based scans`를 지웠다. compact 계약은
  `skills/security-diff-scan/references/compact-phases.md`로, 보고서 규칙은 `scan-artifacts.md`의 Phase 3·4 절로 옮겼다.
- core-scan: 정책 해결을 `security-guidance.md` 링크로 넘기고, 기본 루브릭 링크를 뺐다. security-scan·security-diff-scan·define-security-policy는
  시작·명령을 `skill-runtime` 주제(MCP `get_codex_security_skill_instructions` 또는 `node ./scripts/skill_runtime.mjs <topic>`)로 넘겼다.
- 반영:
  - patch: 선택한 모드의 검증 방법 파일과 `summary.md`를 읽기 목록에 넣었다. static 상수 대신 방법 파일 원문을 쓴다고 적었다.
  - verify-fix: **static 지원 판별을 고쳤다.** 수정 전 스킬은 SKILL.md의 `verificationMode: static` 문구로 판별해서 0.12.0에서 static을
    "지원 안 됨"으로 잘못 알렸을 것이다. 이제 문구 또는 `references/verification-static.md` 파일로 판별한다. 검증 방법 파일과 `json-result.md`를
    적었다.
  - scan: `security-guidance.md`를 읽지 않는 이유(0단계에서 같은 헬퍼로 정책 해결), validation·attack-path 절 삭제를 적었다.
  - scan: 0.12.0 `scan-artifacts.md`가 compact `validation`·`attack_path` 필드 정의를 지웠다(스킬은 이것을 권위로 불렀다). 권위를
    `schemas/tools/candidate-validations.schema.json`(`validationRecord`)·`candidate-attack-paths.schema.json`(결정별 형상)으로 옮기고
    `decision`↔`severity` 규칙과 열거값을 본문에 적었다. 필드·열거값이 스킬 목록과 같음을 대조했다. 순서 있는 결과 매핑은 `final-report.md`에 그대로 있다.
  - diff-scan·validate: 재대조 메모.
- 재발 방지: `repro-u4` M 블록을 넓혔다. `core-scan.md`→스캔, `skills/fix-finding/SKILL.md`→patch, `skills/verify-fix/SKILL.md`→verify-fix 짝마다
  상류가 링크한 문서를 스킬이 언급하는지 본다. 수정 전 문서로 돌리면 0.12.0 소스에서 8건 실패한다.

### 2.3 네이티브 애드온 삭제 (#2922)

- Rust 애드온(`plugins/codex-security/native`)을 지우고 Git 인벤토리·저장 스캔 읽기·Windows 파일 처리를 Node로 다시 구현했다. 런처는 애드온
  로드 검사를 뺐다.
- 0.12.0 게시본의 Node 인벤토리 헬퍼 출력을 0.10.1과 바이트 단위로 비교했다. 전체 인벤토리는 이 저장소 73개·상류 저장소 1499개, diff
  인벤토리(local-patch) 14개가 모두 같았다. `repro-u4` G·I·J 블록(추적 중인 무시 파일, 줄바꿈 경로, diff 인벤토리)도 통과했다.

### 2.4 확인만 한 변경

- `standalone-validation-prompt.ts`가 형식 줄(JSON/산문)을 붙인다. validate 스킬의 출력 규칙과 같다.
- 상류 기본 심각도 루브릭, 분류 지시 9문단, scan-match 판정 문장은 같다.
- 사라진 인용 7건 중 `searchError`·`error.kind`는 스킬 자체 식별자가 상류 문자열과 겹친 오탐이다. 나머지 5건은 위 반영 항목이다.

### 2.5 반영하지 않은 상류 변경

의존성 취약점 조사 개편(#2850 등), hosted 스캔 제외(#2735), `scan --host` 커밋 diff(#2915), GPT-6.1 Sol 기본 모델(#2358), Cheaper Inference
제거(#2885), Tenzai Test import(#2816).

## 3. 검증

| 설치본 | 수정 전 스킬(v0.11.0) | 수정 후 |
| --- | --- | --- |
| npm 0.12.0 | `repro-u4` FAIL 2(H3 `sealedAt`, M `security-guidance.md`, A 블록 출력 KeyError), 나머지 통과 | `repro-u4` 95·`repro-u1` 96·`repro-u7` 73·`repro-u5` 714·`repro-u8` 336, 모두 exit 0 |
| npm 0.11.0 | — | `repro-u4` 90, 나머지 같은 수치, 모두 exit 0 |
| npm 0.10.1 | — | `repro-u4` 90, 나머지 같은 수치, 모두 exit 0 |

FAIL·SKIP·NOTE 0. `repro-u3` 관측 S5 0·S6 0·S9 1·S9b 0(세 버전 같음). verify-fix의 static 판별 결함은 문서 지시라 자기채점으로 잡히지 않는다.
결과는 `docs/verification/phase0-results.md` 마지막 부록에도 적었다.

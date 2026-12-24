---
title: codex-security npm 0.17.0 정합 — 검증 규칙 파일 읽기, 경로별 후보, 미해결 단서 기록
type: chore
date: 2026-12-24
status: done
---

# codex-security npm 0.17.0 정합

상류 `openai/codex-security` 태그 `npm-v0.17.0`(커밋 `9a8c5acf14`)에 스킬을 맞춘 기록이다. 기준선은 npm 0.16.0(v0.16.0 릴리즈)이었다.
0.16.0 → 0.17.0은 커밋 59개다. 지난 기록은 `2026-12-23-1000-chore-codex-security-0160-alignment.md`다. 다섯 버전(0.17.0·0.16.0·0.15.0·0.14.1·0.10.1)을
npm 게시본으로 격리 설치해 검증했다.

## 1. 결론 요약

- 매니페스트는 0.1.95 그대로다. Node `engines`도 같다.
- **수정 전 스킬(v0.16.0)은 0.17.0에서 자기채점을 모두 통과했다.** 결함은 상류 문서 diff를 읽어 찾았다. 스캔 스킬이 읽지 않던
  `references/validate-scan-findings.md`에 새 판정 규칙이 들어갔다(`8ba6537fb6` #4284).
- 고정 리터럴의 원본(dist `scan-comparison`·`finding-catalogue`·`security-policy`·`severity-review`·`default-severity-rubric`·`remediation`·
  `standalone-validation-prompt`)은 0.16.0과 바이트 단위로 같다. 상류 `validation`·`fix-finding`·`verify-fix`·`security-diff-scan` 스킬 문서도 같다.
- 상태 DB 마이그레이션은 86번째(`version` 94)가 늘었다. 실제 상태 DB의 사본을 0.17.0이 열었다(85 → 86, `integrity_check` ok).

## 2. 상류 변경과 반영

### 2.1 판정 규칙과 후보 정리 (`8ba6537fb6` #4284)

| 상류 변경 | 반영 |
| --- | --- |
| `validate-scan-findings.md`에 여섯 문단 추가 | 스캔 3단계, deep-lite, diff 스캔, validate ledger 모드가 이 파일을 읽는다 |
| 브리프·`core-scan.md`의 새 점검 항목 | 런타임에 읽으므로 따로 옮기지 않는다 |
| 미해결 단서를 `resolved_questions`로 반환 | 이 스킬은 그 형식을 쓰지 않는다. 원시 후보 행 → `deferred` → `coverage.deferred`로 남긴다 |
| 경로마다 별도 candidate ID | 위치가 같으면 `instance`를 다르게 준다. 정규화기는 `cwe_ids`·`locations`·`instance`가 같은 행을 합친다(실측: 2행 → 1행, `instance`가 다르면 2행) |
| 중복은 남는 요약이 경로를 설명할 때만 닫음, `groupedFinding` | 원장에 인용을 남긴다. `groupedFinding`은 쓰지 않는다. 봉인기는 틀린 인용도 rc 0으로 봉인한다(실측) |
| 남은 공백을 `scope.limitations`에 요약 | 같은 필드에 쓴다. `report.md`에 나온다(실측) |

### 2.2 영향이 없음을 확인한 것

- 전체 인벤토리: 서브모듈(활성·해제)과 추적된 무시 파일을 담은 픽스처의 스코프 3개, 이 저장소, 상류 저장소에서 0.16.0과 출력이 같다.
  예외: 추적된 무시 파일의 상위 디렉터리를 심링크로 바꾸면 0.17.0은 그 경로를 뺀다(#4248 `inventoryEntry`, 실측). 스킬 절차는 바꿀 필요가 없다.
- `compare-scans`·`list-unmatched-scan-pairs`는 DB가 없을 때 새로 만들지 않는다(#4252). 출력은 같다.
- `attackPath.dataflow` 오류는 여전히 exit 2와 같은 머리 문장이다. 안쪽 이슈의 중첩만 한 단계 줄었다.

### 2.3 감싸지 않는 것

multi-pass 패치 적용 기준(#4305 breaking), 폴더 제외 대소문자와 Apply 복구(#4248의 나머지), Deep 스캔 Git 무시·서브모듈(#4271), 의존성 검증(#4247·#4219·#4214).
스킬은 `CODEX_SECURITY_EXCLUDE_PATHS`와 워크벤치 Apply를 쓰지 않는다. 이 항목들은 실측하지 않았다.

## 3. 시험 스크립트 변경

- `repro-u4` K5: 같은 위치의 두 경로가 `instance` 없이는 1행, 있으면 2행인지 본다.
- `repro-u4` M-읽기: 스캔·validate 스킬이 `validate-scan-findings.md`를 읽는지 본다. 수정 전 SKILL로 돌리면 2건 FAIL이다.
- `repro-u4` M-해시: 읽지 않는 상류 문서 여섯 개를 검토한 SHA-256과 대조한다. 있어야 할 버전에 파일이 없어도 FAIL이다.
- `repro-u8`: `U8_BLOCKS=policy|severity|all`(기본 `all`). 두 블록을 동시에 돌릴 수 있다.

## 4. 검증 결과

수정 전 스킬은 0.17.0과 0.16.0에서 결과가 같았다: `repro-u4` 96, `u1` 105, `u7` 82, `u5` 785, `u8` 350, 모두 exit 0, FAIL·SKIP·NOTE 0.

최종 결과:

| 스크립트 | npm 0.17.0 | npm 0.16.0 | npm 0.15.0 | npm 0.14.1 | npm 0.10.1 |
| --- | --- | --- | --- | --- | --- |
| `repro-u4.sh` | OK 106 | OK 106 | OK 106 | OK 105 | OK 100 |
| `repro-u1-search-command.sh` | OK 105 | OK 105 | OK 101 | OK 99 | OK 99 |
| `repro-u7-coverage-recovery.sh` | OK 82 | OK 82 | OK 82 | OK 82 | OK 82 |
| `repro-u5-match-validator.sh` | OK 785 | OK 785 | OK 772 | OK 772 | OK 772 |
| `repro-u8-policy-severity.sh` | OK 350 | OK 350 | OK 350 | OK 350 | OK 343 |
| `repro-u3.sh` 요약 | S5 0, S6 0, S9 1, S9b 0 | 같음 | 같음 | 같음 | 같음 |

모두 exit 0, FAIL·SKIP·NOTE 0이다. `repro-u8`은 두 블록으로 나눠 돌렸고, 합에서 공용 전제(P0) 1건의 중복을 뺐다.

### 4.1 종단간 확인

격리 상태 디렉터리에서 부트스트랩 → `register` → `contract` → 인벤토리 → 정규화 → 정산 → 봉인 → 검증 → `complete`를 0.17.0과 0.16.0에서 돌렸다.
같은 위치의 두 경로와 파서 단서 하나를 넣었다. 원장 3행, finding 2건, `deferred` 1건이 됐고 `report.md`에 한계 요약이 나왔다. 모든 단계가 rc 0이고
`complete`는 `status: complete`였다. 처음에는 시험 입력이 `CODEX_SECURITY_STARTED_AT`과 `coverage.mode`를 빠뜨려 거부됐다. 두 버전의 거부가 같았고, 스킬 문서의
표대로 채우자 통과했다.

## 5. 독립 코드 리뷰

opus 리뷰는 중요 5건과 nit 6건을 냈다. 상류 코드 계약에서 빠진 것은 찾지 못했다. 재현 가능한 두 건(봉인 거부, 심링크 인벤토리)은 다시 재서 확인했다.

- **중요(모두 반영)**: 같은 위치의 두 finding에 `identity.instance`가 필요하다는 안내와 리페어 항목이 없었다. 닫은 중복 행을 되살릴 절차가 없었다.
  M-해시가 안내문인 `skill-runtime.md`만 보고 실제 내용(`templates/skill-runtime/scans.md`·`posix.md`)을 보지 않았다. "전체 인벤토리가 같다"는 문장이
  심링크 상위 디렉터리에서 틀렸다. 설치 문서에 기준 버전 0.16.0이 한 곳 남았다.
- **반영한 nit**: 문서가 사라지면 FAIL, 해시 목록의 지원 범위 주석, u8 부분 실행의 마지막 줄, deep-scan의 낡은 요약, 이 절.
- **반영하지 않은 nit**: M-읽기가 파일 전체에서 문구를 찾는 점. 문구가 SKILL마다 한 번뿐이라 지금은 판정이 맞다.
- 작업 중 직접 찾은 것: 동결된 원장의 `summary`를 고치라고 쓴 모순. 5단계 finding의 `summary`를 고치도록 바꿨다.

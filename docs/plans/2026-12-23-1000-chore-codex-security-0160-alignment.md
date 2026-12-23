---
title: codex-security npm 0.16.0 정합 — policy 출력 바인딩, diff 스캔 base 커밋 정책, 자격증명 노출 규칙, scan-match lead 규칙 기록
type: chore
date: 2026-12-23
status: done
---

# codex-security npm 0.16.0 정합

상류 `openai/codex-security` 태그 `npm-v0.16.0`(커밋 `b7e421bfde`)에 스킬을 맞춘 기록이다. 기준선은 npm 0.15.0(v0.15.0 릴리즈)이었다.
0.15.0 → 0.16.0은 커밋 203개다. 그중 0.15.1(`cc2c36e002`)까지가 15개이고 의존성 갱신과 multipass 패치 리뷰 수정뿐이다.
지난 기록은 `2026-12-21-1000-chore-codex-security-0150-alignment.md`다. 네 버전(0.16.0·0.15.0·0.14.1·0.10.1)을 npm 게시본으로 격리 설치해 검증했다.
0.15.1은 수정 전·중간 단계에서 따로 돌렸다.

## 1. 결론 요약

- 매니페스트는 0.1.95 그대로다. 플러그인 `scripts/` 구성과 Node `engines`도 같다.
- 상태 DB 마이그레이션은 82~85번째(상류 `version` 78·89·90·93)가 늘었다. 기존 최대값 92보다 낮은 번호가 섞이지만 상류가 빠진 번호를 적용한다.
  0.15.0 워크벤치로 만든 상태(실행 중 diff 스캔 1건)를 0.16.0이 열었다(81 → 85, 스캔 행 유지, `integrity_check` ok). 실제 상태 DB의 사본도 85로 열렸다.
- **수정 전 스킬(v0.15.0)은 0.16.0에서 policy가 깨졌다.** `repro-u8` FAIL 129. 상류 `runSecurityPolicyStages`가 `outputDir` 대신 `bindPolicyOutput()`
  결과를 받게 바뀌어(#3967) `prepare`가 "Cannot read properties of undefined (reading 'identity')"로 끝났다. 나머지 `repro-u4`·`u1`·`u7`·`u5`·`u3`은 통과했다.
- **scan-match 검증기의 상류 이식이 낡았다(#4059).** `findingHistory`에 lead 규칙이 생겼다. 기존 픽스처는 lead가 없어 통과했으므로
  수정 전 매트릭스는 이 차이를 잡지 못했다. 상류 소스 diff를 읽어 찾았다(2.4).
- 고정 리터럴: classify-severity 지시·기본 루브릭, remediation 문장, standalone validation, policy 프롬프트(`repro-u8` P11 문자 단위 대조)는 같다.
  scan-comparison 판정 문장도 같고 비용 한도 문장만 `${CLI_NAME}`을 쓴다. severity-review는 빈 평가 문장 오류만 더했다.

## 2. 상류 변경과 반영

### 2.1 policy 출력 디렉터리 바인딩 (`0bbe5c00b6` #3967)

상류 `bindPolicyOutput(directory)`가 출력 디렉터리를 열어 두고 `{path, identity: [dir, dev, ino], verify, close}`를 돌려준다. `runSecurityPolicyStages`는
이 객체를 `output`으로 받고 쓰기 전후로 `verify()`를 부른다. `policy_draft.mjs`는 하위·보고 정책 가이던스를 상류 코드로 만들 때 이 함수를 가짜 `run()`으로
부른다. 그래서 dist에 `bindPolicyOutput`이 있으면 묶어서 넘기고 `finally`에서 닫는다. 0.15.x 이하를 위해 `outputDir`도 함께 넘긴다.
`threatmodel.md` 투영에 쓰는 `writeThreatModel`은 0.16.0에서도 문자열 경로를 받으므로 그대로 둔다. `repro-u8` P11의 상류 실행 스크립트도 같이 고쳤다.

### 2.2 diff 스캔의 base 커밋 정책 (`adb7c65fee` #2278)

상류 `references/security-guidance.md`가 "diff 스캔은 루트와 모든 하위 정책을 base 커밋에서 읽고 헬퍼에 `--revision <full-base-commit-id>`를 준다"를 더했다.
0.16.0 헬퍼 실측:

- `--revision <전체 SHA>`는 base 트리를 읽는다. head에서 지운 하위 `SECURITY.md`도 나온다.
- `HEAD~1` 같은 ref는 "the policy revision must be a full Git commit ID"(exit 2)로 거부된다.
- `--list`는 `--scope`와 함께 쓸 수 없다("--list cannot be combined with --scope").
- 0.15.0 헬퍼 도움말에는 `--revision`이 없다.

헬퍼 번들은 압축돼 있어 실행 없이 판별하려고 부트스트랩이 문서 문구로 `securityMdHelper.revisionArg`를 낸다. 참이면 diff-scan SKILL 0단계 3번이
(1) `--revision <base> --list`로 base 정책 목록을 얻고, (2) 변경 경로마다 조상의 가장 깊은 정책 디렉터리를 모아, (3) 디렉터리마다 `--revision <base>
--scope=<디렉터리>`로 해결해 한 파일에 잇는다. 리뷰 중에는 워킹트리의 `SECURITY.md`를 정책으로 읽지 않는다.

**리뷰에서 잡은 결함:** 첫 구현은 Phase 1 명령에 `--revision`만 더했다. diff 스캔의 스코프는 저장소 루트라서 헬퍼가 루트 정책만 냈고,
하위 정책은 리뷰 중 head에서 읽힐 수 있었다. 그러면 변경분이 스스로 완화한 하위 정책으로 자기 finding을 억제할 수 있다(#2278이 막으려던 경우).
시험 H14i는 `--scope app`으로만 재서 이 차이를 놓쳤다. H14i-5(루트 스코프는 루트 정책만 낸다)를 더했다.
종단간 확인: 0.16.0 부트스트랩 → `register --mode diff` → contract `baseRevision` → SKILL의 세 명령을 그대로 실행하면 `.`·`app` 두 블록에 base의
루트·지운 하위 정책이 나왔다.

### 2.3 소스 속 자격증명 (`adb7c65fee` #2278)

`core-scan.md`의 `Secrets Exposed In Source` 절이 기준이 됐고 baseline·focused 브리프는 그 절을 가리킨다. 새 규칙은 직접 열거할 때 숨김 파일 포함(ignore·제외 규칙 준수), `SECURITY.md`가
알려진 형식의 단독 키·토큰 finding을 제외할 수 있음(후보만 억제하고 파일 커버리지는 유지), 비밀번호·커스텀 자격증명·서버 토큰 노출은 계속 평가다.
`finding-detail-fields.md`에 `Credential exposure` 절이 생겼다. 스캔 SKILL은 `core-scan.md`를 끝까지 읽으므로 절을 직접 따른다고 적었고, deep-lite는
워커 프롬프트에 절 원문을 함께 준다. validate·verify-fix·patch에는 상류 문장(자격증명을 쓰지 않음, 교체가 남아도 소스 수정이 검증되면 `fixed`,
쓸 수 있는 자격증명이면 폐기 증거)을 옮겼다. diff 스캔은 "자격증명을 지우기만 하는 diff는 노출을 만들지 않는다"를 더했다.

### 2.4 scan-match lead 규칙 (`1d6a228b26` #4059)

상류 `findingHistory(before, after, groups, leadIds)`가 lead 이슈를 따로 다룬다. lead는 입력 `knownLeadIds`, `provenance.lead`, 비어 있지 않은
`provenance.corroboratingLeads`, lead의 `preservedIdentity`(ruleId+anchor+instance)와 같은 `identity`로 정한다. lead가 있으면:

- 카탈로그는 (이슈, 원천 위치)로 묶는다. 같은 `findingId`라도 위치가 다르면 다른 카드다.
- lead 그룹 안에 다른 `findingId`가 있으면 occurrence 단위로만 본다.
- 조정 키(`issueKeys(matches)`)는 명시 매칭 occurrence를 하나씩, 나머지를 (`findingId`, 위치)로 본다.

`validate_matches.py`에 `finding_history`·`finding_group_roots`·`identity_groups`를 옮기고 `reconcile_comparison`을 상류 순서로 다시 썼다.
uncertain·related 쌍은 상류처럼 대표 카드 ID의 키로 같은 그룹인지 본다. 검증기는 버전과 무관하게 0.16.0 규칙을 쓴다. lead가 없으면 0.15.x와 결과가 같다
(기존 픽스처 전부 0.15.0·0.15.1·0.16.0 dist와 일치). 새 픽스처 `leads.json` 5개는 0.16.0 dist 결과를 기록했고, 0.15.x dist와는 모두 다르다(실측).
`repro-u5` S 블록은 dist에 lead 규칙이 없으면 이 픽스처의 실측 대조를 건너뛴다(R 블록 기록값 대조는 항상 한다).

### 2.5 쓰지 않거나 감싸지 않는 것

- Standard 드래프트 `reviewState.reviewedFiles`(#2688, 선택 필드), triage `fixedRevision`과 `resolved` 판정 강화(#3965 — 비교 결과를 그대로 보여 줌).
- `optimize-container` CLI 명령화(#4021 breaking), multipass 패치 기본 모델(#4243), 스캐너 import 게시(#3076·#3056·#2719), 컨테이너 공유 레이어(#4187).

## 3. 시험 스크립트 변경

- `repro-u1`: H14a가 `revisionArg`를 플러그인 문서와 대조한다. H14i(새)는 base·head가 다른 저장소에서 `--revision` 해결, 워킹트리 대조군, `--list`,
  루트 스코프의 한계(H14i-5), 짧은 ref 거부를 본다. npm 0.16.0 이상인데 `revisionArg`가 거짓이면 실패한다. 0.15.x 이하에서는 거짓만 확인한다.
- `repro-u5`: `leads.json` 픽스처 5개(위치로 나뉘는 호출자, `knownLeadIds`와 이동한 호출자, 모호한 lead 그룹, 보존된 lead 신원, anchor만 같은 보존 신원). S 블록 버전 게이트.
- `repro-u8` P11: 상류 `runSecurityPolicyStages` 실행에 `bindPolicyOutput`을 쓴다.
- 작업 중 실수: H14i 초안이 0.15.x에서 `skip`을 써 스크립트가 INCOMPLETE(exit 2)로 끝났다. 버전 분기는 `ok`로 기록하게 바꿨다. `--list`에 `--scope`를
  붙였다가 헬퍼 오류로 실패했다. lead 픽스처 하나는 기대값(`complete`)을 잘못 짐작했고 상류 실측으로 고쳤다.

## 4. 검증 결과

수정 전 스킬(v0.15.0):

| 스크립트 | npm 0.16.0 | npm 0.15.1 |
| --- | --- | --- |
| `repro-u4.sh` | exit 0, OK 96 | 같음 |
| `repro-u1-search-command.sh` | exit 0, OK 99 | 같음 |
| `repro-u7-coverage-recovery.sh` | exit 0, OK 82 | 같음 |
| `repro-u5-match-validator.sh` | exit 0, OK 716 | 같음 |
| `repro-u8-policy-severity.sh` | **exit 1, FAIL 129** | exit 0, OK 350 |
| `repro-u3.sh` 요약 | S5 0, S9 1, S9b 0 | 같음 |

최종 트리 결과:

| 스크립트 | npm 0.16.0 | npm 0.15.0 | npm 0.14.1 | npm 0.10.1 |
| --- | --- | --- | --- | --- |
| `repro-u4.sh` | exit 0, OK 96 | 같음(96) | exit 0, OK 95 | exit 0, OK 90 |
| `repro-u1-search-command.sh` | exit 0, OK 105 | exit 0, OK 101 | exit 0, OK 99 | 같음(99) |
| `repro-u7-coverage-recovery.sh` | exit 0, OK 82 | 같음 | 같음 | 같음 |
| `repro-u5-match-validator.sh` | exit 0, OK 785 | exit 0, OK 772 | 같음(772) | 같음(772) |
| `repro-u8-policy-severity.sh` | exit 0, OK 350 | 같음 | 같음 | exit 0, OK 343 |
| `repro-u3.sh` 요약 | S5 0, S6 0, S9 1, S9b 0 | 같음 | 같음 | 같음 |

FAIL·SKIP·NOTE 0이다. 수치 차이는 버전별로만 도는 검사 때문이다(u1은 H14i가 0.16.0에서 5건, u5는 lead 픽스처의 dist 실측 대조가 0.16.0에서만 돈다,
u4는 0.15.0+의 Node 봉인기 검사).

### 4.1 종단간 확인 (npm 0.16.0)

실제 부트스트랩 출력과 스킬 명령 줄을 고치지 않고 썼다. 상태 디렉터리는 격리했다.

| 흐름 | 결과 |
| --- | --- |
| diff 스캔 0단계 | 부트스트랩 `revisionArg=true` → `register --mode diff --diff-target refs` rc 0 → contract `baseRevision`(전체 SHA) → SKILL 3번의 `--list`·변경 경로·디렉터리별 해결 rc 0, `.`·`app` 블록에 base의 루트·지운 하위 정책 출력 |
| policy `prepare` | 수정 전 rc 2(`reading 'identity'`), 수정 후 rc 0. `repro-u8` 전체(prepare → save-stage → finalize) 통과 |
| 상태 DB 이전 | 0.15.0 워크벤치 상태(스캔 1건)를 0.16.0이 열었다(81 → 85). 실제 상태 DB 사본도 85, `integrity_check` ok |

실행 환경 메모: 상류 워크벤치·봉인기는 상위 경로에 sticky bit 없는 그룹 쓰기 디렉터리가 있으면 거부한다. 그래서 시험은 `TMPDIR`을 권한 700 경로에 두었다.

## 5. 독립 코드 리뷰

opus 리뷰는 중요 1건과 nit 12건을 냈다. 리뷰어는 검증기 이식을 차등 퍼징으로 확인했다. 0.16.0 dist `findingHistory`와 TS 원문 이식 `reconcileComparison`을
17,000건, 실제 `matchScanFindingsInternal`을 2,500건 대조했고 불일치는 0건이었다.

- **중요(반영)**: diff 스캔이 루트 스코프로만 base 정책을 해결했다(2.2).
- 반영한 nit: `priorGroupConcerns`가 lead로 나뉜 그룹 일부만 보고함(신원 그룹으로 되돌림), `policy_draft.mjs`의 `close()` 실패 시 임시 디렉터리 정리 누락,
  u8 P11의 `close()` 누락, 문서의 버전·마이그레이션·픽스처 수 표기, diff-scan의 번호·출처 표기, 숨김 파일 문구를 상류 조건대로, scan-match 문서의 lead 규칙과
  0.15.x 편차 명시, u1 H14i의 버전 조건, u5 S 게이트를 dist 버전 비교로, 보존 신원 분기만 검사하는 픽스처 추가(`preserved-identity-anchor-only`,
  0.15.0 dist와 결과가 다름).
- 반영하지 않음: `knownLeadIds: null`을 빈 배열로 받는 관대함(상류 zod는 거부). 기존 `knownFindingGroups`와 같은 처리라 그대로 둔다.
  S 게이트의 건너뛰기를 SKIP 대신 OK로 기록한다(SKIP은 스크립트를 INCOMPLETE로 만든다. 건너뛴 사유를 OK 줄에 적는다).


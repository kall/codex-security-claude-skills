---
title: codex-security npm 0.15.0 정합 — 상류 Python 제거(Node 워크벤치·헬퍼), 취약점 체인 패스, related 프로브 결함 수정 기록
type: chore
date: 2026-12-21
status: done
---

# codex-security npm 0.15.0 정합

상류 `openai/codex-security` 태그 `npm-v0.15.0`(커밋 `1ae4d37229`, 2026-12-21)에 스킬을 맞춘 기록이다. 기준선은 npm 0.14.1(v0.14.1 릴리즈)이었다.
0.14.1 → 0.15.0은 커밋 206개다. 지난 기록은 `2026-12-17-1000-chore-codex-security-0141-alignment.md`다. 네 버전(0.15.0·0.14.1·0.13.0·0.10.1)을
npm 게시본으로 격리 설치해 검증했다.

## 1. 결론 요약

- 매니페스트는 0.1.95 그대로다. 상태 DB 마이그레이션은 76~81번째(상류 `version` 84~87·91·92)가 늘었다. 0.14.1 Python 워크벤치로 만든 상태
  디렉터리(완료 스캔과 finding 포함)를 0.15.0 Node 워크벤치가 그대로 열었다(`list-scans`·`list-findings` rc 0, 마이그레이션 75 → 81).
- **가장 큰 변경은 상류의 Python 제거다(#3713 breaking).** 워크벤치 CLI가 `scripts/workbench_db.mjs`가 됐고, 봉인·검증·DB 사본이 런처의
  `--helper finalize-scan-contract|validate-scan-contract|snapshot-sqlite`가 됐다. 수정 전 스킬(v0.14.1)은 0.15.0에서 스캔 봉인·워크벤치·policy 투영·
  classify 사본이 모두 실패했다(`repro-u4` FAIL 28, `repro-u8` FAIL 93, `repro-u3` 실패, `repro-u7` SKIP 16).
- 고정 리터럴: classify-severity 지시 9문단, severity-review, validate 단독 프롬프트는 같다. remediation 문장은 같고 위치만 바뀌었다.
  scan-comparison은 카탈로그만 보는 비교 분기에만 문장을 더했다. security-policy의 순환 링크 오류 문구는 다른 함수로 옮겨졌다.
- **기존 결함 발견**: v0.14.1 scan-match 스킬의 `related` 지원 프로브가 npm 0.14.0~0.14.1 도움말 문장을 알아보지 못해 `related` 쌍을 빼고 저장했다(2.4).

## 2. 상류 변경과 반영

### 2.1 Python 제거 (`87c6382162` #3713, `c67769e2f8` #3882)

- 부트스트랩이 파일 존재로 고른 결과를 새 키로 낸다: `workbenchCli`(`python`·`node`·`unavailable`), `scanFinalizer`·`contractValidator`
  (`python` 또는 `node-helper`). Node 런타임 사본(`workbench_db.py` 없음, `workbench_db.mjs` 있음)에서는 `bind-repo-scopes`의 coverage 인자 판정도 바꿨다.
- `workbench_glue.py`는 `workbenchCli.kind`로 실행기를 고르고, 자식 환경에서 `NODE_`·`OPENSSL_` 접두 변수를 모두 지운다(`NODE_OPTIONS` 주입 차단).
- **실패 분류(리뷰에서 발견)**: 상류 Node 워크벤치(`runWorkbenchCli`)는 모든 예외를 한 줄(개행은 `\u000a` 문자열)·rc=1로 쓴다. 그래서 손상 DB나
  `node:sqlite` 없는 Node 같은 인프라 장애도 거부와 형상이 같아 glue가 `gate`(3선택지 안내)로 잘못 분류했다(0.14.1 Python은 `infra`).
  Node 사본에서는 SQLite·Node 런타임 오류 문구로 `infra`를 다시 가른다(`repro-u7` I12n-5·6, 실제 손상 DB로도 확인).
- bootstrap은 Node 워크벤치를 고를 때 신뢰 Node에 `node:sqlite`의 `DatabaseSync`가 있는지, 빌드 산출물 `mcp/helpers.mjs`가 있는지 확인한다.
  스킬 명령은 항상 `CODEX_MCP_NODE_PATH`를 주므로 런처가 SQLite 기능으로 Node를 다시 고르지 않기 때문이다(`repro-u1` H14a-10·11).
- policy는 `threatmodel.md`를 `dist/artifact-export.js`의 `writeThreatModel`로 투영한다(상류 `security-policy.js`와 같음). 실패 경고는 상류 헬퍼 문구다.
- classify-severity는 읽기 전용 DB 사본을 `--helper snapshot-sqlite`로 만든다.
- Node finalizer의 오류 문구가 모두 바뀌었다(스캔 SKILL 리페어 루프에 세 형식을 적었다). 계약 위반은 그대로 exit 2다.
- Node finalizer는 스캔 디렉터리 상위 경로의 sticky 없는 그룹·기타 쓰기 권한을 거부한다. Python finalizer에는 없던 검사다.
- 상류 `engines`가 `^22.22.2 || ^24.15.0 || ^26.0.0`이 됐다(#3851).
- 이 저장소 스크립트(`bootstrap.py` 등)는 계속 Python 3.10+가 필요하다.

### 2.2 취약점 체인 패스 (`7814eb8bd8` #2950)

`core-scan.md` 9항, `finding-discovery`, diff `compact-phases.md`에 `references/chain-findings.md`를 읽는 패스가 생겼다. 스캔 SKILL은 4b절로,
diff-scan은 discovery 뒤 validation 전에, deep-lite는 부모가 단일 원장에 1회 수행한다. 파일이 없는 사본은 건너뛴다.
`repro-u4` M 블록(상류 `core-scan.md` 링크 문서 대조)이 새 링크를 잡았다.

### 2.3 인용 경고 (`final-report.md`·`scan-contract.md`)

상류는 드래프트 영수증과 봉인 전에 없는 파일·파일 끝을 넘는 줄 범위를 경고한다. 이미 봉인된 결과는 건너뛴다(상류 helpers
`findingSourceWarnings()`가 `wasSealed`면 빈 배열). 종단간 스모크에서 18줄 파일에 `endLine` 40을 넣은 번들을 먼저 봉인하면 `scan.warnings`가 없었고,
봉인하지 않은 draft를 `complete`에 넘기면 `"src/download.js" cites line 40 but the file has 18 lines.`가 기록됐다. 그래서 스캔 SKILL에 봉인 전
줄 범위 직접 확인을 더했다.

### 2.4 scan-match related 프로브 (기존 결함)

`save-scan-comparison --help` 문장은 0.13.0 이하 "Comparison payload supports related findings.", 0.14.0~0.14.1 "…; related is optional."(`2a5b2f75e2` #3027),
0.15.0 "The related array is optional."이다. v0.14.1 스킬은 첫 문장만 봤으므로 0.14.x에서 `related`를 빼고 저장했다(`droppedRelatedCount`로 건수만
보고). 이번에 세 문장을 모두 받게 고치고 `repro-u5` U0a로 실제 도움말을 고정했다. 0.14.1 정합 때는 프로브 문장 변경을 대조 대상에 넣지 않아 놓쳤다.

### 2.5 감싸지 않는 것

`fix-finding-multipass`(#3846·#4012), HTML 결과 보고서(#2647), HackerOne 보고서(#2169), Standard 스캔 의존성 리뷰(#3865), 스캔 중 finding 갱신 피드(#2671),
스캔·워커 지시 digest. 상류 네이티브 deep 워커 프롬프트(`references/deep-scan/discovery.md`)는 deep-lite가 쓰지 않는다.

## 3. 시험 스크립트 변경

- `repro-u4`·`repro-u3`·`repro-u7`·`repro-u5`: 봉인·검증·워크벤치 호출을 사본 종류(파일 존재)로 고르는 함수로 바꿨다. u7에 I12n(Node 워크벤치 실패 분류,
  `NODE_OPTIONS` 차단) 4건, u5에 U0a(프로브 세 문장)·U0b를 더했다. u1 H14a-9가 새 부트스트랩 키를 플러그인 파일과 대조한다.
- `repro-u8` P6e: 0.15.0에서는 `threatmodel.md` 자리에 디렉터리를 미리 두어 투영을 실패시킨다.
- 작업 중 실수: u4의 Python 경로 함수(`FIN`·`VAL`)가 자기 자신을 부르게 바뀌어 0.14.1 이하에서 세그폴트가 났다. 0.15.0만 돌렸을 때는 드러나지 않았고
  네 버전 매트릭스에서 잡혔다.

## 4. 검증 결과

최종 트리 결과다.

| 스크립트 | npm 0.15.0 | npm 0.14.1 | npm 0.13.0 | npm 0.10.1 |
| --- | --- | --- | --- | --- |
| `repro-u4.sh` | exit 0, OK 96 | exit 0, OK 95 | 같음(95) | exit 0, OK 90 |
| `repro-u1-search-command.sh` | exit 0, OK 99 | exit 0, OK 97 | 같음(97) | 같음(97) |
| `repro-u7-coverage-recovery.sh` | exit 0, OK 82 | 같음 | 같음 | 같음 |
| `repro-u5-match-validator.sh` | exit 0, OK 716 | 같음 | 같음 | 같음 |
| `repro-u8-policy-severity.sh` | exit 0, OK 350 | 같음 | 같음 | exit 0, OK 343 |
| `repro-u3.sh` 요약 | S5 0, S6 0, S9 1, S9b 0 | 같음 | 같음 | 같음 |

FAIL·SKIP·NOTE 0이다. 수치 차이는 버전별로만 도는 검사 때문이다(u4는 0.15.0의 Node 봉인기 검사, u1은 H14a-10·11이 Node 사본에서만 돈다).

### 4.1 종단간 스모크 테스트 (npm 0.15.0)

실제 부트스트랩 출력과 스킬 명령 줄을 고치지 않고 썼다. 상태 디렉터리는 격리했다(실제 `~/.codex/state`는 열지 않았다).

| 흐름 | 결과 |
| --- | --- |
| 표준 스캔(픽스처 저장소, 서브에이전트가 스캔 SKILL을 따름) | 부트스트랩 `workbenchCli=node`, `scanFinalizer`·`contractValidator=node-helper`. register·봉인·검증·complete rc 0, `report.md`·`exports/results.sarif`·`threatmodel.md` 생성, `list-findings`가 finding을 돌려줌. SKILL 명령 줄 수정 0건 |
| 인용 경고 | 18줄 파일에 `endLine` 40을 넣고 먼저 봉인하면 `scan.warnings`가 없다. 봉인하지 않은 draft를 `complete`에 넘기면 `"src/download.js" cites line 40 but the file has 18 lines.`가 기록된다(상류 `findingSourceWarnings()`가 봉인된 번들을 건너뜀) |
| 경로 범위 스캔(`src`) | 범위 밖 location만 가진 finding은 봉인 뒤 `complete`가 거부했다. 봉인 번들은 고칠 수 없어(`sealed artifact changed or is missing`, exit 2) `fail` 후 새 스캔으로 통과 |
| diff 스캔(refs, working tree) | 인벤토리·정규화·봉인·검증·complete 모두 rc 0 |
| deep-lite 정규화 | raw 파일 2개를 한 번에 정규화(3행 → 2행), 봉인·complete rc 0 |
| scan-match `related` 저장 | 0.15.0은 "The related array is optional.", 0.14.1은 "related is optional"로 프로브 일치. `related` 쌍을 저장하고 `compare-scans`로 다시 읽었다(`scan_comparisons.result_json`) |
| 상태 DB 이전 | 0.14.1 Python 워크벤치로 만든 상태(완료 스캔·finding)를 0.15.0이 열었다. 마이그레이션 75 → 81 |
| 손상 DB | glue `check-running`이 `failureKind: infra`로 분류(수정 전에는 gate) |

실행 환경 메모: 상태 디렉터리를 sticky bit 없는 775 디렉터리 아래에 두면 워크벤치 `register`가 거부했다. 검사는 `/`까지 모든 상위 디렉터리를 본다. 그래서 시험은 `TMPDIR`과 상태 디렉터리를 권한 700 경로 아래에 두었다.

독립 코드 리뷰(opus)는 Node 워크벤치 실패 분류 결함 1건(important)과 nit 6건을 냈다. 모두 반영했다(2.1, 시험 u1 H14a-10·11, u7 I12n-4·5·6, u4 상위 경로 사전 검사).

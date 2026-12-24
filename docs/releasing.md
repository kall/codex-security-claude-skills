# 릴리즈 절차 (Claude 보안 스킬)

배포 형식은 **GitHub 공개 릴리즈 + tarball**이다. 사용자는 링크 하나만 받아 설치한다
([매뉴얼 0절](install-and-usage.md#0-빠른-설치-릴리즈-tarball--링크-하나로)).

## 1. 배포본 빌드

```bash
bash tools/make-release.sh --version v0.1.0 --repo kall/codex-security-claude-skills
```

산출물은 `dist/`에 생성된다(git 추적 제외).

- `dist/codex-security-claude-skills-<version>.tar.gz`
- `dist/SHA256SUMS`

스크립트가 하는 일:

1. `SKILL.md`를 가진 스킬 디렉터리 **전부** + `install.sh` + `skills/README.md` 수집
   (`__pycache__` 제외). `bootstrap.py`나 공용 관문 `workflow_digest.mjs`가 빠지면 **빌드를 중단**한다.
2. 매뉴얼(`docs/install-and-usage.md`)과 재검증 도구 수집 — `repro-u3.sh`, `repro-u4.sh`,
   `repro-u1-search-command.sh`, `repro-u5-match-validator.sh`, `repro-u7-coverage-recovery.sh`,
   `repro-u8-policy-severity.sh`, 그리고 `fixtures/` 전체(하위 디렉터리 `scan-match/` 포함 —
   `repro-u5`가 이 픽스처가 없으면 exit 2다).
3. `LICENSE` 복사 + `NOTICE` 생성(업스트림 Apache-2.0 파생 관계·비지원 경로 명시).
4. 배포본 진입점 `README.md` 생성(설치 3줄 + 검증된 플러그인 조합).
5. **배포본에 없는 문서로의 상대 링크를 절대 GitHub URL로 치환**한다(개발 기록 문서는 담지
   않으므로 링크가 깨지지 않게). 배포본 안에 존재하는 링크는 상대 경로를 유지한다.
6. 결정론적 tarball + `SHA256SUMS` 생성. 같은 커밋이면 언제 어디서 빌드해도 바이트 단위로 같다. 파일 목록을
   정렬하고(`--sort=name`), 소유자·그룹을 지우고, 모든 항목의 mtime을 HEAD 커밋 시각으로 고정하고(`--mtime`),
   권한을 umask와 무관하게 정규화하고(실행 비트만 보존), gzip 헤더에 이름·시각을 넣지 않는다(`gzip -n`).
   v0.8.1까지는 빌드 시각이 mtime에 들어가 재빌드마다 바이트가 달랐다(내용은 같음). 그래서 게시 전후에
   tarball을 대조할 때 v0.8.1 이하 자산은 `cmp` 대신 풀어서 `diff -r`로 비교한다.
   커밋하지 않은 변경이 있으면 내용은 작업 트리를, 시각은 HEAD 커밋을 따르므로 릴리즈는 커밋된 트리에서 빌드한다.

## 2. 배포본 검증 (업로드 전 필수)

실제 사용자 경로를 그대로 재현한다. 저장소 밖 임시 디렉터리에서:

```bash
T=$(mktemp -d) && cp dist/*.tar.gz dist/SHA256SUMS "$T"/ && cd "$T"
sha256sum -c SHA256SUMS
tar xzf codex-security-claude-skills-*.tar.gz
CLAUDE_SKILLS_DIR="$T/skills" bash codex-security-claude-skills-*/skills/install.sh --copy --check
D=codex-security-claude-skills-*/docs/verification/scripts
bash $D/repro-u4.sh                  # 봉인 계약 + 인벤토리 정확성
bash $D/repro-u1-search-command.sh   # 검색 명령 확보와 신뢰 게이트
bash $D/repro-u7-coverage-recovery.sh  # 커버리지 정직성 + 복구 경로
bash $D/repro-u5-match-validator.sh  # 매칭 검증기
bash $D/repro-u8-policy-severity.sh  # SECURITY.md 초안·심각도 재분류 결정론 부분
```

기대: 체크섬 OK → 스킬 9종 설치 → 프로브가 플러그인 경로·버전(매니페스트·npm)·검색 명령·정규화·경로 바인딩·
diff 입력·Node·SECURITY.md 헬퍼·게이트 사본 보고, "사용 불가" 경고 줄 없음(`--check`도 **exit 0/2/1** 세 값을 낸다 — 2는 ripgrep
미확보이며 통과가 아니다) → 자기 채점 스크립트 다섯 개가 모두 `ALL ASSERTIONS PASSED`(exit 0).

**exit 2(`INCOMPLETE`)는 통과가 아니다.** 전제(ripgrep, 플러그인 사본)를 확보하지 못해 검증하지
못한 블록이 있다는 뜻이다. 릴리즈 검증에서는 exit 2를 실패로 취급하고, 전제를 갖춘 뒤 다시 돌린다
— 그러지 않으면 "핵심 주장이 미검증인 상태"와 "전부 통과"가 같은 신호가 된다.

플러그인이 없는 PC도 함께 확인하려면 npm 전역 경로를 빈 디렉터리로 가려 프로브가 exit 1 +
설치 안내를 내는지 본다.

## 3. 루트 README 갱신 (자동 아님)

`make-release.sh`는 배포본 **내부** README(`$PKG/README.md`)만 `${VERSION}`으로 채워서
생성한다. 저장소 루트의 `README.md`·`README.ko.md`는 별도 파일이라 스크립트가 건드리지
않는다 — 태그만 새로 따고 이 두 파일을 그대로 두면 "설치" 섹션의 복사/붙여넣기 문구가
이전 버전 태그(`.../releases/tag/<이전 버전>`)를 계속 가리키게 된다.

버전마다 다음을 수동으로 갱신하고 같은 커밋에 포함한다:

- `README.md`: "Install (users)" 아래 복사/붙여넣기 코드 블록의 태그 URL
- `README.ko.md`: "설치 (사용자)" 아래 복사/붙여넣기 코드 블록의 태그 URL

## 4. 업로드

```bash
gh release create v0.1.0 --repo kall/codex-security-claude-skills \
  dist/codex-security-claude-skills-v0.1.0.tar.gz dist/SHA256SUMS \
  --title 'codex-security-claude-skills-v0.1.0' --notes-file RELEASE_NOTES.md
```

빌드 스크립트가 종료 시 이 명령과 사용자용 설치 안내문을 실제 URL로 출력한다.

## 5. 릴리즈 노트에 반드시 넣을 것

**형식(v0.1.0부터 고정)**: 하나의 노트에 **영문 → 한국어** 두 벌을 담는다. 맨 위에
`*(한국어 버전은 아래로 스크롤 / Korean version below)*`, 한국어 섹션(`## 한국어`) 머리에
`*(English version above)*`를 두고 두 섹션 사이는 `---`로 나눈다. 두 벌은 같은 내용을 담되
번역투가 아니라 각 언어로 자연스럽게 쓴다. **한국어는 존댓말(~합니다체)로 작성한다.**

내용은 순서대로, **맨 위 항목이 가장 중요하다** — 끝까지 읽지 않는 독자가 많으므로 가장 먼저
전달해야 할 내용을 최상단에 둔다.

- **Claude에게 링크만 주고 설치를 맡겨도 된다**: 릴리즈 URL을 Claude Code 세션에 주고
  "설치해줘"라고 하면 아래 curl/sha256sum/tar/install.sh 과정을 그대로 수행한다.
  첫 문단에 **그대로 복사/붙여넣기할 수 있는 문구**를 코드 블록으로 넣는다. 반드시
  `.../releases/tag/<version>` 형태의 **태그가 박힌 URL**을 쓴다(`/releases` 인덱스
  페이지는 Claude가 최신 버전과 에셋 파일명을 다시 추론해야 해서 모호함). 예:

  ```
  https://github.com/kall/codex-security-claude-skills/releases/tag/v0.1.0 이거 설치해줘
  ```

  버전마다 이 URL을 갱신해야 한다(§3 루트 README 갱신, §6 버전 정책과 동일한 이유).
- **검증된 플러그인 조합**: `@openai/codex-security@<npm 버전>` / 플러그인 매니페스트
  `<manifest 버전>`. 스킬은 플러그인 문서를 런타임에 읽으므로 이 조합이 호환성의 기준이다.
- **게이트 사본 차이**: 같은 매니페스트 버전에서도 워킹트리 게이트가 하드 실패/경고로 갈린다.
  `--check`가 판별해준다는 안내([매뉴얼 3.4절](install-and-usage.md#34-플러그인-사본별-동작-차이-확인-권장)).
- 플러그인 자동 설치를 하지 않는다는 사실과 `npm install -g @openai/codex-security` 안내.
- 지원 범위: 비 Codex 경로이며 업스트림 OpenAI 지원 대상이 아님.

## 6. 버전 정책

**번호는 검증 대상 `@openai/codex-security`의 npm 버전과 같은 값을 쓴다**(v0.1.18부터).
스킬이 플러그인 문서를 런타임에 읽으므로 호환성을 결정하는 것은 플러그인 릴리즈이고, 번호가
곧 "어느 플러그인에 맞춰 검증했는가"를 가리킨다. 스킬만 고친 재배포가 필요하면 같은 플러그인
번호 뒤에 접미사를 붙인다(예: `v0.1.18-1`). 릴리즈 노트 첫머리에 이 규칙을 한 문단으로
설명해 0.1.0 → 0.1.18 같은 점프를 오해하지 않게 한다.

tarball 이름·최상위 디렉터리·`NOTICE`·문서 링크가 모두 `--version` 값을 쓴다. 링크가 태그에
고정되므로 **태그를 만든 뒤(또는 같은 이름으로 만들 예정으로) 빌드**한다. 이미 배포한 버전의
tarball을 교체하지 말고 새 버전을 올린다 — 사용자가 체크섬으로 무결성을 검증한다.

## 7. 플러그인 업데이트 대응

업스트림이 번들 플러그인을 갱신하면 스킬 동작이 바뀔 수 있다. 순서:

1. **고정한 상류 영문 리터럴을 새 상류 태그와 다시 대조한다.** 아래 네 곳은 상류 원문을 복사 시점 커밋
   (태그 `npm-v0.1.29` = `6620a380f86c26d6c6428a660b2a90c3b5a1fa45`)과 함께 고정했다. 마지막 재대조는
   태그 `npm-v0.17.0` = `9a8c5acf14`이다. 직전은 `npm-v0.16.0` = `b7e421bfde`(0.15.1 = `cc2c36e002` 포함), 그 앞은 `npm-v0.15.0` = `1ae4d37229`, 그 앞은 `npm-v0.14.1` = `f2de46bd27`(0.13.0 = `582429da47`, 0.14.0 = `1a9a7881a3` 포함), 그 앞은 `npm-v0.12.1` = `ae56ef0606`, 그 앞은 `npm-v0.12.0` = `1d4e251dc5`, 그 앞은 `npm-v0.11.0` = `353fbf8f5c`, 0.10.1 포함. 그 앞은 `npm-v0.10.0` = `f465432bc4`, 그 앞은 `npm-v0.9.1` = `fe1089ab51` — 0.8.3 포함, 0.9.0은 npm에 게시되지 않았다. 그 앞은 `npm-v0.8.2` =
   `79ff4bde8a4685b9c31ad8f449bdb40df8f468f7`, 그 앞은 `npm-v0.8.1` =
   `1f2f96d562b98216257e7f7cdacd40c446b97f70`, 그 앞은 `npm-v0.8.0` =
   `71bd7ae0e9bc859fb8fe9bc4b590b8f8998b19aa`, 그 앞은 `npm-v0.7.0` =
   `f05a0b096cc881242ddf34a4d6b3ce0f322f3cf9`, 그 앞은 `npm-v0.6.0` =
   `13dcc6fec00aaf4c23a6fa7e375ccc1726b22836`. 더 앞은 `npm-v0.5.1` = `b2fa51576d81cda5e311e7eb89131ffb13daad8b`,
   `npm-v0.5.0` = `03414ad84e91a8638bde85af08c47fe957dc9323`, `npm-v0.4.0` = `559b492b22bb457aea8ff88c1bd41aacc2cec8bf`, `npm-v0.2.0` = `4949af70fcfadff154f6e8fdf100faa5bf2f8169`).
   - scan-match: `comparisonPrompt()`(0.4.0 약 973행) 원문이 같았다. 0.5.0은 `scan-comparison.ts`를 바꾸지 않았다.
     0.5.1은 내부 구현만 바꿨고 판정 문장은 같다. 0.6.0 설치본의 `dist/scan-comparison.js`·`dist/finding-catalogue.js`는
     0.5.1 설치본과 바이트 단위로 같다. 0.7.0·0.8.0·0.8.1·0.8.2도 `scan-comparison.ts`·`finding-catalogue.ts`를 바꾸지 않았다. 0.9.1은 판정 문장 8줄은 그대로 두고
     `crossModeSite` 조건부 문장을 더했다. 상류도 single-turn 판정에는 넣지 않으므로 스킬은 반영하지 않는다(scan-match SKILL.md).
     0.10.0은 판정 문장을 바꾸지 않았다(`dist/finding-catalogue.js`도 0.9.1과 같다). `matchCompletedScan`의 이전 스캔 선택만 바뀌었다.
     0.13.0~0.14.1은 `scan-comparison.ts`를 크게 고쳤지만(공급자 선택·저장 트랜잭션·늦은 배치) 판정 문장은 같다. 오류 문구 둘만 사라졌다.
     0.15.0은 카탈로그만 보는 비교(`compareCatalogue`) 분기에만 문장을 더했다. 기본 페이지 비교 프롬프트는 같다.
     0.16.0은 프롬프트 문장을 바꾸지 않았다. 비용 한도 문장만 `${CLI_NAME}`을 쓴다. 대신 `findingHistory`에 lead 규칙(#4059)이 생겨 검증기를 고쳤다.
   - classify-severity: 지시 8문단이 같았다. 0.4.0은 행 번호만 바뀌었다(`classify-severity.ts` 166–173행).
     0.5.0은 8문단을 새 모듈 `severity-review.ts`의 `severityReviewInstructions`로 옮겼다(#1662, 호스트 리뷰와
     공유). 문장과 조립 순서는 같다. 0.5.1은 `classify-severity.ts`·`severity-store.ts`의 내부 구현만 바꿨고
     `severity-review.ts`는 바꾸지 않았다. 0.6.0(#1765, breaking)도 지시 8문단(`severity-review.ts` 27행)은 같다.
     바뀐 것은 계약이다. 루브릭을 생략하면 상류 기본 루브릭(`default-severity-rubric.ts`)으로 모델이 판정하고,
     finding마다 독립 리뷰를 `--runs`번(기본 3) 해 `reviewSeverity`가 다수결을 한다. 재사용 조건에 리뷰 횟수
     일치가 더해졌다(마이그레이션 52). 기본 루브릭은 원문을 복사하지 않고 검토한 원문의 SHA-256 목록(`UPSTREAM_DEFAULT_RUBRIC_SHA256S`)만
     고정했다. 0.7.0·0.8.0·0.8.1·0.8.2는 지시 8문단과 분류 계약이 0.6.0과 같고, 기본 루브릭 SHA-256도 같다.
     0.9.1(0.8.3부터)은 지시 8문단이 같다. 기본 루브릭 원문이 플러그인 문서에서 생성되며 정리됐고(#2260), 보고용
     `rubricSha256`이 원문의 일반 SHA-256으로, 체크포인트는 `rubricCheckpointSha256`(= `workflowDigest`)으로 나뉘었다(#2262).
     새 원문을 검토해 SHA-256을 목록에 더했다. `repro-u8` S1·S5·S7은 `dist/severity-rubric.js` 유무로 digest 계약을 고르고,
     S12는 Node로 import한 원문의 SHA-256이 목록에 있는지 본다(0.9.1 dist는 템플릿 리터럴이 아니라 일반 문자열이다).
     0.10.1(#2619)은 지시를 9문단으로 늘렸다. 새 문단을 검토해 변형 목록에 더했다(0.11.0도 같음, 기본 루브릭 dist 바이트 같음).
     0.10.0은 지시 8문단과 기본 루브릭(`dist/default-severity-rubric.js` 바이트 같음)이 같다. 문서 읽기에 링크 경로 검사가
     더해졌고(#2430), 스킬은 prepare dry-run에도 같은 문서 루트를 넘긴다(`repro-u8` S6L).
     0.13.0~0.14.1은 지시 9문단과 기본 루브릭이 같다. 문서를 스냅샷 순서로 넣는 변경(#3805) 등은 상류 dist 함수로 그대로 따른다.
     0.15.0도 지시 9문단이 같다(dist 리터럴 대조). DB 사본은 `--helper snapshot-sqlite`로 만든다(#3713·#3882).
     0.16.0도 지시와 기본 루브릭이 같다. 심각도 검토 파서에 "Severity assessment text must not be blank." 오류만 생겼다.
   - patch: 검증 지시 주입 문구(`cli.ts` 0.4.0 약 7688행, 0.5.0 약 7747행)가 같았다. 0.5.1은 이 두 줄(약 99–100행)과
     verify-fix 머리말을 `remediation.ts`로 옮겼다(#1684, hosted patch·verification 지원). 문장은 같다.
     0.6.0은 이 두 줄을 그대로 두고(약 108–113행) 앞에 static 분기를 더했다(#1854). static 머리말(약 109행)과
     `STATIC_VERIFICATION_INSTRUCTIONS`(약 38–39행)를 `npm-v0.6.0` 원문으로 새로 고정했다. 0.7.0 재대조에서
     모든 문장이 같다. 위치만 바뀌었다(`remediation.ts` static 머리말 약 90행, 검증 지시 주입 문구 약 93행, 상수 약 26–27행).
     0.7.0에서 `remediation.ts`가 바뀐 것은 hosted verification의 `checks` 스키마 삭제(#1951)뿐이고 `patch` 프롬프트와 무관하다.
     0.8.0·0.8.1·0.8.2는 `remediation.ts`를 바꾸지 않았다. 0.9.1은 verify 요청 분할(`verificationBatches`)만 더했고 문장은 같다.
     0.10.0은 고정한 문장을 바꾸지 않고 구조화 패치 결과 지시 뒤에 `blocked` 사유 문단을 더했다(#2609). 스킬 outcome 매핑에 반영했다.
     0.11.0은 호스트 Continuum 평가가 없을 때의 머리 문장(`STANDALONE_REMEDIATION_EVIDENCE`, #2794)을 더했다. 고정 문장은 같다.
     0.12.0은 static 상수 `STATIC_VERIFICATION_INSTRUCTIONS`를 지우고 선택한 검증 방법 파일 원문을 넣는다(#2296). 검증 지시 머리말 두 줄은 같다.
     0.13.0은 구조화 패치 결과 지시에 "List only files changed for this finding"을 더했다(#3598). 0.14.0은 호스트 평가 필드를
     `validationAssessments`로 바꾸고 머리 문장을 "No host validation assessment was supplied. …"로 바꿨다(#3594). 고정 문장 두 줄은 같다.
     0.15.0은 머리 문장 상수를 `multi-pass/finding.ts`로 옮겼다(문장 같음). 고정 문장 두 줄도 같다.
     0.16.0도 고정 문장 두 줄이 같다(단독 수정 증거·검증 리터럴 대조).
   - 0.17.0 재대조: 위 원본에 해당하는 게시본 dist(`scan-comparison`·`finding-catalogue`·`security-policy`·`severity-review`·
     `default-severity-rubric`·`remediation`·`standalone-validation-prompt`)가 0.16.0과 바이트 단위로 같다(`diff -rq`). 모든 리터럴이 같다.
   - policy: 단계 프롬프트는 같았다. 진행 문구 `[1/3]`·`[2/3]`이 0.3.0(#1416)에서 바뀌어 리터럴과 복사 시점
     커밋을 `npm-v0.4.0`(커밋 `559b492b2`)으로 갱신했다. 그래서 npm 0.2.0 설치본에서는 `repro-u8` P7이 실패한다
     (의도한 드리프트 검출). 0.5.0은 `security-policy.ts`·`security-policy-cli.ts`를 바꾸지 않았다. 0.5.1은 공통 지시
     8번째 줄을 바꿨다(#1741, elevated Windows sandbox): "Inspect the selected component directly; sibling source
     and Git metadata are unavailable." → "Inspect only the selected component; do not inspect sibling source or Git
     metadata." 리터럴과 복사 시점 커밋을 `npm-v0.5.1`(커밋 `b2fa51576`)로 갱신했다. 그래서 npm 0.5.0 설치본에서는
     `repro-u8` P7·P11이 실패한다(의도한 드리프트 검출). 0.6.0 재대조에서 프롬프트 리터럴과 진행 문구는 같다.
     diff 미리보기 구현만 Python difflib에서 Node로 바뀌었다(#1837). 시그니처가 같아 스킬은 영향이 없다(`repro-u8` P8 통과).
     0.7.0 재대조에서도 프롬프트 리터럴과 진행 문구는 같다. 1 MiB 정책 한도와 그 오류 문구가 지워졌다(#1883).
     그래서 한도 문구는 0.6.0 이하 전용 조각(`sizeLimitFragments`)으로 나눴다. `repro-u8`이 0.6.0 이하 dist에서는
     이 문구가 있는지, 0.7.0 이상 dist에서는 없는지 확인한다. 0.8.0 재대조에서도 프롬프트 리터럴·진행 문구·오류 문구는
     같다. 정책 탐색이 Git 무시 파일을 빼도록 바뀌었다(#1535). 스킬은 그 탐색을 상류 함수로 하므로 리터럴과 무관하다.
     0.8.1·0.8.2는 `security-policy.ts`·`security-policy-cli.ts`를 바꾸지 않았다. 0.9.1은 `security-policy.ts`에 텔레메트리
     콜백 타입 한 줄만 더했다(리터럴 같음). 0.10.0은 정책 파일 탐색만 고쳤다(#2572·#2573, 리터럴 같음). 0.8.2는 리터럴과 무관한
     `runtime.ts`의 출력 디렉터리 검사 함수 이름을 바꿨다(#2120). 리터럴 대조(P7·P11)와 별개로 `repro-u8` P3가
     `prepare` 실행으로 이런 dist 함수 이름 변경을 잡는다(0.8.2 정합 전 스킬은 P3~P11에서 113건 실패).
     0.13.0은 리터럴을 바꾸지 않고 하위·보고 정책 절을 붙이는 곳을 `runSecurityPolicyStages` 안으로 옮겼다(#3496). 리터럴이 같아도
     조립 위치가 바뀌면 P11(런타임 프롬프트 동등성)과 P4g(크기 사전 검사)가 잡는다(0.14.1 정합 전 스킬은 4건 실패).
   - validate: 0.13.0~0.15.0은 단독 검증 문서와 프롬프트를 바꾸지 않았다(CLI `cs validate` 통합 #3842는 렌더링 변경). 0.12.0은 `standalone-validation.md` 5단계의 출력 형식 문장을 프롬프트 형식 줄로 옮겼다(스킬 출력 규칙과 같음). 0.5.0·0.5.1·0.6.0·0.7.0·0.8.0·0.8.1·0.8.2·0.9.1·0.10.0·0.10.1·0.11.0은 `references/standalone-validation.md`·`references/static-finding-assessment.md`를 바꾸지
     않았다.

   상류 저장소에서 `git diff npm-v<이전> npm-v<새 버전> -- <원본 파일>`로 원본을 보고, 바뀌었으면 리터럴과 복사
   시점 커밋을 함께 갱신한다. 회귀 스크립트만으로는 전부 잡히지 않는다. `default-severity-rubric.ts`가 바뀌었으면
   새 원문을 검토한 뒤 그 SHA-256을 `UPSTREAM_DEFAULT_RUBRIC_SHA256S` 맨 앞에 더한다(옛 값은 지원하는 옛 버전용으로 둔다).

   | 고정 위치 | 상류 원본 | 드리프트 자동 감지 |
   | --- | --- | --- |
   | `skills/codex-security-scan-match/SKILL.md` 「상류 판정 문장」 | `sdk/typescript/src/scan-comparison.ts` `comparisonPrompt()` | 없음 — 컴파일된 `dist/scan-comparison.js`에 같은 문자열이 있지만 회귀 스크립트가 대조하지 않는다(블록 S는 카탈로그·조정 결과만 대조) |
   | `skills/codex-security-policy/scripts/policy_draft.mjs` `UPSTREAM_*` | `sdk/typescript/src/security-policy.ts` `runSecurityPolicyStages()`(복사 시점 `npm-v0.5.1`, `npm-v0.6.0`·`npm-v0.7.0`·`npm-v0.8.0`·`npm-v0.8.1`·`npm-v0.8.2`에서 재대조 — 같음. 1 MiB 한도 문구는 0.6.0 이하 전용 `sizeLimitFragments`) | `repro-u8` P7·P11이 설치된 dist와 대조 |
   | `skills/codex-security-classify-severity/scripts/classify_severity.mjs` `UPSTREAM_CLASSIFY_INSTRUCTION_VARIANTS`(검토한 변형 목록. 상류가 지시를 바꾸면 새 문장을 검토한 뒤 **새 변형을 더한다** — 기존 변형은 지원하는 옛 버전용으로 둔다) | `sdk/typescript/src/severity-review.ts` `severityReviewInstructions`(npm 0.5.0부터, #1662. 0.10.1부터 9문단, #2619). 0.4.0 이하는 `sdk/typescript/src/classify-severity.ts` `classifySeverityInternal()` | 있음 — 스킬 `prepare`가 다르면 중단하고, `repro-u8` S12가 대조(`dist/severity-review.js`가 있으면 거기서, 없으면 `dist/classify-severity.js`에서) |
   | `skills/codex-security-classify-severity/scripts/classify_severity.mjs` `UPSTREAM_DEFAULT_RUBRIC_SHA256S`(검토한 기본 루브릭 원문의 SHA-256 목록, 원문은 고정하지 않음) | `sdk/typescript/src/default-severity-rubric.ts`(npm 0.6.0부터, #1765. 0.8.3부터 플러그인 `references/default-severity-rubric.md`에서 생성) | 있음 — 스킬 `prepare`가 다르면 `defaultRubricDrift: true`로 알리고(중단하지 않음), `repro-u8` S12가 `dist/default-severity-rubric.js`와 대조 |
   | `skills/codex-security-patch/SKILL.md` 「검증 지시의 위치와 상류 주입 문구」 | `sdk/typescript/src/remediation.ts`의 검증 프롬프트 조립(npm 0.5.1부터, #1684). 0.5.0 이하는 `sdk/typescript/src/cli.ts` `runSkill()`의 검증 프롬프트 블록. static 머리말과 `STATIC_VERIFICATION_INSTRUCTIONS`는 `remediation.ts`(`npm-v0.6.0`, #1854. `npm-v0.7.0`·`npm-v0.8.0`·`npm-v0.8.1`·`npm-v0.8.2`에서 재대조 — 같음) | 없음 — 컴파일된 `dist/remediation.js`(0.5.0 이하 `dist/cli.js`)에 같은 문자열이 있지만 회귀 스크립트가 대조하지 않는다 |
   | (고정 리터럴 없음) `skills/codex-security-validate/SKILL.md` 단독 모드 | 플러그인 `references/standalone-validation.md`·`references/static-finding-assessment.md`(상류 `validate`가 프롬프트에 싣는 두 문서, #1423) | 해당 없음 — 스킬이 런타임에 두 문서를 읽는다. 상류가 두 문서 말고 다른 지시를 프롬프트에 더하면 잡히지 않으므로 `sdk/typescript/src/standalone-validation-prompt.ts`의 diff를 본다 |

2. 새 플러그인으로 자기 채점 스크립트 다섯(`repro-u4.sh`, `repro-u1-search-command.sh`,
   `repro-u7-coverage-recovery.sh`, `repro-u5-match-validator.sh`, `repro-u8-policy-severity.sh`)과
   관측형 `repro-u3.sh` 실행 → 계약 변화 확인. exit 2는 미검증이므로 전제를 갖춰 다시 돌린다.
   npm 0.4.0 정합에서 늘어난 블록은 다음과 같다.
   - `repro-u4`: F 블록(coverage 스키마에 `completeness`가 있는지로 SARIF 형상 분기), I17~I20(diff 인벤토리가
     내용으로 바이너리를 빼고 삭제 파일을 넣음), L 블록(L0 부트스트랩 헬퍼 종류, L1 `bind-repo-scopes`, L2 `copy-deep-review-input`,
     L3 새 finding 검증 오류 문구).
   - `repro-u7`: I5x 블록(`completeness` 없는 coverage의 정산 요약과 사람용 신호).
   - `repro-u1`: H14a-5~7(`npmVersion`·`coverageCompleteness`·헬퍼 종류), H14b-8~9(헬퍼 불가·하위 명령별 판정).

   npm 0.6.0 정합에서는 `repro-u8`에 S13(리뷰 횟수·다수결)이 늘었고, S7·S12가 0.6.0 계약(상속 거부, 기본 루브릭
   SHA-256)을 함께 본다. classify-severity 스크립트는 0.6.0과 0.5.1 이하의 계약을 함께 지원하므로, **`repro-u8`의
   S 블록을 0.6.0과 0.5.1 설치본 양쪽에서** 돌린다. 0.5.1에서는 S13이 0.6.0 전용 NOTE를 낸다.

   기준 버전 하나만 돌리지 않는다. 지원하는 버전마다 7.2절 방법으로 격리 설치본을 만들어 같은 스크립트를 돌린다.
   npm 0.4.0 정합(2026-10-17)에서는 다음을 확인했다.

   | 설치본 | 결과 |
   | --- | --- |
   | npm 0.4.0·0.3.0 | `repro-u4`(OK 80)·`repro-u1`(95)·`repro-u7`(70)·`repro-u5`(714)·`repro-u8`(284) 모두 exit 0. `repro-u3` S5 exit 0(경고 사본) |
   | npm 0.2.0 | `repro-u4`(OK 71, 0.4.0 전용 검사는 NOTE)·`repro-u1`·`repro-u7`·`repro-u5` 통과. `repro-u8`은 P7 리터럴 드리프트 1건만 실패(1번 policy). `repro-u3` 관측 결과는 0.3.0·0.4.0과 같다 |
   | npm 0.1.32 이하 | 다시 검증하지 않음 |

   npm 0.5.0 정합(2026-10-20)에서는 다음을 확인했다.

   | 설치본 | 결과 |
   | --- | --- |
   | npm 0.5.0·0.4.0·0.3.0 | `repro-u4`(OK 80)·`repro-u1`(95)·`repro-u7`(70)·`repro-u5`(714)·`repro-u8`(284) 모두 exit 0. `repro-u3` 관측 S5 0·S6 0·S9 1·S9b 0 |
   | npm 0.2.0 | `repro-u4`(OK 71, 0.3.0 이후 전용 검사는 NOTE)·`repro-u1`(95)·`repro-u7`(70)·`repro-u5`(714) 통과. `repro-u8`은 OK 283, P7 리터럴 드리프트 1건만 실패(의도된 검출). `repro-u3` 관측 결과는 0.5.0과 같다 |
   | npm 0.1.32 이하 | 다시 검증하지 않음 |

   npm 0.5.1 정합(2026-10-21)에서는 다음을 확인했다.

   | 설치본 | 결과 |
   | --- | --- |
   | npm 0.5.1 | `repro-u4`(OK 80)·`repro-u1`(95)·`repro-u7`(70)·`repro-u5`(714)·`repro-u8`(284) 모두 exit 0. `repro-u3` 관측 S5 0·S6 0·S9 1·S9b 0 |
   | npm 0.5.0 | `repro-u4`(OK 80)·`repro-u1`(95)·`repro-u7`(70)·`repro-u5`(714) exit 0. `repro-u8`은 OK 282, P7·P11만 실패(0.5.1 policy 리터럴 변경을 잡는 의도된 드리프트 검출) |
   | npm 0.4.0 이하 | 이번에 다시 돌리지 않음. 결과는 위 npm 0.5.0 정합 때 기록 그대로다 |

   npm 0.6.0 정합(2026-10-22)에서는 다음을 확인했다.

   | 설치본 | 결과 |
   | --- | --- |
   | npm 0.6.0 | `repro-u4`(OK 80)·`repro-u1`(95)·`repro-u7`(70)·`repro-u5`(714)·`repro-u8`(321) 모두 exit 0. `repro-u3` 관측 S5 0·S6 0·S9 1·S9b 0 |
   | npm 0.5.1 | `repro-u4`(OK 80)·`repro-u1`(95)·`repro-u7`(70)·`repro-u5`(714)·`repro-u8`(292, S13 0.6.0 전용 NOTE 1건) 모두 exit 0. `repro-u3` 관측 0.6.0과 같다 |
   | npm 0.5.0 이하 | 이번에 다시 돌리지 않음. 결과는 위 정합 때 기록 그대로다 |

   npm 0.7.0 정합에서는 인벤토리 도우미의 경로 판정이 늘었다. `repro-u4` G0(부트스트랩 `inScopeInventory`·
   `diffRankInput` kind를 사본 파일과 대조, G·I·J 블록은 그 kind의 명령으로 실행), `repro-u1` H14a-8·H14b-8~9
   (두 키), H14g(1 MiB 정책 한도는 0.6.0 이하만), `repro-u8` P4·P4c(정책 크기 한도는 0.6.0 이하만)이다.
   스크립트가 0.7.0과 0.6.0 이하를 함께 지원하므로 **0.7.0과 0.6.0 설치본 양쪽에서** 돌린다.

   npm 0.7.0 정합(2026-10-26)에서는 다음을 확인했다.

   | 설치본 | 결과 |
   | --- | --- |
   | npm 0.7.0 | `repro-u4`(OK 81)·`repro-u1`(96)·`repro-u7`(70)·`repro-u5`(714)·`repro-u8`(332) 모두 exit 0, FAIL·SKIP·NOTE 0. `repro-u3` 관측 S5 0·S6 0·S9 1·S9b 0 |
   | npm 0.6.0 | `repro-u4`(OK 81)·`repro-u1`(96)·`repro-u7`(70)·`repro-u5`(714)·`repro-u8`(324) 모두 exit 0, FAIL·SKIP·NOTE 0. `repro-u3` 관측 0.7.0과 같다 |
   | npm 0.5.1 이하 | 이번에 다시 돌리지 않음. 결과는 위 정합 때 기록 그대로다 |

   npm 0.8.0 정합에서는 경로 바인딩 인자 판정이 늘었다. `repro-u4` L0b(부트스트랩 `bindRepoScopes.coverageArg`를 사본의
   `scripts/review_state.py`와 대조), L1(그 값으로 `--coverage`를 붙이거나 뺌), L1c(0.8.0 사본에 `--coverage`를 주면
   `Unknown option '--coverage'`로 거부되는 대조군), `repro-u7` I17h(0.8.0이면 매니페스트만 바인딩하고 coverage를 직접 맞춤),
   `repro-u7` I5y(정산의 `includePaths` 불일치 경고와 대조군), `repro-u1` H14a-7·H14b-8·H14b-9(`coverageArg` 값)이다. **0.8.0과 0.7.0 설치본 양쪽에서** 돌린다.

   npm 0.8.0 정합(2026-10-28)에서는 다음을 확인했다.

   | 설치본 | 결과 |
   | --- | --- |
   | npm 0.8.0 | `repro-u4`(OK 84)·`repro-u1`(96)·`repro-u7`(73)·`repro-u5`(714)·`repro-u8`(332) 모두 exit 0, FAIL·SKIP·NOTE 0. `repro-u3` 관측 S5 0·S6 0·S9 1·S9b 0 |
   | npm 0.7.0 | `repro-u4`(OK 82)·`repro-u1`(96)·`repro-u7`(73)·`repro-u5`(714)·`repro-u8`(332) 모두 exit 0, FAIL·SKIP·NOTE 0. `repro-u3` 관측 0.8.0과 같다 |
   | npm 0.6.0 이하 | 이번에 다시 돌리지 않음. 결과는 위 정합 때 기록 그대로다 |

   npm 0.8.1 정합(2026-10-29)에서는 스크립트를 바꾸지 않았다. 스킬 경로에 닿는 상류 변경이 없었다.

   | 설치본 | 결과 |
   | --- | --- |
   | npm 0.8.1 | `repro-u4`(OK 84)·`repro-u1`(96)·`repro-u7`(73)·`repro-u5`(714)·`repro-u8`(332) 모두 exit 0, FAIL·SKIP·NOTE 0. `repro-u3` 관측 S5 0·S6 0·S9 1·S9b 0 |
   | npm 0.8.0 이하 | 이번에 다시 돌리지 않음. 자기채점 스크립트는 v0.8.0 때와 같고 스킬 코드는 주석과 안내 문구만 바뀌었다. 결과는 위 기록 그대로다 |

   npm 0.8.2 정합(2026-10-30)에서는 스크립트를 바꾸지 않았다. 수정 전 스킬은 `repro-u8`만 실패했다(policy `prepare`가
   사라진 상류 함수를 불러 P3~P11 113건 FAIL).

   | 설치본 | 결과 |
   | --- | --- |
   | npm 0.8.2 | `repro-u4`(OK 84)·`repro-u1`(96)·`repro-u7`(73)·`repro-u5`(714)·`repro-u8`(332) 모두 exit 0, FAIL·SKIP·NOTE 0. `repro-u3` 관측 S5 0·S6 0·S9 1·S9b 0 |
   | npm 0.8.1 | `repro-u8`(332) exit 0(바뀐 policy 코드 확인). 나머지는 위 0.8.1 정합 기록 그대로다 |

   npm 0.9.1 정합(2026-11-10)에서는 수정 전 스킬이 `repro-u1` H14g(헬퍼 번들이 조각 파일에서 단일 `helpers.mjs.br`로 바뀜, 스크립트만의
   문제)와 `repro-u8` S1·S5·S7·S12(기본 루브릭·digest 계약 변경)에서 실패했다. 스캔 계열(`repro-u4`·`repro-u7`·`repro-u5`·`repro-u3`)은
   수정 전에도 통과했다. 스크립트가 0.9.1과 0.8.2 이하를 함께 지원하므로 **0.9.1과 0.8.2 설치본 양쪽에서** 돌린다.

   | 설치본 | 결과 |
   | --- | --- |
   | npm 0.9.1 | `repro-u4`(OK 84)·`repro-u1`(96)·`repro-u7`(73)·`repro-u5`(714)·`repro-u8`(332) 모두 exit 0, FAIL·SKIP·NOTE 0. `repro-u3` 관측 S5 0·S6 0·S9 1·S9b 0 |
   | npm 0.8.2 | 같은 수치로 모두 exit 0, FAIL·SKIP·NOTE 0. `repro-u3` 관측 0.9.1과 같다 |
   | npm 0.8.3 | 정합 전 스킬로 확인: 스캔 계열 통과, `repro-u8`은 루브릭 계약 변경으로 6건 실패. 정합 뒤에는 다시 돌리지 않았다. 0.8.3의 중간판 기본 루브릭은 검토 목록에 없으므로 정합한 스킬로 돌리면 S7(drift 없음 단언)·S12가 의도대로 실패한다 — 스킬은 `defaultRubricDrift: true`로 알린다 |

   npm 0.10.0 정합(2026-11-12)에서는 수정 전 스킬도 자기채점이 모두 통과했다. 고친 곳(감사 브리프 읽기, classify prepare 문서 루트,
   patch `blocked` 사유)은 자기채점으로 드러나지 않는 차이다. `repro-u8`에 S6L(링크를 거친 지식 베이스)을, `repro-u4`에 M 블록(`core-scan.md`가 링크한 문서를 스캔 SKILL.md가
   다루는지)을 더했다. M 블록은 수정 전 SKILL.md로 돌리면 0.10.0에서 4건 실패한다. 수정을 끄면
   0.10.0에서 S6L 3건이 실패한다.

   | 설치본 | 결과 |
   | --- | --- |
   | npm 0.10.0 | `repro-u4`(OK 88)·`repro-u1`(96)·`repro-u7`(73)·`repro-u5`(714)·`repro-u8`(336) 모두 exit 0, FAIL·SKIP·NOTE 0. `repro-u3` 관측 S5 0·S6 0·S9 1·S9b 0 |
   | npm 0.9.1 | `repro-u4`(85, M 블록 링크 1개)·`repro-u8`(334, S6L 0.9.1 분기)만 수치가 다르고 나머지는 같다. 모두 exit 0, FAIL·SKIP·NOTE 0. `repro-u3` 관측 0.10.0과 같다 |

   npm 0.11.0 정합(2026-11-24)은 npm에 0.11.0이 없어 7.1절대로 태그 소스 빌드로 검증했다. 수정 전 스킬은 0.11.0과 직전 npm 배포본
   0.10.1 모두 `repro-u8`이 93건 실패했다(분류 지시 9문단, prepare `upstreamPromptDrift`). 스캔 계열은 통과했다.

   | 설치본 | 결과 |
   | --- | --- |
   | npm 0.11.0(태그 빌드) | `repro-u4`(OK 88)·`repro-u1`(96)·`repro-u7`(73)·`repro-u5`(714)·`repro-u8`(336) 모두 exit 0, FAIL·SKIP·NOTE 0. `repro-u3` 관측 S5 0·S6 0·S9 1·S9b 0 |
   | npm 0.10.1 | 같은 수치로 모두 exit 0, FAIL·SKIP·NOTE 0. `repro-u3` 관측 0.11.0과 같다 |
   | npm 0.10.0 | `repro-u8`(336) exit 0(8문단 변형 경로 확인) |

   npm 0.12.0 정합(2026-12-03)에서는 수정 전 스킬이 0.12.0에서 `repro-u4`만 실패했다(H3 `sealedAt` 삭제 #2733, M 블록 `security-guidance.md`).
   `repro-u4` M 블록을 fix-finding·verify-fix 링크 문서까지 넓혔다(수정 전 문서로는 0.12.0에서 8건 실패). 레지스트리에 연결할 수 없을 때
   `npm view`가 캐시로 옛 버전 목록을 보여 준 일이 있으므로, "미게시"로 판단하기 전에 레지스트리 연결부터 확인한다.

   | 설치본 | 결과 |
   | --- | --- |
   | npm 0.12.0 | `repro-u4`(OK 95)·`repro-u1`(96)·`repro-u7`(73)·`repro-u5`(714)·`repro-u8`(336) 모두 exit 0, FAIL·SKIP·NOTE 0. `repro-u3` 관측 S5 0·S6 0·S9 1·S9b 0 |
   | npm 0.11.0·0.10.1 | `repro-u4`(90, M 블록 링크 수 차이)만 다르고 나머지 같은 수치. 모두 exit 0. `repro-u3` 관측 같음 |

   npm 0.12.1 정합(2026-12-04)에서는 0.12.0 정합 스킬이 그대로 통과했다. 상류 스킬 문서·참조 문서·스키마와 고정 리터럴의 원본 소스는
   0.12.0과 같다. 바뀐 플러그인 파일은 hosted 스캔 초안 바인딩(#2919) 스크립트뿐이다. 그래서 기준 버전 표기만 올렸다.

   | 설치본 | 결과 |
   | --- | --- |
   | npm 0.12.1 | `repro-u4`(OK 95)·`repro-u1`(96)·`repro-u7`(73)·`repro-u5`(714)·`repro-u8`(336) 모두 exit 0, FAIL·SKIP·NOTE 0. `repro-u3` 관측 S5 0·S6 0·S9 1·S9b 0 |

   npm 0.14.1 정합(2026-12-17, 0.13.0·0.14.0 포함)에서는 수정 전 스킬이 `repro-u8`에서 실패했다. 0.13.0(#3496)이 하위·보고 SECURITY.md
   가이던스 조립을 `runSecurityPolicyStages`로 옮겼기 때문이다. policy 헬퍼가 상류 함수로 전체 가이던스를 얻고, 마무리 전에 다시 확인하고,
   policy 단계 blocked 매니페스트를 쓰도록 고쳤다. `repro-u7`(I17s·I17t)과 `repro-u8`(P8f·P8f2·P8g)에 검사를 더했다. workbench는
   sticky bit 없는 그룹 쓰기 가능 상위 디렉터리를 거부하므로(npm 0.1.5부터, 상류 #118) `TMPDIR`을 권한 700 디렉터리로 두고 실행했다.

   | 설치본 | 결과 |
   | --- | --- |
   | npm 0.14.1·0.13.0 | `repro-u4`(OK 95)·`repro-u1`(96)·`repro-u7`(76)·`repro-u5`(714)·`repro-u8`(350) 모두 exit 0, FAIL·SKIP·NOTE 0. `repro-u3` 관측 S5 0·S6 0·S9 1·S9b 0 |
   | npm 0.12.1 | `repro-u8`(343)만 다르고 나머지 같은 수치. 모두 exit 0 |
   | npm 0.10.1 | `repro-u4`(90)·`repro-u8`(343)만 다르고 나머지 같은 수치. 모두 exit 0 |

   npm 0.15.0 정합(2026-12-21)에서는 수정 전 스킬이 0.15.0에서 `repro-u4`(FAIL 28)·`repro-u8`(FAIL 93)·`repro-u3`에서 실패하고 `repro-u7`이 16건을 건너뛰었다.
   상류가 Python 워크벤치·봉인기·검증기·DB 사본 스크립트를 지웠기 때문이다(#3713). 시험 스크립트는 파일 존재로 Python·Node 경로를 고른다.
   한 버전만 돌리면 다른 경로의 결함이 숨는다(이번에 u4 Python 경로 함수의 자기 재귀가 0.14.1 이하 매트릭스에서만 드러났다). 반드시 네 버전을 모두 돌린다.

   | 설치본 | 결과 |
   | --- | --- |
   | npm 0.15.0 | `repro-u4`(OK 96)·`repro-u1`(99)·`repro-u7`(82)·`repro-u5`(716)·`repro-u8`(350) 모두 exit 0, FAIL·SKIP·NOTE 0. `repro-u3` 관측 S5 0·S6 0·S9 1·S9b 0 |
   | npm 0.14.1·0.13.0 | `repro-u4`(95)·`repro-u1`(97)만 다르고 나머지 같은 수치. 모두 exit 0 |
   | npm 0.10.1 | `repro-u4`(90)·`repro-u1`(97)·`repro-u8`(343)만 다르고 나머지 같은 수치. 모두 exit 0 |
   npm 0.16.0 정합(2026-12-23)에서는 수정 전 스킬이 0.16.0에서 `repro-u8`(FAIL 129)만 실패했다(policy 출력 바인딩 #3967).
   scan-match lead 규칙(#4059)은 기존 픽스처에 lead가 없어 매트릭스가 잡지 못했다. 리터럴 대조와 함께 `finding-catalogue.ts`·`scan-comparison.ts`의
   로직 diff도 읽는다.

   | 설치본 | 결과 |
   | --- | --- |
   | npm 0.16.0 | `repro-u4`(OK 96)·`repro-u1`(105)·`repro-u7`(82)·`repro-u5`(785)·`repro-u8`(350) 모두 exit 0, FAIL·SKIP·NOTE 0. `repro-u3` 관측 S5 0·S6 0·S9 1·S9b 0 |
   | npm 0.15.0 | `repro-u1`(101)·`repro-u5`(772)만 다르고 나머지 같은 수치. 모두 exit 0 |
   | npm 0.14.1 | `repro-u4`(95)·`repro-u1`(99)·`repro-u5`(772). 모두 exit 0 |
   | npm 0.10.1 | `repro-u4`(90)·`repro-u1`(99)·`repro-u5`(772)·`repro-u8`(343). 모두 exit 0 |

   npm 0.17.0 정합(2026-12-24)에서는 수정 전 스킬도 0.17.0에서 모두 통과했다. 스캔 스킬이 읽지 않던 `validate-scan-findings.md`에 새 판정 규칙이
   들어간 것(#4284)은 상류 문서 diff로 찾았다. `repro-u4`에 M-읽기(검증 규칙 파일을 읽는지), M-해시(읽지 않기로 한 상류 문서 여섯 개를 검토한
   SHA-256과 대조), K5(`instance`로 경로 분리)를 더했다. **M-해시가 실패하면** 그 문서의 상류 diff를 읽고, 계속 읽지 않아도 되는지 정한 뒤 새 해시를
   `repro-u4.sh`에 더한다. 있어야 할 버전에 파일이 없어도 실패한다. `repro-u8`은 `U8_BLOCKS=policy`와 `U8_BLOCKS=severity`로 나눠 동시에 돌릴 수 있다. 릴리즈 검증은 두 블록을 모두 돌린다.
   아래 `repro-u8` 수치는 두 블록의 합에서 공용 전제 1건의 중복을 뺀 값이다.

   | 설치본 | 결과 |
   | --- | --- |
   | npm 0.17.0·0.16.0 | `repro-u4`(OK 106)·`repro-u1`(105)·`repro-u7`(82)·`repro-u5`(785)·`repro-u8`(350) 모두 exit 0, FAIL·SKIP·NOTE 0. `repro-u3` 관측 S5 0·S6 0·S9 1·S9b 0 |
   | npm 0.15.0 | `repro-u1`(101)·`repro-u5`(772)만 다르고 나머지 같은 수치. 모두 exit 0 |
   | npm 0.14.1 | `repro-u4`(105)·`repro-u1`(99)·`repro-u5`(772). 모두 exit 0 |
   | npm 0.10.1 | `repro-u4`(100)·`repro-u1`(99)·`repro-u5`(772)·`repro-u8`(343). 모두 exit 0 |
3. 변화가 있으면 해당 SKILL.md와 매뉴얼(특히 3.4절 표)을 갱신. 스캔 스킬의 버전 경고 기준
   (매니페스트 축)과 각 스킬의 "기준 실측 버전"(npm 축)을 함께 올린다.
4. 새 버전으로 재배포하고 릴리즈 노트에 검증된 조합을 갱신.

### 7.1 상류 태그가 npm에 아직 없을 때

> npm 0.2.0, 0.4.0(0.3.0 포함), 0.5.0, 0.5.1, 0.6.0, 0.7.0, 0.8.0, 0.8.1, 0.8.2, 0.8.3, 0.9.1, 0.10.0, 0.10.1은 레지스트리에 있었다(0.9.0은 태그만 있고 npm에 게시되지 않았다). 0.11.0은 v0.11.0 릴리즈 때(2026-11-24 08:24Z) 아직 게시되지 않아 아래 빌드로 검증했다(같은 날 18:46Z 게시). 0.12.0·0.12.1·0.13.0·0.14.1은 게시본을 설치했다. 그때는 아래 빌드 없이 `npm install -g --prefix /tmp/<dir>
> @openai/codex-security@<버전>`으로 격리 설치하고 7.2절 방법으로 검증했다.

상류가 `npm-v<버전>` 태그를 만든 뒤에도 npm 레지스트리 배포는 늦을 수 있다(0.1.32가 그랬다). 그때는 태그
소스로 패키지를 빌드해 격리 경로에 설치하고 검증한다. 전역 설치본은 건드리지 않는다.

```bash
B=$(mktemp -d) && git -C <상류 체크아웃> archive npm-v<버전> | tar -x -C "$B"
# 네이티브 바이너리(plugins/codex-security/native/prebuilt)는 git에 없다. 직전 npm 배포본에서 가져온다.
# 두 태그 사이의 native/ 변경이 대상 플랫폼과 무관한지 먼저 git diff --stat 으로 확인한다.
(cd "$B" && npm pack @openai/codex-security@<직전 버전> && tar xzf openai-codex-security-*.tgz &&
  mkdir -p plugins/codex-security/native/prebuilt &&
  cp -a package/_bundled_plugin/mcp/native/. plugins/codex-security/native/prebuilt/)
npx -y pnpm@<package.json의 packageManager 버전> --dir "$B/sdk/typescript" install --frozen-lockfile
npx -y pnpm@<같은 버전> --dir "$B/plugins/codex-security/mcp-app" install --frozen-lockfile
(cd "$B/sdk/typescript" && npx -y pnpm@<같은 버전> pack --pack-destination "$B/dist")
npm install -g --prefix /tmp/cs-prefix "$B"/dist/openai-codex-security-<버전>.tgz
P=/tmp/cs-prefix/lib/node_modules/@openai/codex-security/_bundled_plugin
# 자기채점 스크립트는 경로 변수로 이 사본을 가리킨다. 부트스트랩을 거치는 스크립트는 7.2절 npm 래퍼도 필요하다.
CODEX_SECURITY_PLUGIN_DIR=$P CODEX_SECURITY_PLUGIN_ROOT=$P \
  PATH=/tmp/cs-bin:/tmp/cs-prefix/bin:$PATH bash docs/verification/scripts/repro-u4.sh
```

빌드한 tarball의 파일 목록을 직전 npm 배포본과 비교해 빠진 파일이 없는지 본다. 릴리즈 노트와 README에는
"태그 소스 빌드로 검증했고 npm 배포 전에는 직전 버전을 설치한다"를 적고, 직전 npm 배포본으로도 자기채점
스크립트를 돌려 통과를 확인한다.

### 7.2 전역 설치본을 바꾸지 않고 다른 버전으로 검증

`bootstrap.py`는 `npm root -g`를 **정화된 환경**에서 실행한다. 그래서 `NPM_CONFIG_PREFIX` 환경변수만으로는
채택 사본이 바뀌지 않는다(2026-10-14 실측: 전역 0.1.29가 계속 선택됐다). PATH 맨 앞에 `--prefix`를 고정한
`npm` 래퍼를 둔다.

```bash
npm install -g --prefix /tmp/cs-prefix @openai/codex-security@<버전>
mkdir -p /tmp/cs-bin
printf '#!/bin/sh\nexec %s --prefix /tmp/cs-prefix "$@"\n' "$(command -v npm)" > /tmp/cs-bin/npm
chmod 755 /tmp/cs-bin/npm
P=/tmp/cs-prefix/lib/node_modules/@openai/codex-security/_bundled_plugin
PATH=/tmp/cs-bin:$PATH CODEX_SECURITY_PLUGIN_DIR=$P CODEX_SECURITY_PLUGIN_ROOT=$P \
  bash docs/verification/scripts/repro-u1-search-command.sh
```

먼저 `PATH=/tmp/cs-bin:$PATH python3 skills/codex-security-scan/scripts/bootstrap.py --no-scan-dir`의
`pluginRoot`가 격리 사본인지, `npmVersion`이 검증할 버전인지 확인한 뒤 자기채점 스크립트를 돌린다.

여러 버전을 비교할 때는 버전마다 prefix와 래퍼 디렉터리를 따로 둔다(예: `/tmp/cs040-g`·`/tmp/cs040-bin`,
`/tmp/cs030-g`·`/tmp/cs030-bin`, `/tmp/cs020-g`·`/tmp/cs020-bin`). 그리고 같은 스크립트를 버전마다 돌린다.
`/tmp` 아래 격리 설치본은 시스템의 임시 파일 정리로 지워질 수 있다(2026-10-20 실제로 지워졌다). 자기채점 전에
`pluginRoot`가 있는지 보고, 없으면 같은 명령으로 다시 설치한다.

**`mise exec`를 쓰는 PC의 주의.** `mise exec -- <명령>`은 mise가 관리하는 Node의 `bin`을 PATH 앞에 넣는다. 그래서
`PATH=/tmp/cs-bin:$PATH mise exec -- python3 …`처럼 쓰면 전역 `npm`과 전역 `codex-security`가 다시 먼저 잡혀
격리 사본 대신 전역 설치본이 채택될 수 있다(2026-10-17 실측: 전역 0.3.0이 채택됐다). Python은
`PY=$(mise which python3)`로 절대 경로를 얻어 `mise exec` 없이 부른다. 상류 CLI를 손으로 확인할 때도 PATH에
기대지 말고 `node /tmp/<prefix>/bin/codex-security …`처럼 격리 설치본의 실행 파일을 직접 지정한다.

새 버전이 상태 DB 마이그레이션을 늘렸으면
기본 상태 디렉터리를 그 버전으로 열지 않는다 — 자기채점 스크립트는 임시 상태 디렉터리를 쓰지만, 실제 스캔을
돌려 볼 때는 `CODEX_SECURITY_STATE_DIR`를 임시 경로로 둔다.

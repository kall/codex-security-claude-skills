#!/usr/bin/env python3
"""커버리지 정산(R9)과 finding 경로 검사(R10) 게이트.

`bind-repo-scopes` 다음, `finalize_scan_contract.py` 직전에 실행한다(KTD7).
플러그인 finalizer가 강제하지 않는 두 가지 정직성 속성만 담당하며,
finalizer가 이미 검증하는 항목(스키마, scope 일치, receiptRefs 실존,
surface id 중복)은 중복 검사하지 않는다.

R9  커버리지 정산
    `in_scope_files.txt`(리뷰 대상 목록)와 `review_log.jsonl`(실제 리뷰 기록)을
    대조해, 리뷰 완료 파일이 목록에 미달하면 미완 파일을 `coverage.json`의
    `deferred`에 기록한다. `review_log.jsonl` 부재 자체가 정직성 위반이다 —
    리뷰 기록 없는 스캔은 완전 커버리지를 주장할 수 없다.

    `completeness` 필드는 버전마다 다르다. npm 0.2.0 이하 coverage 스키마는
    `completeness`(complete|partial|unknown)를 필수로 요구하고, npm 0.4.0 은 이 필드를
    지웠다(finalizer 가 unsealed draft 에서 버린다, 상류 c380befb9 #1633). 그래서
    `coverage.json`에 이 키가 **있을 때만** 값을 정직한 방향(`partial`)으로 내리고,
    없으면 키를 새로 만들지 않는다. 완결성 판정은 두 경우 모두 이 스크립트가 계산한
    `coverageComplete`(미리뷰·deferred·needs_follow_up 이 모두 0)로 보고한다.

R10 finding 경로 실존
    `findings.json`의 모든 `locations[].path`(및 있으면 `codeEvidence[].path`)를
    소스 루트 기준 realpath로 정규화해 루트 하위 실존 파일인지 검사한다.
    finalizer는 경로 *형태*만 보고 파일시스템에 접근하지 않으므로
    (Phase 0 U4 프로브 D 실증) 이 스크립트가 안전망이다.

종료 코드
    0  정산 성공(무변경 또는 정직한 하향 수정) + 모든 경로 유효
    1  정직성 위반 — 리뷰 로그 부재, 또는 유효하지 않은 finding 경로
    2  CLI 오사용(argparse)
    3  입력 오류 — 필수 산출물 부재, JSON/JSONL 파싱 실패,
       빈 `in_scope_files.txt`(커버리지 분모가 없으면 완결성을 주장할 수 없다)

이 스크립트는 `--scan-dir` 하위의 `coverage.json` 외에는 아무것도 쓰지 않는다.
"""

from __future__ import annotations

import argparse
import json
import os
import pathlib
import stat
import sys
from dataclasses import dataclass, field
from typing import Any

EXIT_OK = 0
EXIT_VIOLATION = 1
EXIT_USAGE = 2
EXIT_INPUT_ERROR = 3

DISCOVERY_SUBDIR = os.path.join("artifacts", "02_discovery")
IN_SCOPE_BASENAME = "in_scope_files.txt"
REVIEW_LOG_BASENAME = "review_log.jsonl"

#: 인벤토리가 없거나 빈 원인 후보 — 줄바꿈이 든 경로(npm 0.1.29부터).
#: 상류 인벤토리 도우미(npm 0.6.0 이하 generate_in_scope_files.py, npm 0.7.0 Node 헬퍼
#: generate-in-scope-files)는 스코프 안 경로 이름에 \n·\r 이 있으면 경로
#: 이름 없이 "Repository contains a path that cannot fit in the file inventory" 로
#: exit 2 한다. 출력은 원자적으로 쓰므로 새 인벤토리 파일이 생기지 않는다.
#: 정산은 인벤토리를 재생성하지 않으므로 원인 후보만 안내한다.
NEWLINE_PATH_HINT = (
    "원인 후보: 스코프 안 경로 이름에 줄바꿈(\\n)이나 CR(\\r)이 있으면 상류 인벤토리가 "
    "'Repository contains a path that cannot fit in the file inventory' 로 실패하고 "
    "파일을 쓰지 않습니다(npm 0.1.29부터, 경로 이름은 알려 주지 않음). "
    "codex-security-scan SKILL.md 2단계의 탐색 명령으로 그 경로를 찾으세요. "
    "스코프 안에 있으면 이름을 바꾸기 전에는 그 스코프를 스캔할 수 없고, "
    "그 경로를 포함하지 않는 디렉터리만 scoped-path 로 스캔할 수 있습니다."
)

#: 정산이 생성/갱신하는 deferred 항목의 고정 id. 재실행 시 이 id를 갱신하므로
#: 리페어 루프에서 여러 번 돌려도 항목이 누적되지 않는다.
DEFERRED_ID = "unreviewed-in-scope-files"

#: `deferred[].paths`에 남기는 미리뷰 경로 최대 개수(그 이상은 reason에 총계로 표기).
MAX_DEFERRED_PATHS = 50

#: 이 outcome 은 "리뷰 완료"로 세지 않는다. 리뷰를 시도했다는 기록일 뿐이므로
#: 커버리지 주장의 근거가 될 수 없다.
NOT_REVIEWED_OUTCOMES = frozenset(
    {
        "aborted",
        "cancelled",
        "canceled",
        "deferred",
        "error",
        "failed",
        "failure",
        "incomplete",
        "not_reviewed",
        "pending",
        "skip",
        "skipped",
        "timeout",
        "unreviewed",
    }
)

MAX_REPORTED_LINES = 5


class ReconcileError(Exception):
    """사용자에게 그대로 보여줄 한국어 메시지와 종료 코드를 담은 오류."""

    def __init__(self, message: str, exit_code: int) -> None:
        super().__init__(message)
        self.message = message
        self.exit_code = exit_code


# --------------------------------------------------------------------------- #
# 경로 정규화
# --------------------------------------------------------------------------- #


def _canonical(raw: str, root_real: str) -> tuple[str | None, str]:
    """`raw`를 소스 루트 기준 POSIX 상대 경로로 정규화한다.

    반환값은 `(루트 하위 상대 경로 또는 None, realpath)`. 루트를 이탈하면
    첫 값이 None이다. 심볼릭 링크는 realpath 단계에서 해소되므로 루트 밖을
    가리키는 링크도 이탈로 잡힌다. 파일 실존 여부는 판단하지 않는다.
    """
    candidate = raw if os.path.isabs(raw) else os.path.join(root_real, raw)
    real = os.path.realpath(candidate)
    try:
        rel = os.path.relpath(real, root_real)
    except ValueError:  # 다른 드라이브(Windows)
        return None, real
    if rel == os.curdir:
        return None, real
    if rel == os.pardir or rel.startswith(os.pardir + os.sep) or os.path.isabs(rel):
        return None, real
    return rel.replace(os.sep, "/"), real


def _has_parent_segment(raw: str) -> bool:
    """경로 문자열에 `..` 세그먼트가 들어 있는지 본다(구분자 종류 무관)."""
    return any(part == os.pardir for part in raw.replace("\\", "/").split("/"))


# --------------------------------------------------------------------------- #
# 입력 로딩
# --------------------------------------------------------------------------- #


def _resolve_artifact(
    scan_dir: str, override: str | None, basename: str
) -> tuple[str | None, list[str]]:
    """산출물 경로를 해석한다. 반환값은 `(발견된 경로 또는 None, 탐색한 후보들)`."""
    if override is not None:
        return (override if os.path.exists(override) else None), [override]
    candidates = [
        os.path.join(scan_dir, DISCOVERY_SUBDIR, basename),
        os.path.join(scan_dir, basename),
    ]
    for candidate in candidates:
        if os.path.exists(candidate):
            return candidate, candidates
    return None, candidates


def _read_text(path: str, label: str) -> str:
    try:
        with open(path, encoding="utf-8") as handle:
            return handle.read()
    except OSError as exc:
        raise ReconcileError(f"{label} 을 읽을 수 없습니다: {path} ({exc})", EXIT_INPUT_ERROR)
    except UnicodeDecodeError as exc:
        raise ReconcileError(f"{label} 이 UTF-8 이 아닙니다: {path} ({exc})", EXIT_INPUT_ERROR)


def _load_json_object(path: str, label: str) -> dict[str, Any]:
    text = _read_text(path, label)
    try:
        data = json.loads(text)
    except json.JSONDecodeError as exc:
        raise ReconcileError(
            f"{label} JSON 파싱 실패: {path} ({exc.lineno}행 {exc.colno}열: {exc.msg})",
            EXIT_INPUT_ERROR,
        )
    if not isinstance(data, dict):
        raise ReconcileError(f"{label} 의 최상위가 객체가 아닙니다: {path}", EXIT_INPUT_ERROR)
    return data


def _load_in_scope(path: str, root_real: str) -> tuple[list[str], list[str]]:
    """in_scope 목록을 정규화한다. 반환값은 `(루트 하위 경로 키, 이탈 경로 원문)`."""
    keys: list[str] = []
    seen: set[str] = set()
    outside: list[str] = []
    for raw_line in _read_text(path, "in_scope_files.txt").splitlines():
        entry = raw_line.strip()
        if not entry:
            continue
        key, _real = _canonical(entry, root_real)
        if key is None:
            outside.append(entry)
            continue
        if key not in seen:
            seen.add(key)
            keys.append(key)
    return keys, outside


@dataclass
class ReviewLog:
    reviewed: set[str] = field(default_factory=set)
    total_rows: int = 0
    not_reviewed_rows: int = 0
    outside_root_rows: list[str] = field(default_factory=list)


def _load_review_log(path: str, root_real: str) -> ReviewLog:
    log = ReviewLog()
    malformed: list[str] = []
    for lineno, raw_line in enumerate(
        _read_text(path, "review_log.jsonl").splitlines(), start=1
    ):
        line = raw_line.strip()
        if not line:
            continue
        log.total_rows += 1
        try:
            row = json.loads(line)
        except json.JSONDecodeError as exc:
            malformed.append(f"{lineno}행: JSON 파싱 실패 ({exc.msg})")
            continue
        if not isinstance(row, dict):
            malformed.append(f"{lineno}행: 객체가 아님")
            continue
        raw_path = row.get("path")
        if not isinstance(raw_path, str) or not raw_path.strip():
            malformed.append(f"{lineno}행: path 필드가 비어 있거나 문자열이 아님")
            continue
        outcome = row.get("outcome")
        if isinstance(outcome, str) and outcome.strip().lower() in NOT_REVIEWED_OUTCOMES:
            log.not_reviewed_rows += 1
            continue
        key, _real = _canonical(raw_path.strip(), root_real)
        if key is None:
            log.outside_root_rows.append(raw_path.strip())
            continue
        log.reviewed.add(key)
    if malformed:
        shown = "\n".join(f"  - {item}" for item in malformed[:MAX_REPORTED_LINES])
        more = (
            f"\n  ... 그 외 {len(malformed) - MAX_REPORTED_LINES}건"
            if len(malformed) > MAX_REPORTED_LINES
            else ""
        )
        raise ReconcileError(
            f"review_log.jsonl 에 해석할 수 없는 행이 {len(malformed)}건 있습니다: {path}\n"
            f"{shown}{more}\n"
            "  각 행은 {\"path\": ..., \"reviewed_at\": ..., \"outcome\": ...} 형태여야 합니다.",
            EXIT_INPUT_ERROR,
        )
    return log


# --------------------------------------------------------------------------- #
# R9 — 커버리지 정산
# --------------------------------------------------------------------------- #


@dataclass
class Reconciliation:
    in_scope_count: int = 0
    reviewed_count: int = 0
    unreviewed: list[str] = field(default_factory=list)
    changes: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    completeness_before: str | None = None
    completeness_after: str | None = None
    #: coverage.json 에 completeness 키가 있었는가(npm 0.2.0 이하 형상).
    completeness_field: bool = False


def _needs_follow_up_surfaces(coverage: dict[str, Any]) -> list[str]:
    surfaces = coverage.get("surfaces")
    if not isinstance(surfaces, list):
        return []
    ids: list[str] = []
    for surface in surfaces:
        if not isinstance(surface, dict):
            continue
        if surface.get("disposition") == "needs_follow_up":
            surface_id = surface.get("id")
            ids.append(surface_id if isinstance(surface_id, str) else "<id 없음>")
    return ids


def _upsert_deferred(coverage: dict[str, Any], unreviewed: list[str], in_scope: int) -> str:
    """미리뷰 파일에 대한 deferred 항목을 생성하거나 갱신하고, 변경 설명을 반환한다."""
    truncated = len(unreviewed) > MAX_DEFERRED_PATHS
    reason = (
        f"in_scope_files.txt 의 {in_scope}개 파일 중 {len(unreviewed)}개가 "
        f"review_log.jsonl 에 리뷰 완료로 기록되지 않았습니다. "
        "커버리지 정산(R9)이 미리뷰 파일을 후속 작업으로 기록했습니다."
    )
    if truncated:
        reason += f" paths 에는 앞선 {MAX_DEFERRED_PATHS}개만 기록했습니다."
    entry = {
        "id": DEFERRED_ID,
        "reason": reason,
        "paths": unreviewed[:MAX_DEFERRED_PATHS],
    }

    deferred = coverage.get("deferred")
    if not isinstance(deferred, list):
        deferred = []
        coverage["deferred"] = deferred

    for index, existing in enumerate(deferred):
        if isinstance(existing, dict) and existing.get("id") == DEFERRED_ID:
            if existing == entry:
                return f"deferred[{index}] ({DEFERRED_ID}) 는 이미 최신 상태 — 변경 없음"
            deferred[index] = entry
            return f"deferred[{index}] ({DEFERRED_ID}) 갱신 — 미리뷰 {len(unreviewed)}개"
    deferred.append(entry)
    return (
        f"deferred 에 {DEFERRED_ID} 항목 추가 — 미리뷰 {len(unreviewed)}개 "
        f"(기존 항목 {len(deferred) - 1}개 보존)"
    )


def reconcile_coverage(
    coverage: dict[str, Any],
    in_scope: list[str],
    log: ReviewLog,
    allow_empty_inventory: bool = False,
) -> Reconciliation:
    """coverage 딕셔너리를 제자리에서 정산한다(파일 쓰기는 호출자 책임).

    `allow_empty_inventory` 는 diff·deep 스캔 전용이다 — 그 경로에서는 변경분에
    리뷰 대상 파일이 없는 것이 정직한 상태이므로 빈 인벤토리를 경고로 통과시킨다.
    저장소 전체 스캔은 기본값(False)으로 호출해 하드 실패를 유지한다.
    """
    result = Reconciliation(in_scope_count=len(in_scope))
    in_scope_set = set(in_scope)
    reviewed_in_scope = log.reviewed & in_scope_set
    result.reviewed_count = len(reviewed_in_scope)
    result.unreviewed = [key for key in in_scope if key not in reviewed_in_scope]

    before = coverage.get("completeness")
    result.completeness_before = before if isinstance(before, str) else None
    # 키가 없으면 npm 0.3.0 이후 형상이다 — 정산도 키를 새로 만들지 않는다.
    result.completeness_field = "completeness" in coverage

    if not in_scope and allow_empty_inventory:
        # diff·deep 스캔의 정당한 0건: 변경분에 source-like 파일이 없으면(문서만
        # 바뀐 커밋 등) 상류 인벤토리는 정직하게 비어 있다. 전체 스캔과 달리
        # 이건 결함이 아니므로 경고로 남기고 통과시킨다.
        # 원인을 diff 범위로 단정하지 않는다. 이 플래그에는 기계적 가드가 없어
        # (정산은 스캔 모드를 모른다) 전체 스캔에 실수로 붙을 수 있고, 그때 원인을
        # 단정하면 인벤토리 생성 완전 실패를 정상 상태로 설명해 버린다.
        result_warning = (
            "in_scope_files.txt 가 비어 있습니다 — --allow-empty-inventory 로 통과시켰습니다. "
            "diff·deep 범위에 리뷰 대상 파일이 없는 정직한 0건이면 정상입니다. "
            "전체 스캔이거나 인벤토리 생성 실패가 의심되면 스코프 인자, 상류 "
            "인벤토리 도우미(generate_in_scope_files.py 또는 Node 헬퍼 generate-in-scope-files)의 "
            "종료 상태, 부트스트랩이 보고한 searchCommand 를 "
            "확인하세요(정산은 인벤토리를 재생성하지 않습니다). " + NEWLINE_PATH_HINT
        )
        result.warnings.append(result_warning)
    elif not in_scope:
        # 전체 스캔에서 빈 인벤토리는 하드 실패다(P5-KTD3). 인벤토리는 커버리지
        # 분모이고 정산은 그것을 재생성하지 않으므로, 비어 있으면 어떤 완결성
        # 주장도 근거가 없다. 인벤토리 생성을 상류 인벤토리 도우미에
        # 위임한 뒤로는 분모의 정확성이 우리 통제 밖에 있어, 이 지점이 전면
        # 실패를 잡는 유일한 관문이다.
        # (0.1.18 기준에서는 경고였다 — 상류 위임과 함께 승격했다.)
        raise ReconcileError(
            "in_scope_files.txt 가 비어 있습니다 — 인벤토리 단계가 파일을 하나도 찾지 "
            "못했습니다. 커버리지 분모가 비어 있으면 완결성을 주장할 수 없으므로 정산을 "
            "중단합니다.\n"
            "확인할 것: 스코프 인자, 상류 인벤토리 도우미(generate_in_scope_files.py 또는 "
            "Node 헬퍼 generate-in-scope-files)의 종료 상태, "
            "부트스트랩이 보고한 searchCommand(해석된 ripgrep 경로).\n"
            f"{NEWLINE_PATH_HINT}\n"
            "정산은 인벤토리를 재생성하지 않습니다.",
            EXIT_INPUT_ERROR,
        )

    extra = len(log.reviewed - in_scope_set)
    if extra:
        result.warnings.append(
            f"review_log.jsonl 에 in_scope 목록에 없는 파일 {extra}개가 기록되어 있습니다 "
            "(정산 집계에서 제외했습니다)."
        )
    if log.outside_root_rows:
        result.warnings.append(
            f"review_log.jsonl 의 경로 {len(log.outside_root_rows)}건이 소스 루트를 "
            f"벗어나 집계에서 제외했습니다 (예: {log.outside_root_rows[0]})."
        )
    if log.not_reviewed_rows:
        result.warnings.append(
            f"review_log.jsonl 의 {log.not_reviewed_rows}행은 outcome 이 미완료 상태여서 "
            "리뷰 완료로 세지 않았습니다."
        )
    if in_scope and not isinstance(coverage.get("surfaces"), list):
        result.warnings.append("coverage.surfaces 가 배열이 아닙니다 — finalizer 가 거부합니다.")
    elif in_scope and not coverage.get("surfaces"):
        result.warnings.append(
            "coverage.surfaces 가 비어 있습니다 — 리뷰한 표면을 기록하지 않으면 "
            "커버리지 원장이 근거를 갖지 못합니다."
        )

    if result.unreviewed:
        # 리뷰 로그가 뒷받침하지 않는 완결성 주장을 하향 조정한다.
        if result.completeness_field and before != "partial":
            coverage["completeness"] = "partial"
            result.changes.append(
                f"completeness: {before!r} -> 'partial' (리뷰 완료 "
                f"{result.reviewed_count}/{result.in_scope_count})"
            )
        result.changes.append(
            _upsert_deferred(coverage, result.unreviewed, result.in_scope_count)
        )
    else:
        # 전 파일 리뷰됨 — completeness 는 모델이 쓴 값을 존중한다. 단
        # 'complete' 인데 deferred/needs_follow_up 이 남아 있으면 스키마가
        # 거부하므로 정직한 방향(partial)으로만 내린다.
        blockers: list[str] = []
        deferred = coverage.get("deferred")
        if isinstance(deferred, list) and deferred:
            blockers.append(f"deferred {len(deferred)}건")
        follow_up = _needs_follow_up_surfaces(coverage)
        if follow_up:
            blockers.append(f"needs_follow_up surface {len(follow_up)}건 ({', '.join(follow_up)})")
        if result.completeness_field and before == "complete" and blockers:
            coverage["completeness"] = "partial"
            result.changes.append(
                f"completeness: 'complete' -> 'partial' ({', '.join(blockers)} 이 남아 있음)"
            )

    after = coverage.get("completeness")
    result.completeness_after = after if isinstance(after, str) else None
    return result


def write_coverage(path: str, coverage: dict[str, Any]) -> None:
    """coverage.json 을 원자적으로 덮어쓴다(기존 퍼미션 유지, 기본 0600)."""
    try:
        mode = stat.S_IMODE(os.stat(path).st_mode)
    except OSError:
        mode = 0o600
    tmp_path = f"{path}.reconcile.tmp"
    payload = json.dumps(coverage, indent=2, ensure_ascii=False) + "\n"
    try:
        fd = os.open(tmp_path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, mode)
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as handle:
                handle.write(payload)
                handle.flush()
                os.fsync(handle.fileno())
        finally:
            os.chmod(tmp_path, mode)
        os.replace(tmp_path, path)
    except OSError as exc:
        if os.path.exists(tmp_path):
            try:
                os.unlink(tmp_path)
            except OSError:
                pass
        raise ReconcileError(f"coverage.json 을 쓸 수 없습니다: {path} ({exc})", EXIT_INPUT_ERROR)


# --------------------------------------------------------------------------- #
# R10 — finding 경로 실존
# --------------------------------------------------------------------------- #


@dataclass
class PathViolation:
    finding_index: int
    title: str
    field_path: str
    raw_path: str
    reason: str

    def render(self) -> str:
        return (
            f'  - findings[{self.finding_index}] "{self.title}"\n'
            f"      {self.field_path} = {self.raw_path}\n"
            f"      → {self.reason}"
        )


def _check_path(raw: str, root_real: str) -> str | None:
    """경로 하나를 검사해 위반 사유를 반환한다(유효하면 None)."""
    entry = raw.strip()
    if not entry:
        return "빈 문자열입니다."
    if os.path.isabs(entry):
        return (
            "절대 경로입니다 — locations[].path 는 소스 루트 기준 상대 POSIX 경로여야 "
            "합니다(finalizer 도 절대 경로를 거부합니다)."
        )
    if _has_parent_segment(entry):
        return "'..' 세그먼트로 소스 루트를 이탈하려 합니다."
    key, real = _canonical(entry, root_real)
    if key is None:
        return f"정규화 결과가 소스 루트 밖을 가리킵니다 (realpath: {real}) — 루트 밖 심볼릭 링크일 수 있습니다."
    if not os.path.exists(real):
        return f"소스 루트 하위에 존재하지 않습니다 (검사 경로: {real})."
    if os.path.isdir(real):
        return f"디렉터리입니다 — 파일이어야 합니다 (검사 경로: {real})."
    if not os.path.isfile(real):
        return f"일반 파일이 아닙니다 (검사 경로: {real})."
    return None


def _count_lines(real_path: str) -> int | None:
    try:
        with open(real_path, "rb") as handle:
            return sum(1 for _ in handle)
    except OSError:
        return None


def check_finding_paths(
    findings_doc: dict[str, Any], root_real: str
) -> tuple[list[PathViolation], int, list[str]]:
    """모든 finding 경로를 검사한다. 반환값은 `(위반 목록, 검사한 경로 수, 경고)`."""
    findings = findings_doc.get("findings")
    if findings is None:
        raise ReconcileError(
            "findings.json 에 'findings' 키가 없습니다 — 취약점이 없더라도 빈 배열이 필요합니다.",
            EXIT_INPUT_ERROR,
        )
    if not isinstance(findings, list):
        raise ReconcileError("findings.json 의 'findings' 가 배열이 아닙니다.", EXIT_INPUT_ERROR)

    violations: list[PathViolation] = []
    warnings: list[str] = []
    checked = 0

    for index, finding in enumerate(findings):
        if not isinstance(finding, dict):
            raise ReconcileError(
                f"findings.json 의 findings[{index}] 가 객체가 아닙니다.", EXIT_INPUT_ERROR
            )
        raw_title = finding.get("title")
        title = raw_title if isinstance(raw_title, str) and raw_title else "<제목 없음>"

        for group, required in (("locations", True), ("codeEvidence", False)):
            entries = finding.get(group)
            if entries is None:
                if required:
                    violations.append(
                        PathViolation(index, title, group, "<없음>", "필수 배열이 없습니다.")
                    )
                continue
            if not isinstance(entries, list):
                violations.append(
                    PathViolation(index, title, group, "<배열 아님>", "배열이어야 합니다.")
                )
                continue
            if required and not entries:
                violations.append(
                    PathViolation(index, title, group, "<빈 배열>", "최소 1개가 필요합니다.")
                )
                continue
            for entry_index, entry in enumerate(entries):
                field_path = f"{group}[{entry_index}].path"
                if not isinstance(entry, dict):
                    violations.append(
                        PathViolation(index, title, field_path, "<객체 아님>", "객체여야 합니다.")
                    )
                    continue
                raw_path = entry.get("path")
                if not isinstance(raw_path, str):
                    violations.append(
                        PathViolation(
                            index, title, field_path, repr(raw_path), "문자열이어야 합니다."
                        )
                    )
                    continue
                checked += 1
                reason = _check_path(raw_path, root_real)
                if reason is not None:
                    violations.append(
                        PathViolation(index, title, field_path, raw_path, reason)
                    )
                    continue
                # 경로가 유효할 때만 라인 범위를 확인한다. finalizer 도 보지 않는
                # 항목이지만 게이트 실패로 다루지는 않는다(경고만).
                start_line = entry.get("startLine")
                if isinstance(start_line, int) and not isinstance(start_line, bool):
                    _key, real = _canonical(raw_path.strip(), root_real)
                    total = _count_lines(real)
                    if total is not None and start_line > max(total, 1):
                        warnings.append(
                            f"findings[{index}] \"{title}\" {field_path.rsplit('.', 1)[0]}"
                            f".startLine={start_line} 이 파일 실제 라인 수({total})를 "
                            f"초과합니다: {raw_path}"
                        )
    return violations, checked, warnings


# --------------------------------------------------------------------------- #
# 실행
# --------------------------------------------------------------------------- #


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="coverage_reconcile.py",
        description=(
            "커버리지 정산(R9)과 finding 경로 검사(R10). "
            "bind-repo-scopes 다음, finalize_scan_contract.py 직전에 실행한다."
        ),
    )
    parser.add_argument("--scan-dir", required=True, help="스캔 산출물 디렉터리")
    parser.add_argument("--source-root", required=True, help="스캔 대상 저장소 루트")
    parser.add_argument(
        "--allow-empty-inventory",
        action="store_true",
        help=(
            "빈 in_scope_files.txt 를 하드 실패가 아니라 경고로 처리한다. diff·deep 스캔에서 "
            "변경분에 리뷰 대상 파일이 없는 경우(문서만 변경된 커밋 등)에만 쓴다. 저장소 "
            "전체 스캔에는 쓰지 않는다 — 그 경우 빈 인벤토리는 항상 결함이다"
        ),
    )
    parser.add_argument(
        "--in-scope-file",
        help=(
            "in_scope_files.txt 경로 명시 지정. 기본값은 "
            "<scan-dir>/artifacts/02_discovery/in_scope_files.txt, 없으면 <scan-dir>/in_scope_files.txt"
        ),
    )
    parser.add_argument(
        "--review-log",
        help=(
            "review_log.jsonl 경로 명시 지정. 기본값은 "
            "<scan-dir>/artifacts/02_discovery/review_log.jsonl, 없으면 <scan-dir>/review_log.jsonl"
        ),
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="coverage.json 을 쓰지 않고 무엇이 바뀔지만 보고한다.",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        dest="as_json",
        help="stdout 에 결과 JSON 을 출력한다(사람용 요약은 stderr 로 보낸다).",
    )
    parser.add_argument(
        "--fp-recheck",
        action="store_true",
        help=(
            "R9/R10 정산 대신, finalize 이후 봉인된 findings.json 의 fingerprint 를 "
            "false_positive_feedback.json 과 대조해 과거 false-positive 재등장을 경고한다(Phase 2 U3). "
            "finalize 다음에 실행한다."
        ),
    )
    return parser


def _fp_recheck(scan_dir: str, source_root: str, out) -> tuple[int, dict[str, Any]]:
    """봉인된 findings 의 fingerprint 를 FP 피드백과 대조해 재등장을 경고(R9).

    억제하지 않고 가시화만 한다(KTD3). 피드백 파일이 없으면 무경고 통과.
    """
    feedback_path = os.path.join(scan_dir, "artifacts", "01_context", "false_positive_feedback.json")
    findings_path = os.path.join(scan_dir, "findings.json")
    warnings: list[dict[str, Any]] = []
    origin_note: str | None = None
    if not os.path.isfile(feedback_path):
        print("FP 재등장 검사: 피드백 파일 없음 — 대조 생략.", file=out)
        result = {"status": "pass", "checked": False, "reason": "피드백 파일 없음", "warnings": []}
        return EXIT_OK, result
    feedback = _load_json_object(feedback_path, "false_positive_feedback.json")
    findings_doc = _load_json_object(findings_path, "findings.json")
    fps = feedback.get("falsePositives") or feedback.get("false_positives") or []
    fp_by_fingerprint: dict[str, dict[str, Any]] = {}
    for entry in fps:
        if isinstance(entry, dict) and isinstance(entry.get("fingerprint"), str):
            fp_by_fingerprint[entry["fingerprint"]] = entry
    findings = findings_doc.get("findings")
    if isinstance(findings, list):
        for finding in findings:
            if not isinstance(finding, dict):
                continue
            fp = (finding.get("fingerprints") or {}).get("primary")
            if isinstance(fp, str) and fp in fp_by_fingerprint:
                past = fp_by_fingerprint[fp]
                warnings.append(
                    {
                        "title": finding.get("title"),
                        "occurrenceId": finding.get("occurrenceId"),
                        "fingerprint": fp,
                        "pastReason": past.get("reason"),
                    }
                )
    # targetId 경로 해시 부작용: 같은 경로에 다른 저장소가 체크아웃된 경우를 사용자가
    # 알아볼 수 있도록 현재 저장소 origin/HEAD 를 기록한다.
    origin, origin_error = _git_origin(source_root)
    if origin:
        origin_note = origin
    if warnings:
        print(
            f"FP 재등장 경고: 과거 false-positive 로 판정된 finding {len(warnings)}건이 다시 보고되었습니다 "
            "(자동 억제하지 않음 — 판정 사유를 확인하세요):",
            file=out,
        )
        for w in warnings:
            print(f"  - {w.get('title')} (occ={w.get('occurrenceId')}) — 과거 사유: {w.get('pastReason')}", file=out)
    else:
        print("FP 재등장 검사: 과거 false-positive 와 동일 fingerprint 의 finding 없음.", file=out)
    if origin_note:
        print(f"소스 저장소 origin: {origin_note} (targetId 경로 해시 오연결 확인용)", file=out)
    elif origin_error:
        # 조용히 사라지면 안 된다 — origin 대조는 targetId 경로 해시 오연결을
        # 잡는 안전장치이고, 포기했다는 사실 자체가 사용자에게 필요한 정보다.
        print(
            f"소스 저장소 origin 대조를 건너뜀: {origin_error} "
            "(targetId 경로 해시 오연결을 이 실행에서는 확인하지 못했습니다)",
            file=out,
        )
    result = {
        "status": "pass",  # 경고는 게이트 실패가 아님(가시화만)
        "checked": True,
        "reemergedCount": len(warnings),
        "warnings": warnings,
        "sourceOrigin": origin_note,
        "sourceOriginError": origin_error,
    }
    return EXIT_OK, result


def _bootstrap_module():
    """형제 `bootstrap.py` 를 모듈로 불러온다(보안 규칙의 단일 정의 지점).

    한때 PATH 정화와 git config 무력화 목록을 이 파일에서 재구현했는데, 둘 다
    **더 약한 사본**이었다. 실측: 저장소가 `escape -> /tmp` 를 커밋하고 별칭
    표기를 PATH 에 얹으면 정화 PATH 의 첫 항목이 `/tmp` 가 되어 `/tmp/git` 이
    실행됐다(`within_target` 은 같은 항목을 거부한다). 같은 보안 규칙의 두 사본은
    반드시 어긋난다 — 그래서 사본을 두지 않는다.

    `exec_module` 이 설치 트리에 `__pycache__` 를 만들지 않게 임포트 구간에서만
    바이트코드 쓰기를 끈다(읽기 전용 설치본에서는 조용히 무시되지만, 보안 경로가
    설치 디렉터리에 부작용을 남기지 않는 편이 옳다).
    """
    import importlib.util
    import pathlib
    import sys as _sys

    here = pathlib.Path(os.path.abspath(__file__)).parent
    spec = importlib.util.spec_from_file_location(
        "_codex_bootstrap_rules", str(here / "bootstrap.py")
    )
    if spec is None or spec.loader is None:
        raise ImportError(f"bootstrap.py 를 찾을 수 없습니다: {here / 'bootstrap.py'}")
    previous = _sys.dont_write_bytecode
    _sys.dont_write_bytecode = True
    try:
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
    finally:
        _sys.dont_write_bytecode = previous
    return module


def _git_child_env(source_root: str) -> tuple[dict[str, str] | None, str | None]:
    """`git` 을 돌릴 정화된 환경. 실패하면 `(None, 사유)` 를 돌려준다.

    `source_root` 는 **스캔 대상 저장소**이고 신뢰할 수 없다. 원시 환경을 물려주면
    부트스트랩이 상류 스크립트에 대해 막은 것과 똑같은 구멍이 이 스크립트에 남는다:
      - `PATH` — 저장소가 커밋한 `./node_modules/.bin/git` 이 해석된다.
      - `GIT_CONFIG_COUNT`/`GIT_CONFIG_KEY_*` — `core.fsmonitor` 로 임의 명령 실행.
      - `GIT_DIR`/`GIT_WORK_TREE` — 다른 저장소의 정보를 보고한다.

    **PATH 정화 규칙과 git config 무력화 목록 둘 다 `bootstrap.py` 에서 가져온다.**
    실패 센티넬로 빈 문자열 PATH 를 쓰면 안 된다 — `subprocess` 는
    `os.get_exec_path(env)` 를 쓰고 `"".split(":") == [""]` 이므로 `PATH=""` 는
    "git 을 못 찾는다"가 아니라 **"cwd 상대 `git` 을 실행한다"** 가 된다
    (실측: cwd 안의 `git` 스텁이 실행됐다). 그래서 `None` 을 돌려주고 호출자가
    참조하면 즉시 깨지게 한다.
    """
    root_real = os.path.realpath(source_root)
    try:
        bootstrap = _bootstrap_module()
        sanitized_path = bootstrap.sanitize_pathlist(
            os.environ.get("PATH") or "", pathlib.Path(root_real)
        )
        overrides = bootstrap.git_config_overrides(pathlib.Path(root_real))
    except Exception as error:  # noqa: BLE001 — 규칙을 못 가져오면 git 을 돌리지 않는다.
        return None, f"bootstrap 보안 규칙 로드 실패: {type(error).__name__}: {error}"
    if not sanitized_path:
        return None, "정화된 PATH 가 비어 있습니다 — 신뢰할 수 있는 git 을 확보할 수 없습니다."
    env: dict[str, str] = {
        "PATH": sanitized_path,
        "HOME": os.devnull,
        "LC_ALL": "C",
        "GIT_CONFIG_NOSYSTEM": "1",
        "GIT_CONFIG_GLOBAL": os.devnull,
    }

    def _apply(pairs: list[tuple[str, str]]) -> None:
        env["GIT_CONFIG_COUNT"] = str(len(pairs))
        for index, (key, value) in enumerate(pairs):
            env[f"GIT_CONFIG_KEY_{index}"] = key
            env[f"GIT_CONFIG_VALUE_{index}"] = value

    _apply(overrides)
    # `.gitattributes` 가 이름을 고르는 filter/diff 드라이버는 고정 키 열거로 닫을
    # 수 없다 — 정의된 키를 열거해 함께 못 박는다(근거는 bootstrap 쪽 독스트링).
    try:
        drivers, _ = bootstrap.git_driver_overrides(pathlib.Path(root_real), dict(env))
    except Exception as error:  # noqa: BLE001
        return None, f"git 드라이버 키 열거 실패: {type(error).__name__}: {error}"
    if drivers:
        _apply(overrides + drivers)
    return env, None


def _git_origin(source_root: str) -> tuple[str | None, str | None]:
    """(origin 메모, 포기 사유). 포기 사유는 결과에 실어 사용자에게 보인다."""
    import subprocess

    env, failure = _git_child_env(source_root)
    if env is None:
        return None, failure
    try:
        head = subprocess.run(
            ["git", "-C", source_root, "rev-parse", "HEAD"],
            capture_output=True, text=True, timeout=10, check=False, env=env,
        ).stdout.strip()
        remote = subprocess.run(
            ["git", "-C", source_root, "config", "--get", "remote.origin.url"],
            capture_output=True, text=True, timeout=10, check=False, env=env,
        ).stdout.strip()
    except (OSError, subprocess.SubprocessError) as error:
        return None, f"git 실행 실패: {type(error).__name__}: {error}"
    if not head and not remote:
        return None, None
    return f"origin={remote or '<none>'} HEAD={head[:12] or '<none>'}", None


def run(args: argparse.Namespace, out) -> tuple[int, dict[str, Any]]:
    scan_dir = os.path.abspath(args.scan_dir)
    if not os.path.isdir(scan_dir):
        raise ReconcileError(f"--scan-dir 이 디렉터리가 아닙니다: {scan_dir}", EXIT_INPUT_ERROR)
    source_root = os.path.abspath(args.source_root)
    if not os.path.isdir(source_root):
        raise ReconcileError(
            f"--source-root 이 디렉터리가 아닙니다: {source_root}", EXIT_INPUT_ERROR
        )
    root_real = os.path.realpath(source_root)

    if getattr(args, "fp_recheck", False):
        return _fp_recheck(scan_dir, source_root, out)

    # --- 입력 해석 --------------------------------------------------------- #
    in_scope_path, in_scope_candidates = _resolve_artifact(
        scan_dir, args.in_scope_file, IN_SCOPE_BASENAME
    )
    if in_scope_path is None:
        tried = "\n".join(f"  - {candidate}" for candidate in in_scope_candidates)
        raise ReconcileError(
            "in_scope_files.txt 를 찾을 수 없습니다 — 인벤토리 단계가 완료되지 않았습니다.\n"
            f"다음 경로를 찾아봤습니다:\n{tried}\n"
            "상류 인벤토리 도우미(generate_in_scope_files.py 또는 Node 헬퍼 "
            "generate-in-scope-files)의 종료 상태와 오류 문구를 먼저 확인하세요.\n"
            f"{NEWLINE_PATH_HINT}",
            EXIT_INPUT_ERROR,
        )

    review_log_path, review_log_candidates = _resolve_artifact(
        scan_dir, args.review_log, REVIEW_LOG_BASENAME
    )
    if review_log_path is None:
        tried = "\n".join(f"  - {candidate}" for candidate in review_log_candidates)
        raise ReconcileError(
            "[R9 위반] review_log.jsonl 이 없습니다. 파일별 리뷰 기록이 없는 스캔은 "
            "커버리지 완결성을 주장할 수 없습니다(리뷰 로그 부재 자체가 정직성 위반).\n"
            f"다음 경로를 찾아봤습니다:\n{tried}\n"
            "리뷰한 파일마다 {\"path\": ..., \"reviewed_at\": ..., \"outcome\": ...} 를 "
            "한 줄씩 추가하세요.",
            EXIT_VIOLATION,
        )

    coverage_path = os.path.join(scan_dir, "coverage.json")
    if not os.path.exists(coverage_path):
        raise ReconcileError(
            f"coverage.json 이 없습니다: {coverage_path}", EXIT_INPUT_ERROR
        )
    findings_path = os.path.join(scan_dir, "findings.json")
    if not os.path.exists(findings_path):
        raise ReconcileError(
            f"findings.json 이 없습니다: {findings_path}", EXIT_INPUT_ERROR
        )

    coverage = _load_json_object(coverage_path, "coverage.json")
    findings_doc = _load_json_object(findings_path, "findings.json")

    in_scope, in_scope_outside = _load_in_scope(in_scope_path, root_real)
    review_log = _load_review_log(review_log_path, root_real)

    # --- R9 --------------------------------------------------------------- #
    recon = reconcile_coverage(
        coverage, in_scope, review_log, allow_empty_inventory=args.allow_empty_inventory
    )
    if in_scope_outside:
        recon.warnings.insert(
            0,
            f"in_scope_files.txt 의 {len(in_scope_outside)}개 항목이 소스 루트를 벗어나 "
            f"집계에서 제외했습니다 (예: {in_scope_outside[0]}).",
        )
    # npm 0.8.0 의 bind-repo-scopes 는 매니페스트만 바꾸므로(상류 #1762) coverage 쪽을 빠뜨리기 쉽다.
    # finalize 가 `coverage.includePaths: must match manifest scope` 로 거부하기 전에 알린다.
    manifest_path = os.path.join(scan_dir, "scan-manifest.json")
    if os.path.exists(manifest_path):
        scan = _load_json_object(manifest_path, "scan-manifest.json").get("scan")
        scope = scan.get("scope") if isinstance(scan, dict) else None
        if isinstance(scope, dict) and "includePaths" in scope:
            if coverage.get("includePaths") != scope["includePaths"]:
                recon.warnings.append(
                    "coverage.json 의 includePaths "
                    f"{json.dumps(coverage.get('includePaths'), ensure_ascii=False)} 가 매니페스트 "
                    f"scan.scope.includePaths {json.dumps(scope['includePaths'], ensure_ascii=False)} 와 "
                    "다릅니다 — finalize 가 거부합니다. 경로 지정 스캔이면 bind-repo-scopes 뒤에 "
                    "coverage.json 의 includePaths 를 같은 배열로 맞추세요(bindRepoScopes.coverageArg=false)."
                )

    coverage_written = False
    if recon.changes and not args.dry_run:
        write_coverage(coverage_path, coverage)
        coverage_written = True

    # --- R10 -------------------------------------------------------------- #
    violations, checked_paths, path_warnings = check_finding_paths(findings_doc, root_real)

    # --- 보고 -------------------------------------------------------------- #
    print("=== 커버리지 정산 (R9) ===", file=out)
    print(f"  in_scope 목록: {in_scope_path}", file=out)
    print(f"  리뷰 로그   : {review_log_path} ({review_log.total_rows}행)", file=out)
    print(
        f"  리뷰 완료   : {recon.reviewed_count}/{recon.in_scope_count} "
        f"(미리뷰 {len(recon.unreviewed)}개)",
        file=out,
    )
    print(
        (
            f"  completeness: {recon.completeness_before!r} -> {recon.completeness_after!r}"
            if recon.completeness_field
            else "  completeness: 필드 없음(npm 0.3.0 이후 형상 — 정산도 만들지 않음)"
        ),
        file=out,
    )
    if recon.changes:
        for change in recon.changes:
            print(f"  변경: {change}", file=out)
        print(
            "  coverage.json 재작성: "
            + ("생략(--dry-run)" if args.dry_run else f"완료 ({coverage_path})"),
            file=out,
        )
    else:
        print("  변경: 없음 — 리뷰 로그가 기존 커버리지 주장을 뒷받침합니다.", file=out)
    if recon.unreviewed:
        preview = ", ".join(recon.unreviewed[:3])
        suffix = " ..." if len(recon.unreviewed) > 3 else ""
        print(f"  미리뷰 예시: {preview}{suffix}", file=out)

    print("", file=out)
    print("=== finding 경로 검사 (R10) ===", file=out)
    findings_count = len(findings_doc.get("findings") or [])
    print(f"  finding {findings_count}건 / 경로 {checked_paths}개 검사", file=out)
    print(f"  소스 루트: {root_real}", file=out)
    if violations:
        print(f"  위반 {len(violations)}건:", file=out)
        for violation in violations:
            print(violation.render(), file=out)
    else:
        print("  위반 없음 — 모든 경로가 소스 루트 하위 실존 파일입니다.", file=out)

    # --- 부분 커버리지 정직성 신호 (P5-KTD8 · P5-R13·P5-R14) ------------------ #
    # 상류 0.1.25 부터 SARIF 의 executionSuccessful 은 종결 상태만 반영한다.
    # completeness 가 partial 이어도 스캔이 completed 면 '성공'으로 표시되고,
    # deferred 가 비어 있으면 toolExecutionNotifications 가 0건이라 SARIF 만
    # 봐서는 불완전 스캔임을 알 수 없다(실측 확인). 그 사실을 여기서 잡아
    # 최종 보고가 자체 산출물을 근거로 완결성을 말할 수 있게 한다.
    #
    # 이 계산은 아래 경고 출력보다 **먼저** 와야 한다 — 뒤에 두면 append 한
    # 문구가 사람용 출력에는 절대 찍히지 않고 --json 요약에만 남는다.
    #
    # npm 0.4.0 은 completeness 를 지웠고 SARIF invocations 를 "종결 상태가 completed 가
    # 아니거나 deferred 가 있을 때"만 만든다(상류 c380befb9). 그래서 판정 축은 두 버전
    # 모두 같다 — 불완전한데 deferred 가 비면 SARIF 에 경고가 없다.
    deferred_entries = coverage.get("deferred")
    deferred_count = len(deferred_entries) if isinstance(deferred_entries, list) else 0
    follow_up_count = len(_needs_follow_up_surfaces(coverage))
    coverage_complete = (
        not recon.unreviewed
        and deferred_count == 0
        and follow_up_count == 0
        and (not recon.completeness_field or recon.completeness_after == "complete")
    )
    partial_without_deferred = not coverage_complete and deferred_count == 0

    all_warnings = recon.warnings + path_warnings
    if partial_without_deferred:
        state = (
            f"completeness 가 {recon.completeness_after!r}"
            if recon.completeness_field
            else f"needs_follow_up surface {follow_up_count}건이 남아 커버리지가 불완전"
        )
        all_warnings.append(
            f"{state}인데 coverage.deferred 가 비어 "
            "있습니다 — 상류 SARIF 는 이 조합에서 경고를 하나도 남기지 않고 스캔을 '성공'으로 "
            "표시합니다. 최종 보고에 완결성과 미리뷰 파일 수를 반드시 명시하세요."
        )

    print("", file=out)
    print("=== 부분 커버리지 정직성 (P5-R13) ===", file=out)
    print(
        f"  완전 커버리지={'예' if coverage_complete else '아니오'}"
        + (f" · completeness={recon.completeness_after!r}" if recon.completeness_field else "")
        + f" · deferred={deferred_count}건 · needs_follow_up={follow_up_count}건"
        f"{' · SARIF 경고 없음(보고 필수)' if partial_without_deferred else ''}",
        file=out,
    )

    if all_warnings:
        print("", file=out)
        print("=== 경고 (게이트 실패 아님) ===", file=out)
        for warning in all_warnings:
            print(f"  - {warning}", file=out)

    exit_code = EXIT_VIOLATION if violations else EXIT_OK
    print("", file=out)
    if exit_code == EXIT_OK:
        # 마지막 한 줄만 읽는 소비자가 있다. partial_without_deferred 는 SARIF 가
        # 드러내지 않는 불완전이므로 이 줄에도 실어야 한다 — 위쪽 경고 블록에만
        # 있으면 "통과, 진행하세요"로 요약돼 완전 커버리지처럼 전달된다.
        print(
            "판정: 통과 — 커버리지가 리뷰 로그와 일치하고 모든 finding 경로가 유효합니다. "
            "봉인(bootstrap scanFinalizer)을 진행하세요."
            + (
                " 단, 커버리지가 완전하지 않은데 deferred 가 비어 SARIF 는 이를 "
                "드러내지 않습니다 — 최종 보고에 완결성을 명시하세요."
                if partial_without_deferred
                else ""
            )
            # 분모가 0 인데 "커버리지가 리뷰 로그와 일치"로 끝나면, 마지막 한 줄만
            # 읽는 소비자에게는 완전 커버리지로 전달된다. 위 조건절과 같은 이유다.
            + (
                " 단, in_scope 인벤토리가 비어 통과했습니다(분모 0) — "
                "완결성을 주장하지 마세요."
                if recon.in_scope_count == 0
                else ""
            ),
            file=out,
        )
    else:
        print(
            f"판정: 실패 — finding 경로 위반 {len(violations)}건. draft 를 수정한 뒤 "
            "이 스크립트를 다시 실행하세요(finalize 로 넘기지 마세요).",
            file=out,
        )

    summary = {
        "status": "pass" if exit_code == EXIT_OK else "fail",
        "exitCode": exit_code,
        "scanDir": scan_dir,
        "sourceRoot": root_real,
        "coverage": {
            "path": coverage_path,
            "inScopeFile": in_scope_path,
            "reviewLog": review_log_path,
            "inScopeCount": recon.in_scope_count,
            "reviewedCount": recon.reviewed_count,
            "unreviewedCount": len(recon.unreviewed),
            "completenessBefore": recon.completeness_before,
            "completenessAfter": recon.completeness_after,
            "completenessField": recon.completeness_field,
            "coverageComplete": coverage_complete,
            "needsFollowUpCount": follow_up_count,
            "deferredCount": deferred_count,
            "partialWithoutDeferred": partial_without_deferred,
            "changes": recon.changes,
            "written": coverage_written,
        },
        "locations": {
            "findingsPath": findings_path,
            "findingCount": findings_count,
            "checkedPathCount": checked_paths,
            "violations": [
                {
                    "findingIndex": violation.finding_index,
                    "title": violation.title,
                    "field": violation.field_path,
                    "path": violation.raw_path,
                    "reason": violation.reason,
                }
                for violation in violations
            ],
        },
        "warnings": all_warnings,
    }
    return exit_code, summary


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    out = sys.stderr if args.as_json else sys.stdout
    try:
        exit_code, summary = run(args, out)
    except ReconcileError as exc:
        print(f"coverage_reconcile.py: 오류: {exc.message}", file=sys.stderr)
        return exc.exit_code
    if args.as_json:
        json.dump(summary, sys.stdout, indent=2, ensure_ascii=False, sort_keys=True)
        sys.stdout.write("\n")
    return exit_code


if __name__ == "__main__":
    sys.exit(main())

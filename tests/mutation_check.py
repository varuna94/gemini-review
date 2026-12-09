#!/usr/bin/env python3
# [26.09.14] 변이 검사 — "가드가 실제로 빨개지는가" 를 매번 다시 증명한다.
#
# 왜 있는가: 이 저장소의 가드는 두 번 **조용히 죽어 있었다**(문자열 존재 검사가 다른
# 함수의 같은 문자열로 통과). 테스트가 초록이라는 것만으로는 가드가 살아 있다는 증거가
# 아니다. 여기서는 코드를 한 줄씩 되돌린 복사본에서 스위트를 돌려, 기대한 검사가 **그
# 이유로** 빨개지는지 본다.
#
#   sh tests/run_mutation_container.sh      # 호스트에서 직접 돌리지 않는다(아래 1.11.2) — 이 컨테이너 안에서 돈다
#
# 종료 코드: 0 전부 기대대로 / 1 살아남은 변이 · 적용 실패 · 대조군 실패 · 격리가 뚫림 · 감사 훅이 실리지 않음 /
#            ([1.11.2 25회차 배선 렌즈 질문] 감사 훅이 스위트 환경에 실리지 않으면 대조군 전에 멈춘다 — `_hook_alive`)
#            2 돌리지 않음(격리된 곳이 아님 · 인자 오류 · 찾지 못한 --only 이름 · 빈 --shard 조각 ·
#              파괴형 변이 이름(`_DESTRUCTIVE`)이 변이 목록과 어긋남 · 검증한 변이가 0개)
#
# ⛔ 안전 장치 (26.09.14 사고 — 변이 아래에서 테스트가 `rmtree("/tmp")` 를 실행):
#   · 복사본은 새 임시 폴더에 만들고, 자식 스위트의 TMPDIR · TEMP · TMP 를 **그 안 세 겹
#     아래의 격리 폴더**로 돌린다. 각 층에 카나리를 두고 변이마다 살아 있는지 본다.
#     (같은 날 두 번째 사고: 대상 코드의 정리 경로를 부모 쪽으로 바꾼 변이가 격리 폴더의
#     상위를 지웠다 — 깊이가 없으면 격리 폴더 바깥이 곧 호출자의 작업 폴더다.)
#   · 이 스크립트가 쓰는 파일은 전부 그 임시 폴더 안에 있다. 호출자의 TMPDIR 에 소중한
#     것을 두지 말 것 — 격리의 마지막 층은 결국 거기다.
#   · 기대 실패 문구가 맞아야 "빨강" 으로 친다 — 무관한 검사(버전 · 경로)가 빨개진 것을
#     변이 검출로 오인하지 않는다.
#   · 변이 없는 복사본이 초록인지 **대조군**으로 먼저 확인한다.
#
# ⛔ [1.11.2 — 26.11.22 사고] 위 가둠(깊이 · 카나리)은 테스트 코드 안의 약속이라 두 번 뚫렸다. 26.11.22 에는
#   카나리가 사라진 것을 보고도 같은 파괴형 변이를 호스트에서 다시 돌려 **홈 폴더와 sshfs 로 붙은 원격 마운트
#   폴더가 지워졌다.** 그래서 이제 운영체제 쪽에서 막는다.
#   · 이 저장소의 변이 검사 컨테이너(`tests/run_mutation_container.sh` — 이미지가 심은 표지 파일) 안이 아니면, 또는 sshfs
#     마운트가 보이거나 마운트 정보를 읽지 못하면 돌지 않는다. CI 도 같은 컨테이너에서 돈다. 아무 컨테이너나 허락하지
#     않는다 — toolbox · distrobox · devcontainer 는 홈을 그대로 붙인다.
#   · 스위트 실행에 감사 훅(`sys.addaudithook`)을 심어 **격리 폴더 밖을 지우거나 옮기려 하면 막고 기록한다.** 훅이
#     스위트 환경에 실제로 실리는지 대조군 전에 확인하고(`_hook_alive`), 실리지 않으면 멈춘다.
#   · 카나리가 사라지거나 감사 훅이 막은 기록이 생기면 **그 자리에서 멈춘다** — 다음 변이로 넘어가지 않는다.
#   · 감사 훅이 없는 Python(3.7)에서는 파괴형 변이(`_DESTRUCTIVE`)를 건너뛴다. 검증한 변이가 0개면 통과가 아니다(exit 2).
#
#   sh tests/run_mutation_container.sh                 # 전부
#   sh tests/run_mutation_container.sh --only "이름"   # 고른 변이만(대조군은 늘 먼저 돈다)

import hashlib
import io
import os
import re
import shutil
import subprocess
import sys
import tempfile

_HERE = os.path.dirname(os.path.abspath(__file__))
_REPO = os.path.abspath(os.path.join(_HERE, os.pardir))
_TIMEOUT = 300

_G = os.path.join("plugins", "gemini-review", "skills", "gemini-review", "gemini_review.py")
_S = os.path.join("plugins", "gemini-review", "skills", "gemini-review", "SKILL.md")
_H = os.path.join("plugins", "gemini-review", "hooks", "commit_gate.py")
_SH = os.path.join("plugins", "gemini-review", "hooks", "commit-gate.sh")
_A = os.path.join("plugins", "gemini-review", "agents", "lens-adversarial.md")
_MC = os.path.join("tests", "mutation_check.py")
_TT = os.path.join("tests", "test_gemini_review.py")
_RC = os.path.join("tests", "run_mutation_container.sh")
_CI = os.path.join(".github", "workflows", "tests.yml")
_RM = "README.md"
_DF = os.path.join("tests", "mutation.Dockerfile")

# 실제로 파일을 지우는 변이 — 감사 훅이 없는 Python 에서는 돌리지 않는다.
# ⚠ [1.11.2 17회차 적대적 렌즈 질문 · 사용자 결정 26.12.02] 지원하는 실행 경로(`run_mutation_container.sh` 의 3.12 · 3.9 이미지)는
#   늘 감사 훅이 있어 이 건너뛰기 갈래에 닿지 않는다 — 훅이 없는 판(3.7)으로 이미지를 만든 경우를 위한 마지막 가드다. 그래서 다른
#   변이(결과 폴더 기본값 · 샌드박스 삭제 가드 되돌림 등)는 넣지 않는다: 지원 경로에서는 컨테이너와 감사 훅이 그 효과를 막는다.
_DESTRUCTIVE = frozenset(["중단 정리가 임시 폴더의 조부모를 지움"])

# `tests/mutation.Dockerfile` 이 이미지에 심는 표지 — 이 파일이 있어야 컨테이너 안으로 친다(`_isolation_problem`).
_SANDBOX_MARK = "/etc/gr-mutation-sandbox"

# 스위트 실행에 심는 감사 훅(sitecustomize). GR_DELETE_ROOTS 밖을 지우거나 옮기려 하면 GR_DELETE_LOG 에 적고 막는다.
_AUDIT_HOOK = r'''# tests/mutation_check.py 가 스위트 실행에 심는 감사 훅이다(1.11.2 — 26.11.22 홈 삭제 사고 뒤).
# 격리 폴더(GR_DELETE_ROOTS) 밖을 지우거나 옮기려 하면 GR_DELETE_LOG 에 적고 PermissionError 로 막는다.
import os
import sys


def _install():
    roots = [os.path.realpath(p) for p in os.environ.get("GR_DELETE_ROOTS", "").split(os.pathsep) if p]
    log = os.environ.get("GR_DELETE_LOG", "")
    if not roots or not log or not hasattr(sys, "addaudithook"):
        return

    def where(path, dir_fd):
        try:
            p = os.fsdecode(path)
        except TypeError:
            return None
        # dir_fd 를 주지 않은 호출도 이벤트에는 -1 이 온다(CPython 이 기본값을 -1 로 넘긴다 · 3.12.3 실측, 1.11.2 4회차
        #   적대적 렌즈 질문 — 처음엔 AT_FDCWD(-100)로 잘못 적었다) — 음수는 현재 폴더 기준이다.
        if dir_fd is not None and dir_fd >= 0 and not os.path.isabs(p):
            try:
                p = os.path.join(os.readlink("/proc/self/fd/%d" % dir_fd), p)
            except (OSError, TypeError):
                return None
        # ⛔ [1.11.2 3회차 적대적 렌즈 low] `..` 를 글자 그대로 접지 않는다(abspath · normpath 를 쓰지 않는다). 커널은
        #   `link/..` 를 링크를 따라간 실제 위치에서 푼다 — 처음엔 abspath 가 먼저 접어, 격리 폴더 안의 링크를 거친
        #   `안/link/../밖/파일` 을 `안/밖/파일` 로 보고 허락했다. realpath 는 링크를 따라간 뒤 `..` 를 푼다.
        if not os.path.isabs(p):
            try:
                p = os.path.join(os.getcwd(), p)
            except OSError:
                return None
        head, tail = os.path.split(p.rstrip(os.sep) or os.sep)
        if tail in ("", os.curdir, os.pardir):
            return os.path.realpath(p)
        # 지울 대상 자신은 따라가지 않는다 — 격리 폴더 안의 심볼릭 링크를 지우는 것은 안이다.
        return os.path.join(os.path.realpath(head), tail)

    def inside(p):
        return p is not None and any(p == r or p.startswith(r + os.sep) for r in roots)

    # 이 프로세스가 새로 만든 파일(O_CREAT|O_EXCL). 그 파일 하나를 지우는 것은 허락한다 — 원래 있던 데이터일 수 없다.
    #   TMPDIR 이 사라지면 tempfile 이 /tmp · /var/tmp 에 시험 파일을 만들었다 지운다(1.11.2 컨테이너 변이 검사에서 잡힘).
    # ⛔ [1.11.2 1회차 보안 · 적대적 렌즈 low] 감사 이벤트는 실제 열기 **전에** 온다. 그래서 이미 있는 파일은 넣지 않는다 —
    #   처음엔 O_EXCL 로 만들다 실패한(FileExistsError) 기존 파일도 "스스로 만든 파일" 이 되어 지울 수 있었다.
    created = set()
    excl = os.O_CREAT | os.O_EXCL

    def hook(event, args):
        if event == "open":
            try:
                path, flags = args[0], args[2]
                if isinstance(flags, int) and flags & excl == excl and isinstance(path, (str, bytes)):
                    p = where(path, None)
                    if p and not os.path.lexists(p):
                        created.add(p)
            except Exception:
                pass
            return
        if event == "os.remove":
            p = where(args[0], args[1] if len(args) > 1 else None)
            if p in created:
                created.discard(p)
                return
        if event == "os.rename":
            # 스스로 만든 파일을 다른 이름으로 옮기는 것(원자적 쓰기: mkstemp → os.replace)은 쓰기와 같다 — 쓰기는 막지 않는다.
            #   상태 격리를 끈 변이에서 실제 코드가 홈의 상태 파일을 원자적으로 쓰다 막혀 변이 검사가 멈췄다(1.11.2).
            src = where(args[0], args[2] if len(args) > 2 else None)
            if src in created and os.path.lexists(src):
                created.discard(src)
                dst = where(args[1], args[3] if len(args) > 3 else None)
                # 덮어쓴 기존 파일은 "스스로 만든 파일" 이 아니다 — 그 뒤의 삭제는 다시 막는다(1.11.2 1회차 보안 렌즈 low).
                if dst and not os.path.lexists(dst):
                    created.add(dst)
                return
        if event in ("shutil.rmtree", "os.remove", "os.rmdir"):
            targets = [(args[0], args[1] if len(args) > 1 else None)]
        elif event == "os.rename":
            targets = [(args[0], args[2] if len(args) > 2 else None),
                       (args[1], args[3] if len(args) > 3 else None)]
        else:
            return
        for path, fd in targets:
            p = where(path, fd)
            if not inside(p):
                try:
                    with open(log, "a") as fh:
                        fh.write("%s\t%s\t%d\n" % (event, p if p else repr(path), os.getpid()))
                except OSError:
                    pass
                raise PermissionError("감사 훅: 격리 폴더 밖을 지우거나 옮기지 않는다: %s" % (p or path,))

    sys.addaudithook(hook)


_install()
'''


def _isolation_problem(environ=None, exists=os.path.exists, mountinfo="/proc/self/mountinfo"):
    """변이 검사를 돌려도 되는 격리된 곳인지 본다. 괜찮으면 None, 아니면 이유.

    허락하는 곳: 이 저장소의 변이 검사 컨테이너(`tests/mutation.Dockerfile` 이 심은 `_SANDBOX_MARK`) 하나다. CI 도 같은
    컨테이너 안에서 돈다(`.github/workflows/tests.yml`). 그 안이라도 sshfs 마운트가 보이거나 마운트 정보를 읽지 못하면
    거부한다 — 지워지면 원격 서버의 파일이 사라진다.
    ⛔ [1.11.2 1회차 보안 · 상태 · 테스트 · 적대적 렌즈] 처음엔 `/.dockerenv` · `/run/.containerenv` 나 `GITHUB_ACTIONS=true`
      하나만 봤다. toolbox · distrobox · devcontainer 처럼 홈을 그대로 붙이는 컨테이너와 self-hosted 러너(개발자 PC 일 수
      있다)도 통과했고, 그 안에서 홈을 지키는 것은 Python 삭제만 보는 감사 훅 하나뿐이다. 위조를 막자는 것이 아니라
      망각 · 재시도로 우연히 통과하지 않게 하려는 것이다. `environ` 은 시험이 환경 변수(GITHUB_ACTIONS 등)를 넣어 그것으로
      허락되지 않음을 보는 데 쓴다.
    """
    del environ                     # 환경 변수로는 허락하지 않는다(위)
    if not exists(_SANDBOX_MARK):
        return "이 저장소의 변이 검사 컨테이너 안이 아니다"
    try:
        with io.open(mountinfo, encoding="utf-8", errors="replace") as fh:
            info = fh.read()
    except (IOError, OSError):
        return "마운트 정보(%s)를 읽지 못했다 — 원격 마운트가 없는지 확인할 수 없다" % mountinfo
    if "fuse.sshfs" in info:
        # [1.11.2 7회차 호환성 렌즈 low] macOS 의 colima(sshfs 마운트) · lima(reverse-sshfs)는 docker VM 이 호스트 폴더를 sshfs 로
        #   붙여, 저장소를 읽기 전용으로 붙인 /src 줄도 fuse.sshfs 로 보인다 — 거부는 그대로 두고(닫힌 쪽) 원인을 알린다.
        return ("원격 마운트(fuse.sshfs)가 보인다 — macOS 의 colima · lima 처럼 docker VM 이 호스트 폴더를 sshfs 로 붙이면 "
                "저장소 마운트(/src)도 이렇게 보인다. virtiofs · 9p 마운트나 Docker Desktop 에서 돌린다")
    return None


def _write_audit_hook(folder):
    """감사 훅을 `folder/sitecustomize.py` 로 쓴다. 반환 `(PYTHONPATH 에 넣을 폴더, 기록 파일)`."""
    os.makedirs(folder, exist_ok=True)
    with io.open(os.path.join(folder, "sitecustomize.py"), "w", encoding="utf-8") as fh:
        fh.write(_AUDIT_HOOK)
    return folder, os.path.join(folder, "blocked.log")


def _blocked(log):
    """감사 훅이 막은 기록 줄."""
    try:
        with io.open(log, encoding="utf-8", errors="replace") as fh:
            return [ln.rstrip("\n") for ln in fh if ln.strip()]
    except (IOError, OSError):
        return []

# (이름, 대상 파일, [(원문, 변이), …], 기대 실패 문구 일부)
#   여러 쌍은 **함께** 적용한다 — 두 겹 방어는 한 겹만 지우면 동작이 같아(등가 변이) 살아남는다.
_MUTATIONS = [
    ("agy 호출 --mode agent", _G,
     [('cmd = [agy, "--mode", "plan",         # ★', 'cmd = [agy, "--mode", "agent",         # ★')],
     "_invoke_schema 의 agy 명령에 `--mode plan`"),
    ("atexit 정리 제거", _G,
     [("    atexit.register(shutil.rmtree, tmpdir, True)\n", "    pass\n")],
     "diff 를 담은 임시 디렉터리"),
    ("생존 확인이 공통 함수를 우회", _G,
     [("    run = _run_agy(agy, model, [\n        \"--output-format\", \"text\",\n        \"--print-timeout\", _PROBE_TIMEOUT,",
       "    run = subprocess.run([agy, \"--model\", model]) and _run_agy(agy, model, [\n        \"--output-format\", \"text\",\n        \"--print-timeout\", _PROBE_TIMEOUT,")],
     "허용 목록 밖에서 프로세스를"),
    ("agy 바깥 하드 상한 제거", _G,
     [("                              stdin=subprocess.DEVNULL, timeout=hard)\n    except subprocess.TimeoutExpired as exc:",
       "                              stdin=subprocess.DEVNULL)\n    except subprocess.TimeoutExpired as exc:")],
     "하드 상한"),
    # [1.5.0 C1] 가장 비싼 실패(쿼터 + 하드 상한)를 지키는 두 겹. 각각 따로 되돌린다.
    ("C1 하드 상한의 부분 출력 버리기", _G,
     [("        return _AgyRun(None, stdout=_decode_stream(exc.stdout),\n                       stderr=_decode_stream(exc.stderr),\n                       elapsed=time.time() - started",
       "        return _AgyRun(None,\n                       elapsed=time.time() - started")],
     "하드 상한의 부분 출력을 버렸다"),
    ("C1 하드 상한 앞의 쿼터 선판정 제거", _G,
     [('        detail = _failure_signal(run.stdout, run.stderr, structured)\n'
       '        if _looks_like_quota_error(detail):\n            return "quota", "", _first_line(detail)\n        return "timeout", "hard",',
       '        return "timeout", "hard",')],
     "하드 상한 + stderr 쿼터(C1)"),
    # [1.5.0 A2] 해시가 기기마다 달라지는 경로와, 해시 자체가 빠지는 경로를 각각 죽인다.
    ("A2 diff 를 텍스트 모드로 쓰기", _G,
     [('    with open(diff_path, "wb") as f:\n        f.write(diff_bytes)',
       '    with open(diff_path, "w", encoding="utf-8", newline="\\r\\n") as f:\n        f.write(diff)')],
     "CRLF"),
    ("A2 finish 의 diff_sha256 대입 제거", _G,
     [('        if state["diff_sha256"]:\n            meta["diff_sha256"] = state["diff_sha256"]\n'
       '            meta["diff_bytes"] = state["diff_bytes"]\n', "")],
     "diff_sha256"),
    ("A3 detached HEAD 가드 제거", _G,
     [('        try:\n            return _git(["symbolic-ref", "--short", "-q", "HEAD"], root).strip() or None\n        except RuntimeError:\n            return None',
       '        return _git(["symbolic-ref", "--short", "-q", "HEAD"], root).strip() or None')],
     "detached HEAD"),
    ("시각을 로컬로", _G,
     [('    return datetime.now(timezone.utc).replace(tzinfo=None)',
       '    return datetime.now()')],
     "UTC 가 아니다"),
    # [1.5.0 A4] 쿼터 단락 — 실측 609초의 낭비를 없애는 자리. 세 겹을 각각 죽인다.
    ("A4 단락을 건너뛴다", _G,
     [("    if not args.ignore_quota_cache:\n        hit = _quota_cache_hit(agy, args.model, root, calls)",
       "    if False:\n        hit = _quota_cache_hit(agy, args.model, root, calls)")],
     "구조화 호출 1회 (기대 0)"),
    ("A4 차단 판정이 여유를 둔다", _G,
     [("        if isinstance(frac, bool) or not isinstance(frac, (int, float)) or frac > 0:",
       "        if isinstance(frac, bool) or not isinstance(frac, (int, float)) or frac > 0.01:")],
     "구조화 호출 0회 (기대 1)"),
    ("A4 상태 부작용이 종료 코드를 바꾼다", _G,
     [('        _say_note("쿼터 상태를 다루지 못했다",', '        raise exc\n        _say_note("쿼터 상태를 다루지 못했다",')],
     "상태 기록이 실패해도"),
    ("A4 _parse_hms 가 빈 문자열을 받는다", _G,
     [("    if not m or not any(m.groups()):\n        return None",
       "    if not m:\n        return None")],
     "_parse_hms('') →"),     # [1.11.2 18회차] 처음엔 None(아무 빨강이나 기대한 이유) — 실측한 실패 문구다
    # [1.5.0 A5] 집계 — 파일 하나로 전체를 잃지 않고, 약어로 리뷰 인자가 새지 않는다.
    ("A5 깨진 파일이 전체 집계를 죽인다", _G,
     [("        row = _stats_read(path)\n        if row is None:\n            unreadable += 1\n            continue",
       "        row = _stats_read(path)\n        if row is None:\n            unreadable += 1")],
     "파일 하나로 전체 집계를 잃는다"),
    ("A5 충돌 검사가 약어를 놓친다", _G,
     [("            if name.startswith(head) and name not in hit:",
       "            if name == head and name not in hit:")],
     "_named_in_argv"),
    ("A5 루프 종류를 가르지 않는다", _G,
     [("        (grew, fixed) = (grew + 1, fixed) if sizes[-1] > sizes[0] * 1.5 else (grew, fixed + 1)",
       "        (grew, fixed) = (grew, fixed + 1)")],
     "루프 종류를 가르지 못했다"),
    # [26.09.16 교차리뷰 HIGH] 로컬 시각 → UTC 부호 역전. CI 는 UTC 라 시간대를 강제해야 잡힌다.
    ("A5 파일명 시각을 로컬 그대로 쓴다", _G,
     [("    try:\n        stamp = time.mktime(local.timetuple())\n    except (OverflowError, ValueError):\n        return None\n    return datetime(1970, 1, 1) + timedelta(seconds=stamp)",
       "    return local")],
     "_file_time [Asia/Seoul]"),
    # [1.5.1] 스위트 전체 상태 샌드박스 — 격리를 잊은 검사가 있어도 진짜 폴더에 못 쓰게 하는 보호막.
    ("스위트 상태 샌드박스를 안 건다", os.path.join("tests", "test_gemini_review.py"),
     [("    _isolate_suite_state()                # ⛔ 검사보다 먼저 — 위 docstring 참조\n", "")],
     "스위트 상태 샌드박스가 걸려 있지 않다"),
    # [1.5.1] 격리 가드가 헬퍼 구간을 `end_lineno` 로 잰다 — 3.12 에서는 똑같고 3.7 에서만 죽는다.
    ("격리 가드가 end_lineno 에 기댄다", os.path.join("tests", "test_gemini_review.py"),
     [("            helper_nodes.update(id(c) for c in ast.walk(n))\n",
       "            helper_nodes.update(id(c) for c in ast.walk(n)\n"
       "                                if getattr(c, \"lineno\", 0) <= (getattr(n, \"end_lineno\", None) or n.lineno))\n")],
     "end_lineno 가 없는 파이썬(3.7)"),
    # [1.5.1] 정의만 있고 등록 안 된 검사(죽은 검사)를 잡는 가드 — 실제로 한 번 새었다.
    ("검사 하나를 실행 목록에서 뺀다", os.path.join("tests", "test_gemini_review.py"),
     [("    _check_hms_parser,\n", "")],
     "정의만 있고 실행 목록에 없는 검사"),
    # [1.6.0] 커밋 게이트 — 조용히 열리는 갈래를 하나씩 되돌린다.
    # [1.7.0] 커밋 형태를 막지 않고 **담을 내용을 모사**한다 — 모사의 각 갈래를 되돌린다.
    ("게이트가 -a 를 스테이징 그대로로 읽는다", _H,
     [('_COMMIT_CONTENT_FLAGS = {"a": "all", "i": "include", "o": "only"}',
       '_COMMIT_CONTENT_FLAGS = {"i": "include", "o": "only"}')],
     "게이트 커밋 형태 [-am x]"),
    ("게이트가 커밋 앞의 모사하지 않는 인덱스 명령을 허용", _H,
     [('        elif step["kind"] in ("git", "opaque") and step["sub"] not in _READ_ONLY_GIT:',
       '        elif False:')],
     "모사하지 않는 인덱스 명령"),
    ("게이트가 앞선 git add 를 모사에 넘기지 않는다", _H,
     [('            adds.append((add_dir, list(step["args"])))\n', '            pass\n')],
     "add -A 가 리뷰 안 된 새 파일을 더한다"),
    ("모사가 앞선 git add 를 버린다", _G,
     [('        for add_cwd, add_args in adds:\n            _git(["add"] + list(add_args), add_cwd, env=env)\n', '')],
     "커밋 모사 [git add b.py && git commit -m x]"),
    ("경로 지정 커밋을 HEAD 가 아니라 스테이징 위에서 모사한다", _G,
     [('        elif mode == "only":\n', '        elif False:\n')],
     "커밋 모사 [git commit -m x -- b.py c.py]"),
    ("경로 지정 모사가 스테이징된 삭제를 빠뜨린다", _G,
     [('            known |= set(_git(["diff", "--cached", "--name-only", "-z", "--diff-filter=D", "--"]\n'
       '                              + list(pathspec), where, _DIFF_CONFIG, env=env).split("\\0"))\n', '')],
     "커밋 모사 [git commit -m x -- f.py]"),
    ("경로 지정 모사가 파일 목록을 명령줄로 펼친다", _G,
     [('                _git(["update-index", "--add", "--remove", "-z", "--stdin"], root, env=env,\n'
       '                     stdin=b"".join(p.encode("utf-8") + b"\\0" for p in sorted(known)))\n',
       '                _git(["update-index", "--add", "--remove", "--"] + sorted(known), root, env=env)\n')],
     "명령줄로 펼친다"),
    ("게이트가 옵션 값을 설정 키로 읽는다", _H,
     [('            if name in _CONFIG_VALUE_OPTS and "=" not in a:\n                k += 1                   # 옵션 값은 키가 아니다\n', '')],
     "게이트 설정 보호 [--file gemini-review.conf user.name foo]"),
    ("모사가 진짜 인덱스를 쓴다", _G,
     [('        env = dict(os.environ, GIT_INDEX_FILE=work)\n', '        env = None\n')],
     "진짜 인덱스"),
    # [1.7.0] 대체 리뷰 기록 — Gemini 가 수행되지 않았을 때만, 운영자가 끄지 않았을 때만.
    # [1.11.0] 렌즈 리뷰는 Gemini 시도를 요구하지 않는다(사용자 지시 26.11.19) — 1.10.x 의 요구를 되살리면 빨개진다.
    ("렌즈 리뷰가 Gemini 시도를 요구한다", _G,
     [('    flagged = _flagged_response(attempts)\n    if flagged is None:\n        return None\n',
       '    if not attempts:\n        return ("같은 내용으로 Gemini 리뷰를 시도한 기록이 없다", "먼저 Gemini")\n'
       '    flagged = _flagged_response(attempts)\n    if flagged is None:\n        return None\n')],
     "렌즈 리뷰 준비 [Gemini 시도 없음]"),
    ("렌즈 리뷰가 Gemini 의 지적을 덮는다", _G,
     [('    flagged = _flagged_response(attempts)\n    if flagged is None:\n        return None\n',
       '    flagged = None\n    if flagged is None:\n        return None\n')],
     "렌즈 리뷰 기록 [Gemini 가 지적을 낸 뒤]"),
    ("렌즈 리뷰가 agy 를 찾는다", _G,
     [('    no_agy = args.record_fallback or args.prepare_fallback or args.discard_lens\n',
       '    no_agy = args.record_fallback or args.discard_lens\n')],
     "렌즈 리뷰 준비 [Gemini 시도 없음]"),
    ("렌즈 고르기가 코드 변경에도 늘 도는 넷만 띄운다", _G,
     [('    code = not files or any(not _is_doc_file(f) for f in files)\n', '    code = False\n')],
     "_select_lenses(['a.py'])"),
    # [1.11.0 1회차 렌즈 리뷰] 반영한 지적마다 되돌리면 빨개지는지 본다.
    ("렌즈 준비 · 기록이 민감 경로를 거르지 않는다", _G,
     [('    if lens_step and blocked and not args.allow_sensitive:\n', '    if False:\n')],
     "렌즈 리뷰 준비 [민감 경로]"),
    ("게이트가 수행되지 않은 시도로 판정 · 기록을 가린다", _H,
     [('            if meta.get("mode") not in _UNPERFORMED_MODES:\n', '            if True:\n')],
     "게이트 [렌즈 기록 뒤 Gemini 쿼터]"),
    ("게이트가 Gemini 민감 경로 중단에 렌즈 리뷰를 권한다", _H,
     [('        fix = "차단 목록을 사용자에게 보여 주고 판단을 받는다."\n', '        fix = fix\n')],
     "게이트 [Gemini 민감 경로 중단]"),
    ("렌즈 기록이 Gemini 모델명을 남긴다", _G,
     [('        model=None,\n', '')],
     "렌즈 기록 [Gemini 시도 없음]"),
    ("렌즈 기록이 Gemini 시도 없이는 실패한다", _G,
     [('                            "written_at": attempt.get("written_at")} if attempt else None),\n',
       '                            "written_at": attempt.get("written_at")}),\n')],
     "렌즈 기록 [Gemini 시도 없음]"),
    ("렌즈 기록이 Gemini 전용 인자를 받는다", _G,
     [('                       "--base", "--head", "--two-dot", "--prepare-fallback", "--lens", "--out",\n'
       '                       "--model", "--timeout", "--probe-model", "--no-probe-fallback",\n',
       '                       "--base", "--head", "--two-dot", "--prepare-fallback", "--lens", "--out",\n'
       '                       "--timeout", "--probe-model", "--no-probe-fallback",\n')],
     "렌즈 기록이 Gemini 전용 인자(--model)를 받았다"),
    ("--stats 가 lens_reviewed 를 세지 않는다", _G,
     [('    fallbacks = [r for r in rows if r["mode"] in _LENS_RECORD_MODES]\n',
       '    fallbacks = [r for r in rows if r["mode"] == "fallback_reviewed"]\n')],
     "--stats 가 렌즈 기록(lens_reviewed)을 세지 않는다"),
    (".txt 를 문서로 친다", _G,
     [('_DOC_EXTS = frozenset((".md", ".markdown", ".rst", ".adoc"))', '_DOC_EXTS = frozenset((".md", ".markdown", ".rst", ".adoc", ".txt"))')],
     "_select_lenses(['requirements.txt'])"),
    ("게이트가 렌즈 기록을 끈 저장소에서 쿼터를 가르지 않는다", _H,
     [('        elif not lens_on and mode == "quota_exhausted":\n', '        elif False:\n')],
     "게이트 [렌즈 기록을 끈 저장소 · 쿼터]"),
    # [1.11.0 2회차 렌즈 리뷰]
    ("실행 블록이 Gemini 를 기본으로 부른다", _S,
     [('"$PY" "$GR" --staged --lens\n', '"$PY" "$GR" --staged\n')],
     "python3 만 있는 환경에서 블록이"),
    ("렌즈 준비가 0 으로 끝난다", _G,
     [('    return EXIT_LENS_PREPARED\n', '    return EXIT_PASSED\n')],
     "렌즈 리뷰 준비 [기본 흐름]"),
    ("게이트가 렌즈 기록 뒤 늦게 끝난 Gemini 지적을 보지 않는다", _H,
     [('        late = gr._flagged_response(gr._attempts(root, sha, limit=_RESULT_SCAN_CAP))\n', '        late = None\n')],
     "게이트 [렌즈 기록 뒤 늦게 끝난 Gemini 지적]"),
    ("게이트가 텍스트 원문을 수행되지 않은 시도로 친다", _H,
     [('    "in_progress", "check", "no_changes", "fallback_refused")',
       '    "in_progress", "check", "no_changes", "fallback_refused", "text_fallback")')],
     "게이트 [Gemini 통과 뒤 텍스트 원문]"),
    # [1.11.0 3회차 렌즈 리뷰]
    ("게이트가 모르는 mode 를 건너뛴다", _H,
     [('            if meta.get("mode") not in _UNPERFORMED_MODES:\n',
       '            if meta.get("mode") in ("reviewed", "text_fallback", "parse_failed") + _LENS_RECORD_MODES:\n')],
     "게이트 [렌즈 기록 뒤 모르는 mode]"),
    ("재준비 안내에 승인을 잇는다", _G,
     [('                    % _scope_argv(args))\n        _safe_print("      `%s --record-lens --reviewer',
       '                    % _lens_argv(args))\n        _safe_print("      `%s --record-lens --reviewer')],
     "렌즈 리뷰 준비 [민감 경로 · 사용자 승인]"),
    ("범위 리뷰에도 기록용 거부를 건다", _G,
     [('           if commit_scope else None)\n    missing = _missing_lenses(agents)',
       '           if True else None)\n    missing = _missing_lenses(agents)')],
     "렌즈 리뷰 준비 [렌즈 기록을 끈 저장소 · 범위 리뷰]"),
    ("게이트 해결 줄이 경로를 인용하지 않는다", _H,
     [('" ".join(word(p) for p in plan["pathspec"])', '" ".join(plan["pathspec"])')],
     "게이트 [경로 지정 커밋 · 공백 경로]"),
    ("승인한 --allow-sensitive 를 다음 명령에 잇지 않는다", _G,
     [('    return _scope_argv(args) + (" --allow-sensitive" if args.allow_sensitive else "")\n',
       '    return _scope_argv(args)\n')],
     "렌즈 리뷰 준비 [민감 경로 · 사용자 승인]"),
    ("렌즈 기록이 --allow-sensitive 를 거부한다", _G,
     [('_FALLBACK_CONFLICTS = ("--check", "--allow-empty", "--ignore-quota-cache",\n',
       '_FALLBACK_CONFLICTS = ("--check", "--allow-sensitive", "--allow-empty", "--ignore-quota-cache",\n')],
     "렌즈 리뷰 기록 [민감 경로 · 사용자 승인]"),
    # [1.11.0 4회차 렌즈 리뷰]
    ("exit 4 안내가 Gemini 전송 승인을 렌즈 준비로 잇는다", _G,
     [('                % _scope_argv(args))\n    # [1.11.0 1회차 배선 렌즈 low]',
       '                % _lens_argv(args))\n    # [1.11.0 1회차 배선 렌즈 low]')],
     "렌즈 리뷰 안내 [승인]"),
    ("exit 4 안내가 범위 리뷰에도 기록용 거부를 건다", _G,
     [('    off = (_trust_refusal() or (_operator_refusal(root) if root else None)) if commit_scope else None\n',
       '    off = (_trust_refusal() or (_operator_refusal(root) if root else None))\n')],
     "exit 4 안내 [렌즈 기록을 끈 저장소 · 범위 리뷰]"),
    ("게이트 비수행 목록이 중단을 빠뜨린다", _H,
     [('"internal_error", "interrupted", "not_run",', '"internal_error", "not_run",')],
     "게이트 비수행 목록이 스크립트의 비판정 mode 와 다르다"),
    ("모르는 확장자 없는 파일을 문서로 친다", _G,
     [('    return ext in _DOC_EXTS or (not ext and stem in _DOC_NAMES)\n', '    return ext in _DOC_EXTS or not ext\n')],
     "_select_lenses(['Makefile'])"),
    # [1.10.0 대체 리뷰 배선 · 적대적 렌즈] 지적 뒤에 같은 내용의 exit 4 가 쌓이면 가장 최근 시도만 보던 판단이 풀렸다.
    ("지적 뒤 exit 4 가 지적을 가린다", _G,
     [('    response = next((a for a in attempts if a.get("mode") in _GEMINI_RESPONSE_MODES), None)\n',
       '    response = attempts[0] if attempts and attempts[0].get("mode") in _GEMINI_RESPONSE_MODES else None\n')],
     "렌즈 리뷰 준비 [지적 뒤 쿼터]"),
    # [1.10.0 2회차 렌즈 medium] 텍스트 리뷰(exit 6)도 Gemini 의 응답이다.
    ("텍스트 리뷰 뒤 exit 4 가 그 리뷰를 가린다", _G,
     [('_GEMINI_RESPONSE_MODES = ("reviewed", "text_fallback", "parse_failed", "response_lost")\n',
       '_GEMINI_RESPONSE_MODES = ("reviewed",)\n')],
     "렌즈 리뷰 준비 [텍스트 리뷰 뒤 쿼터]"),
    ("하드 상한이 완결된 래퍼의 본문으로 쿼터를 판정한다", _G,
     [('        detail = _failure_signal(run.stdout, run.stderr, structured)\n',
       '        detail = _agy_error_detail(run.stdout, run.stderr)\n')],
     "하드 상한 + 완결된 래퍼 본문의 'quota' 낱말"),
    ("운영자 설정을 git 불리언 해석 없이 읽는다", _G,
     [('        value = _git(["config", "--bool", "--get", "gemini-review.gatefallback"], root, missing_ok=True)\n',
       '        value = _git(["config", "--get", "gemini-review.gatefallback"], root, missing_ok=True)\n')],
     "운영자 설정 [gateFallback = yes]"),
    ("게이트가 지적 이력에도 렌즈 리뷰를 권한다", _H,
     [('    flagged = (gr._flagged_response(gr._attempts(root, sha, limit=_RESULT_SCAN_CAP))\n'
       '               if lens_on else None)\n',
       '    flagged = None\n')],
     "게이트 [지적 뒤 쿼터] 해결 줄"),
    ("게이트가 운영자의 렌즈 리뷰 끄기를 무시한다", _H,
     [('        if not lens_on:\n            return EXIT_BLOCK, _message(\n'
       '                "같은 내용의 렌즈 리뷰 기록이 있지만',
       '        if False:\n            return EXIT_BLOCK, _message(\n'
       '                "같은 내용의 렌즈 리뷰 기록이 있지만')],
     "렌즈 리뷰를 끈 저장소"),
    ("게이트가 렌즈 리뷰 기록을 인정하지 않는다", _H,
     [('    if mode in _LENS_RECORD_MODES and code == 0:\n', '    if False:\n')],
     "렌즈 리뷰 기록 뒤"),
    ("게이트가 1.10.x 의 fallback_reviewed 기록을 인정하지 않는다", _H,
     [('_LENS_RECORD_MODES = ("lens_reviewed", "fallback_reviewed")', '_LENS_RECORD_MODES = ("lens_reviewed",)')],
     "게이트 [1.10.x 의 fallback_reviewed 기록]"),
    ("게이트가 렌즈 기록을 끈 저장소에도 렌즈 기록을 권한다", _H,
     [('    fix = _review_hint(plan, adds, lens_on)\n', '    fix = _review_hint(plan, adds)\n')],
     "게이트 [렌즈 리뷰를 끈 저장소]"),
    # [1.10.0] 대체 리뷰 준비 — 렌즈가 본 바이트와 기록 · 커밋할 바이트가 같아야 한다.
    ("준비가 거부 판단을 건너뛴다", _G,
     [('    why = ((_trust_refusal() or _fallback_refusal(attempts, "준비한다") or _operator_refusal(root))\n',
       '    why = ((None)\n')],
     "렌즈 리뷰 준비 [운영자가 끈 저장소]"),
    ("결과 폴더를 믿을 수 없을 때 시도 기록 없음으로 알린다", _G,
     [('    _base, trust = _state_dir(create=False)\n    if trust == "ok":\n        return None\n',
       '    _base, trust = _state_dir(create=False)\n    if True:\n        return None\n')],
     "렌즈 리뷰 준비 [믿을 수 없는 결과 폴더]"),
    ("준비가 렌즈 정의를 확인하지 않는다", _G,
     [('    missing = _missing_lenses(agents) if why is None else []\n', '    missing = []\n')],
     "렌즈 리뷰 준비 [렌즈 정의가 없는 설치본]"),
    ("운영자가 끈 저장소에서도 준비 · 기록한다", _G,
     [('    if value == "true":\n        return None\n    # [3회차 보안',
       '    if True:\n        return None\n    # [3회차 보안')],
     "렌즈 리뷰 준비 [운영자가 끈 저장소]"),
    ("준비가 하루 지난 준비를 지우지 않는다", _G,
     [('        _sweep_prepared(folder, keep=path, cutoff=time.time() - _FALLBACK_STALE_SECONDS)\n', '')],
     "준비가 하루 지난 준비 diff 를 지우지 않았다"),
    ("기록이 앞 회차의 준비를 남긴다", _G,
     [('            _sweep_prepared(os.path.dirname(prepared), keep=None,\n'
       '                            cutoff=max(stamp, time.time() - _FALLBACK_STALE_SECONDS))\n', '')],
     "기록 뒤에도 앞 회차의 준비 diff"),
    ("기록이 결과 폴더에 못 써도 0 이다", _G,
     [('        if (written is None or unseen) and (args.out or mode in _JUDGED_RESULT_MODES):\n',   # [1.11.2 20 · 21회차] 판정도 2 다
       '        if (written is None or unseen) and args.out:\n')],
     "결과 폴더에 못 쓴 렌즈 리뷰 기록"),
    ("게이트가 준비 없는 옛 기록을 인정한다", _H,
     [('        if not match.get("prepared_at"):\n', '        if False:\n')],
     "게이트 [준비 없는 옛 기록]"),
    # [1.11.0] 게이트는 Gemini exit 4 에도 재시도를 요구하지 않는다 — 1.10.x 의 재시도 안내로 되돌리면 빨개진다.
    ("게이트가 exit 4 에 Gemini 재시도를 요구한다", _H,
     [('            fix = "Gemini 를 기다리지 않는다 — " + fix\n',
       '            fix = "화면의 원인 · 해결 줄대로 같은 모델로 재시도한다. " + fix\n')],
     "게이트 [쿼터] 해결 줄"),
    ("기록이 준비 없이도 남는다", _G,
     [('        except (OSError, RuntimeError):\n            same = None\n',
       '        except (OSError, RuntimeError):\n            same, prepared_at = True, datetime.now(timezone.utc)\n')],
     "렌즈 리뷰 기록 [준비 없이]"),
    ("기록이 준비한 diff 의 내용을 확인하지 않는다", _G,
     [('                same = _sha256_hex(fh.read()) == sha\n', '                same = True\n')],
     "렌즈 리뷰 기록 [준비한 diff 가 바뀜]"),
    ("기록 뒤 준비한 diff 를 남긴다", _G,
     [('            os.unlink(prepared)\n', '            pass\n')],
     "기록한 뒤에도 준비한 diff"),
    ("exit 4 결과가 대체 리뷰 길을 알리지 않는다", _G,
     [('        if mode in _NOT_PERFORMED_MODES:\n            # [1.10.0]',
       '        if False:\n            # [1.10.0]')],
     "exit 4 결과가 렌즈 리뷰 준비를 알리지 않는다"),
    ("렌즈 서브에이전트에 쓰기 도구", _A,
     [("tools: Read, Grep, Glob\n", "tools: Read, Grep, Glob, Edit\n")],
     "렌즈 에이전트가 읽기 전용이 아니다 [adversarial]"),
    ("--paths 리뷰가 경로 지정 모사를 쓰지 않는다", _G,
     [('            diff, files = _commit_diff(root, "only", args.paths, os.getcwd())\n',
       '            diff, files = _collect_diff(root, None, None, True)\n')],
     "리뷰한 경로 지정 커밋"),
    ("게이트가 최신 결과 대신 통과 기록을 찾는다", _H,
     [('            if meta.get("mode") not in _UNPERFORMED_MODES:\n                return meta, latest_here, unperformed',
       '            if meta.get("passed") is True:\n                return meta, latest_here, unperformed')],
     "통과 뒤 같은 내용이 request_changes"),
    ("게이트가 통과 아닌 결과를 허용", _H,
     [('    if match.get("passed") is True and mode == "reviewed" and code == 0:',
       '    if mode == "reviewed":')],
     "통과 뒤 같은 내용이 request_changes"),
    ("게이트 해시를 git 원본 바이트로 잰다", _H,
     [('    sha = gr._sha256_hex(gr._diff_bytes(diff))',
       '    sha = gr._sha256_hex(diff.encode("utf-8") + b"\\n")')],
     "통과 리뷰 뒤"),
    ("게이트가 다른 저장소의 결과로 판정", _H,
     [('        if not (isinstance(scope.get("repo"), str)\n                and os.path.realpath(scope["repo"]) == real_root):\n            continue\n', '')],
     "게이트가 다른 저장소의 결과로 판정했다"),
    ("게이트가 대상을 모르면 현재 폴더 설정만 본다", _H,
     [('    here = gate_state(cwd)\n    if here != "off":\n        return here\n',
       '    return gate_state(cwd)\n')],
     "게이트 대상 판정 [전역으로 켰고 대상을 확정할 수 없다]"),
    ("셸 진입점이 전역 설정을 보지 않는다", _SH,
     [('if [ "$global" != "true" ] && {', 'if {')],
     "저장소는 끄고 전역은 켬"),
    ("게이트가 셸 안으로 GIT_DIR 을 넘기지 않는다", _H,
     [('                outer_unknown = bool(chdirs) or repo_env or any(\n                    a.split("=", 1)[0] in _REPO_ENV for a in assigns)\n',
       '                outer_unknown = bool(chdirs)\n')],
     "게이트 저장소 위치 [GIT_DIR=/elsewhere/.git bash -c"),
    ("게이트가 env -C 의 폴더 이동을 버린다", _H,
     [('                if name in _WRAPPER_CHDIR.get(w, ()):\n                    chdirs.append(value)\n',
       '                if name in _WRAPPER_CHDIR.get(w, ()):\n                    pass\n')],
     "게이트 저장소 위치 [env -C /elsewhere git commit -m x]"),
    ("게이트 내부 오류를 통과시킨다", _H,
     [('    except Exception as exc:\n        lowered = raw.lower()',
       '    except Exception as exc:\n        return EXIT_ALLOW, ""\n        lowered = raw.lower()')],
     "게이트 내부 오류 [gate=true]"),
    ("게이트 끄기를 허용", _H,
     [('    return "게이트 설정을 바꾸는 명령"\n', '    return None\n')],
     "게이트 설정 보호 [--global gemini-review.gate false]"),
    ("게이트가 다른 gemini-review 설정 쓰기를 허용", _H,
     [('    if key == GATE_KEY and value in ("true", "yes", "on", "1"):',
       '    if value in ("true", "yes", "on", "1"):')],
     "게이트 설정 보호 [gemini-review.gateFallback true]"),
    ("heredoc 본문을 명령으로 읽는다", _H,
     [('            for delim, strip in heredocs:\n                i = _skip_heredoc(text, i, delim, strip)\n', '')],
     "게이트 명령 해석"),
    ("셸 진입점이 게이트 비정상 종료를 통과", _SH,
     [('  if [ "$rc" -eq 0 ] || [ "$rc" -eq 2 ]; then', '  if true; then')],
     "게이트 스크립트 비정상 종료"),
    ("셸 빠른 경로가 commit 을 건너뛴다", _SH,
     [('  *commit*|*gemini-review.gate*|*-section*gemini-review*) ;;',
       '  *gemini-review.gate*|*-section*gemini-review*) ;;')],
     "파이썬 없음 · 켜진 저장소"),
    ("hooks.json 매처 오타", os.path.join("plugins", "gemini-review", "hooks", "hooks.json"),
     [('"matcher": "Bash"', '"matcher": "bash"')],
     "hooks.json 에 PreToolUse(Bash)"),
    ("상대 경로 agy 허용", _G,
     [("        if not cand or not os.path.isabs(cand):\n            continue\n",
       "        if not cand:\n            continue\n")],
     "상대 경로"),
    ("PATH 의 현재 폴더 · 저장소 안 허용", _G,
     [("        if real == cwd or (root_real and _is_within(real, root_real)):\n            continue\n", "")],
     "현재 폴더 · 저장소 안 PATH"),
    ("--out 사전 무효화 제거", _G,
     [("    out_early = _peek_out(argv)\n", "    out_early = None\n")],
     "직전 실행의 approve"),
    ("원자적 기록 제거", _G,
     [('    fd, tmp = tempfile.mkstemp(prefix=".gemini_review_", suffix=".tmp", dir=d)\n    try:\n        with os.fdopen(fd, "w", encoding="utf-8") as f:',
       '    tmp = path\n    try:\n        with open(path, "w", encoding="utf-8") as f:')],
     "기록 도중 끊기자 결과 파일이 깨졌거나"),     # [1.11.2 18회차] 처음엔 None — 실측한 실패 문구다
    ("결과 폴더 링크 검사 제거", _G,
     [("        if (stat.S_ISLNK(st.st_mode) or not stat.S_ISDIR(st.st_mode)\n                or st.st_uid != os.getuid()):",
       "        if False:")],
     "심볼릭 링크"),
    ("신호 처리기 설치 제거", _G,
     [("    restore, suppress = _install_signal_handlers()\n",
       "    restore, suppress = (lambda: None), (lambda: None)\n")],
     "SIGTERM 처리기를 설치하지 않"),
    ("신호 뒤 처리기 복원 안 함", _G,
     [("    def restore():\n", "    def restore():\n        if state['fired']: return\n")],
     "처리기 미복원"),
    ("생존 확인 종료 코드 무시", _G,
     [("    alive = (run.rc == 0\n", "    alive = (run.rc is not None\n")],
     "종료코드 1 의 'OK'"),
    ("리뷰 JSON 둘 이상이면 하나 고름", _G,
     [("    return found[0] if len(found) == 1 else None", "    return found[-1] if found else None")],
     "서로 다른 리뷰 JSON 이 둘"),
    ("git 이름 변경 감지 복귀", _G,
     [('    "-c", "diff.renames=false",\n', "")],
     "이름 변경으로 민감 경로"),
    ("git 실행 예외 두 겹 미처리", _G,
     [("    except FileNotFoundError:\n        # ⛔ [26.09.14 실측] 종전에는 traceback",
       "    except ZeroDivisionError:\n        # ⛔ [26.09.14 실측] 종전에는 traceback"),
      ('    except OSError as exc:\n        raise RuntimeError("git 실행 실패',
       '    except ZeroDivisionError as exc:\n        raise RuntimeError("git 실행 실패')],
     "git 없음"),
    ("exit 3 가 우회를 권함", _G,
     [('        _safe_print("   리뷰는 수행되지 않았다. 목록을 사용자에게 보여 주고, 사용자가")\n        _safe_print("   전송을 명시적으로 승인한 경우에만 --allow-sensitive 로 다시 실행할 것.")',
       '        _safe_print("   의도한 것이면 --allow-sensitive 로 다시 실행하라.")')],
     "승인 조건 없이"),
    # ── 대체 주 모델 (1.8.0 — agy 가 기본 모델을 모를 때만 바꾼다) ──
    ("대체 주 모델이 빈 응답에도 바뀜", _G,
     [('    if cause != "model_unavailable" or getattr(args, "model_explicit", True):',
       '    if cause not in ("model_unavailable", "empty") or getattr(args, "model_explicit", True):')],
     "모델 없음 외의 원인에서 바꾼다"),
    ("대체 주 모델이 --model 명시를 무시", _G,
     [('    args.model_explicit = bool(_named_in_argv(argv, ("--model",)))',
       '    args.model_explicit = False')],
     "--model 을 적었으면 바꾸지 않는다"),
    ("--check 가 대체 주 모델을 확인하지 않음", _G,
     [('    if _may_substitute(args, cause):\n        standin, why = _choose_standin(agy, where, calls, ids)',
       '    if False:\n        standin, why = _choose_standin(agy, where, calls, ids)')],
     "--check 대체 주 모델"),
    # ── 모델 목록 기반 선택 (1.9.0) ──
    ("판정 후보에 medium 이 들어감", _G,
     [('_JUDGE_MODEL_RE = re.compile(r"^gemini-(\\d+(?:\\.\\d+)*)-(pro|flash)-high$")',
       '_JUDGE_MODEL_RE = re.compile(r"^gemini-(\\d+(?:\\.\\d+)*)-(pro|flash)-(?:high|medium)$")')],
     "medium · low 는 후보가 아니다"),
    ("판을 문자열로 비교", _G,
     [('    return _JUDGE_TIER_RANK[m.group(2)], tuple(int(x) for x in m.group(1).split("."))',
       '    return _JUDGE_TIER_RANK[m.group(2)], tuple(m.group(1).split("."))')],
     "판은 숫자로"),
    ("목록을 못 읽으면 대체하지 않음", _G,
     [('        return _STANDIN_MODEL, "`agy models` 를 읽지 못해 내장 대체 모델을 쓴다"',
       '        return "", "`agy models` 를 읽지 못해 내장 대체 모델을 쓴다"')],
     "목록을 읽지 못함"),
    ("진단 모델을 목록에서 다시 고르지 않음", _G,
     [('        if c2 == "model_unavailable" and not getattr(args, "probe_explicit", True):',
       '        if False:')],
     "진단 모델이 목록에서 빠짐"),
    # ── 목록 조회 배선 (1.9.0 교차리뷰) ──
    ("--stats 가 목록 조회를 토큰 불완전으로 셈", _G,
     [('_NO_TOKEN_STAGES = frozenset(("quota_query", "probe", "models"))',
       '_NO_TOKEN_STAGES = frozenset(("quota_query", "probe"))')],
     "토큰 불완전으로 읽었다"),
    ("--check 가 --probe-model 명시를 무시", _G,
     [('        if getattr(args, "probe_explicit", True):\n            mark("진단 모델"',
       '        if False:\n            mark("진단 모델"')],
     "--probe-model 을 적었는데"),
    ("--check 새 모델이 --model 값과 비교", _G,
     [('    if best and best != _DEFAULT_MODEL and _judge_rank(best) > _judge_rank(_DEFAULT_MODEL):',
       '    if best and _judge_rank(args.model) is not None and _judge_rank(best) > _judge_rank(args.model):')],
     "'새 모델' 로 불렀다"),
    ("--check 진단 모델 안내가 원래 주 모델 기준", _G,
     [('            alt = _pick_probe_model(ids, main_model)',
       '            alt = _pick_probe_model(ids, args.model)')],
     "대체 주 모델("),
    ("SKILL.md 가 flash 를 권함", _S,
     [("- Gemini 리뷰 1회에 **1~6분** 걸린다. 느리다고 모델을 낮추지 않는다(위 「Gemini 모델」 절).",
       "- Gemini 리뷰 1회에 **1~6분** 걸린다. 급하면 `--model gemini-3.8-flash-high`.")],
     "flash 모델을 --model 로 권한다"),
    ("SKILL.md PowerShell 블록이 종료 코드를 삼킴", _S,
     [("exit $LASTEXITCODE   # ⚠", "# exit $LASTEXITCODE   # ⚠")],
     "삼켜진다"),
    # ⚠ 파괴형 변이다 — 테스트의 가둠(`_contained` · `_nested_tmp`)이 살아 있어야 샌드박스 안에서
    #   멈춘다. 가둠이 빠지면 삭제가 격리 폴더 쪽으로 올라오고, 아래 카나리가 그것을 알린다.
    ("중단 정리가 임시 폴더의 조부모를 지움", _G,
     [('                shutil.rmtree(ctx["tmpdir"], True)\n            return _record_interrupt(',   # [23회차] 한 겹 들어갔다
       '                shutil.rmtree(os.path.dirname(os.path.dirname(ctx["tmpdir"])), True)\n            return _record_interrupt(')],
     "상위를 지"),
    ("프롬프트가 명령 시도를 막지 않음", _G,
     [("        _NO_COMMANDS,\n", "")],
     "명령 시도 금지 줄이 없다"),
    # ── agy 원인 분류 (1.4.0 — 세 호출이 `_classify_run` 한 곳을 쓴다) ──
    ("agy 실패 판정에서 종료 코드 무시", _G,
     [('    if run.rc != 0 or (structured and _wrapper_status(raw) == "ERROR"):',
       '    if structured and _wrapper_status(raw) == "ERROR":')],
     "agy 종료코드 1 의 출력을 리뷰로"),
    ("agy 실패를 빈 응답으로", _G,
     [('    if run.rc != 0 or (structured and _wrapper_status(raw) == "ERROR"):',
       "    if run.rc != 0 and not raw:")],
     "생존 확인 · 폴백 없음"),
    ("출력 시간 초과 검사 제거", _G,
     [("    if _is_print_timeout(err):\n        return \"timeout\", \"agy\"",
       "    if False:\n        return \"timeout\", \"agy\""),
      ("    if not structured and _has_agy_timeout_line(raw):", "    if False:")],
     "잘린 부분 출력을 리뷰로"),
    ("구조화 시간 초과를 빈 응답으로", _G,
     [("    if _is_print_timeout(err):\n        return \"timeout\", \"agy\"",
       "    if False:\n        return \"timeout\", \"agy\"")],
     "계약표 [agy 출력 시간 초과]"),
    ("도구 권한 거부 원인을 숨김", _G,
     [("        denied = _denied_tool_notice(err)\n        return (\"tool_denied\"",
       "        denied = ''\n        return (\"tool_denied\"")],
     "빈 응답의 원인(도구 권한 거부)"),
    # ⚠ [1.5.0 C1] 쿼터 판정 자리가 둘이 됐다(rc≠0 갈래 · 하드 상한 선판정). 앞 줄을 붙여
    #   **원래 자리만** 겨냥한다 — 선판정 쪽은 바로 아래 전용 항목이 따로 죽인다.
    ("쿼터를 도구 오류로", _G,
     [("        signal = _failure_signal(raw, err, structured)\n        if _looks_like_quota_error(signal):\n",
       "        signal = _failure_signal(raw, err, structured)\n        if False:\n")],
     "쿼터"),
    ("시간 초과 뒤 재시도", _G,
     [('_FAILURE_CAUSES = ("tool_error", "model_unavailable", "quota", "timeout")',
       '_FAILURE_CAUSES = ("tool_error", "model_unavailable", "quota")')],
     "계약표 [agy 출력 시간 초과]"),
    # ── 결과 계약 (1.4.0) ──
    ("진단 모델로 리뷰 요청(1.3.x 폴백 판정 복귀)", _G,
     [("    # ② 살아 있다 → 형식을 포기하고",
       "    _fb = _resolve_probe_model(args)\n"
       "    if _fb:\n"
       "        _r2 = _invoke_schema(agy, _fb, args, root, os.path.join(os.path.dirname(diff_path), 'schema.json'), '')\n"
       "        _p2 = _extract_json(_r2.stdout)\n"
       "        if _p2 is not None:\n"
       "            return 'reviewed', dict(_p2), {'rc': _exit_code_for(_p2)}\n"
       "    # ② 살아 있다 → 형식을 포기하고")],
     "주 모델이 아닌 모델로 리뷰를 요청"),
    ("LLM 응답 키를 거르지 않음", _G,
     [("    review = dict((k, payload[k]) for k in _REVIEW_KEYS if k in payload)",
       "    review = dict(payload)")],
     "심은 결과 계약 키"),
    ("판정 모델 기록이 LLM 값을 따름", _G,
     [("    review = dict((k, payload[k]) for k in _REVIEW_KEYS if k in payload)",
       "    review = dict(payload)"),
      ('        body["model"] = meta["model"]', '        body.setdefault("model", meta["model"])')],
     "실제 판정 모델"),
    ("실패 경로 최상위 model 누락(1.3.x 호환)", _G,
     [('        body = dict(body)\n        body["model"] = meta["model"]', '        body = dict(body)')],
     "최상위 model"),
    ("passed 가 종료 코드만 봄", _G,
     [('    return mode == "reviewed" and exit_code == EXIT_PASSED',
       "    return exit_code == EXIT_PASSED")],
     "passed"),
    ("빈 스테이징 exit 0 복귀", _G,
     [("        if args.staged and not args.allow_empty:", "        if False:")],
     "스테이징 비어 있음"),
    ("내부 오류를 기록하지 않음", _G,
     [("        except Exception as exc:\n            # ⛔ [26.09.14 Eng 교차리뷰 → 1.4.0]",   # [23회차] 한 겹 들어갔다
       "        except ZeroDivisionError as exc:\n            # ⛔ [26.09.14 Eng 교차리뷰 → 1.4.0]")],
     "_check_result_contract_matrix 가 예외로"),
    ("도움말에 cp949 밖 문자", _G,
     [('    ("3", "민감 경로: Gemini 전송 · 렌즈 준비 · 기록 중단 (사용자 승인 뒤 --allow-sensitive)"),',
       '    ("3", "민감 경로 \u2014 Gemini 전송 · 렌즈 준비 · 기록 중단 (사용자 승인 뒤 --allow-sensitive)"),')],
     "cp949"),
    # ── --check (1.4.0) ──
    ("점검이 저장소에서 agy 를 돌림", _G,
     [('    where = tempfile.mkdtemp(prefix="gemini_review_check_")\n',
       '    where = root or cwd\n'),
      ("        shutil.rmtree(where, True)\n\n\ndef _check_agy_surface(",
       "        pass\n\n\ndef _check_agy_surface(")],
     "코드를 보내면 안 된다"),
    ("점검이 시간 초과 안내 변화를 못 알아봄", _G,
     [('    if cause == "timeout" and kind == "agy":\n        mark("시간 초과 안내", True',
       '    if True:\n        mark("시간 초과 안내", True')],
     "--check [시간 초과 안내문이 바뀜]"),
    ("점검이 래퍼 변화를 모델 무응답으로", _G,
     [("    if missing:\n        mark(\"모델 응답\", None,", "    if False:\n        mark(\"모델 응답\", None,")],
     "--check [래퍼 필드가 바뀜]"),
    # ⚠ [1.4.0 교차리뷰 HIGH] 원문을 `## 1.4.0 …` 로 박아 두면 다음 판 절이 추가된 뒤에는 옛 절만
    #   바꿔 **거짓 실패**가 난다 — 지금 판을 스크립트에서 읽어 그 절을 바꾼다(`_current_version_heading`).
    ("CHANGELOG 에 지금 판이 없음", "CHANGELOG.md",
     lambda: _current_version_heading(),
     "CHANGELOG.md 에 지금 판"),
    ("변이 검사가 cp949 보호를 잃음", os.path.join("tests", "mutation_check.py"),
     [("    _make_stdout_safe()\n    only, shard, err = _parse_args(", "    only, shard, err = _parse_args(")],
     "cp949 에서 결과를 끝까지"),
    # [1.10.1] 실측(26.10.22) 뒤 고친 네 자리.
    ("rc≠0 갈래가 응답 본문으로 쿼터를 판정한다", _G,
     [("        signal = _failure_signal(raw, err, structured)\n", "        signal = _agy_error_detail(raw, err)\n")],
     "rc≠0 + 텍스트 본문의 'quota' 낱말"),
    ("텍스트 호출의 응답 본문을 래퍼로 읽는다", _G,
     [('    wrapper = _wrapper_error(raw) if structured else ""\n', "    wrapper = _wrapper_error(raw)\n")],
     "텍스트 본문이 래퍼 꼴"),
    ("--out 결과를 결과 폴더에 남기지 않는다", _G,
     [("        copied = bool(args.out) and _copy_to_result_dir(payload, sweep=False)\n",
       "        copied = False\n")],
     "--out 리뷰의 사본이 결과 폴더에 없다"),
    ("--out 사본이 믿을 수 없는 결과 폴더에서 임시 폴더로 샌다", _G,
     [("    d, status = _state_dir(create=True)\n    if d is None or status != \"ok\":\n        return False\n"
       "    if _write_out(os.path.join(d, _result_file_name()), payload, quiet=True) is None:\n",
       "    d = _default_result_dir()\n"
       "    if _write_out(os.path.join(d, _result_file_name()), payload, quiet=True) is None:\n")],
     "믿을 수 없는 결과 폴더에서 --out 사본"),
    ("internal_error 가 --out 사본을 남기지 않는다", _G,
     [("            copied = _copy_to_result_dir(payload, sweep=False)\n", "            copied = False\n")],
     "internal_error 의 --out 사본"),
    ("연결 워크트리 준비가 Read 거부를 알리지 않는다", _G,
     [("    if outside:\n", "    if False:\n")],
     "연결 워크트리 준비가 /add-dir"),
    ("작업 폴더 밖 판정이 저장소 루트를 기준으로 한다", _G,
     [("    cwd = os.path.realpath(os.getcwd())\n    folder = os.path.dirname(diff_path)\n",
       "    cwd = os.path.realpath(root)\n    folder = os.path.dirname(diff_path)\n")],
     "하위 폴더 준비가 /add-dir"),
    ("하위 폴더 세션에 diff 폴더만 더하라고 한다", _G,
     [("    return [root] if _is_within(rfolder, rroot) else [root, folder]\n", "    return [folder]\n")],
     "하위 폴더 준비가 /add-dir"),
    ("문서가 인용한 준비 경고 문구를 코드가 찍지 않는다", _G,
     [('        _safe_print("⚠ 렌즈가 읽을 폴더가 작업 폴더 밖이다(', '        _safe_print("⚠ 작업 폴더 밖이다(')],
     "SKILL.md 가 인용한 준비 경고"),
    ("--check 새 계열이 판 번호로 시작하는 이름만 본다", _G,
     [('_UNKNOWN_GEMINI_HIGH_RE = re.compile(r"^gemini-[a-z0-9.\\-]+-high$")',
       '_UNKNOWN_GEMINI_HIGH_RE = re.compile(r"^gemini-[0-9][a-z0-9.\\-]*-high$")')],
     "판 번호가 앞에 오지 않는"),
    ("--check 가 등급 모르는 새 계열을 알리지 않는다", _G,
     [("    if unknown:\n        mark(\"새 계열\"", "    if False:\n        mark(\"새 계열\"")],
     "'새 계열' 로 알리지 않았다"),
    # [1.10.2] TODOS 남은 사항 — 대체 주 모델 쿼터 단락 · --check 텍스트 표면 · 보존 기한 · 결과 폴더 안 --out.
    ("대체 주 모델의 쿼터 기록을 단락하지 않는다", _G,
     [("        hit = None if args.ignore_quota_cache else _quota_cache_hit(agy, model, root, calls)\n",
       "        hit = None\n")],
     "대체 주 모델 쿼터 단락 [기록 있음"),
    ("--check 가 텍스트 모드 모델 없음을 늘 통과로 적는다", _G,
     [('    mark("모델 없음 안내(텍스트)", cause == "model_unavailable",\n',
       '    mark("모델 없음 안내(텍스트)", True,\n')],
     "텍스트 모델 없음 안내가 stdout 으로 옮김"),
    ("보존 기한이 지나도 지우지 않는다", _G,
     [("    cutoff = time.time() - _RESULT_RETENTION_DAYS * 86400\n", "    cutoff = 0\n")],
     "보존 기한이 지난 결과만 지우지 않았다"),
    # [1.11.2 18회차 배선 렌즈 질문] 아래 둘은 함수 기본값(sweep=True) 계약만 지킨다 — 실행 코드의 정리는 finish 가 직접 한다.
    ("_write_out 기본값이 보존 기한 정리를 부르지 않는다", _G,
     [("        _sweep_old_results()             # [1.10.2] 결과 폴더 보존 기한\n", "        pass\n")],
     "보존 기한이 지난 결과만 지우지 않았다"),
    ("결과 폴더 안 --out 이면 사본을 건너뛴다", _G,
     [("    if _write_out(os.path.join(d, _result_file_name()), payload, quiet=True) is None:\n        return False\n"
       "    # `--out` 을 주면",
       "    return True\n    # `--out` 을 주면")],
     "결과 폴더 안 --out"),
    ("_copy_to_result_dir 기본값이 보존 기한 정리를 부르지 않는다", _G,
     [("    _sweep_old_results()\n    return True\n", "    return True\n")],
     "사본을 남기는 함수가 기본값(sweep=True)에서 보존 기한"),
    ("--stats 가 같은 실행을 두 번 센다", _G,
     [('            if copy_key in seen_runs:\n                continue\n',
       '            if False:\n                continue\n')],
     "--stats 가 같은 실행을"),
    ("--stats --since 가 d(일)를 읽지 못한다", _G,
     [('    num, unit = (text[:-1], text[-1]) if text[-1:] in mult else (text, "s")\n',
       '    num, unit = (text, "s")\n')],
     "--since 기간 _since_seconds('30d')"),
    ("--since 를 읽지 못해도 알리지 않는다", _G,
     [('        _safe_print("⚠ --since %r 를 읽지 못해 기본 14일로 집계한다(d · h · m · s 단위)." % args.since)\n',
       "        pass\n")],
     "--since 를 읽지 못했는데"),
    ("쿼터 그룹이 둘 이상이면 좁히지 않는다", _G,
     [("    if len(hits) > 1:\n        by_name = ", "    if False:\n        by_name = ")],
     "쿼터 그룹 대응 [실측 · flash]"),
    ("쿼터 그룹을 설명의 낱말 하나로 좁힌다", _G,
     [('if any("%s %s" % (token, w) in str(g.get("description", "")).lower() for w in words)]',
       'if any(w in str(g.get("description", "")).lower() for w in words)]')],
     "쿼터 그룹 대응 [실측 · pro"),
    ("--check 가 쿼터 그룹 대응 실패를 통과로 적는다", _G,
     [("        mark(\"쿼터 그룹\", group is not None,\n", "        mark(\"쿼터 그룹\", True,\n")],
     "--check [쿼터 그룹 대응이 깨짐]"),
    ("--since 상한을 단위 앞 숫자에 건다", _G,
     [("    if not (1 <= secs <= _SINCE_MAX_SECONDS):\n", "    if not (1 <= secs):\n")],
     "--since 기간 _since_seconds('800000d')"),
    ("--check 가 /quota 형식 변화를 참고로만 적는다", _G,
     [("        mark(\"쿼터 그룹\", False if answered else None,\n", "        mark(\"쿼터 그룹\", None,\n")],
     "--check [쿼터 응답 형식이 바뀜]"),
    ("--check 가 일찍 끝나면 쿼터 그룹을 보지 않는다", _G,
     [("        _check_quota_group(agy, args.model, where, calls, mark)     # ④ 는 토큰 0 — 쿼터 소진 중에 가장 쓸모 있다\n",
       "")],
     "--check [쿼터 중에도 쿼터 그룹 대응을 본다]"),
    ("쿼터 그룹 하나에만 걸리면 모델 낱말을 보지 않는다", _G,
     [("    if len(hits) == 1 and words and not any(says(hits[0], w) for w in words) and any(\n",
       "    if False and any(\n")],
     "쿼터 그룹 대응 [이름이 바뀌어 엉뚱한 그룹 하나에만 걸림]"),
    ("--stats 가 run_id 형을 보지 않는다", _G,
     [('            "run_id": meta.get("run_id") if isinstance(meta.get("run_id"), str) else None,\n',
       '            "run_id": meta.get("run_id"),\n')],
     "run_id 가 문자열이 아닌 결과 파일 하나"),
    ("--since 1초 미만을 0 으로 읽는다", _G,
     [("    if not (1 <= secs <= _SINCE_MAX_SECONDS):\n", "    if not (0 < secs <= _SINCE_MAX_SECONDS):\n")],
     "--since 기간 _since_seconds('0.5')"),
    ("중단 · 내부 오류 기록이 model 을 잃음", _G,
     [('    ctx["model"] = args.model\n', "    pass\n")],
     "중단 기록의 model"),
    # [1.11.1] 1.11.0 이 TODOS 에 남긴 렌즈 리뷰 후속 넷.
    ("같은 기록을 다시 돌리면 이미 있는 기록을 보지 않는다", _G,
     [("        existing = _lens_record(root, sha) if same is None else None\n", "        existing = None\n")],
     "렌즈 기록 [같은 기록을 다시]"),
    ("준비 시각 없는 옛 기록을 이미 있다로 친다", _G,
     [('        if (meta.get("mode") in _LENS_RECORD_MODES and meta.get("exit_code") == EXIT_PASSED\n'
       '                and meta.get("prepared_at")):\n',
       '        if (meta.get("mode") in _LENS_RECORD_MODES and meta.get("exit_code") == EXIT_PASSED):\n')],
     "렌즈 기록 [준비 시각 없는 옛 기록]"),
    ("--discard-lens 가 준비 diff 를 지우지 않는다", _G,
     [("            os.unlink(path)\n        except FileNotFoundError:\n", "            pass\n        except FileNotFoundError:\n")],
     "--discard-lens [범위 리뷰]"),
    ("--discard-lens 가 앞 회차 준비를 남긴다", _G,
     [("        cutoff = max(cutoff, stamp)\n", "        pass\n")],
     "--discard-lens [범위 리뷰]"),
    ("--discard-lens 가 하루 지난 준비도 지우지 않는다", _G,
     [("    _sweep_prepared(folder, keep=None, cutoff=cutoff)\n", "")],
     "--discard-lens [범위 리뷰]"),
    ("--discard-lens 정리 기준이 지운 준비의 시각뿐이다", _G,
     [("        cutoff = max(cutoff, stamp)\n", "        cutoff = stamp\n")],
     "--discard-lens [사흘 된 준비 · 이틀 된 다른 준비]"),
    ("기록의 정리 기준이 기록한 준비의 시각뿐이다", _G,
     [("                            cutoff=max(stamp, time.time() - _FALLBACK_STALE_SECONDS))\n",
       "                            cutoff=stamp)\n")],
     "렌즈 기록 [사흘 된 준비를 기록]"),
    ("--discard-lens 가 지우지 못해도 0 이다", _G,
     [('        except OSError as exc:\n            _safe_print("⛔ 준비 diff 를 지우지 못했다(exit %d): %s" % (EXIT_TOOL_ERROR, exc))\n'
       '            return EXIT_TOOL_ERROR\n',
       "        except OSError:\n            stamp = None\n")],
     "--discard-lens [지우지 못함]"),
    ("내부 오류 처리기가 기록보다 먼저 · 감싸지 않고 출력한다", _G,
     [('    written = None\n    copied = False\n',
       '    _say_internal_error(exc, lost, None, False)\n    written = None\n    copied = False\n'),
      ("    except Exception:          # noqa: BLE001 — 출력 실패가 기록 · 종료 코드를 바꾸지 않는다\n        pass\n",
       "    except UnicodeEncodeError:\n        pass\n")],
     "응답 뒤 내부 오류 [출력 파이프가 닫힘]"),
    ("이미 기록돼 있음이 게이트보다 많이 본다", _G,
     [("    for meta in _same_diff_metas(root, sha, limit=_LENS_RECORD_SCAN_CAP):\n",
       "    for meta in _same_diff_metas(root, sha):\n")],
     "렌즈 기록 [같은 기록을 다시 · 더 새 결과 500개 뒤]"),
    ("--discard-lens 가 남은 준비를 알리지 않는다", _G,
     [("    if left:\n        _safe_print(\"⚠ 준비 폴더에 준비 diff %d개가 남았다: %s\" % (len(left), folder))\n",
       "    if False:\n        _safe_print(\"⚠ 준비 폴더에 준비 diff %d개가 남았다: %s\" % (len(left), folder))\n")],
     "--discard-lens [범위 리뷰]"),
    ("--discard-lens 가 범위를 읽지 못하면 결과 파일을 쓴다", _G,
     [("        if args.prepare_fallback or args.discard_lens:\n", "        if args.prepare_fallback:\n")],
     "--discard-lens [경계]"),
    ("--discard-lens 의 빈 범위가 no_changes 결과를 쓴다", _G,
     [("    if not diff.strip() and args.discard_lens:\n", "    if False:\n")],
     "--discard-lens [경계]"),
    ("--discard-lens 가 기록 인자를 받는다", _G,
     [("_DISCARD_CONFLICTS = _PREPARE_CONFLICTS + (", "_DISCARD_CONFLICTS = (")],
     "--discard-lens [경계]"),
    ("이미 기록돼 있음 단락이 거부 검사보다 앞선다", _G,
     [('    why = _trust_refusal() or _fallback_refusal(attempts, "준비하고 기록한다") or _operator_refusal(root)\n',
       '    why = None if _lens_record(root, sha) else (_trust_refusal() or _fallback_refusal(attempts, "준비하고 기록한다") '
       'or _operator_refusal(root))\n')],
     "렌즈 기록 [운영자가 렌즈 기록을 끈 뒤 다시]"),
    ("텍스트 응답을 받았다는 표시를 하지 않는다", _G,
     [('            on_response=lambda text, run=None: _hold_text_response(ctx, model, text, run))',
       '            on_response=lambda text, run=None: None)')],
     "응답 뒤 내부 오류 [텍스트 재시도 · 발췌 실패]"),
    ("발췌 계산이 실패하면 기록이 사라진다", _G,
     [("            try:\n                excerpt = _response_text(str(lost))\n"
       "            except Exception:            # noqa: BLE001",
       "            if True:\n                excerpt = _response_text(str(lost))\n"
       "            if False:            # noqa: BLE001")],
     "응답 뒤 내부 오류 [텍스트 재시도 · 발췌 실패]"),
    ("--stats 가 response_lost 를 회차로 세지 않는다", _G,
     [('    "model_unavailable", "tool_error", "response_lost"))\n', '    "model_unavailable", "tool_error"))\n')],
     "--stats 회차 목록에 Gemini 응답 mode 가 빠졌다"),
    ("범위 리뷰 준비가 --discard-lens 를 안내하지 않는다", _G,
     [('        _safe_print("      범위 리뷰는 기록 단계가 없다 — 결과를 사용자에게 보고한 뒤 `%s --discard-lens` 로"\n'
       '                    % _scope_argv(args))\n',
       '        _safe_print("      범위 리뷰는 기록 단계가 없다 — 결과를 사용자에게 보고한다.")\n')],
     "--discard-lens [범위 리뷰]"),
    ("응답 뒤 예외를 internal_error 로 남긴다", _G,
     [('    mode = "response_lost" if lost is not None else "internal_error"\n',
       '    mode = "internal_error"\n')],
     "응답 뒤 내부 오류 [response_lost]"),
    ("내부 오류 기록이 범위(scope)를 잃는다", _G,
     [('                          scope=ctx.get("scope"), run_id=ctx.get("run_id"), **meta)\n',
       '                          run_id=ctx.get("run_id"), **meta)\n')],
     "응답 뒤 내부 오류 [response_lost]"),
    # [1.11.2 13회차] 응답 표시는 분류 전에 `_hold_response` 가 켠다 — 분류 뒤에 다시 넣던 줄(옛 변이 대상)은 등가로 드러나 뺐다.
    ("응답을 받았다는 표시를 하지 않는다", _G,
     [('    ctx["response"] = run.stdout if held else None\n', '    ctx["response"] = None\n')],
     "응답 뒤 내부 오류 [response_lost]"),
    ("response_lost 를 Gemini 응답으로 치지 않는다", _G,
     [('_GEMINI_RESPONSE_MODES = ("reviewed", "text_fallback", "parse_failed", "response_lost")\n',
       '_GEMINI_RESPONSE_MODES = ("reviewed", "text_fallback", "parse_failed")\n')],
     "응답 뒤 내부 오류 [response_lost]"),
    ("찍기가 심각도 타입을 보지 않는다", _G,
     [("    return sev if isinstance(sev, str) else None\n", "    return sev\n")],
     "응답 [필드 타입이 어긋난 지적]"),
    ("찍기가 파일 위치를 문자열로 바꾸지 않는다", _G,
     [('            loc = str(f.get("file") or "")\n', '            loc = f.get("file") or ""\n')],
     "응답 [필드 타입이 어긋난 지적]"),
    ("찍기가 질문이 배열이라고 가정한다", _G,
     [("    for q in (questions if isinstance(questions, list) else [questions]):\n", "    for q in questions:\n")],
     "응답 [필드 타입이 어긋난 지적]"),
    ("결과 쓰기가 서로게이트를 utf-8 로 쓴다", _G,
     [("        ascii_only = True\n", "        pass\n")],
     "응답 [짝 없는 서로게이트]"),
    ("응답 표시를 응답 줄 뒤에 켠다", _G,
     [('    ctx["response"] = run.stdout if held else None\n', '    ctx["response"] = None\n'),
      ('    payload = _extract_json(run.stdout)\n', '    ctx["response"] = run.stdout\n    payload = _extract_json(run.stdout)\n')],
     "응답 뒤 내부 오류 [응답 줄에서 끊김]"),
    ("텍스트 재시도가 원문을 받았다고 알리지 않는다", _G,
     [('    held = bool(on_response is not None and run.rc == 0 and (run.stdout or "").strip())\n', "    held = False\n")],
     "텍스트 재시도 [원문을 받은 직후 끊김]"),
    ("결과 저장 안내를 응답 표시를 끄기 전에 찍는다", _G,
     [("        written = _write_out(args.out, payload, announce=False, sweep=False)\n",
       "        written = _write_out(args.out, payload, sweep=False)\n")],
     "응답 [결과 저장 줄에서 끊김]"),
    ("--stats 가 같은 실행의 다른 기록을 접는다", _G,
     [('            copy_key = (row["run_id"], row.get("mode"), row.get("exit_code"))\n',
       '            copy_key = row["run_id"]\n')],
     "--stats 가 같은 실행의 판정을"),
    ("이미 기록돼 있음이 더 새 판정을 건너뛴다", _G,
     [("        return None                     # 가장 최근 판정이 인정받는 렌즈 기록이 아니다\n", "        continue\n")],
     "렌즈 기록 [더 새 옛 판 기록]"),
    ("이미 기록돼 있음이 비수행 결과에서 멈춘다", _G,
     [("        if meta.get(\"mode\") in _UNDECIDED_MODES:\n            continue\n", "")],
     "렌즈 기록 [더 새 쿼터 결과 뒤]"),
    ("결과 폴더 사본 실패를 기록 성공으로 친다", _G,
     [("        recorded = copied if ctx[\"out\"] else (written is not None and _in_gate_dir(written))\n",
      "        recorded = written is not None\n")],   # [22회차 · 24회차] 원문 갱신
     "응답 뒤 내부 오류 [--out 은 썼지만 결과 폴더 사본 실패]"),
    ("응답 뒤 기록 실패 경고를 지운다", _G,
     [('"   ⚠ 그 사실도 결과 폴더에 남기지 못했다 — 게이트', '"   ⚠ 게이트')],
     "응답 뒤 내부 오류 [기록도 실패]"),
    ("내부 오류 기록 실패를 알리지 않는다", _G,
     [("            if not recorded:\n                _safe_print(\"   ⚠ 결과도 남기지 못했다",
       "            if False:\n                _safe_print(\"   ⚠ 결과도 남기지 못했다")],
     "내부 오류 [기록도 실패]"),
    ("결과 파일 이름에 실행 안의 순번이 없다", _G,
     [("    _RESULT_SEQ[0] += 1\n", "")],
     "한 실행에서 결과 파일 이름이 겹친다"),
    ("기록하지 못했어도 남겼다고 말한다", _G,
     [("        recorded = copied if ctx[\"out\"] else (written is not None and _in_gate_dir(written))\n",
      "        recorded = True\n")],   # [22회차 · 24회차] 원문 갱신
     "응답 뒤 내부 오류 [기록도 실패]"),
    # ── [1.11.2] 1.11.1 이 남긴 렌즈 질문 · TODOS ──
    ("응답 뒤 중단을 interrupted 로 남긴다", _G,
     [('    if ctx.get("response") is not None:\n        return _record_failure(ctx, None, rc, signame=name)\n',
       '    if False:\n        return _record_failure(ctx, None, rc, signame=name)\n')],
     "응답 뒤 중단 [SIGINT]"),
    ("응답 뒤 중단이 신호 종료 코드를 잃는다", _G,
     [("        return _record_failure(ctx, None, rc, signame=name)\n",
       "        return _record_failure(ctx, None, EXIT_PARSE_FAILED, signame=name)\n")],
     "응답 뒤 중단 [SIGINT]"),
    ("응답 뒤 중단 안내가 스크립트 결함이라고 한다", _G,
     [('            if signame is None:\n                _safe_print("   위 traceback 을 그대로 보고할 것(스크립트 결함이다).")\n',
       '            if True:\n                _safe_print("   위 traceback 을 그대로 보고할 것(스크립트 결함이다).")\n')],
     "응답 뒤 중단 [SIGINT]"),
    ("--out 쓰기 실패 때 판정 사본을 남기지 않는다", _G,
     [("        copied = bool(args.out) and _copy_to_result_dir(payload, sweep=False)\n",
       "        copied = bool(args.out) and written is not None and _copy_to_result_dir(payload, sweep=False)\n")],
     "--out 쓰기 실패 [판정 사본]"),
    ("--out 쓰기 실패 때 사본을 남긴 사실을 알리지 않는다", _G,
     [("            if copied:\n                # [1.11.2 7회차 일반 · 적대적 렌즈 low] 판정 · 기록의 사본일 때만",
       "            if False:\n                # [1.11.2 7회차 일반 · 적대적 렌즈 low] 판정 · 기록의 사본일 때만")],
     "--out 쓰기 실패 [판정 사본]"),
    ("내부 오류 기록이 --out 쓰기 실패 때 사본을 남기지 않는다", _G,
     [('        if ctx["out"]:\n            # [1.10.1 대체 리뷰 배선 렌즈 low]',
       '        if ctx["out"] and written is not None:\n            # [1.10.1 대체 리뷰 배선 렌즈 low]')],
     "응답 뒤 내부 오류 [--out 쓰기 실패]"),
    ("이미 기록돼 있음이 남은 준비를 알리지 않는다", _G,
     [("            if others:\n", "            if False:\n")],
     "렌즈 기록 [다른 내용으로 준비한 diff 가 남음]"),   # [1.11.2 10회차] 시험 라벨을 바꿨다
    ("--discard-lens 가 범위가 바뀐 뒤 남은 준비를 나열하지 않는다", _G,
     [("        if stamp is None:\n            # [1.11.2", "        if False:\n            # [1.11.2")],
     "--discard-lens [범위가 바뀐 뒤]"),
    ("--discard-lens 가 빈 범위에서 남은 준비를 나열하지 않는다", _G,
     [("        if stamp is None:\n            # [1.11.2", "        if stamp is None and sha is not None:\n            # [1.11.2")],
     "--discard-lens [범위가 바뀐 뒤]"),
    # ── 변이 검사 자신의 격리 (1.11.2 — 26.11.22 홈 삭제 사고) ──
    #   이 스크립트의 복사본을 고친다. 바깥에서 도는 이 스크립트(원본)의 격리 · 감사 훅은 그대로다.
    ("변이 검사가 격리를 확인하지 않는다", _MC,
     [("    problem = _isolation_problem()\n    if problem:\n        print(", "    problem = None\n    if problem:\n        print(")],
     "격리 밖에서 변이 검사가 멈추지 않았다"),
    ("격리 확인이 sshfs 마운트를 보지 않는다", _MC,
     [('    if "fuse.sshfs" in info:\n', "    if False:\n")],
     "컨테이너인데 sshfs 가 보임"),
    ("감사 훅이 격리 폴더 밖 삭제를 막지 않는다", _MC,
     [("            if not inside(p):\n", "            if False:\n")],
     "감사 훅 판정이 기대와 다르다"),
    ("감사 훅이 음수 dir_fd 를 파일 디스크립터로 읽는다", _MC,
     [("        if dir_fd is not None and dir_fd >= 0 and not os.path.isabs(p):\n",
       "        if dir_fd is not None and not os.path.isabs(p):\n")],
     "감사 훅 판정이 기대와 다르다"),
    ("감사 훅이 스스로 만든 파일 삭제도 막는다", _MC,
     [("            if p in created:\n", "            if False:\n")],
     "감사 훅 판정이 기대와 다르다"),
    ("감사 훅이 스스로 만든 파일의 원자적 교체도 막는다", _MC,
     [("            if src in created and os.path.lexists(src):\n", "            if False:\n")],
     "감사 훅 판정이 기대와 다르다"),
    # ── 렌즈 리뷰 1회차 반영 (1.11.2) ──
    ("감사 훅이 실패한 O_EXCL 열기도 스스로 만든 파일로 친다", _MC,
     [("                    if p and not os.path.lexists(p):\n", "                    if p:\n")],
     "감사 훅 판정이 기대와 다르다"),
    ("감사 훅이 덮어쓴 기존 파일도 스스로 만든 파일로 친다", _MC,
     [("                if dst and not os.path.lexists(dst):\n", "                if dst:\n")],
     "감사 훅 판정이 기대와 다르다"),
    ("격리 확인이 아무 컨테이너나 허락한다", _MC,
     [("    if not exists(_SANDBOX_MARK):\n", '    if not (exists(_SANDBOX_MARK) or exists("/.dockerenv")):\n')],
     "/.dockerenv 만 있는 컨테이너"),
    ("격리 확인이 마운트 정보를 못 읽으면 허락한다", _MC,
     [('        return "마운트 정보(%s)를 읽지 못했다 — 원격 마운트가 없는지 확인할 수 없다" % mountinfo\n',
       '        info = ""\n')],
     "마운트 정보를 읽지 못함"),
    ("감사 훅 폴더가 허락 폴더 안에 있다", _MC,
     [('    audit = tempfile.mkdtemp(prefix="gr_mutation_audit_")\n', '    audit = os.path.join(base, "audit")\n')],
     "감사 훅 폴더가 삭제를 허락하는 폴더 안에 있다"),
    ("스위트 환경에 감사 훅을 싣지 않는다", _MC,
     [("    if hook:\n        folder, log, allowed = hook\n", "    if False:\n        folder, log, allowed = hook\n")],
     "감사 훅이 스위트 환경에 실리지 않는다"),
    ("스위트 환경이 물려받은 PYTHONPATH 를 잇는다", _MC,
     [('        env["PYTHONPATH"] = folder\n',
       '        env["PYTHONPATH"] = os.pathsep.join([folder] + [p for p in [env.get("PYTHONPATH")] if p])\n')],
     "죽은 훅을 알아보지 못한다"),
    ("감사 훅 자기 점검을 건너뛴다", _MC,
     [("        if hook and not _hook_alive(iso, hook):\n", "        if False:\n")],
     "감사 훅이 실리지 않았는데 멈추지 않았다"),
    ("대조군에서 격리가 뚫려도 멈추지 않는다", _MC,
     [("            return _report(failures, 0)\n        if rc != 0:\n", "            pass\n        if rc != 0:\n")],
     "대조군에서 격리가 뚫렸는데 멈추지 않았다"),
    ("검증한 변이가 0개여도 통과로 친다", _MC,
     [("    if verified == 0:\n", "    if False:\n")],
     "검증한 변이가 없는데 통과로 끝났다"),
    ("--only 가 고른 변이만 돌리지 않는다", _MC,
     [("        mutations = [m for m in _MUTATIONS if m[0] in only]\n", "        mutations = list(_MUTATIONS)\n")],
     "--only 로 고른 변이만 돌지 않았다"),
    ("--only 가 없는 이름을 거부하지 않는다", _MC,
     [("        if missing:\n", "        if False:\n")],
     "없는 --only 이름을 거부하지 않았다"),
    ("리뷰 실행기가 TMPDIR 이 없어도 자식을 띄운다", _TT,
     [("        if tmp_env and not os.path.isdir(tmp_env):\n", "        if False:\n")],
     "TMPDIR 이 없는데 자식을 띄웠다"),
    ("중단 갈래가 SIGINT 를 무시하지 않는다", _G,
     [('        if not state.get("sigint_saved"):\n', "        if False:\n")],
     "기록 중 두 번째 Ctrl+C"),
    ("판정을 쓴 뒤 응답 표시를 끄기 전에 정리한다", _G,
     [("        written = _write_out(args.out, payload, announce=False, sweep=False)\n",
       "        written = _write_out(args.out, payload, announce=False)\n")],
     "판정 뒤 정리 도중 SIGTERM"),
    ("--out 실패를 알리지 않는다", _G,
     [("        if out_failed and recorded:\n", "        if False:\n")],
     "--out 실패 안내"),
    ("격리가 뚫려도 다음 변이로 넘어간다", _MC,
     [("                return _report(failures, 0)\n    finally:", "                pass\n    finally:")],
     "멈추지 않았다(대조군 + 첫 변이"),
    ("감사 훅이 없어도 파괴형 변이를 돌린다", _MC,
     [("            if name in _DESTRUCTIVE and not hook_ok:\n", "            if False:\n")],
     "감사 훅이 없는데 파괴형 변이를 돌렸다"),
    # [1.11.2 2회차 렌즈 반영] ---------------------------------------------------------------------------------------------
    ("판정을 남긴 뒤 중단이 그 결과를 덮는다", _G,
     [('    where = ctx.get("recorded")\n    if where:\n', "    where = None\n    if where:\n")],
     "판정 뒤 정리 도중 SIGTERM [--out]"),
    ("판정을 남긴 뒤 예외가 그 결과를 덮는다", _G,
     [('            if ctx.get("recorded"):\n                _say_after_recorded(ctx["recorded"], exc, None, ctx.get("copy_failed"), ctx.get("recorded_mode"))\n',
       '            if False:\n                _say_after_recorded(ctx["recorded"], exc, None, ctx.get("copy_failed"), ctx.get("recorded_mode"))\n')],
     "결과 저장 줄에서 끊김"),
    ("사본만 남긴 판정을 남긴 결과로 치지 않는다", _G,
     [("        if written is not None or copied:\n            # [1.11.1] 응답이 결과로 남았다",
       "        if written is not None:\n            # [1.11.1] 응답이 결과로 남았다")],
     "--out 쓰기 실패 · 사본만"),
    ("--out 실행에서 보존 기한 정리를 부르지 않는다", _G,
     [("            _sweep_old_results()             # [1.10.2] 결과 폴더 보존 기한 — 응답 표시를 끈 뒤(1.11.2)\n",
       "            if not args.out:\n                _sweep_old_results()\n")],
     "판정 뒤 정리 도중 SIGTERM [--out]"),
    ("SIGINT 처리기를 되돌리지 않는다", _G,
     [("                saved.append((signal.SIGINT, signal.signal(signal.SIGINT, signal.SIG_IGN)))\n",
       "                signal.signal(signal.SIGINT, signal.SIG_IGN)\n")],
     "SIGINT 처리기 미복원"),
    ("감사 훅 파일이 사라져도 멈추지 않는다", _MC,
     [('            if hook and not os.path.isfile(os.path.join(hook_dir, "sitecustomize.py")):\n', "            if False:\n")],
     "감사 훅 파일이 사라졌는데 멈추지 않았다"),
    ("짝을 찾아 지워도 범위가 바뀐 안내를 붙인다", _G,
     [("        if stamp is None:\n            # [1.11.2", "        if True:\n            # [1.11.2")],
     "--discard-lens [범위 리뷰]"),
    ("예외 갈래가 traceback 을 찍지 않는다", _G,
     [("        if signame is None:\n            traceback.print_exc()\n        if lost is not None:\n",
       "        if False:\n            traceback.print_exc()\n        if lost is not None:\n")],
     "응답 뒤 내부 오류 [response_lost]"),
    ("예외 갈래가 traceback 을 그대로 보고하라고 하지 않는다", _G,
     [('            if signame is None:\n                _safe_print("   위 traceback 을 그대로 보고할 것(스크립트 결함이다).")\n',
       '            if False:\n                _safe_print("   위 traceback 을 그대로 보고할 것(스크립트 결함이다).")\n')],
     "응답 뒤 내부 오류 [response_lost]"),
    ("파괴형 이름 확인을 건너뛴다", _MC,
     [("    if unknown:\n", "    if False:\n")],
     "파괴형 이름이 변이 목록에 없는데 돌렸다"),
    ("파괴형 이름이 변이 목록과 어긋난다", _MC,
     [('_DESTRUCTIVE = frozenset(["중단 정리가 임시 폴더의 조부모를 지움"])\n',
       '_DESTRUCTIVE = frozenset(["중단 정리가 임시 폴더의 조부모를 지운다"])\n')],
     "파괴형 변이 이름(_DESTRUCTIVE)이 변이 목록에 없다"),
    # [1.11.2 3회차 렌즈 반영] ---------------------------------------------------------------------------------------------
    ("결과 표시보다 응답 표시를 먼저 끈다", _G,
     [('    ctx["recorded"] = where\n    ctx["response"] = None\n', '    ctx["response"] = None\n    ctx["recorded"] = where\n')],
     "두 대입 사이의 SIGTERM"),
    ("예외 갈래가 기록하는 동안 SIGINT 를 무시하지 않는다", _G,
     [('            suppress()\n            if ctx["tmpdir"]:\n', '            if ctx["tmpdir"]:\n')],   # [23회차] 한 겹 들어갔다
     "응답 뒤 내부 오류 [기록 중 Ctrl+C]"),
    ("실제 스위트 실행이 감사 훅을 싣지 않는다", _MC,
     [("    env = _suite_env(iso, hook)\n", "    env = _suite_env(iso)\n")],
     "실제 스위트 실행(_run_suite)에 감사 훅이 실리지 않는다"),
    ("대조군이 감사 훅 없이 돈다", _MC,
     [('        rc, out = _run_suite(root, iso, hook)\n        print("대조군', '        rc, out = _run_suite(root, iso)\n        print("대조군')],
     "감사 훅 없이 돈 스위트 호출이 있다"),
    ("감사 훅이 .. 를 글자 그대로 접는다", _MC,
     [("                p = os.path.join(os.getcwd(), p)\n            except OSError:\n                return None\n        head, tail",
       "                pass\n            except OSError:\n                return None\n        p = os.path.abspath(p)\n        head, tail")],
     "감사 훅 판정이 기대와 다르다"),
    # [1.11.2 4회차 렌즈 반영] ---------------------------------------------------------------------------------------------
    ("결과를 남긴 뒤 예외 갈래가 traceback 을 찍지 않는다", _G,
     [('            traceback.print_exc()\n            _safe_print("⛔ 결과를 남긴 뒤',
       '            pass\n            _safe_print("⛔ 결과를 남긴 뒤')],
     "응답 [결과 저장 줄에서 끊김]"),
    # [1.11.2 5회차 렌즈 반영] ---------------------------------------------------------------------------------------------
    ("사본 실패 안내를 결과 표시보다 먼저 찍는다", _G,
     [("        copied = bool(args.out) and _copy_to_result_dir(payload, sweep=False)\n",
       "        copied = bool(args.out) and _copy_to_result_dir(payload, sweep=False)\n"
       "        if args.out and not copied:\n            _safe_print(_COPY_FAILED_NOTE)\n"),
      # [27회차] 뒤쪽 안내 줄만 뺀다 — 그 블록에 게이트 안내(`_say_gate_without_copy`)가 더해졌다.
      ("            _safe_print(_COPY_FAILED_NOTE)\n            _say_gate_without_copy(mode)\n",
       "            _say_gate_without_copy(mode)\n")],
     "판정 뒤 사본 실패 안내 도중 SIGTERM [--out]"),
    # ("사본 실패 안내를 보존 기한 정리 뒤에 찍는다" 는 6회차에 뺐다 — 중단 · 오류 안내가 그 줄을 다시 찍게 되어(`copy_failed`)
    #   정리와의 순서는 화면에 남는지를 가르지 않는다. 남겨 두면 살아남는 동치 변이다.)
    ("신호 갈래도 traceback 을 찍는다", _G,
     [("        if signame is None:\n            traceback.print_exc()\n        if lost is not None:\n",
       "        if True:\n            traceback.print_exc()\n        if lost is not None:\n")],
     "응답 뒤 중단 [SIGINT]"),
    ("응답 뒤 내부 오류를 중단 문구로 안내한다", _G,
     [('            if signame is None:\n                _safe_print("⛔ Gemini 가 응답했지만 결과를 처리하다',
       '            if False:\n                _safe_print("⛔ Gemini 가 응답했지만 결과를 처리하다')],
     "응답 뒤 내부 오류 [response_lost]"),
    ("응답 뒤 중단 안내가 SKILL.md 의 기준 문구와 다르다", _G,
     [("— Gemini 가 응답한 뒤 결과를 쓰기 전이라 판정을 남기지 못했다. 통과가 아니다.",
       "— 리뷰가 수행되지 않았다. 통과가 아니다.")],
     "응답 뒤 중단 [SIGINT]"),
    # [1.11.2 6회차 렌즈 반영] ---------------------------------------------------------------------------------------------
    ("중단 안내가 사본 실패를 다시 알리지 않는다", _G,
     [('% (signame, "결과를 이미 남겼다" + note if judged else "리뷰가 수행되지 않은 결과(%s)를 이미 남겼다" % mode,\n'
       '                           where))\n            if copy_failed:\n',
       '% (signame, "결과를 이미 남겼다" + note if judged else "리뷰가 수행되지 않은 결과(%s)를 이미 남겼다" % mode,\n'
       '                           where))\n            if False:\n')],   # [32회차] 원문 갱신(두 갈래의 끝 줄이 같아졌다)
     "판정 뒤 사본 실패 안내 도중 SIGTERM [--out]"),
    ("오류 안내가 사본 실패를 다시 알리지 않는다", _G,
     [('% ("결과를 이미 남겼다" + note if judged else "리뷰가 수행되지 않은 결과(%s)를 이미 남겼다" % mode,\n'
       '                           where))\n            if copy_failed:\n',
       '% ("결과를 이미 남겼다" + note if judged else "리뷰가 수행되지 않은 결과(%s)를 이미 남겼다" % mode,\n'
       '                           where))\n            if False:\n')],   # [32회차] 원문 갱신
     "판정 뒤 사본 실패 안내 도중 예외 [--out]"),
    ("결과 표시가 사본 실패를 담지 않는다", _G,
     [("                           copy_failed=\"unseen\" if unseen else (bool(args.out) and not copied), mode=mode)\n",
       "                           copy_failed=False, mode=mode)\n")],   # [25회차] 원문 갱신
     "판정 뒤 사본 실패 안내 도중 SIGTERM [--out]"),
    ("중단 갈래가 사본 실패를 넘기지 않는다", _G,
     [('        _say_after_recorded(where, None, name, ctx.get("copy_failed"), ctx.get("recorded_mode"))\n',
       '        _say_after_recorded(where, None, name, False, ctx.get("recorded_mode"))\n')],
     "판정 뒤 사본 실패 안내 도중 SIGTERM [--out]"),
    ("예외 갈래가 사본 실패를 넘기지 않는다", _G,
     [('            _say_after_recorded(ctx["recorded"], exc, None, ctx.get("copy_failed"), ctx.get("recorded_mode"))\n',
       '            _say_after_recorded(ctx["recorded"], exc, None, False, ctx.get("recorded_mode"))\n')],
     "판정 뒤 사본 실패 안내 도중 예외 [--out]"),
    ("--out 에 쓴 실행도 --out 실패를 알린다", _G,
     [('    out_failed = ctx["out"] if ctx["out"] and written is None else None\n',
       '    out_failed = ctx["out"] if ctx["out"] else None\n')],
     "--out 에 쓴 내부 오류 실행이"),
    ("사본이 없어도 사본을 남겼다고 알린다", _G,
     [("            if copied:\n                # [1.11.2 7회차 일반 · 적대적 렌즈 low] 판정 · 기록의 사본일 때만",
       "            if True:\n                # [1.11.2 7회차 일반 · 적대적 렌즈 low] 판정 · 기록의 사본일 때만")],
     "--out 쓰기 · 사본 모두 실패"),
    ("SKILL.md 가 인용한 화면 줄이 스크립트와 다르다", _S,
     [("`결과 폴더에 사본을 남기지 못했다` 줄도 있으면", "`결과 폴더 사본이 없다` 줄도 있으면")],
     "SKILL.md 가 인용한 화면 줄이"),
    ("사본 실패를 결과 표시 뒤에 담는다", _G,
     [('    ctx["copy_failed"] = "unseen" if copy_failed == "unseen" else bool(copy_failed)\n    ctx["recorded"] = where\n',
       '    ctx["recorded"] = where\n    ctx["copy_failed"] = "unseen" if copy_failed == "unseen" else bool(copy_failed)\n')],   # [25회차] 원문 갱신
     "두 대입 사이의 SIGTERM"),
    ("격리 확인의 표지가 어디에나 있는 경로다", _MC,
     [('_SANDBOX_MARK = "/etc/gr-mutation-sandbox"\n', '_SANDBOX_MARK = "/etc/hostname"\n')],
     "변이 검사 컨테이너가 심는 표지"),
    ("격리 확인의 기본 표지 검사가 늘 참이다", _MC,
     [('def _isolation_problem(environ=None, exists=os.path.exists, mountinfo="/proc/self/mountinfo"):\n',
       'def _isolation_problem(environ=None, exists=lambda p: True, mountinfo="/proc/self/mountinfo"):\n')],
     "격리 확인의 기본 인자가 바뀌었다"),
    # [1.11.2 7회차 렌즈 반영] ---------------------------------------------------------------------------------------------
    ("비수행 결과의 사본도 판정 사본으로 알린다", _G,
     [("                if mode in _JUDGED_RESULT_MODES:\n", "                if True:\n")],
     "--out 쓰기 실패 [비수행 사본]"),
    ("비수행 결과를 남긴 뒤 안내가 판정으로 말한다", _G,
     [("    judged = mode is None or mode in _JUDGED_RESULT_MODES\n", "    judged = True\n")],
     "비수행 결과 뒤 정리 도중 SIGTERM"),
    ("결과 표시가 mode 를 담지 않는다", _G,
     [("                           copy_failed=\"unseen\" if unseen else (bool(args.out) and not copied), mode=mode)\n",
       "                           copy_failed=\"unseen\" if unseen else (bool(args.out) and not copied))\n")],   # [25회차] 원문 갱신
     "비수행 결과 뒤 정리 도중 SIGTERM"),
    ("중단 갈래가 결과 mode 를 넘기지 않는다", _G,
     [('        _say_after_recorded(where, None, name, ctx.get("copy_failed"), ctx.get("recorded_mode"))\n',
       '        _say_after_recorded(where, None, name, ctx.get("copy_failed"))\n')],
     "비수행 결과 뒤 정리 도중 SIGTERM"),
    ("예외 갈래가 결과 mode 를 넘기지 않는다", _G,
     [('            _say_after_recorded(ctx["recorded"], exc, None, ctx.get("copy_failed"), ctx.get("recorded_mode"))\n',
       '            _say_after_recorded(ctx["recorded"], exc, None, ctx.get("copy_failed"))\n')],
     "비수행 결과 뒤 결과 저장 줄에서 끊김"),
    ("결과 mode 를 결과 표시 뒤에 담는다", _G,
     [('    ctx["recorded_mode"] = mode\n    ctx["copy_failed"] = "unseen" if copy_failed == "unseen" else bool(copy_failed)\n'
       '    ctx["recorded"] = where\n',
       '    ctx["copy_failed"] = "unseen" if copy_failed == "unseen" else bool(copy_failed)\n    ctx["recorded"] = where\n'
       '    ctx["recorded_mode"] = mode\n')],   # [25회차] 원문 갱신
     "두 대입 사이의 SIGTERM"),
    ("감사 훅이 끝 이름 .. 를 풀지 않는다", _MC,
     [('        if tail in ("", os.curdir, os.pardir):\n', "        if False:\n")],
     "감사 훅 판정이 기대와 다르다"),
    ("화면 출력 인용 검사가 파일 전체를 본다", _TT,
     [("    printed = []\n    for node in ast.walk(tree):\n        if isinstance(node, ast.Call) and getattr(node.func, \"id\", None) == \"_safe_print\":\n",
       "    printed = [_read_text(gr.__file__)]\n    for node in ast.walk(tree):\n        if isinstance(node, ast.Call) and getattr(node.func, \"id\", None) == \"_safe_print\":\n")],
     "화면 출력 문자열을 모으는 쪽이"),
    # [1.11.2 8회차 렌즈 반영] ---------------------------------------------------------------------------------------------
    ("조각이 변이를 고르지 않는다", _MC,
     [("        picked = [m for i, m in enumerate(mutations) if i % n == k - 1]\n", "        picked = list(mutations)\n")],
     "--shard 로 고른 조각만 돌지 않았다"),
    ("조각 번호 범위를 확인하지 않는다", _MC,
     [("and 1 <= int(k) <= int(n)):\n", "and int(n) > 0):\n")],
     "잘못된 --shard 를 거부하지 않았다"),
    ("조각 번호가 ASCII 숫자인지 보지 않는다", _MC,
     [("거절한다.\n            if not (sep and k.isascii() and n.isascii() and ", "거절한다.\n            if not (sep and ")],
     "잘못된 --shard 를 거부하지 않았다"),
    ("실행 함수가 격리를 확인하지 않는다", _MC,
     [('    problem = _isolation_problem()\n    if problem:\n        raise RuntimeError(',
       '    problem = None\n    if problem:\n        raise RuntimeError(')],
     "변이를 띄우는 함수(_run_suite)가 격리 밖에서"),
    ("실행 함수가 감사 훅 없이도 띄운다", _MC,
     [('    if hook is None and hasattr(sys, "addaudithook"):\n', "    if False:\n")],
     "감사 훅 없이 스위트를 띄웠다"),
    ("CI 변이 조각 하나가 빠진다", _CI,
     [("        shard: [1, 2, 3, 4, 5, 6]\n", "        shard: [1, 2, 3, 4, 5]\n")],
     "CI 변이 작업의 조각 목록"),
    ("CI 변이 작업에 상한이 없다", _CI,
     [("    timeout-minutes: 300\n", "")],
     "CI 변이 작업에 작업 상한"),
    ("CI 가 앞선 실행을 취소하지 않는다", _CI,
     [("  cancel-in-progress: true\n", "  cancel-in-progress: false\n")],
     "앞선 실행을 취소하는 concurrency"),
    ("변이 컨테이너에 라벨이 없다", _RC,
     [('--network none --label "gr-mutation=$run_id" \\\n', "--network none \\\n")],
     "변이 검사 컨테이너에 라벨"),
    ("컨테이너 스크립트가 빈 /src 를 보지 않는다", _RC,
     [("if [ ! -f /src/tests/mutation_check.py ]; then", "if false; then")],
     "저장소가 붙었는지(/src)"),
    # [1.11.2 9회차 렌즈 반영] ---------------------------------------------------------------------------------------------
    ("빈 조각을 대조군 전에 거르지 않는다", _MC,
     [("        if not picked:\n", "        if False:\n")],
     "빈 조각을 대조군 전에 제 원인으로 거르지 않았다"),
    ("컨테이너 스크립트가 받은 인자를 docker run 으로 넘기지 않는다", _RC,
     [('    sh "$@"\n', "    sh\n")],
     "받은 인자를 docker run 의 sh -c 로 넘기지 않는다"),
    ("컨테이너 안 스크립트가 받은 인자를 넘기지 않는다", _RC,
     [("mutation_check.py \"$@\"' \\\n", "mutation_check.py' \\\n")],
     "받은 인자를 mutation_check.py 로 넘기지 않는다"),
    ("빈 /src 에서 0 으로 끝난다", _RC,
     [('context)다" >&2\n               exit 2\n', 'context)다" >&2\n               exit 0\n')],
     "컨테이너에서 2 로 끝나지 않았다"),
    ("판정 · 기록 mode 집합에서 렌즈 기록이 빠진다", _G,
     [("_JUDGED_RESULT_MODES = frozenset(_GEMINI_RESPONSE_MODES + _LENS_RECORD_MODES)\n",
       "_JUDGED_RESULT_MODES = frozenset(_GEMINI_RESPONSE_MODES)\n")],
     "판정 · 기록 mode 집합이 다르다"),
    ("판정 · 기록 mode 집합에 비수행 mode 가 섞인다", _G,
     [("_JUDGED_RESULT_MODES = frozenset(_GEMINI_RESPONSE_MODES + _LENS_RECORD_MODES)\n",
       "_JUDGED_RESULT_MODES = frozenset(_GEMINI_RESPONSE_MODES + _LENS_RECORD_MODES + (\"timeout\",))\n")],
     "판정 · 기록 mode 집합이 다르다"),
    ("CI 변이 작업이 checkout 토큰을 남긴다", _CI,
     [("          persist-credentials: false\n      # [1.11.2] 변이 검사는",
       "          persist-credentials: true\n      # [1.11.2] 변이 검사는")],
     "CI 변이 작업의 checkout 이 persist-credentials: false 가 아니다"),
    # [1.11.2 10회차 렌즈 반영] --------------------------------------------------------------------------------------------
    ("응답 없는 결과를 사본보다 먼저 표시하지 않는다", _G,
     [("        if written is not None and ctx.get(\"response\") is None:\n", "        if False:\n")],
     "비수행 결과의 사본을 쓰는 도중 SIGTERM"),
    ("응답 있는 결과도 사본보다 먼저 표시한다", _G,
     [("        if written is not None and ctx.get(\"response\") is None:\n", "        if written is not None:\n")],
     "응답 결과의 사본을 쓰는 도중 SIGTERM"),
    ("컨테이너가 저장소를 쓰기 가능하게 붙인다", _RC,
     [('    -v "$repo:/src:ro" \\\n', '    -v "$repo:/src" \\\n')],
     "컨테이너 격리 플래그가 다르다"),
    ("컨테이너가 홈 캐시를 더 붙인다", _RC,
     [('    -v "$repo:/src:ro" \\\n', '    -v "$repo:/src:ro" \\\n    -v "$HOME/.cache:/home/tester/.cache" \\\n')],
     "컨테이너 격리 플래그가 다르다"),
    ("컨테이너가 네트워크를 끄지 않는다", _RC,
     [('exec docker run --rm --init --network none --label "gr-mutation=$run_id" \\\n',
       'exec docker run --rm --init --label "gr-mutation=$run_id" \\\n')],
     "컨테이너 격리 플래그가 다르다"),
    ("docker 데몬 연결 실패가 1 로 끝난다", _RC,
     [('    echo "   확인: docker info" >&2\n    exit 2\n', '    echo "   확인: docker info" >&2\n    exit 1\n')],
     "docker 실패[info]에서 2 로 끝나지 않았다"),
    ("이미지 빌드 실패가 1 로 끝난다", _RC,
     [('변이 검사를 돌리지 않았다" >&2\n        exit 2\n', '변이 검사를 돌리지 않았다" >&2\n        exit 1\n')],
     "docker 실패[image build]에서 2 로 끝나지 않았다"),
    ("모르는 인자를 건너뛴다", _MC,
     [('        else:\n            return None, None, "모르는 인자',
       '        else:\n            i += 1\n            continue\n            return None, None, "모르는 인자')],
     "모르는 인자를 거부하지 않았다"),
    ("남은 준비 나열이 최근 것부터가 아니다", _G,
     [("    aged.sort(reverse=True)\n", "    aged.sort()\n")],
     "남은 준비 나열이 최근 것부터 5개"),
    ("남은 준비 나열에 상한이 없다", _G,
     [("    for when, n in aged[:limit]:\n", "    for when, n in aged:\n")],
     "남은 준비 나열이 최근 것부터 5개"),
    # [1.11.2 11회차 렌즈 반영] --------------------------------------------------------------------------------------------
    ("중단 갈래가 기록 전에 출력한다", _G,
     [('    if out:\n        body = {"signal": name,\n                "note": "신호로 중단됐다',
       '    _safe_print("")\n    if out:\n        body = {"signal": name,\n                "note": "신호로 중단됐다')],
     "출력이 죽은 중단 [--out]"),
    ("중단 갈래의 출력 실패가 빠져나간다", _G,
     [("    except Exception:          # noqa: BLE001 — 출력 실패가 종료 코드를 바꾸지 않는다\n        pass\n    return rc\n",
       "    except UnicodeError:\n        pass\n    return rc\n")],
     "출력이 죽은 중단 [--out 없음]"),
    ("종료 코드 표에 SIGHUP 129 가 없다", _G,
     [('    ("130 · 143 · 129", "중단 (Ctrl+C · 종료 신호 · 129 는 SIGHUP 터미널 닫힘, POSIX 만',
       '    ("130 · 143", "중단 (Ctrl+C · 종료 신호 · SIGHUP 터미널 닫힘, POSIX 만')],
     "--help 종료 코드 표"),
    ("컨테이너가 --init 없이 뜬다", _RC,
     [('exec docker run --rm --init --network none --label "gr-mutation=$run_id" \\\n',
       'exec docker run --rm --network none --label "gr-mutation=$run_id" \\\n')],
     "컨테이너 격리 플래그가 다르다"),
    ("컨테이너 안 복사 실패가 1 로 끝난다", _RC,
     [('권한은 풀지 않는다)" >&2\n               exit 2\n', '권한은 풀지 않는다)" >&2\n               exit 1\n')],
     "컨테이너 안 복사 실패(읽지 못하는 파일)에서 2 로 끝나지 않았다"),
    ("컨테이너 안 복사가 tar 실패를 삼킨다", _RC,
     [("if ! tar -C /src --exclude=./.git --exclude=./.claude -cf /tmp/src.tar .; then",
       "if ! tar -C /src --exclude=./.git --exclude=./.claude -cf /tmp/src.tar . | cat; then")],
     "컨테이너 안 복사 실패(읽지 못하는 파일)에서 2 로 끝나지 않았다"),
    ("컨테이너 안 풀기 실패가 1 로 끝난다", _RC,
     [('저장소 사본을 풀지 못했다 — 변이 검사를 돌리지 않았다" >&2\n               exit 2\n',
       '저장소 사본을 풀지 못했다 — 변이 검사를 돌리지 않았다" >&2\n               exit 1\n')],
     "컨테이너 안 풀기 실패(사본 폴더를 만들지 못함)에서 2 로 끝나지 않았다"),
    ("사본을 쓴 뒤 응답 표시를 끄기 전에 정리한다", _G,
     [("        copied = bool(args.out) and _copy_to_result_dir(payload, sweep=False)\n",
       "        copied = bool(args.out) and _copy_to_result_dir(payload)\n")],
     "판정 뒤 정리 도중 SIGTERM [--out]"),
    # [1.11.2 12회차 렌즈 반영] --------------------------------------------------------------------------------------------
    ("_run_suite 가 훅 폴더의 sitecustomize.py 를 보지 않는다", _MC,
     [('    if hook is not None and not os.path.isfile(os.path.join(hook[0], "sitecustomize.py")):\n',
       "    if hook is not None and not os.path.isdir(hook[0]):\n")],
     "훅이 실리지 않는 폴더(sitecustomize.py 없음)로 스위트를 띄웠다"),
    ("SKILL.md 의 남은 준비 안내 인용이 낡았다", _S,
     [("`⚠ 준비 폴더에 다른 내용으로 준비한 diff N개가 남아 있다`", "`⚠ 준비 폴더에 다른 diff N개가 남아 있다`")],
     "SKILL.md 가 인용한 화면 줄이 문서나 스크립트 출력에 없다"),
    ("README 종료 코드 표가 사본 줄 인용을 잃었다", _RM,
     [("[1.11.2] `--out` 에만 못 쓰고 결과 폴더에 판정 사본을 남겼으면(화면의 `결과 폴더에는 사본을 남겼다` 줄)",
       "[1.11.2] `--out` 에만 못 쓰고 결과 폴더에 판정 사본을 남겼으면")],
     "종료 코드 표가 화면 줄 인용을 잃었다"),
    ("--help 종료 코드 표가 사본 줄 인용을 잃었다", _G,
     [("--discard-lens 실패. --out 에만 못 쓰고 결과 폴더에 판정 사본을 남겼으면('결과 폴더에는 사본을 남겼다' 줄) ",
       "--discard-lens 실패. --out 에만 못 쓰고 결과 폴더에 판정 사본을 남겼으면 ")],
     "종료 코드 표가 화면 줄 인용을 잃었다"),
    ("화면 문구가 바뀌었는데 종료 코드 표가 옛 글귀를 인용한다", _G,
     [('_safe_print("   결과 폴더에는 사본을 남겼다 — 게이트', '_safe_print("   결과 폴더에 사본을 남겼다 — 게이트')],
     "종료 코드 표가 인용한 화면 줄이 스크립트 출력에 없다"),
    ("README 종료 코드 표가 129 는 POSIX 만이라고 적지 않는다", _RM,
     [("129 는 SIGHUP: 터미널이 닫힘. 129 는 POSIX 에서만 나온다 — Windows 에서 콘솔을 닫으면 표에 없는 코드로 끝난다) — 리뷰가",
       "129 는 SIGHUP: 터미널이 닫힘) — 리뷰가")],
     "129 행이 POSIX 에서만 나온다고 적지 않는다"),
    ("출력이 죽으면 표준 출력을 돌리지 않는다", _G,
     [("                os.dup2(fd, stream.fileno())\n", "                pass\n")],
     "출력이 죽은 채 끝난 실행의 종료 코드가 바뀌었다"),
    ("진입점이 출력 정리를 거치지 않는다", _G,
     [('if __name__ == "__main__":\n    raise SystemExit(_run())\n',
       'if __name__ == "__main__":\n    raise SystemExit(main())\n')],
     "출력이 죽은 채 끝난 실행의 종료 코드가 바뀌었다 [--version]"),
    ("이미지 빌드가 tests/ 를 빌드 컨텍스트로 보낸다", _RC,
     [('--build-arg BASE="$base" - < "$here/mutation.Dockerfile" >/dev/null',
       '--build-arg BASE="$base" -f "$here/mutation.Dockerfile" "$here" >/dev/null')],
     "이미지 빌드가 빌드 컨텍스트를 보낸다"),
    ("컨테이너 라벨이 정리 명령의 라벨과 다르다", _RC,
     [('exec docker run --rm --init --network none --label "gr-mutation=$run_id" \\\n',
       'exec docker run --rm --init --network none --label "gr-mutation-old=$run_id" \\\n')],
     "컨테이너 라벨이 실행별 gr-mutation=<값> 이 아니다"),
    # [13회차 사용자 결정 26.12.01] 12회차의 CI concurrency 변이 둘(「ref 로만 갈린다」 · 「포크 PR 을 브랜치 이름으로 묶는다」)은 그
    #   식을 뺐으므로 아래 13회차 블록의 둘(push 트리거 · head_ref 그룹)로 바꿨다.
    # [1.11.2 13회차 렌즈 반영] --------------------------------------------------------------------------------------------
    ("CI push 가 모든 브랜치에서 돈다", _CI,
     [('  push:\n    branches: [main]\n    tags: ["v*"]\n', "  push:\n")],
     "CI push 트리거가 main · 태그로 좁혀지지 않았다"),
    ("CI concurrency 가 포크 PR 을 브랜치 이름으로 묶는다", _CI,
     [("  group: tests-${{ github.workflow }}-${{ github.ref }}\n",
       "  group: tests-${{ github.workflow }}-${{ github.head_ref || github.ref }}\n")],
     "CI concurrency 그룹이 어긋난다"),
    ("출력 정리가 닫힌 파이프만 처리한다", _G,
     [("        except Exception:          # noqa: BLE001 — BrokenPipeError · EIO · ENOSPC · 닫힌 파일\n",
       "        except BrokenPipeError:\n")],
     "출력이 죽은 채 끝난 실행의 종료 코드가 바뀌었다 [--version · /dev/full]"),
    ("출력 정리가 표준 오류를 돌리지 않는다", _G,
     [('    for name in ("stdout", "stderr"):\n        stream = getattr(sys, name, None)\n',
       '    for name in ("stdout",):\n        stream = getattr(sys, name, None)\n')],
     "출력이 죽은 채 끝난 실행의 종료 코드가 바뀌었다 [내부 오류(표준 출력 · 오류 모두 닫힘)]"),
    ("결과를 남긴 뒤의 안내가 출력 실패를 빠져나가게 둔다", _G,
     [("    except Exception:          # noqa: BLE001 — 출력 실패가 종료 코드를 바꾸지 않는다\n        pass\n\n\ndef _record_failure",
       "    except UnicodeError:\n        pass\n\n\ndef _record_failure")],
     "출력이 죽은 중단 [결과를 남긴 뒤]"),
    ("응답 표시를 분류 뒤로 미룬다", _G,
     [('    _hold_response(ctx, run, model)\n    cause, kind, detail = _classify_run(run, structured=True)\n',
       '    cause, kind, detail = _classify_run(run, structured=True)\n    _hold_response(ctx, run, model)\n')],
     "응답 뒤 중단 [분류 도중 SIGTERM]"),
    ("분류가 ok 가 아니어도 응답 표시를 끄지 않는다", _G,
     [('    cause, kind, detail = _classify_run(run, structured=True)\n    if cause != "ok":\n        ctx["response"] = None\n',
       "    cause, kind, detail = _classify_run(run, structured=True)\n")],
     "응답 표시 [분류가 ok 가 아닌 뒤의 Ctrl+C]"),
    ("--only 를 여러 번 주면 마지막만 남는다", _MC,
     [("            names.append(argv[i + 1])\n", "            names = [argv[i + 1]]\n")],
     "--only 를 여러 번 준 변이가 모두 돌지 않았다"),
    ("이미지 빌드가 Python 판을 넘기지 않는다", _RC,
     [('-t "$image" --build-arg BASE="$base" - <', '-t "$image" - <')],
     "이미지 빌드가 Python 판을 넘기지 않는다"),
    ("이미지 태그에 Dockerfile 체크섬이 없다", _RC,
     [('image="gr-mutation:$py-$sum-$dig"\n', 'image="gr-mutation:$py-$dig"\n')],
     "이미지 태그에 Dockerfile 체크섬 · 베이스 다이제스트가 없다"),
    ("docker 가 없을 때 1 로 끝난다", _RC,
     [('컨테이너 안에서만 돈다" >&2; exit 2; }', '컨테이너 안에서만 돈다" >&2; exit 1; }')],
     "docker 가 없을 때 2 로 끝나지 않았다"),
    # [1.11.2 14회차 렌즈 반영] --------------------------------------------------------------------------------------------
    # 대체 주 모델 경로(8칸 들여쓰기)의 응답 표시 · 해제 — 13회차 변이는 4칸 들여쓰기인 기본 모델 자리만 겨눴다.
    ("대체 주 모델의 응답에 표시를 켜지 않는다", _G,
     [("        _hold_response(ctx, run, model)\n        cause, kind, detail = _classify_run(run, structured=True)\n",
       "        cause, kind, detail = _classify_run(run, structured=True)\n")],
     "응답 뒤 중단 [대체 주 모델 · 분류 도중 SIGTERM]"),
    ("대체 주 모델의 분류가 ok 가 아니어도 응답 표시를 끄지 않는다", _G,
     [('        cause, kind, detail = _classify_run(run, structured=True)\n        if cause != "ok":\n'
       '            ctx["response"] = None\n',
       "        cause, kind, detail = _classify_run(run, structured=True)\n")],
     "응답 표시 [대체 주 모델 · 분류가 ok 가 아닌 뒤의 Ctrl+C]"),
    # 텍스트 재시도의 원문도 분류 전에 알리고, ok 가 아니면 거둔다.
    ("텍스트 재시도가 분류 뒤에 원문을 알린다", _G,
     [("    if held:\n        on_response(run.stdout, run)\n"
       "    # [1.4.0] 두 판정은 이제 `_classify_run` 한 곳에 있다(구조화 호출과 같은 규칙).\n"
       "    cause, kind, detail = _classify_run(run, structured=False)\n",
       "    # [1.4.0] 두 판정은 이제 `_classify_run` 한 곳에 있다(구조화 호출과 같은 규칙).\n"
       "    cause, kind, detail = _classify_run(run, structured=False)\n"
       "    if held:\n        on_response(run.stdout, run)\n")],
     "응답 뒤 중단 [텍스트 재시도 · 분류 도중 SIGTERM]"),
    ("텍스트 재시도가 ok 가 아닌 원문의 알림을 거두지 않는다", _G,
     [("    if held and not text:\n        on_response(None)\n", "")],
     "응답 표시 [텍스트 재시도 · 분류가 ok 가 아닌 뒤의 Ctrl+C]"),
    # 변이 검사 이미지의 베이스를 판마다 다이제스트로 고정한다(보안 렌즈 질문 · 사용자 결정 26.12.02).
    ("이미지 태그에 베이스 다이제스트가 없다", _RC,
     [('image="gr-mutation:$py-$sum-$dig"\n', 'image="gr-mutation:$py-$sum"\n')],
     "이미지 태그에 Dockerfile 체크섬 · 베이스 다이제스트가 없다"),
    ("다이제스트를 모르는 판에 고정하지 않은 베이스를 쓴다", _RC,
     [('    *) echo "⛔ Python $py 의 베이스 이미지 다이제스트를 모른다 — tests/run_mutation_container.sh 의 표에 줄을 더한다" >&2;'
       ' exit 2 ;;\n',
       '    *) base="python:$py-slim" ;;\n')],
     "다이제스트를 모르는 판(GR_MUTATION_PY=3.99)에서 2 로 끝나지 않았다"),
    ("베이스 표의 3.9 줄이 3.12 베이스를 가리킨다", _RC,
     [('    3.9) base="python:3.9-slim@', '    3.9) base="python:3.12-slim@')],
     "베이스 이미지 다이제스트 표가 판과 맞지 않는다"),
    ("Dockerfile 이 고정한 베이스를 쓰지 않는다", _DF,
     [("ARG BASE\nFROM ${BASE}\n", "ARG BASE\nFROM python:3.12-slim\n")],
     "베이스 이미지 다이제스트 표가 판과 맞지 않는다"),
    # [1.11.2 15회차 렌즈 반영] --------------------------------------------------------------------------------------------
    # 배선 렌즈 low: 분류 도중 중단의 response_lost 에도 응답한 호출이 `_meta.calls` 에 남는다(보류 호출).
    ("응답 뒤 중단 기록에 보류 호출을 보충하지 않는다", _G,
     [("        if lost is not None and held is not None and len(calls) <= held[3]:\n", "        if False:\n")],
     "응답 뒤 중단 [분류 도중 SIGTERM]"),
    ("보류 호출을 이미 기록된 뒤에도 다시 넣는다", _G,
     [("        if lost is not None and held is not None and len(calls) <= held[3]:\n",
       "        if lost is not None and held is not None:\n")],
     "응답 뒤 중단 [SIGINT]"),
    ("구조화 응답의 보류 호출을 남기지 않는다", _G,
     [('    ctx["held_call"] = ("structured", model, run, len(ctx["calls"])) if held else None\n',
       '    ctx["held_call"] = None\n')],
     "응답 뒤 중단 [분류 도중 SIGTERM]"),
    ("텍스트 원문의 보류 호출을 남기지 않는다", _G,
     [("    if held:\n        on_response(run.stdout, run)\n", "    if held:\n        on_response(run.stdout)\n")],
     "응답 뒤 중단 [텍스트 재시도 · 분류 도중 SIGTERM]"),
    # 테스트 렌즈 low 둘: "알리지 않아야 할 때" 조건.
    ("--out 없이도 사본 실패를 알린다", _G,
     [("        if args.out and not copied:\n            _safe_print(_COPY_FAILED_NOTE)\n",
       "        if not copied:\n            _safe_print(_COPY_FAILED_NOTE)\n")],
     "비수행 결과 뒤 정리 도중 SIGTERM"),
    ("--out 없이도 사본 실패를 표시한다", _G,
     [("                           copy_failed=\"unseen\" if unseen else (bool(args.out) and not copied), mode=mode)\n",
       "                           copy_failed=\"unseen\" if unseen else (not copied), mode=mode)\n")],   # [25회차] 원문 갱신
     "비수행 결과 뒤"),
    ("--out 과 사본이 모두 실패해도 사본이 있다고 말한다", _G,
     [("        if out_failed and recorded:\n", "        if out_failed:\n")],
     "응답 뒤 내부 오류 [--out · 사본 모두 실패]"),
    # 일반 렌즈 low: 종료 코드 표 1 행도 비수행 결과의 줄을 인용한다 · 적대적 렌즈 low(문서화 결정): 130 행이 남은 틈을 적는다.
    ("--help 1 행이 비수행 결과의 줄을 인용하지 않는다", _G,
     [("\n          \"남긴 결과가 유효하다('결과를 이미 남겼다' 줄). '리뷰가 수행되지 않은 결과(mode)를 이미 남겼다' 줄이면 \"\n"
       "          \"리뷰가 안 된 것이다\"),\n",
       "\n          \"남긴 결과가 유효하다('결과를 이미 남겼다' 줄)\"),\n")],
     "종료 코드 표가 화면 줄 인용을 잃었다"),
    ("SKILL.md 1 행이 비수행 결과의 줄을 인용하지 않는다", _S,
     [("줄이 가리키는 결과가 유효하다. `리뷰가 수행되지 않은 결과(timeout)를 이미 남겼다` 처럼 mode 가 붙은 줄이면 리뷰가 안 된 것이다 |",
       "줄이 가리키는 결과가 유효하다 |")],
     "종료 코드 표가 화면 줄 인용을 잃었다"),
    ("--help 130 행이 응답을 넘겨받기 전의 틈을 적지 않는다", _G,
     [("response_lost 로 남는다(agy 가 끝난 뒤 응답을 넘겨받기 \"\n"
       "                  \"전의 아주 짧은 틈에 든 중단만 interrupted 로 남는다: 남은 위험). \"",
       "response_lost 로 남는다. \"")],
     "130 행 '넘겨받기 전'"),
    # 상태 렌즈 low: 라벨 값은 실행마다 다르고, 정리 안내는 이 실행의 값을 가리킨다.
    ("라벨에 실행별 값이 없다", _RC,
     [('exec docker run --rm --init --network none --label "gr-mutation=$run_id" \\\n',
       "exec docker run --rm --init --network none --label gr-mutation \\\n")],
     "컨테이너 라벨이 실행별 gr-mutation=<값> 이 아니다"),
    ("라벨 값이 실행마다 같다", _RC,
     [("run_id=$(date +%Y%m%d%H%M%S)-$$\n", "run_id=run\n")],
     "컨테이너 라벨이 실행별 gr-mutation=<값> 이 아니다"),
    ("정리 안내가 값 없는 라벨로 멈춘다", _RC,
     [("docker stop \\$(docker ps -q --filter label=gr-mutation=$run_id)\" >&2",
       "docker stop \\$(docker ps -q --filter label=gr-mutation)\" >&2")],
     "정리 안내가 이 실행의 라벨을 가리키지 않는다"),
    # 보안 렌즈 질문(사용자 결정 26.12.02): 스위트 작업도 checkout 토큰을 남기지 않는다.
    ("CI 스위트 작업이 checkout 토큰을 남긴다", _CI,
     [("          persist-credentials: false\n      - uses: actions/setup-python@v5\n",
       "          persist-credentials: true\n      - uses: actions/setup-python@v5\n")],
     "CI 스위트 작업의 checkout 이 persist-credentials: false 가 아니다"),
    # [1.11.2 16회차 렌즈 반영] --------------------------------------------------------------------------------------------
    # 테스트 렌즈 low: 보충된 호출은 응답한 호출 그 자체다(usage 가 실린다).
    ("응답 뒤 중단 기록이 응답한 호출 대신 빈 호출을 보충한다", _G,
     [('            calls.append(_call_record(held[0], held[1], held[2], "unclassified", "",\n',
       '            calls.append(_call_record(held[0], held[1], _AgyRun(held[2].rc), "unclassified", "",\n')],
     "응답 뒤 중단 [분류 도중 SIGTERM]"),
    ("구조화 응답의 보류 호출에 출력 없는 사본을 남긴다", _G,
     [('    ctx["held_call"] = ("structured", model, run, len(ctx["calls"])) if held else None\n',
       '    ctx["held_call"] = ("structured", model, _AgyRun(run.rc), len(ctx["calls"])) if held else None\n')],
     "응답 뒤 중단 [분류 도중 SIGTERM]"),
    # 상태 렌즈 질문(사용자 결정 26.12.02): 응답 뒤 내부 오류 · 중단의 기록은 신호를 무시하는 구간 안이라 보존 기한 정리를 하지 않는다.
    ("응답 뒤 내부 오류의 기록이 결과 폴더를 정리한다", _G,
     [('        written = _write_out(ctx["out"], payload, quiet=True, sweep=False)\n',
       '        written = _write_out(ctx["out"], payload, quiet=True)\n')],
     "응답 뒤 내부 오류 [결과 폴더에 직접 · 보존 기한 정리]"),
    ("응답 뒤 내부 오류의 사본이 결과 폴더를 정리한다", _G,
     [("            copied = _copy_to_result_dir(payload, sweep=False)\n",
       "            copied = _copy_to_result_dir(payload)\n")],
     "응답 뒤 내부 오류 [--out · 사본 · 보존 기한 정리]"),
    # [1.11.2 17회차 렌즈 반영] --------------------------------------------------------------------------------------------
    # 테스트 렌즈 질문(사용자 결정 26.12.02): 스위트가 변이 원문을 먼저 센다(`_stale_originals`). 세는 함수와 변이 실행의 표지를
    #   겨눈다 — 변이 실행 안의 대조는 표지가 가리키는 원본을 읽는다(적용한 변이의 원문이 사본에서 사라진다, 19회차).
    ("원문 세기가 여러 번 나오는 원문을 통과시킨다", _MC,
     [("        if not counts or any(c != 1 for c in counts):\n",
       "        if not counts or any(c == 0 for c in counts):\n")],
     "원문 세기(_stale_originals)가 어긋난 변이를 가려내지 못했다"),
    ("원문 세기가 원문 없는 변이를 통과시킨다", _MC,
     [("        if not counts or any(c != 1 for c in counts):\n", "        if any(c != 1 for c in counts):\n")],
     "원문 세기(_stale_originals)가 어긋난 변이를 가려내지 못했다"),
    ("변이 실행의 스위트 환경에 표지가 없다", _MC,
     [('    env[_MUTATION_RUN_ENV]\x20= _REPO', "    pass")],   # \x20 — 대상이 이 파일이라 원문이 이 줄에서 다시 맞지 않게
     "변이 실행의 스위트 환경에 표지(GR_MUTATION_RUN — 원본 저장소)가 없다"),
    # 적대적 렌즈 질문(사용자 결정 26.12.02): 컨테이너 인자 시험은 바꾸지 않은 절대 경로가 남은 안쪽 스크립트를 호스트에서 돌리지
    #   않는다 — 아무것도 하지 않는 명령(`:`)에 다른 절대 경로를 붙여 더한다(가드가 없어도 지워지는 것은 없다).
    ("컨테이너 인자 시험이 바꾸지 않은 절대 경로를 호스트에서 돌린다", _RC,
     [("           rm -f /tmp/src.tar\n", "           rm -f /tmp/src.tar\n           : /home/tester/.cache\n")],
     "컨테이너 안 스크립트에 바꾸지 않은 절대 경로가 있다"),
    # [1.11.2 18회차 렌즈 반영] --------------------------------------------------------------------------------------------
    # 배선 렌즈 low: --out 없는 실행의 보존 기한 정리(finish 의 직접 호출)를 겨눈다 — 옛 변이는 죽은 기본값 갈래만 겨눴다.
    ("--out 없는 실행에서 보존 기한 정리를 부르지 않는다", _G,
     [("            _sweep_old_results()             # [1.10.2] 결과 폴더 보존 기한 — 응답 표시를 끈 뒤(1.11.2)\n",
       "            if args.out:\n                _sweep_old_results()\n")],
     "보존 기한 정리 표지 [대조: 정상 판정]"),
    # 테스트 렌즈 low: 변이 실행 안의 원문 대조가 사본을 읽는다 — 그 변이의 원문이 사본에서 사라져 대조가 빨개진다. [19회차] 처음엔
    #   건너뛰기를 지우는 변이였다(건너뛰기는 19회차에 없앴다 — 원본을 읽는다).
    ("원문 대조가 변이 실행 안에서 사본을 읽는다", _TT,
     [("    root = os.environ.get(mc._MUTATION_RUN_ENV) or mc._REPO\n", "    root = mc._REPO\n")],
     "변이 원문이 대상 파일에 정확히 한 번 나오지 않는다"),
    # 테스트 렌즈 low: 기대 문구 없는 변이를 목록에 두지 않는다 — 한 변이의 기대 문구를 None 으로 바꾼다(\u2192 · \' 는 이 줄에서
    #   원문이 다시 맞지 않게 하는 이스케이프다).
    ("기대 문구 없는 변이를 목록에 둔다", _MC,
     [('     "_parse_hms(\'\') \u2192"),', '     None),')],
     "기대 문구가 없는 변이가 있다"),
    # 보안 · 테스트 렌즈 질문(사용자 결정 26.12.02): 컨테이너 인자 시험은 안쪽 스크립트를 최소 환경 · 빈 작업 폴더에서 돌린다.
    #   [19회차] 네 실행 모두 한 도우미(`run_inner`)로 돈다 — 도우미를 바꾸면 네 실행이 함께 바뀐다.
    ("컨테이너 인자 시험이 안쪽 스크립트에 호스트 환경을 넘긴다", _TT,
     [("\"sh\"] + args, env=inner_env, cwd=work, capture_output=True,", "\"sh\"] + args, env=env, cwd=work, capture_output=True,")],
     "컨테이너 안 스크립트를 호스트 환경 변수를 물려받은 채 돌렸다"),
    ("컨테이너 인자 시험이 안쪽 스크립트를 저장소 루트에서 돌린다", _TT,
     [("\"sh\"] + args, env=inner_env, cwd=work, capture_output=True,", "\"sh\"] + args, env=inner_env, capture_output=True,")],
     "컨테이너 안 스크립트를 빈 작업 폴더(WORKDIR 자리)가 아닌 곳에서 돌렸다"),
    # 배선 렌즈 질문(사용자 결정 26.12.02): 절대 경로 가드는 붙여 쓴 꼴(`${X:-/abs}`)도 본다 — 아무것도 하지 않는 명령에 붙인다.
    ("컨테이너 인자 시험이 붙여 쓴 절대 경로를 호스트에서 돌린다", _RC,
     [("           rm -f /tmp/src.tar\n", "           rm -f /tmp/src.tar\n           : \"${GR_UNSET:-/home/tester/.cache}\"\n")],
     "컨테이너 안 스크립트에 바꾸지 않은 절대 경로가 있다"),
    # [1.11.2 19회차 렌즈 반영] --------------------------------------------------------------------------------------------
    # 테스트 렌즈 low(사용자 결정 26.12.04): 절대 경로 가드의 대안 셋을 표 시험(`_check_absolute_path_guard`)으로 지킨다 — 지금 안쪽
    #   스크립트에는 그런 꼴이 없어 실제 스크립트로는 잡히지 않는다.
    ("절대 경로 가드가 백틱 뒤의 경로를 놓친다", _TT,
     [(";&:`-])|", ";&:-])|")],
     "절대 경로 가드(_absolute_paths_left)가 붙여 쓴 꼴을 놓치거나"),
    ("절대 경로 가드가 한 글자 옵션에 붙은 경로를 놓친다", _TT,
     [(r'''|(?<=[\s"'=]-[A-Za-z])|''', "|")],
     "절대 경로 가드(_absolute_paths_left)가 붙여 쓴 꼴을 놓치거나"),
    ("절대 경로 가드가 두 글자 옵션에 붙은 경로를 놓친다", _TT,
     [(r'''|(?<=[\s"'=]-[A-Za-z]{2}))''', ")")],
     "절대 경로 가드(_absolute_paths_left)가 붙여 쓴 꼴을 놓치거나"),
    # 호환성 렌즈 low(사용자 결정 26.12.04): 컨테이너 사용자가 /src 에 들어가지 못하면 권한 원인을 알린다.
    ("컨테이너 안 /src 권한 문제를 붙지 않음으로 안내한다", _RC,
     [("               if [ -d /src ] && {", "               if false && {")],
     "컨테이너 안 /src 에 들어가지 못할 때 권한 원인으로 2 로 끝나지 않았다"),
    # [1.11.2 20회차 렌즈 반영] --------------------------------------------------------------------------------------------
    # 호환성 렌즈 low(사용자 결정 26.12.04): 빌드 뒤 이미지가 로컬에 있는지 다시 본다(buildx docker-container 빌더는 적재하지 않는다).
    ("빌드 뒤 이미지가 로컬에 있는지 보지 않는다", _RC,
     [('    docker image inspect "$image" >/dev/null 2>&1 || {\n', "    true || {\n")],
     "빌드 뒤 이미지가 로컬에 없을 때(buildx 빌더) 2 로 끝나지 않았다"),
    # 적대적 렌즈 low(사용자 결정 26.12.04): --out 없이 받은 판정을 결과 폴더에 못 쓰면 2 다 — 판정이 없는 결과는 원래 코드 그대로다.
    ("--out 없이 받은 판정을 결과 폴더에 못 써도 원래 코드로 끝난다", _G,
     [("        if (written is None or unseen) and (args.out or mode in _JUDGED_RESULT_MODES):\n",
       "        if (written is None or unseen) and (args.out or mode in _LENS_RECORD_MODES):\n")],
     "결과 폴더 쓰기 실패 [--out 없음 · resdir_fail_approve]"),
    ("결과 폴더 쓰기 실패를 판정 없는 결과까지 2 로 바꾼다", _G,
     [("        if (written is None or unseen) and (args.out or mode in _JUDGED_RESULT_MODES):\n", "        if written is None or unseen:\n")],
     "결과 폴더 쓰기 실패 [--out 없음 · resdir_fail_timeout]"),
    ("결과 폴더에 판정을 남기지 못했다는 안내를 찍지 않는다", _G,
     [("            if not args.out and mode in _GEMINI_RESPONSE_MODES:\n", "            if False:\n")],
     "결과 폴더 쓰기 실패 [--out 없음 · resdir_fail_approve]"),
    # [1.11.2 21회차 렌즈 반영] --------------------------------------------------------------------------------------------
    # 일반 · 배선 · 적대적 렌즈 low(사용자 결정 26.12.04): 믿을 수 없는 결과 폴더 때문에 임시 폴더에 남은 판정도 게이트가 보지 못한다.
    ("믿을 수 없는 결과 폴더의 --out 없는 판정이 원래 코드로 끝난다", _G,
     [("        unseen = written is not None and not args.out and not _in_gate_dir(written)\n", "        unseen = False\n")],
     "믿을 수 없는 결과 폴더(임시 폴더 대체)의 --out 없는 판정이 2 로 끝나지 않았다"),
    ("게이트 결과 폴더 판단이 신뢰 상태를 보지 않는다", _G,
     [('        return (base is not None and trust == "ok"\n', "        return (base is not None\n")],
     "게이트 결과 폴더 판단(_in_gate_dir)이 어긋났다"),   # Windows 공유 폴더(shared) 갈래 — 단위 시험이 본다
    # 테스트 렌즈 low: 판정 안내 줄을 찍지 않아야 할 때(--out 실행 · 렌즈 기록).
    ("판정 안내 줄이 --out 실행에서도 찍힌다", _G,
     [("            if not args.out and mode in _GEMINI_RESPONSE_MODES:\n", "            if mode in _GEMINI_RESPONSE_MODES:\n")],
     "--out 쓰기 실패 [승인 사본]"),
    ("판정 안내 줄이 렌즈 기록에서도 찍힌다", _G,
     [("            if not args.out and mode in _GEMINI_RESPONSE_MODES:\n", "            if not args.out:\n")],
     "결과 폴더에 못 쓴 렌즈 리뷰 기록"),
    # 일반 렌즈 low: 판정이 없는 응답을 판정이라 부르지 않는다.
    ("판정이 없는 응답도 판정이라 부른다", _G,
     [('                what = ("이 판정" if mode == "reviewed" else\n', '                what = ("이 판정" if True else\n')],
     "결과 폴더 쓰기 실패 [--out 없음 · resdir_fail_parse]"),
    # 상태 렌즈 low: 응답을 남기지 못하면 앞선 렌즈 기록으로 게이트가 열 수 있다고 알린다.
    ("결과 폴더 쓰기 실패가 앞선 렌즈 기록 경고를 뺀다", _G,
     # [27회차] 안내 줄은 상수(`_PRIOR_LENS_NOTE`)가 됐다 — `_say_gate_without_copy` 도 같은 줄을 찍는다.
     [("                if distrust is None:\n                    _safe_print(_PRIOR_LENS_NOTE)\n",
       "                if False:\n                    _safe_print(_PRIOR_LENS_NOTE)\n")],
     "결과 폴더 쓰기 실패 [--out 없음 · resdir_fail_approve]"),
    # [1.11.2 22회차 렌즈 반영] --------------------------------------------------------------------------------------------
    # 적대적 렌즈 low(사용자 결정 26.12.04): 응답 뒤 내부 오류 · 중단의 --out 없는 기록도 게이트가 읽는 결과 폴더에 남았는지 본다.
    ("응답 뒤 내부 오류의 임시 폴더 기록을 남겼다고 친다", _G,
     [('        recorded = copied if ctx["out"] else (written is not None and _in_gate_dir(written))\n',
       '        recorded = copied if ctx["out"] else written is not None\n')],   # [24회차] 원문 갱신
     "믿을 수 없는 결과 폴더의 응답 뒤 내부 오류가"),
    # 일반 · 상태 · 적대적 렌즈 질문: 임시 폴더에 남긴 결과의 결과 표시가 사본 실패 표지를 담는다.
    ("임시 폴더에 남긴 결과 표시가 사본 실패 표지를 빠뜨린다", _G,
     [('copy_failed="unseen" if unseen else (bool(args.out) and not copied), mode=mode)',
       "copy_failed=bool(args.out) and not copied, mode=mode)")],   # [25회차] 원문 갱신
     "믿을 수 없는 결과 폴더의 결과 표시 뒤 중단이"),
    # 테스트 렌즈 low: 분류 전 응답 표시는 rc 0 일 때만 켠다(구조화 호출 · 텍스트 재시도).
    ("분류 전 응답 표시가 rc 0 이 아닌 출력도 응답으로 본다", _G,
     [('    held = run.rc == 0 and bool((run.stdout or "").strip())\n', '    held = bool((run.stdout or "").strip())\n')],
     "응답 표시 [구조화 호출 rc 1"),
    ("텍스트 재시도의 응답 알림이 rc 0 이 아닌 출력도 알린다", _G,
     [('    held = bool(on_response is not None and run.rc == 0 and (run.stdout or "").strip())\n',
       '    held = bool(on_response is not None and (run.stdout or "").strip())\n')],
     "응답 표시 [텍스트 재시도 rc 1"),
    # [1.11.2 23회차 렌즈 반영] --------------------------------------------------------------------------------------------
    # 적대적 렌즈 low(사용자 결정 26.12.05): 중단 · 예외 갈래에 들어간 직후 처리된 신호도 기록한다(바깥 try).
    ("갈래 첫 명령에서 처리된 신호가 기록 없이 빠져나간다", _G,
     [("    except (_Interrupted, KeyboardInterrupt) as late:\n", "    except ZeroDivisionError as late:\n")],
     "갈래 첫 명령의 신호"),
    # 테스트 렌즈 low: 응답 전 내부 오류는 게이트가 쓰지 않는 결과라 쓰기만 본다.
    ("응답 전 내부 오류도 게이트 결과 폴더를 따진다", _G,
     [("        recorded = written is not None or copied\n",
       "        recorded = (written is not None and _in_gate_dir(written)) or copied\n")],   # [24회차] 원문 갱신(등가가 됐다)
     "믿을 수 없는 결과 폴더의 응답 전 내부 오류가"),
    # 보안 렌즈 질문(사용자 결정 26.12.05): 컨테이너 인자 시험의 경로 가드는 거슬러 오르는 경로와 틸드도 본다.
    ("경로 가드가 거슬러 오르는 경로를 놓친다", _TT,
     [("    return _ABS_PATH_RE.findall(text) + _UP_PATH_RE.findall(text) + _TILDE_RE.findall(text)\n",
       "    return _ABS_PATH_RE.findall(text) + _TILDE_RE.findall(text)\n")],
     "절대 경로 가드(_absolute_paths_left)가 붙여 쓴 꼴을 놓치거나"),
    ("경로 가드가 틸드를 놓친다", _TT,
     [("    return _ABS_PATH_RE.findall(text) + _UP_PATH_RE.findall(text) + _TILDE_RE.findall(text)\n",
       "    return _ABS_PATH_RE.findall(text) + _UP_PATH_RE.findall(text)\n")],
     "절대 경로 가드(_absolute_paths_left)가 붙여 쓴 꼴을 놓치거나"),
    # [1.11.2 24회차 렌즈 반영] --------------------------------------------------------------------------------------------
    # 적대적 · 상태 · 테스트 렌즈 low(사용자 결정 26.12.06): 신호 처리.
    ("Ctrl+C 가 첫 신호 표지를 켜지 않는다", _G,
     [("        if signal.getsignal(signal.SIGINT) is signal.default_int_handler:\n", "        if False:\n")],
     "Ctrl+C 가 첫 신호 표지(fired)를 켜지 않는다"),
    ("신호 처리기를 설치한 순서대로 되돌린다", _G,
     [("        for sig, old in reversed(saved):\n", "        for sig, old in saved:\n")],
     "신호 처리기를 설치한 역순으로 되돌리지 않았다"),
    ("suppress 가 무시를 걸기 전에 표지를 켠다", _G,
     [('        if not state.get("sigint_saved"):\n            try:\n',
       '        if not state.get("sigint_saved"):\n            state["sigint_saved"] = True\n            try:\n')],
     "suppress 가 SIGINT 무시를 걸기 전에 표지를 켜"),
    ("바깥 갈래가 기록하는 동안 SIGINT 를 무시하지 않는다", _G,
     [("    except (_Interrupted, KeyboardInterrupt) as late:\n        suppress()\n",
       "    except (_Interrupted, KeyboardInterrupt) as late:\n")],
     "갈래 첫 명령의 신호"),
    # 호환성 · 배선 · 테스트 렌즈 low: 안내 문구.
    ("Windows 공유 결과 폴더도 링크 · 소유자를 고치라고 한다", _G,
     [('    if trust == "shared":\n', "    if False:\n")],   # [25회차] 원문 갱신(도우미 `_distrusted_dir_hint` 로 옮겼다)
     "Windows 공유 결과 폴더(shared)의 --out 없는 판정 안내가"),
    ("--out 에 쓴 응답 전 내부 오류도 결과를 남기지 못했다고 한다", _G,
     [("        recorded = written is not None or copied\n",
       "        recorded = copied if ctx[\"out\"] else written is not None\n")],   # [24회차] 원문 갱신
     "internal_error 의 --out 사본을 남기지 못했는데"),
    ("SKILL.md 의 덮지 않는다 인용이 화면 줄과 어긋난다", _S,
     [("`덮지 않는다:` 줄이 가리키는", "`덮어쓰지 않는다:` 줄이 가리키는")],
     "SKILL.md 가 인용한 화면 줄이 문서나 스크립트 출력에 없다"),
    # 일반 렌즈 low: 경로 가드의 기본값 확장 꼴(`${X:-../..}`).
    ("경로 가드가 기본값 확장 뒤의 거슬러 오르는 경로를 놓친다", _TT,
     [(r'''&:`-])\.\.''', r'''&:`])\.\.''')],
     "절대 경로 가드(_absolute_paths_left)가 붙여 쓴 꼴을 놓치거나"),
    ("경로 가드가 중괄호 앞의 거슬러 오르는 경로를 놓친다", _TT,
     [(r'''<>`}])""")''', r'''<>`])""")''')],
     "절대 경로 가드(_absolute_paths_left)가 붙여 쓴 꼴을 놓치거나"),
    # 적대적 렌즈 질문(사용자 결정 26.12.06): 기록 경로 · 허락 폴더가 빈 훅은 거부한다(\x20 — 대상이 이 파일이라 원문이 이 줄에서 다시
    #   맞지 않게).
    ("빈 기록 경로 · 허락 폴더의 훅으로 스위트를 띄운다", _MC,
     [('    if hook is not None and not (hook[1]\x20and hook[2]):\n', "    if False:\n")],
     "기록 경로 · 허락 폴더가 빈 훅으로"),
    # [1.11.2 25회차 렌즈 반영] --------------------------------------------------------------------------------------------
    # 일반 · 호환성 렌즈 low(사용자 결정 26.12.07): 응답 뒤 내부 오류 · 중단의 기록 실패 안내도 결과 폴더의 신뢰 상태로 원인을 가른다.
    ("응답 뒤 내부 오류 안내가 믿을 수 없는 결과 폴더의 원인을 알리지 않는다", _G,
     [("                blocked = _distrusted_dir_hint()\n", "                blocked = None\n")],
     "믿을 수 없는 결과 폴더의 응답 뒤 내부 오류가 원인"),
    # 배선 렌즈 low: 임시 · 공유 폴더에 남긴 결과의 결과 표시 뒤 중단은 사본 실패 줄('--stats 가 보지 못한다')이 아니다.
    ("결과 표시 뒤 중단이 임시 · 공유 폴더의 결과를 사본 실패로 알린다", _G,
     [('    if copy_failed == "unseen":\n        _safe_print(_UNSEEN_NOTE)\n', "    if False:\n        _safe_print(_UNSEEN_NOTE)\n")],
     "Windows 공유 결과 폴더(shared)의 결과 표시 뒤 중단 안내가"),
    ("결과 표시가 임시 · 공유 폴더 표지를 참으로 바꾼다", _G,
     [('    ctx["copy_failed"] = "unseen" if copy_failed == "unseen" else bool(copy_failed)\n    ctx["recorded"] = where\n',
       '    ctx["copy_failed"] = bool(copy_failed)\n    ctx["recorded"] = where\n')],
     "Windows 공유 결과 폴더(shared)의 결과 표시 뒤 중단 안내가"),
    ("결과 표시 뒤 중단이 결과 폴더를 믿지 않는 원인을 알리지 않는다", _G,
     [("        hint = _distrusted_dir_hint()\n        if hint is not None:\n", "        hint = None\n        if hint is not None:\n")],
     "Windows 공유 결과 폴더(shared)의 결과 표시 뒤 중단 안내가"),
    # 테스트 렌즈 low: 첫 신호 뒤의 Ctrl+C 는 다시 끊지 않는다(int_handler 의 표지 가드).
    ("첫 신호 뒤의 Ctrl+C 가 다시 끊는다", _G,
     [('    def int_handler(signum, frame):\n        if state["fired"]:\n            return\n',
       "    def int_handler(signum, frame):\n        if False:\n            return\n")],
     "첫 신호 뒤의 Ctrl+C 가 다시 끊는다(int_handler 의 표지 가드)"),
    # 배선 렌즈 low: 응답 전 내부 오류는 --out 에 못 써도 결과 폴더 사본이 남았으면 남긴 것이다.
    ("응답 전 내부 오류가 결과 폴더 사본을 남긴 것으로 치지 않는다", _G,
     [("        recorded = written is not None or copied\n", "        recorded = written is not None\n")],
     "응답 전 내부 오류 [--out 실패 · 사본 성공]"),
    # 배선 렌즈 low: SKILL.md 의 새 인용.
    ("SKILL.md 의 임시 · 공유 폴더 결과 인용이 화면 줄과 어긋난다", _S,
     [("`게이트가 읽는 결과 폴더가 아닌 곳` 줄이 있으면", "`게이트가 보지 못하는 곳` 줄이 있으면")],
     "SKILL.md 가 인용한 화면 줄이 문서나 스크립트 출력에 없다"),
    # 보안 렌즈 질문(사용자 결정 26.12.07): 컨테이너의 권한 축소 · 프로세스 상한.
    ("컨테이너가 capability 를 버리지 않는다", _RC,
     [("    --cap-drop ALL --security-opt no-new-privileges --pids-limit 1024 \\\n",
       "    --security-opt no-new-privileges --pids-limit 1024 \\\n")],
     "컨테이너 권한 축소 · 프로세스 상한이 없다"),
    ("컨테이너가 setuid 로 권한을 얻을 수 있다", _RC,
     [("    --cap-drop ALL --security-opt no-new-privileges --pids-limit 1024 \\\n",
       "    --cap-drop ALL --pids-limit 1024 \\\n")],
     "컨테이너 권한 축소 · 프로세스 상한이 없다"),
    ("컨테이너의 프로세스 수에 상한이 없다", _RC,
     [("    --cap-drop ALL --security-opt no-new-privileges --pids-limit 1024 \\\n",
       "    --cap-drop ALL --security-opt no-new-privileges \\\n")],
     "컨테이너 권한 축소 · 프로세스 상한이 없다"),
    # 26회차 테스트 렌즈 low(사용자 결정 26.12.07): 결과 폴더를 믿을 수 있는데 응답 뒤 기록에 실패하면 게이트가 앞선 렌즈 기록으로
    #   커밋을 연다 — 그 경고와 '커밋하지 말고' 를 뺀다.
    ("응답 뒤 기록 실패 안내가 앞선 렌즈 기록 경고를 뺀다", _G,
     [("_safe_print(\"   같은 내용의 앞선 렌즈 기록이 있으면 커밋이 열린다. 커밋하지 말고 결과 폴더 · --out 경로를 확인한 뒤 \"",
       "_safe_print(\"   결과 폴더 · --out 경로를 확인한 뒤 \"")],
     "응답 뒤 내부 오류 [기록도 실패]"),
    # 26회차 테스트 렌즈 low: `finish` 가 다시 쓰기 성공 여부로 가른다(24회차 꼴) — 믿을 수 없는 폴더에서 쓰기까지 실패하면 '앞선
    #   렌즈 기록으로 연다' 를 찍는다(게이트는 그 폴더를 믿지 않아 막는다).
    ("믿을 수 없는 결과 폴더의 쓰기 실패가 앞선 렌즈 기록으로 연다고 안내한다", _G,
     [("                distrust = _distrusted_dir_hint()\n",
       "                distrust = _distrusted_dir_hint() if written is not None else None\n")],
     "믿을 수 없는 결과 폴더에서 쓰기까지 실패한 --out 없는 판정이"),
    # 26회차 보안 · 적대적 렌즈 질문(사용자 결정 26.12.07): 컨테이너 인자 시험은 안쪽 스크립트의 임시 폴더 · 홈을 시험 폴더 세 겹
    #   아래에 가둔다 — 바로 아래면 `"$(dirname "$TMPDIR")"` 한 번이 호스트의 /tmp 를 겨눈다.
    ("컨테이너 인자 시험이 안쪽 스크립트의 임시 폴더를 시험 폴더 바로 아래에 둔다", _TT,
     [("\"HOME\": home, \"TMPDIR\": tmp_dir,", "\"HOME\": home, \"TMPDIR\": sandbox,")],
     "컨테이너 안 스크립트의 TMPDIR · HOME 이"),
    ("컨테이너 인자 시험이 안쪽 스크립트의 홈을 시험 폴더 바로 아래에 둔다", _TT,
     [("\"HOME\": home, \"TMPDIR\": tmp_dir,", "\"HOME\": sandbox, \"TMPDIR\": tmp_dir,")],
     "컨테이너 안 스크립트의 TMPDIR · HOME 이"),
    # [1.11.2 27회차 렌즈 반영] --------------------------------------------------------------------------------------------
    # 적대적 렌즈 low(사용자 결정 26.12.07): `--out` 을 준 Gemini 응답의 사본이 실패하면(`--out` 에 썼든 못 썼든) 게이트 안내를 찍는다.
    ("--out 사본 실패 뒤 게이트 안내를 찍지 않는다", _G,
     [("            _safe_print(_COPY_FAILED_NOTE)\n            _say_gate_without_copy(mode)\n",
       "            _safe_print(_COPY_FAILED_NOTE)\n")],
     "--out 쓰기 · 사본 모두 실패"),
    ("--out 에 썼으면 사본 실패 뒤 게이트 안내를 찍지 않는다", _G,
     [("            _safe_print(_COPY_FAILED_NOTE)\n            _say_gate_without_copy(mode)\n",
       "            _safe_print(_COPY_FAILED_NOTE)\n            if written is None:\n                _say_gate_without_copy(mode)\n")],
     "--out 에 쓰고 사본만 실패 [copy_fail_only]"),
    ("사본 실패 뒤 게이트 안내가 응답이 아닌 결과에도 찍힌다", _G,
     [("    if mode not in _GEMINI_RESPONSE_MODES:\n        return\n    hint = _distrusted_dir_hint()\n",
       "    hint = _distrusted_dir_hint()\n")],
     "--out 에 쓰고 사본만 실패 [timeout_copy_fail]"),
    ("믿을 수 없는 결과 폴더의 --out 사본 실패가 앞선 렌즈 기록으로 연다고 안내한다", _G,
     [("    hint = _distrusted_dir_hint()\n    _safe_print(_PRIOR_LENS_NOTE if hint is None else \"   \" + hint)\n",
       "    hint = None\n    _safe_print(_PRIOR_LENS_NOTE if hint is None else \"   \" + hint)\n")],
     "믿을 수 없는 결과 폴더에서 --out 사본이 새거나 경고가 없다"),
    ("결과 표시 뒤 중단의 사본 실패 안내가 게이트 안내를 뺀다", _G,
     [("        _safe_print(_COPY_FAILED_NOTE)\n        _say_gate_without_copy(mode)\n", "        _safe_print(_COPY_FAILED_NOTE)\n")],
     "판정 뒤 사본 실패 안내 도중 SIGTERM [--out]"),
    ("결과 표시 뒤 중단이 사본 실패 안내에 mode 를 넘기지 않는다", _G,
     [("                _say_copy_failed(copy_failed, mode)\n    except Exception:",
       "                _say_copy_failed(copy_failed)\n    except Exception:")],
     "판정 뒤 사본 실패 안내 도중 SIGTERM [--out]"),
    ("결과 표시 뒤 예외가 사본 실패 안내에 mode 를 넘기지 않는다", _G,
     [("                _say_copy_failed(copy_failed, mode)\n            _safe_print(\"   위 traceback",
       "                _say_copy_failed(copy_failed)\n            _safe_print(\"   위 traceback")],
     "판정 뒤 사본 실패 안내 도중 예외 [--out]"),
    # 테스트 렌즈 low(사용자 결정 26.12.07): 컨테이너 인자 시험의 카나리 판정과 가둠 깊이를 증명한다.
    ("컨테이너 인자 시험이 카나리 판정을 남기지 않는다", _TT,
     [("            found[\"gone\"] = [c for missing in jails for c in missing()]\n", "            pass\n")],
     "컨테이너 인자 시험이 카나리 판정을 내지 못했다"),
    ("컨테이너 인자 시험의 홈 가둠이 얕다", _TT,
     [("        home, gone_home = _nested_tmp(os.path.join(sandbox, \"home\"))\n",
       "        home, gone_home = _nested_tmp(os.path.join(sandbox, \"home\"), depth=1)\n")],
     "컨테이너 인자 시험의 가둠이 얕다"),
    ("컨테이너 인자 시험의 임시 폴더 가둠이 얕다", _TT,
     [("        tmp_dir, gone_tmp = _nested_tmp(os.path.join(sandbox, \"tmp\"))\n",
       "        tmp_dir, gone_tmp = _nested_tmp(os.path.join(sandbox, \"tmp\"), depth=1)\n")],
     "컨테이너 인자 시험의 가둠이 얕다"),
    ("컨테이너 인자 시험의 작업 폴더 가둠이 얕다", _TT,
     [("        work, gone_work = _nested_tmp(os.path.join(sandbox, \"work\"))\n",
       "        work, gone_work = _nested_tmp(os.path.join(sandbox, \"work\"), depth=1)\n")],
     "컨테이너 인자 시험의 가둠이 얕다"),
    # ⚠ 파일을 지우는 변이다(사용자 승인 26.12.07 · 컨테이너에서만 돈다). 안쪽 스크립트가 가둔 임시 폴더 바로 위 층의 카나리 **하나만**
    #   지운다 — 경로 가드(글자 꼴)를 지나는 부모 계산이라, 카나리 판정(`found["gone"]`) 자체가 살아 있는지는 이것으로만 드러난다.
    #   실제 컨테이너에는 TMPDIR 이 없어 작업 폴더의 ./CANARY 를 지우려 할 뿐이다. 감사 훅 · 격리 폴더 카나리가 막을 변이가 아니라
    #   `_DESTRUCTIVE` 에는 넣지 않는다(그 목록은 컨테이너 · 감사 훅이 막지 못하는 삭제만 담는다 — 17회차 결정).
    ("컨테이너 안 스크립트가 가둔 임시 폴더 위층의 카나리를 지운다", _RC,
     [("           rm -f /tmp/src.tar\n", "           rm -f /tmp/src.tar\n           rm -f \"$(dirname \"$TMPDIR\")/CANARY\"\n")],
     "컨테이너 인자 시험: 안쪽 · 바깥 스크립트가 가둔"),
    # 상태 렌즈 low(사용자 결정 26.12.07): 앞쪽 카나리 확인 뒤에 돈 run_sig 시나리오의 가둠도 본다.
    ("뒤쪽 카나리 확인이 뒤쪽 시나리오를 보지 않는다", _TT,
     [("        seen_jails = len(sig_checks)      #", "        seen_jails = 10 ** 6      #")],
     "응답 뒤 중단 [뒤쪽 시나리오"),
    # [1.11.2 28회차 렌즈 반영 · 사용자 결정 26.12.07] ----------------------------------------------------------------------------
    # 배선 · 테스트 렌즈 low: 27회차가 SKILL.md 에 더한 인용(`_PRIOR_LENS_NOTE`)을 화면 쪽 · 문서 쪽에서 모두 고정한다.
    ("앞선 렌즈 기록 경고가 SKILL.md 인용과 어긋난다", _G,
     [('_PRIOR_LENS_NOTE = ("   같은 내용의 앞선 렌즈 기록이', '_PRIOR_LENS_NOTE = ("   앞선 렌즈 기록이')],
     "SKILL.md 가 인용한 화면 줄이 문서나 스크립트 출력에 없다"),
    ("SKILL.md 의 앞선 렌즈 기록 인용이 화면 줄과 어긋난다", _S,
     [("`같은 내용의 앞선 렌즈 기록이 있으면 게이트가 그것으로 커밋을 연다` 줄이 붙는다",
       "`앞선 렌즈 기록이 있으면 커밋이 열린다` 줄이 붙는다")],
     "SKILL.md 가 인용한 화면 줄이 문서나 스크립트 출력에 없다"),
    # 테스트 렌즈 low: 뒤쪽 run_sig 가둠 · 링크 결과 폴더 블록 가둠의 '카나리가 사라지면 빨강' 갈래. 판정 직전에 마지막 가둠의
    #   임시 폴더 바로 위 층(t0/t1)의 카나리 **하나만** 지운다 — 파일을 지우는 변이(사용자 승인 · 컨테이너에서만). 지우는 곳은 그
    #   시험의 샌드박스 안이다.
    ("뒤쪽 시나리오 가둠의 카나리가 사라져도 알리지 않는지 본다", _TT,
     [("        late_gone = [g for missing_ in sig_checks[seen_jails:] for g in missing_()]\n",
       '        os.remove(os.path.join(sandbox, "sig%d" % (len(sig_checks) - 1), "t0", "t1", "CANARY"))\n'
       "        late_gone = [g for missing_ in sig_checks[seen_jails:] for g in missing_()]\n")],
     "응답 뒤 중단 [뒤쪽 시나리오"),
    ("링크 결과 폴더 블록 가둠의 카나리가 사라져도 알리지 않는지 본다", _TT,
     [("            gone3 = [c for missing_ in jails3 for c in missing_()]\n",
       '            os.remove(os.path.join(sandbox, "sig-link-%d" % (len(jails3) - 1), "t0", "t1", "CANARY"))\n'
       "            gone3 = [c for missing_ in jails3 for c in missing_()]\n")],
     "믿을 수 없는 결과 폴더의 중단 · 예외: 정리가"),
    # [1.11.2 30회차 · 사용자 결정 26.12.08] 보안 렌즈 low: 복사 실패 안내가 일부러 0600 인 결과 · 비밀 파일의 권한을 풀라고 했다.
    ("컨테이너 안 복사 실패 안내가 권한을 풀라고 한다", _RC,
     [("저장소 밖으로 옮기거나 uid 1000 계정에서 돌린다(결과 · 비밀 파일의 권한은 풀지 않는다)",
       "저장소 밖으로 옮기거나 남이 읽을 수 있게 한다")],
     "컨테이너 안 복사 실패 안내가 읽지 못하는 파일의 권한을 풀라고 한다"),
    # 보안 렌즈 질문: 확인과 실행 사이에 이미지가 지워지면 레지스트리에서 받으려 한다.
    ("컨테이너가 로컬에 없는 이미지를 받으려 한다", _RC,
     [("    --pull never \\\n", "")],
     "컨테이너가 로컬에 없는 이미지를 레지스트리에서 받으려 한다"),
    # 테스트 렌즈 low: 사본 안내 줄 끝의 원래 종료코드(종료 코드 표 2 행이 그 숫자로 판정이 없는 응답을 가른다).
    ("사본 안내 줄이 원래 종료코드를 싣지 않는다", _G,
     [('이 결과(종료코드 %d)를 본다." % rc)', '이 결과(종료코드 %d)를 본다." % EXIT_TOOL_ERROR)')],
     "--out 쓰기 실패 [판정 사본]"),
    ("사본만 남은 중단 안내가 원래 종료코드를 싣지 않는다", _G,
     [('"결과 폴더의 사본(--out 에는 쓰지 못했다 · 종료코드 %d)" % rc,',
       '"결과 폴더의 사본(--out 에는 쓰지 못했다 · 종료코드 %d)" % EXIT_TOOL_ERROR,')],
     "판정 뒤 정리 도중 SIGTERM [--out 쓰기 실패 · 사본만]"),
    # [1.11.2 31회차 렌즈 반영] ---------------------------------------------------------------------------------------------
    # 테스트 렌즈 low: 결과를 남기지 못한 첫 줄 · 판정이 없는 응답 줄의 원래 종료코드(종료 코드 표 2 행이 그 숫자로 가른다).
    ("쓰기 실패 첫 줄이 원래 종료코드를 싣지 않는다", _G,
     [('결과를 쓰지 못했다 — 종료코드 %d 대신 2 로 끝낸다." % rc)',
       '결과를 쓰지 못했다 — 종료코드 %d 대신 2 로 끝낸다." % EXIT_TOOL_ERROR)')],
     "--out 쓰기 · 사본 모두 실패"),
    ("게이트가 못 보는 결과의 첫 줄이 원래 종료코드를 싣지 않는다", _G,
     [('"끝낸다." % rc)', '"끝낸다." % EXIT_TOOL_ERROR)')],
     "믿을 수 없는 결과 폴더(임시 폴더 대체)의 --out 없는 판정이 2 로 끝나지 않았다"),
    ("판정이 없는 응답 줄이 원래 종료코드를 싣지 않는다", _G,
     [('원래 종료코드 %d 의 뜻대로 읽는다)" % rc)', '원래 종료코드 %d 의 뜻대로 읽는다)" % EXIT_TOOL_ERROR)')],
     "결과 폴더 쓰기 실패 [--out 없음 · resdir_fail_parse]"),
    # 테스트 렌즈 low: SKILL.md 가 세 곳에서 인용한 '게이트는 … 커밋을 막는다' 줄의 공유 결과 폴더 판.
    ("공유 결과 폴더 안내가 게이트가 막는다고 말하지 않는다", _G,
     [('("게이트는 공유 임시 폴더(%LOCALAPPDATA% 가 없다)의 결과를 믿지 않아 커밋을 막는다 — LOCALAPPDATA 를 설정한 뒤 "',
       '("결과 폴더가 공유 임시 폴더다(%LOCALAPPDATA% 가 없다) — LOCALAPPDATA 를 설정한 뒤 "')],
     "Windows 공유 결과 폴더(shared)의 --out 없는 판정 안내가 원인을 가리키지 않는다"),
    # 테스트 렌즈 low: 명령행으로 돌릴 때 인자를 읽는 마지막 고리(CI 조각 · 로컬 --only 가 여기를 지난다).
    ("변이 검사가 명령행 인자를 읽지 않는다", _MC,
     [("    only, shard, err = _parse_args(sys.argv[1:] if argv is None else argv)\n",
       "    only, shard, err = _parse_args(argv or [])\n")],
     "명령행 인자를 읽지 않는다[main() 이 sys.argv 를 읽음]"),
    ("변이 검사 스크립트 진입점이 인자를 버린다", _MC,
     [('if __name__ == "__main__":\n    sys.exit(main())\n', 'if __name__ == "__main__":\n    sys.exit(main([]))\n')],
     "명령행 인자를 읽지 않는다[파일 끝 __main__ 블록]"),
    # [1.11.2 32회차 렌즈 반영] ---------------------------------------------------------------------------------------------
    # 테스트 렌즈 low: SKILL.md 의 '게이트는 … 커밋을 막는다' 인용(문서 쪽)과 믿을 수 없는 결과 폴더 안내의 머리(화면 쪽).
    ("SKILL.md 의 결과 폴더 차단 인용이 화면 줄과 어긋난다", _S,
     [("그 자리에 '게이트는 … 커밋을 막는다' 줄과 해결이 나온다.", "그 자리에 '게이트가 … 막는다' 줄과 해결이 나온다.")],
     "SKILL.md 의 '게이트는 … 커밋을 막는다' 인용"),
    ("믿을 수 없는 결과 폴더 안내가 게이트를 말하지 않는다", _G,
     [('    return "게이트는 결과 폴더를 믿을 수 없어 커밋을 막는다 — ', '    return "결과 폴더를 믿을 수 없어 커밋을 막는다 — ')],
     "믿을 수 없는 결과 폴더에서 --out 사본이 새거나 경고가 없다(원인 안내 포함)"),
    # 일반 렌즈 질문: 물려받은 무시(nohup 의 SIGHUP)를 덮지 않는다.
    ("물려받은 신호 무시를 처리기로 덮는다", _G,
     [("            if signal.getsignal(sig) is signal.SIG_IGN:\n                continue\n", "")],
     "물려받은 SIGHUP 무시를 덮었다"),
    # 적대적 렌즈 질문: 판정이 없는 응답을 남긴 뒤의 안내가 그 사실과 원래 종료코드를 싣는다.
    ("판정 없는 응답을 남긴 뒤 안내가 판정처럼 말한다", _G,
     [('    if judged and mode in _GEMINI_RESPONSE_MODES and mode != "reviewed":\n', "    if False:\n")],
     "결과를 남긴 뒤의 안내가 판정이 없는 응답"),
    ("판정 없는 응답을 남긴 뒤 안내의 원래 종료코드가 틀린다", _G,
     [('        code = None if mode == "response_lost" else _MODE_EXIT.get(mode)\n',
       '        code = None if mode == "response_lost" else EXIT_TOOL_ERROR\n')],
     "결과를 남긴 뒤의 안내가 판정이 없는 응답"),
    # [1.11.2 33회차 · 사용자 결정 26.12.09] 보안 렌즈 low: /src 에 들어가지 못할 때 저장소 폴더 · tests/ 에 o+rx 를 주라고 했다.
    ("/src 권한 안내가 저장소 폴더를 열라고 한다", _RC,
     [("uid 1000 계정에서 돌리거나, 그 계정이 읽을 수 있는 곳에 비밀 파일을 뺀 사본을 만들어 돌린다(저장소 폴더의 권한은 풀지 않는다)",
       "저장소 폴더와 tests/ 에 남이 읽고 들어갈 수 있는 권한(o+rx)을 주거나, uid 1000 계정에서 돌린다")],
     "컨테이너 안 /src 에 들어가지 못할 때 안내가 저장소 폴더의 권한을 풀라고 한다"),
    # 일반 · 테스트 · 상태 렌즈 질문: 러너가 SIGTERM 을 무시하면 진짜 SIGTERM 에 기대는 검사가 거짓으로 빨개졌다.
    ("SIGTERM 에 기대는 검사가 러너의 무시를 물려받는다", _TT,
     [("    runner_term = signal.getsignal(signal.SIGTERM)\n    signal.signal(signal.SIGTERM, signal.SIG_DFL)\n    return runner_term\n",
       "    runner_term = signal.getsignal(signal.SIGTERM)\n    return runner_term\n")],
     "SIGTERM 을 무시한 러너에서 신호 검사가 거짓으로 빨개지거나"),
    ("신호 시험 자식이 러너의 SIGTERM 무시를 물려받는다", _TT,
     [("\nsignal.signal(signal.SIGTERM, signal.SIG_DFL)\nspec = importlib.util.spec_from_file_location",
       "\nspec = importlib.util.spec_from_file_location")],
     "SIGTERM 을 무시한 러너에서 신호 검사가 거짓으로 빨개지거나"),
]


def _current_version_heading():
    """CHANGELOG.md 에서 **지금 판**(스크립트 `__version__`) 절 제목을 찾아 (원문, 변이) 쌍으로 돌려준다."""
    with io.open(os.path.join(_REPO, _G), encoding="utf-8") as fh:
        m = re.search(r'^__version__ = "([^"]+)"', fh.read(), re.M)
    ver = m.group(1) if m else "?"
    with io.open(os.path.join(_REPO, "CHANGELOG.md"), encoding="utf-8") as fh:
        heads = [ln for ln in fh.read().splitlines()
                 if ln == "## " + ver or ln.startswith("## %s " % ver)]
    # 못 찾으면 원문이 없는 쌍을 돌려준다 → "정확히 한 번 나오지 않는다" 로 드러난다(조용히 넘기지 않는다).
    head = heads[0] if len(heads) == 1 else "## %s (CHANGELOG 에서 못 찾음)" % ver
    return [(head + "\n", head.replace("## " + ver, "## 0.0.0-mutated", 1) + "\n")]


def _make_stdout_safe():
    """cp949 콘솔에서 결과를 찍다 죽지 않게 한다(`tests/test_gemini_review.py` 와 같은 보호).

    ⛔ [1.4.0 교차리뷰 HIGH — 재현] 이 스크립트는 보호 없이 `print` 로 em dash 를 찍어,
      `PYTHONIOENCODING=cp949` 에서 적용 실패를 알리는 첫 줄에서 UnicodeEncodeError 로 죽었다 —
      **무엇이 실패했는지 한 줄도 못 본다.** 1.3.2 부터 있던 결함이다.
    """
    for stream in ("stdout", "stderr"):
        try:
            getattr(sys, stream).reconfigure(errors="replace")
        except (AttributeError, OSError, ValueError):
            pass


# [1.11.2 17회차] 변이 실행 안에서 도는 스위트라는 표지(`_suite_env` 가 단다) — 값은 **원본 저장소**(이 스크립트를 띄운 저장소)다.
#   스위트의 원문 대조(`_check_mutation_originals_apply`)는 이 표지가 있으면 사본 대신 원본을 읽는다 — 적용한 변이의 원문은 사본에서
#   사라져, 사본을 읽으면 그 대조가 변이마다 빨개지고 기대 문구가 없는 변이가 실제 시험과 무관하게 늘 '기대한 이유로' 빨개졌다
#   (17회차 반영 직후 바뀐 영역 변이 실행에서 드러났다).
#   ⛔ [1.11.2 19회차 테스트 렌즈 low · 사용자 결정 26.12.04] 그다음엔 표지가 있으면 대조를 건너뛰었다. 그 조건이 늘 참이 되는 편집은
#   변이 실행 안에서 등가라 변이 검사가 잡지 못하고, 호스트 · CI 스위트에는 '건너뜀' 만 남았다 — 이제 건너뛰는 갈래가 없다.
_MUTATION_RUN_ENV = "GR_MUTATION_RUN"


def _stale_originals(mutations, read):
    """변이마다 원문이 대상 파일에 **정확히 한 번** 나오는지 센다 — 어긋난 변이의 (이름, 원문별 개수) 목록. 원문이 없는 변이도 낸다.

    `read(rel)` 은 대상 파일 내용을 준다. `main` 의 적용 규칙과 같다: 원문마다 고치기 전의 대상 파일에서 세고, 원문이 함수면 불러서
    쓴다. 변이를 돌리지 않으므로 스위트가 먼저 부른다(1.11.2 17회차 테스트 렌즈 질문 · 사용자 결정 26.12.02).
    """
    stale, cache = [], {}
    for name, rel, pairs, _expect in mutations:
        if callable(pairs):
            pairs = pairs()
        if rel not in cache:
            cache[rel] = read(rel)
        counts = [cache[rel].count(old) for old, _new in pairs]
        if not counts or any(c != 1 for c in counts):
            stale.append((name, counts))
    return stale


def _suite_env(iso, hook=None):
    """스위트 실행 환경. `hook` = (훅 폴더, 기록 파일, 허락할 폴더) — 스위트와 그 자식이 그 폴더 밖을 지우지 못하게 한다."""
    env = dict(os.environ, TMPDIR=iso, TEMP=iso, TMP=iso)
    env.pop("PYTHONIOENCODING", None)
    env[_MUTATION_RUN_ENV] = _REPO       # [1.11.2 17 · 19회차] 변이 실행 안의 스위트다 — 값은 원본 저장소(위 `_MUTATION_RUN_ENV`)
    if hook:
        folder, log, allowed = hook
        # 물려받은 PYTHONPATH 는 잇지 않는다 — 변이 검사 안에서 도는 스위트에는 바깥 훅 폴더가 이미 들어 있어, 훅이 없는 폴더를
        #   줘도 바깥 sitecustomize 가 대신 실렸다(1.11.2 — 자기 점검이 죽은 훅을 살아 있다고 답했다). 스위트는 표준 라이브러리만 쓴다.
        env["PYTHONPATH"] = folder
        env["GR_DELETE_ROOTS"] = allowed
        env["GR_DELETE_LOG"] = log
    return env


# 감사 훅 자기 점검 — 허락 폴더 밖의 **없는** 경로를 rmdir 해 본다. 훅이 실렸으면 시스템 호출 전에 막고 기록한다.
_HOOK_PROBE = r'''
import os, sys
try:
    os.rmdir(sys.argv[1])
    print("NOT_BLOCKED")
except PermissionError:
    print("BLOCKED")
except OSError as exc:
    print("NOT_BLOCKED %s" % exc.__class__.__name__)
'''


def _hook_alive(iso, hook):
    """감사 훅이 스위트 환경(`_suite_env`)으로 띄운 자식 Python 에 **실제로 실리는지** 본다(1.11.2 1회차 테스트 · 배선 ·
    적대적 렌즈). 훅은 환경이 비면 조용히 꺼지므로, 배선이 끊겨도 대조군은 초록이고 "막은 기록 없음" 이 이상 없음으로
    읽혔다. 지우려는 경로는 없는 폴더 아래라 훅이 꺼져 있어도 아무것도 지워지지 않는다. 기록은 따로 쓴다(변이의 기록과
    섞지 않는다)."""
    folder, _log, allowed = hook
    probe_log = os.path.join(folder, "selfcheck.log")
    target = os.path.join(os.path.dirname(os.path.abspath(allowed)),
                          "gr_hook_selfcheck_%d_absent" % os.getpid(), "x")
    try:
        proc = subprocess.run([sys.executable, "-c", _HOOK_PROBE, target], capture_output=True, timeout=60,
                              env=_suite_env(iso, (folder, probe_log, allowed)))
    except (OSError, subprocess.SubprocessError):
        return False
    said = proc.stdout.decode("utf-8", "replace").split()
    # 훅은 폴더 쪽만 실제 경로로 풀어 적는다(`where`) — 같은 방식으로 비교한다.
    want = os.path.join(os.path.realpath(os.path.dirname(target)), os.path.basename(target))
    return said[:1] == ["BLOCKED"] and any(want in line for line in _blocked(probe_log))


def _run_suite(root, iso, hook):
    """변이를 적용한 사본의 스위트를 띄운다. `hook` 은 `_suite_env` 와 같다(감사 훅이 없는 Python 에서만 None).

    ⛔ [1.11.2 8회차 보안 · 적대적 렌즈 low] 격리 확인과 감사 훅은 변이된 코드를 **실제로 띄우는 이 함수**에서도 본다. 처음엔
      `main()` 에만 있어, 이 함수를 직접 부르는 보조 스크립트(26.11.22 사고 때 쓴 방식)는 표지 파일 없는 호스트에서 감사 훅 없이
      스위트를 띄웠다. 호스트에서 이 함수를 부르는 시험은 `_isolation_problem` 을 바꿔 끼운다.
    """
    problem = _isolation_problem()
    if problem:
        raise RuntimeError("변이 검사를 돌리지 않는다: %s" % problem)
    if hook is None and hasattr(sys, "addaudithook"):
        raise RuntimeError("감사 훅 없이 스위트를 띄우지 않는다(hook 이 None 이다)")
    # [1.11.2 12회차 적대적 렌즈 low] 인자만 보면 아무 튜플이나 넘겨도 통과했다 — 훅은 훅 폴더의 sitecustomize.py 가 실어
    #   주므로, 그 파일이 없는 폴더를 넘긴 보조 스크립트는 훅 없이 변이된 스위트를 띄웠다(README 의 "직접 불러도 거부된다" 가
    #   이 경로에서 거짓이었다). 훅이 실제로 도는지는 `main()` 의 `_hook_alive` 가 자식을 띄워 본다 — 여기서는 파일만 본다.
    if hook is not None and not os.path.isfile(os.path.join(hook[0], "sitecustomize.py")):
        raise RuntimeError("감사 훅 폴더에 sitecustomize.py 가 없다 — 훅이 실리지 않는 스위트를 띄우지 않는다: %s" % hook[0])
    # [1.11.2 24회차 적대적 렌즈 질문 · 사용자 결정 26.12.06] 기록 경로 · 허락 폴더가 비어도 훅이 조용히 꺼진다(훅의 `_install` 이
    #   GR_DELETE_LOG · GR_DELETE_ROOTS 가 비었다며 돌아선다) — 그런 hook 으로는 띄우지 않는다.
    if hook is not None and not (hook[1] and hook[2]):
        raise RuntimeError("감사 훅의 기록 경로 · 허락 폴더가 비었다 — 훅이 꺼진 스위트를 띄우지 않는다: %r" % (hook,))
    env = _suite_env(iso, hook)
    try:
        proc = subprocess.run([sys.executable, os.path.join(root, "tests", "test_gemini_review.py")],
                              capture_output=True, timeout=_TIMEOUT, env=env, cwd=root)
    except subprocess.TimeoutExpired as exc:
        # ⚠ [26.09.14 Gemini 교차리뷰] 잡지 않으면 변이 하나가 멈추게 만든 스위트가 이 스크립트를
        #   죽여 **나머지 변이 결과와 요약이 사라진다.** 시간 초과는 "기대한 이유로 빨개지지 않음".
        out = (exc.stdout or b"").decode("utf-8", "replace")
        return "시간초과(%d초)" % _TIMEOUT, out
    return proc.returncode, proc.stdout.decode("utf-8", "replace")


def _sha(path):
    with open(path, "rb") as fh:
        return hashlib.sha256(fh.read()).hexdigest()[:12]


def _parse_args(argv):
    """`--only 이름`(여러 번) · `--shard K/N`. 반환 (고른 이름 목록 또는 None, (K, N) 또는 None, 오류).

    [1.11.2 8회차 상태 · 호환성 · 테스트 · 일반 · 적대적 렌즈 medium] `--shard K/N` 은 변이 목록(`--only` 로 고른 뒤)을 번호로 N 조각
      내어 K 번째만 돌린다 — 변이 i(0부터)는 `i % N == K - 1` 인 조각이다. CI 는 조각마다 작업을 하나씩 띄운다(작업 하나에 전부를
      돌리면 GitHub 호스팅 러너의 작업 상한 6시간을 넘는다). 대조군은 조각마다 먼저 돈다.
    """
    names, shard, i = [], None, 0
    while i < len(argv):
        if argv[i] == "--only" and i + 1 < len(argv):
            names.append(argv[i + 1])
            i += 2
        elif argv[i] == "--shard" and i + 1 < len(argv):
            k, sep, n = argv[i + 1].partition("/")
            # isascii: '²' 같은 문자는 isdigit 이 참인데 int() 가 거절한다.
            if not (sep and k.isascii() and n.isascii() and k.isdigit() and n.isdigit() and 1 <= int(k) <= int(n)):
                return None, None, "--shard 는 K/N 꼴이고 1 <= K <= N 이다: %s" % argv[i + 1]
            shard = (int(k), int(n))
            i += 2
        else:
            return None, None, "모르는 인자: %s (쓸 수 있는 것: --only 이름 · --shard K/N)" % argv[i]
    return (names or None), shard, None


def main(argv=None):
    _make_stdout_safe()
    only, shard, err = _parse_args(sys.argv[1:] if argv is None else argv)
    if err:
        print("⛔ %s" % err)
        return 2
    problem = _isolation_problem()
    if problem:
        print("⛔ 변이 검사를 돌리지 않는다: %s" % problem)
        print("   변이 가운데 파일을 지우는 것이 있어, 격리된 곳에서만 돈다(26.11.22 홈 삭제 사고).")
        print("   실행: sh tests/run_mutation_container.sh")
        return 2
    mutations = _MUTATIONS
    if only:
        mutations = [m for m in _MUTATIONS if m[0] in only]
        missing = sorted(set(only) - set(m[0] for m in mutations))
        if missing:
            print("⛔ 찾지 못한 변이: %r" % missing)
            return 2
    if shard:
        k, n = shard
        picked = [m for i, m in enumerate(mutations) if i % n == k - 1]
        print("조각 %d/%d: 변이 %d개(고른 %d개 가운데)" % (k, n, len(picked), len(mutations)))
        # [1.11.2 9회차 일반 렌즈 low] 고른 변이가 N 개보다 적으면 빈 조각이 생긴다. 처음엔 대조군(스위트 한 번)을 다 돌린 뒤
        #   '검증한 변이가 없다(0개 모두 건너뜀)' 으로 끝나, 감사 훅이 없는 Python 의 건너뜀과 원인이 섞였다. 대조군 전에 거른다.
        if not picked:
            print("⛔ 조각 %d/%d 에 변이가 없다(고른 %d개를 %d조각으로 나누면 이 조각은 빈다) — 대조군도 돌리지 않았다 · 통과가 아니다"
                  % (k, n, len(mutations), n))
            return 2
        mutations = picked
    # ⛔ [1.11.2 2회차 적대적 렌즈 low] 파괴형 변이는 이름으로 고른다 — 이름이 변이 목록과 어긋나면 감사 훅이 없는 Python 에서
    #   그 변이를 건너뛰지 못하고 경고 없이 돈다. 어긋나면 아무것도 돌리지 않는다.
    unknown = sorted(_DESTRUCTIVE - set(m[0] for m in _MUTATIONS))
    if unknown:
        print("⛔ 파괴형 변이(_DESTRUCTIVE) 이름이 변이 목록에 없다: %r — 두 이름을 맞춘다" % unknown)
        return 2
    hook_ok = hasattr(sys, "addaudithook")
    base = tempfile.mkdtemp(prefix="gr_mutation_")
    # ⛔ [1.11.2 1회차 보안 렌즈 low] 감사 훅 폴더는 삭제를 허락하는 base **밖**에 둔다. 처음엔 base/audit 이라, 허락된 삭제
    #   (base 나 base/audit)로 훅이 조용히 꺼지고 기록이 사라져 "막은 것 없음" 으로 읽혔다.
    audit = tempfile.mkdtemp(prefix="gr_mutation_audit_")
    iso = os.path.join(base, "i1", "i2", "iso_tmp")
    canaries = [os.path.join(d, "CANARY") for d in (
        base, os.path.join(base, "i1"), os.path.join(base, "i1", "i2"), iso)]

    def plant():
        os.makedirs(iso, exist_ok=True)
        for c in canaries:
            open(c, "w").close()

    failures = []
    try:
        # 준비도 try 안에서 한다 — 여기서 실패해도 base 를 지운다 [26.09.14 Gemini 교차리뷰].
        plant()
        def fresh_copy():
            root = os.path.join(base, "repo")
            shutil.rmtree(root, True)
            shutil.copytree(_REPO, root, ignore=shutil.ignore_patterns(
                ".git", "__pycache__", "docs", "gr_mutation_*"))
            return root

        hook_dir, hook_log = _write_audit_hook(audit)
        hook = (hook_dir, hook_log, base) if hook_ok else None

        def escaped():
            """격리가 뚫린 흔적 — 사라진 카나리 · 감사 훅 파일과 감사 훅이 막은 기록."""
            gone = [os.path.relpath(c, base) for c in canaries if not os.path.exists(c)]
            if hook and not os.path.isfile(os.path.join(hook_dir, "sitecustomize.py")):
                gone.append("감사 훅(sitecustomize.py)")
            return gone, _blocked(hook_log)

        root = fresh_copy()
        if hook and not _hook_alive(iso, hook):
            failures.append("감사 훅이 스위트 환경에 실리지 않는다 — 격리 밖 삭제를 막지 못하므로 여기서 멈춘다")
            return _report(failures, 0)
        rc, out = _run_suite(root, iso, hook)
        print("대조군(변이 없음): exit %s · 대상 sha %s" % (rc, _sha(os.path.join(root, _G))))
        gone, blocked = escaped()
        if gone or blocked:
            # 변이 없이도 격리 밖을 건드린다 — 스위트 자체를 먼저 고쳐야 한다.
            failures.append("대조군에서 격리가 뚫렸다(카나리 사라짐 %r · 감사 훅이 막음 %r) — 여기서 멈춘다"
                            % (gone, blocked[:5]))
            return _report(failures, 0)
        if rc != 0:
            failures.append("대조군이 초록이 아니다 — 변이 결과를 믿을 수 없다")
            print(out[-800:])
            return 1

        skipped = []
        for name, rel, pairs, expect in mutations:
            if name in _DESTRUCTIVE and not hook_ok:
                skipped.append(name)
                print("--   %s · 건너뜀(이 Python 에 감사 훅이 없다 — 파괴형 변이)" % name)
                continue
            if callable(pairs):
                pairs = pairs()
            with io.open(os.path.join(_REPO, rel), encoding="utf-8") as fh:
                src = fh.read()
            bad = [old for old, _ in pairs if src.count(old) != 1]
            if bad:
                failures.append("%s: 원문이 정확히 한 번 나오지 않는다 — 목록을 갱신할 것" % name)
                print("!! %s — 적용 실패" % name)
                continue
            for old, new in pairs:
                src = src.replace(old, new)
            root = fresh_copy()
            target = os.path.join(root, rel)
            with io.open(target, "w", encoding="utf-8") as fh:
                fh.write(src)
            rc, out = _run_suite(root, iso, hook)
            fails = [ln.strip() for ln in out.splitlines() if ln.strip().startswith("✗")]
            matched = rc == 1 and bool(fails) and (expect is None or any(expect in f for f in fails))
            gone, blocked = escaped()
            if not matched:
                failures.append("%s: 기대한 이유로 빨개지지 않았다(exit %s, 기대 문구 %r)" % (name, rc, expect))
            print("%s %s · exit %s · sha %s%s" % ("RED " if matched else "!!  ", name, rc, _sha(target),
                                                  " · 격리가 뚫림" if gone or blocked else ""))
            # [1.11.2 28회차 테스트 렌즈 low · 사용자 결정 26.12.07] 기대 문구에 맞는 실패 줄을 먼저 찍는다. 앞의 두 줄만 찍으면, 같은
            #   변이가 앞쪽 검사에서도 빨개질 때 기대 문구를 낸 판정이 화면에 남지 않았다.
            hit = [f for f in fails if expect is not None and expect in f][:1]
            for f in (hit + [f for f in fails if f not in hit])[:2]:
                print("       %s" % f[:140])
            if gone or blocked:
                # ⛔ [1.11.2] 다시 돌려 확인하지 않는다 — 26.11.22 에는 이 자리에서 같은 변이를 다시 돌려 홈이 지워졌다.
                failures.append("%s: 격리가 뚫렸다(카나리 사라짐 %r · 감사 훅이 막음 %r) — 여기서 멈춘다. "
                                "같은 변이를 다시 돌려 확인하지 말고 원인을 먼저 찾을 것" % (name, gone, blocked[:5]))
                return _report(failures, 0)
    finally:
        # base · audit 은 이 스크립트가 만든 gr_mutation_* 폴더다 — 그 밖은 지우지 않는다.
        for made in (base, audit):
            if os.path.basename(made).startswith("gr_mutation_"):
                shutil.rmtree(made, True)

    if failures:
        return _report(failures, len(skipped))
    verified = len(mutations) - len(skipped)
    if verified == 0:
        # [1.11.2 1회차 배선 · 적대적 렌즈 질문] 감사 훅이 없는 Python 에서 --only 로 파괴형 변이만 고르면 아무것도 검증하지
        #   않고 0 으로 끝났다 — 조용한 통과다.
        print("\n⛔ 검증한 변이가 없다(%d개 모두 건너뜀) — 통과가 아니다" % len(skipped))
        return 2
    print("\n변이 %d개가 기대한 이유로 빨개졌다%s" % (verified, " · 건너뜀 %d개" % len(skipped) if skipped else ""))
    return 0


def _report(failures, skipped):
    print("\n실패 %d건%s" % (len(failures), " · 건너뜀 %d개" % skipped if skipped else ""))
    for f in failures:
        print("  ✗ %s" % f)
    return 1


if __name__ == "__main__":
    sys.exit(main())

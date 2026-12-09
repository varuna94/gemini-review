# [26.08.12] gemini_review — Antigravity CLI(agy)로 Gemini 교차 코드 리뷰 (전역)
"""변경분을 **Gemini** 에게 독립적으로 리뷰시킨다 (Claude 리뷰와 교차검증용).

왜 필요한가: 같은 모델이 짠 코드를 같은 모델이 리뷰하면 같은 맹점을 공유한다.
도입 당일 실측으로, 어시스턴트가 "silent-dead 를 막겠다"며 만든 가드가 **두 번
연속 dead** 였고 둘 다 이 교차 리뷰가 잡았다.

## 왜 API 가 아니라 agy 인가

`agy`(Antigravity CLI)는 **Google AI Pro/Ultra 구독**으로 인증된다. Gemini API
키(무료 tier)를 쓰는 다른 배치가 있는 저장소라면 그 quota 를 잠식하지 않는다.

## 안전

- **`--mode plan` 고정** — read-only. Gemini 가 저장소 파일을 수정할 수 없다.
- diff 는 임시 파일로 넘긴다 (Windows 명령줄 길이 제한 ~8191자 회피).
- 민감 경로(.env·secrets·credentials·*.pem/key 등)가 diff 에 있으면 **중단**한다.
  `--allow-sensitive` 는 사용자의 명시 승인 뒤에만 쓴다.

## 프로젝트별 리뷰 관점 주입

저장소 루트에 **`.gemini-review.md`** 가 있으면 그 내용을 리뷰 지시에 덧붙인다.
그 저장소에서 실제로 반복된 실패 계열을 적어두면 리뷰 품질이 크게 올라간다.
없으면 범용 지시만 쓴다.

## [1.11.0] 기본 리뷰는 Claude 렌즈 서브에이전트다

`--lens` 는 Gemini(agy)를 부르지도, 쓸 수 있는지 확인하지도 않는다. 리뷰 · 게이트와 같은 바이트의
diff 를 저장소 git 폴더에 쓰고, 변경에 맞는 렌즈 목록과 프롬프트를 찍는다. 렌즈는 플러그인
`agents/lens-*.md` 의 읽기 전용 서브에이전트이고, 리뷰를 마치면 `--record-lens` 로 기록한다(게이트가
인정한다). `--lens` 없이 부르면 종전처럼 Gemini 교차 리뷰다 — 사용자가 Gemini 를 요청할 때만 쓴다.

사용법:
    python gemini_review.py --staged --lens    # 렌즈 리뷰 준비 (기본 · 커밋 직전, 1.11.0)
    python gemini_review.py --staged --record-lens --reviewer 이름 --summary 요약
                                               # 렌즈 리뷰를 마친 뒤 기록 (게이트가 인정한다)
    python gemini_review.py --paths a.py --lens
                                               # `git commit -- a.py` 가 담을 변경의 렌즈 리뷰 준비
    python gemini_review.py --base main --lens # 브랜치 전체의 렌즈 리뷰 준비 (기록 단계 없음)
    python gemini_review.py --staged           # Gemini 교차 리뷰 (선택 · 사용자가 요청할 때만)
    python gemini_review.py                    # Gemini: 마지막 커밋
    python gemini_review.py --base HEAD~3      # Gemini: 최근 3커밋
    python gemini_review.py --paths a.py b.py  # Gemini: `git commit -- a.py b.py` 가 담을 변경 (1.7.0)
    (`--prepare-fallback` · `--record-fallback` 은 1.10.x 이름이다 — `--lens` · `--record-lens` 와 같다.)

⚠ 모델은 `gemini-3.1-pro-high` 고정이다 — 느리다고 flash 로 낮추지 않는다(SKILL.md).
  단, agy 가 그 모델을 모를 때(`agy models` 에 없음)만 대체 주 모델로 판정한다(1.8.0 · 사용자
  지시 26.10.13). 대체 주 모델은 `agy models` 목록에서 규칙으로 고른다(1.9.0, `_pick_judge_model`).
  `--model` 을 적으면 바꾸지 않는다.
  **판정은 주 모델만 낸다.** 진단 모델(`--probe-model`)은 빈 응답일 때 한 줄 생존
  확인에만 쓴다(1.4.0).

종료 코드: 0 통과(주 모델의 approve · approve_with_comments) / 1 파싱 실패 · 내부 오류(응답 뒤 포함) /
          2 실행 실패 / 3 민감 경로 / 4 리뷰 안 됨(시간 초과 · 쿼터 · 무응답 · 빈 응답) /
          **5 request_changes** / **6 구조화 실패** / **8 빈 스테이징** /
          **9 렌즈 리뷰 준비함(리뷰 아님)** / 130 · 143 · 129 중단(신호 — 129 는 SIGHUP). 이 목록에 없는 코드는 통과가 아니다.

⚠ [26.08.25] 5·6 은 **신설**이다. 종전엔 판정과 무관하게 0 이었다 — 실측
  리뷰 236건 중 `request_changes` 가 **141건(68%)** 이고 critical 지적이 111건인데
  전부 exit 0 이었다. 그래서 규약이 *"exit 0 도 통과를 뜻하지 않는다"* 는
  **문서 경고**로 막고 있었고, 이제 그것을 코드로 옮긴다.
⚠ [1.4.0] 결과 계약이 바뀌었다(CHANGELOG.md). 폴백 모델의 approve 가 더는 0 이 아니고,
  `--staged` 인데 스테이징이 비면 8 이다. 모든 종료 경로가 `--out` 에 `_meta`
  (mode · exit_code · passed · model · calls · scope)를 남긴다.
"""
from __future__ import annotations

import argparse
import atexit
import contextlib
import hashlib
import io
import json
import os
import re
import shlex
import shutil
import signal
import stat
import subprocess
import sys
import tempfile
import threading
import time
import traceback
from datetime import datetime, timedelta, timezone
from typing import List, Optional, Tuple

# agy 는 PATH 에 없을 수 있어 알려진 설치 경로를 fallback 으로 둔다.
_AGY_CANDIDATES = [
    os.path.join(os.environ.get("LOCALAPPDATA", ""), "agy", "bin", "agy.exe"),
    os.path.expanduser("~/.local/bin/agy"),
    # ⚠ bare "agy" 는 두지 않는다 — PATH 는 `_which_agy` 가 **절대 경로**로 해석한다.
]

# diff 에 이것이 섞이면 외부로 나가면 안 되는 것이 있을 수 있다 → 중단.
#
# ⚠ [26.08.13] 부분문자열 매칭을 **경로 세그먼트·확장자 단위**로 교체했다.
# 종전 `_SENSITIVE_PARTS` 는 `any(p in f.lower() ...)` 였고, 그중 `token` 과
# `.key` 가 웹/프론트엔드 저장소의 평범한 파일을 상시 차단했다 (실측: 현실적
# 경로 26개 중 10건 차단 — `design-tokens.ts` · `anim.keyframes.css`(`.key`
# 부분일치) · `TokenService.php` · `useToken.ts` · `api-tokens.md` …).
# 원 저장소(Python 매매 시스템)엔 그런 파일명이 드물어 한 번도 드러나지 않았다.
#
# 오탐이 잦은 것이 왜 '안전'의 문제인가: 유일한 우회가 all-or-nothing 인
# `--allow-sensitive` 라, 매번 막히면 그 플래그가 습관이 된다. 그 시점부터
# 진짜 `.env` 도 무경고 통과한다 — 느슨한 매칭이 가드를 영구히 끄는 경로다.
# ⚠ `.env` 가 **확장자로도** 온다 — `production.env`·`devel.env` 는 배포
# 스크립트의 흔한 관례다. 실측(회사 저장소 cak-front): `.build/devel.env` ·
# `live.env` · `stage.env` 3건이 세그먼트 규칙만으로는 전부 통과했다.
# 종전 부분문자열 구현은 이것을 잡았으므로 **놓치면 회귀**다 [26.08.13].
_SECRET_EXTS = frozenset((
    ".pem", ".key", ".pfx", ".p12", ".keystore", ".jks", ".ppk", ".asc",
    ".env",
))
# 이 이름의 **디렉터리 안**이면 민감 (파일명 부분일치가 아니다).
# strict = 예외 없음 (그 안에 소스가 있을 리 없고, 있어도 차단이 옳다).
# soft   = 소스·문서 파일은 예외 — `src/auth/credentials/validator.ts` 같은
#          '비밀을 다루는 코드'를 막으면 다시 오탐 습관화로 돌아간다.
_SECRET_DIRS_STRICT = frozenset((".ssh", ".gnupg", ".aws"))
_SECRET_DIRS_SOFT = frozenset((
    "secrets", "secret", ".secrets", ".secret", "credentials", "credential",
))
_SECRET_BASENAMES = frozenset((
    "id_rsa", "id_dsa", "id_ecdsa", "id_ed25519", ".htpasswd", ".netrc",
    ".npmrc", ".pypirc", "service-account.json", "token.json", "tokens.json",
    ".token",
))
# basename 을 `-`·`_`·`.` 로 쪼갠 **단어**가 이 집합에 걸리면 민감.
# ⚠ 접두 매칭만으로는 `client_secret.json`(Google OAuth 표준 파일명)·
# `app-secret.yml`·`api_key.json` 을 통째로 놓친다 [26.08.13 Gemini 교차리뷰
# 지적 — 실측 확인. 종전 부분문자열 구현도 같이 놓치던 미탐이라 회귀는 아니다].
# 단어 경계로 보므로 `SecretsManager.ts`(구분자 없음)는 걸리지 않고,
# 아래 `is_code` 예외가 `credentials_test.go` 류를 다시 걸러낸다.
_SECRET_WORDS = frozenset((
    "secret", "secrets", "credential", "credentials",
    "password", "passwords", "passwd", "apikey", "key", "keys", "privatekey",
))
# ⚠ `token` 은 **일부러 빼 둔다** [26.08.25 재검토].
# 넣으면 `api-token.json`·`slack_token.yml` 을 잡지만 `design-tokens.json` 처럼
# 프론트엔드에서 흔한 파일도 함께 차단된다. 이름만으로는 둘을 가를 수 없다.
# 지금은 오탐 회피를 택했고, 그래서 **접두사가 붙은 토큰 파일은 놓친다** —
# `_SECRET_BASENAMES` 의 `token.json`·`tokens.json`·`.token` 만 잡힌다.
# 균형을 바꾸려면 여기에 "token" 을 넣고 그 오탐을 감수하면 된다.
# 단어 규칙은 **데이터·설정 파일에서만** 발동한다.
# ⚠ [26.08.13] 종전엔 "소스 확장자가 아니면" 이라는 여집합이었는데, 여집합은
# 세상의 모든 확장자를 포함한다 — `assets/icons/key.svg` · `infra/keys.tf` ·
# `src/utils/apiKey.mjs` 가 전부 차단됐다(실측). 오탐은 이 도구를 못 쓰게
# 만드는 실패 모드이므로, 화이트리스트로 뒤집어 **비밀이 실제로 담기는 형식**
# 에서만 단어를 본다. 확장자 없는 파일(`credentials`)도 포함한다.
_DATA_EXTS = frozenset((
    ".json", ".jsonl", ".yml", ".yaml", ".toml", ".ini", ".cfg", ".conf",
    ".config", ".properties", ".txt", ".csv", ".tsv", ".xml", ".enc", ".gpg",
))
# soft 디렉터리 예외용 — '비밀을 다루는 코드'와 '비밀 그 자체'는 다르다
# (`credentials_test.go`·`src/secrets/index.py`·`secrets/README.md`).
# ⚠ `.txt`·`.sql`·`.rst` 는 뺐다. 코드가 아니라 **평문 데이터 컨테이너**라
# `secrets/notes.txt`·`secrets/dump.sql` 을 통과시켰다(조상 구현은 차단).
_CODE_EXTS = frozenset((
    ".go", ".py", ".js", ".jsx", ".ts", ".tsx", ".java", ".kt", ".rb", ".php",
    ".cs", ".rs", ".c", ".h", ".cpp", ".swift", ".md", ".mdx",
    ".css", ".scss", ".less", ".html", ".vue", ".sh", ".ps1",
    # ⚠ `.js` 만 두었더니 `src/secrets/apiKey.mjs` 가 차단됐다(실측). 같은 언어의
    #   같은 코드인데 확장자 표기만으로 갈리던 자리다.
    ".mjs", ".cjs", ".mts", ".cts", ".bash", ".zsh", ".psm1",
))
# placeholder 관례 — 값이 아니라 키 목록만 담는다. 차단하지 않되 **경고**한다
# (관례일 뿐 보증이 아니라서, 통과시키되 사람이 보게 만든다).
_PLACEHOLDER_SUFFIXES = (".example", ".sample", ".template", ".dist", ".defaults")
# 백업 접미는 벗겨서 **원래 파일**로 판정한다 — `prod.env.bak` 은 `.env` 다.
_BACKUP_SUFFIXES = (".bak", ".backup", ".save", ".orig", ".old", ".swp")


def _classify_path(path: str) -> str:
    """민감도 판정. 반환: `""`(안전) / `"block"`(차단) / `"warn"`(통과+경고)."""
    # ⚠ camelCase 경계를 `_` 로 벌린 뒤 소문자화한다. lower() 를 먼저 하면
    #   `clientSecret.json` 이 `clientsecret` 한 덩어리가 되어 아래 단어 규칙의
    #   `secret` 에 걸리지 않고 그대로 외부로 나갔다(실측: `dbPassword.txt` 도 통과).
    #   이 규칙은 데이터·설정 확장자에서만 발동하므로 `apiKey.mjs` 류 오탐은 늘지 않는다.
    # ⚠ [26.08.27 교차리뷰 지적 — 실측 확인] 경계 규칙이 하나면 **약어 뒤**를 못 벌린다.
    #   `(?<=[a-z0-9])(?=[A-Z])` 는 소문자·숫자 뒤의 대문자만 자르므로 `DBPassword` 는
    #   통째로 `dbpassword` 가 되어 `password` 규칙을 빠져나갔다(`AWSCredentials` 도 동일).
    #   두 번째 규칙이 약어와 뒤 낱말의 경계를 자른다: `AWSCredentials` → `AWS_Credentials`.
    norm = re.sub(r"(?<=[A-Z])(?=[A-Z][a-z])", "_",
                  re.sub(r"(?<=[a-z0-9])(?=[A-Z])", "_",
                         path.replace("\\", "/"))).lower()
    # git 이 인용한 경로에 대한 방어 (근본 해결은 `_git` 의 core.quotePath=false).
    if len(norm) >= 2 and norm.startswith('"') and norm.endswith('"'):
        norm = norm[1:-1]
    segs = [s for s in norm.split("/") if s]
    if not segs:
        return ""
    base, parents = segs[-1], segs[:-1]

    # 하드 디렉터리는 placeholder 강등도 적용하지 않는다.
    if any(p in _SECRET_DIRS_STRICT for p in parents):
        return "block"

    # `prod.env.bak` · `id_rsa.old` — 편집기·배포 스크립트가 흔히 남긴다.
    for _ in range(2):
        if base.endswith("~"):
            base = base[:-1]
        elif base.endswith(_BACKUP_SUFFIXES):
            base = base.rsplit(".", 1)[0]
        else:
            break

    # `.example`·`.template` 등은 관례상 값이 아니라 키 목록이다 → 경고로 강등.
    # ⚠ [26.08.13] 강등을 `.env` 에만 걸었더니 `secrets.yml.example` 은 차단,
    # `server.pem.example` 은 아예 무판정이 되어 규칙이 셋으로 갈렸다. 판정을
    # 한 번에 내고 **마지막에 일괄 강등**하는 형태로 통일한다.
    placeholder = base.endswith(_PLACEHOLDER_SUFFIXES)
    stem = base.rsplit(".", 1)[0] if placeholder else base
    verdict = "warn" if placeholder else "block"

    ext = os.path.splitext(stem)[1]

    if any(p in _SECRET_DIRS_SOFT for p in parents) and ext not in _CODE_EXTS:
        return verdict
    # ⚠ 이름 비교는 구분자를 통일한 뒤에 한다. 목록에 `service-account.json`
    #   하나만 적혀 있어 `serviceAccount.json`·`service_account.json` 이 그대로
    #   통과했다(실측). GCP 키가 실제로 쓰는 이름이라 놓치면 키 전문이 나간다.
    # ⚠ [26.08.27 교차리뷰 지적 — 실측 확인] `_`↔`-` 만 통일하면 **공백·마침표**
    #   변형이 빠져나간다. `service account.json`·`service.account.json` 이 그랬다
    #   — `service` 도 `account` 도 단독으로는 민감 단어가 아니라 이 basename
    #   매칭이 유일한 가드인데, 구분자 한 종류만 보고 있었다.
    _sep = lambda x: re.sub(r"[^a-z0-9]+", "-", x).strip("-")
    if stem in _SECRET_BASENAMES or _sep(stem) in {_sep(b) for b in _SECRET_BASENAMES}:
        return verdict
    if ext in _SECRET_EXTS:
        return verdict
    # `.env` 뒤에 오는 구분자는 `.` 만이 아니다 (`.env-local`·`.env_prod`).
    if stem == ".env" or stem.startswith((".env.", ".env-", ".env_")):
        return verdict
    if ext in _DATA_EXTS or not ext:
        # ⚠ [26.08.27 교차리뷰 지적 — 실측 확인] 구분자가 `-`·`.` 뿐이면 **공백**이
        #   낱말을 가르지 못한다. `my secret.txt` 가 `{"my secret"}` 한 덩어리가 되어
        #   `secret` 규칙을 빠져나갔다. 영숫자가 아닌 것은 모두 구분자로 본다.
        words = set(re.split(r"[^a-z0-9]+", os.path.splitext(stem)[0]))
        words.discard("")
        if words & _SECRET_WORDS:
            return verdict
    return ""

# ⚠ 배포 판. `plugin.json` · SKILL.md frontmatter 와 같아야 한다(테스트가 본다).
#   [26.09.14 DX 교차리뷰] 1.2.0 · 1.3.x 설치 캐시가 함께 있으면 무엇이 돌았는지 알 수
#   없었다 — 배너와 `--version` 에 판과 스크립트 경로를 남긴다.
__version__ = "1.11.2"

_DEFAULT_MODEL = "gemini-3.1-pro-high"
# [1.8.0] **대체 주 모델.** 사용자 지시(26.10.13 확인): "pro-high 가 agy models 에 없는 동안에는
#   gemini-3.8-flash-high 를 쓴다." 그래서 agy 가 기본 모델을 **모른다고 답할 때만**
#   (`model_unavailable`) 이 모델로 바꿔 판정을 받는다(`_standin_model`).
#   ⛔ 빈 응답 · 시간 초과 · 쿼터로는 바꾸지 않는다 — 그것은 "느리다고 낮추기" 이고 지시가 막는다.
#   ⚠ 바꾸는 판단을 `agy models` 목록으로 미리 하지 않는다. 목록 조회는 실측 4초라 모든 리뷰에
#     붙으면 비용이 되고, agy 의 거부 응답은 0초에 같은 사실을 알려 준다. pro-high 가 돌아오면
#     첫 호출이 성공하므로 저절로 pro-high 로 돌아간다.
#   [1.9.0] 이 값은 **목록을 읽지 못할 때의 마지막 대비**다. 평소에는 `agy models` 에서
#   `_pick_judge_model` 규칙으로 고른다 — 모델 목록이 바뀔 때마다 판을 새로 내지 않기 위해서다
#   (1.8.0 은 바로 그 이유로 나왔다).
_STANDIN_MODEL = "gemini-3.8-flash-high"
# [1.9.0] 판정 모델 후보: `gemini-<판>-<등급>-high` 만. 등급이 먼저, 판이 다음이다.
#   ⛔ medium · low 는 후보가 아니다 — "더 낮은 모델로는 바꾸지 않는다"(사용자 지시).
#   ⛔ claude · gpt 계열은 후보가 아니다 — 리뷰를 요청하는 쪽이 Claude 라 교차 리뷰가 무너진다.
#   ⚠ 모르는 등급(예: flash-lite)은 후보가 아니다. 새 등급이 생기면 사람이 재서 여기에 넣는다.
_JUDGE_MODEL_RE = re.compile(r"^gemini-(\d+(?:\.\d+)*)-(pro|flash)-high$")
_JUDGE_TIER_RANK = {"pro": 2, "flash": 1}
# [1.10.1] `--check` 가 알리는 "새 계열" — gemini `-high` 인데 위 규칙에 맞지 않는 모델(예: gemini-4-argon-high).
#   [2회차 적대적 렌즈 low] 판 번호가 앞에 오지 않는 이름(gemini-ultra-high 등)도 잡는다.
_UNKNOWN_GEMINI_HIGH_RE = re.compile(r"^gemini-[a-z0-9.\-]+-high$")
_MODEL_ID_RE = re.compile(r"^[a-z0-9][a-z0-9.\-]*$")
# `agy models` 는 토큰을 쓰지 않는 목록 조회다(실측 4초, 에이전트 턴 없음).
_MODELS_TIMEOUT = 30
# ⛔ [1.4.0] **진단 전용**이다 — 이 모델로 리뷰를 요청하지 않는다(`_recover_empty_response`).
#   [1.8.0] `gemini-3.6-flash-high` 는 agy 목록에서 빠졌다(26.10.15 `agy models` 실측). 대체
#   주 모델과 **다른** 모델이어야 생존 확인이 의미가 있다 — 같은 계열의 medium 을 쓴다.
_DEFAULT_PROBE_MODEL = "gemini-3.8-flash-medium"
_CONTEXT_FILE = ".gemini-review.md"

# [26.09.10] **도구 계층 생존 확인.** 빈 응답이 났을 때 원인이 둘 중 어느
# 쪽인지 가른다: ① agy/모델 계층이 통째로 응답하지 않는다 ② 이 프롬프트·스키마
# 조합만 빈 응답을 낸다. 실측 근거는 26.09.10 이다 — 다섯 단어 프롬프트가
# 2분 무응답이었고(`print timeout with turn in progress`), 같은 시각 폴백
# 모델도 439초 output 0 이었다. ①이면 재시도는 전부 낭비다(그날 400~550초
# 짜리 호출이 4회 헛돌았다). 그래서 재시도 **전에** 한 줄을 던져 본다.
_PROBE_PROMPT = "Reply with exactly: OK"
_PROBE_TIMEOUT = "60s"
# ⚠ [26.09.10 리뷰] agy 의 `--print-timeout` 은 **응답 불능이 의심되는 그 도구**
#   에게 상한을 맡기는 것이다. 그것이 지켜지지 않으면(재인증 프롬프트 · 자체
#   타임아웃 실패) 프로세스가 영원히 매달리고, 시간 낭비를 막으려던 확인이
#   가장 큰 낭비가 된다. 그래서 **바깥에서도** 벽시계 상한을 건다. agy 가 스스로
#   끝낼 여유를 주려고 자기 타임아웃보다 넉넉하게 둔다.
_HARD_TIMEOUT_MARGIN = 120


_SINCE_MAX_SECONDS = 100 * 365 * 86400


def _since_seconds(spec: str) -> Optional[int]:
    """`--stats --since` 기간을 초로. `d`(일) · `h` · `m` · `s` · 단위 없는 초를 읽고, 읽지 못하면 None(1.10.2).

    ⛔ [1.10.2 작업 중 발견] `--since` 도움말은 1.5.0 부터 "d(일) · h(시간) 단위 (기본 14d)" 인데 `_duration_seconds` 는
      `d` 를 읽지 못해, `--since 30d` 가 **조용히 14일**로 집계됐다(기본값 14d 와 우연히 같아 드러나지 않았다).
      `_duration_seconds` 에 `d` 를 더하지 않는다 — 그쪽은 agy 에 그대로 넘기는 `--timeout` 도 읽는다.
    ⛔ [1.10.2 대체 리뷰 1회차 일반 렌즈 low] 읽지 못하면 None 을 돌려 호출부가 **알리게** 한다 — 조용히 기본값으로
      떨어지는 길이 바로 위 결함을 1.5.0 부터 숨겼다(`2w` · `30days` 도 14일이었다).
    """
    text = (spec or "").strip().lower()
    mult = {"d": 86400, "h": 3600, "m": 60, "s": 1}
    num, unit = (text[:-1], text[-1]) if text[-1:] in mult else (text, "s")
    try:
        secs = float(num) * mult[unit]
    except ValueError:
        return None
    # 0 · 음수 · inf · nan 과 100년이 넘는 기간은 읽지 못한 것으로 본다 — [2회차 보안 · 일반 렌즈 low] 상한을 단위를
    #   곱하기 전 값에 걸어 `800000d` 가 날짜 하한을 넘겨 OverflowError(internal_error)로 끝났다.
    #   [3회차 적대적 렌즈 low] 하한은 1초다 — `0.5` 가 검사를 지난 뒤 0 으로 내림돼 경고 없이 0건이 됐다.
    if not (1 <= secs <= _SINCE_MAX_SECONDS):
        return None
    return int(secs)


def _duration_seconds(spec: str, default: int) -> int:
    """agy 표기(`1h`·`10m`·`90s`·`600`)를 초로. 해석할 수 없으면 `default`.

    ⚠ [26.09.10 2회차 리뷰] `--timeout` 원문은 agy 에 그대로 넘어가지만 **바깥
      하드 상한은 이 파서가 읽은 값**으로 정해진다. 그래서 못 읽는 표기는 그냥
      기본값이 아니라 **요청보다 훨씬 짧은 상한**이 된다.
      · `1h` 를 못 읽어 720초에 죽였다(agy 는 1시간을 기다린다).
      · `--timeout 0`("제한 없음" 의도)이 120초가 됐다 → 0 이하는 기본값으로 본다.
      · `inf` 는 `int(float("inf"))` 가 **OverflowError** 라 `except ValueError` 를
        비껴가 스택 트레이스로 죽었다.
    """
    text = (spec or "").strip().lower()
    try:
        if text.endswith("h"):
            secs = float(text[:-1]) * 3600
        elif text.endswith("m"):
            secs = float(text[:-1]) * 60
        elif text.endswith("s"):
            secs = float(text[:-1])
        else:
            secs = float(text)
        value = int(secs)
    except (ValueError, OverflowError):
        return default
    return value if value > 0 else default


def _ensure_utf8_stdout() -> None:
    """Git Bash(MSYS)에서 한국어 리뷰가 깨지는 것을 막는다.

    ⚠ [26.08.13] 실측: Git Bash 의 파이썬은 `stdout.encoding=cp949` 인데
    MinTTY 는 UTF-8 로 해석한다 — 한글이 전부 mojibake 로 나오고, cp949 에
    없는 em dash(—)는 `_safe_print` fallback 이 `?` 로 지운다. 프롬프트가
    "한국어로 답하라" 고정이라 **리뷰 본문 전체**가 이 경로를 탄다.

    ⚠ 조건이 `MSYSTEM` 이면 부족하다 [26.08.13 재점검]. Windows 파이썬은
    stdout 이 **진짜 콘솔**이면 PEP 528 로 WriteConsoleW 를 쓰고 encoding 을
    'utf-8' 로 보고한다 — cp949 로 보이는 것은 파이프·리다이렉트된 경우뿐이고
    (Git Bash · CI · 에이전트 캡처), 그 소비자는 대개 UTF-8 이다. 즉
    "UTF-8 이 아니면 전환" 이 정확하며, 진짜 cp949 콘솔을 깨뜨리지 않는다.
    `PYTHONIOENCODING` 이 명시된 경우는 사용자 의도를 존중한다.
    """
    if os.environ.get("PYTHONIOENCODING"):
        return
    for stream in (sys.stdout, sys.stderr):
        enc = (getattr(stream, "encoding", "") or "").lower().replace("-", "")
        if enc == "utf8":
            continue
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, OSError, ValueError):
            pass


def _safe_print(text: str) -> None:
    try:
        print(text)
    except UnicodeEncodeError:
        # ⚠ [26.08.27 교차리뷰 지적 — 실측 확인] 기본값을 utf-8 로 두면 안 된다.
        #   utf-8 은 모든 유니코드를 표현하므로 replace 가 아무것도 바꾸지 않고,
        #   같은 문자열을 다시 print 해 **두 번째 UnicodeEncodeError 로 죽는다**
        #   — 리뷰 결과를 한 줄도 남기지 못한 채 조용히 끝난다.
        enc = getattr(sys.stdout, "encoding", None) or "ascii"
        print(text.encode(enc, errors="replace").decode(enc, errors="replace"))


def _agy_names() -> List[str]:
    if os.name == "nt":
        return ["agy.exe", "agy.cmd", "agy.bat"]
    return ["agy"]


def _is_within(path: str, root: str) -> bool:
    try:
        return os.path.commonpath([path, root]) == root
    except ValueError:                    # Windows 에서 드라이브가 다르면
        return False


def _which_agy(root: Optional[str]) -> Optional[str]:
    """PATH 항목을 **직접** 돌며 agy 의 절대 경로를 찾는다.

    ⛔ [26.09.14 Eng 교차리뷰] 종전에는 bare `"agy"` 를 그대로 실행했다. Windows 의
      CreateProcess 는 PATH 보다 **현재 폴더**를 먼저 찾으므로, 리뷰 대상 저장소
      루트에 `agy.exe` 가 있으면 그것이 실행된다 — 상대 경로 후보를 건너뛰어 막은
      공격이 옆문으로 들어온다. `shutil.which` 도 기본값에서는 현재 폴더를 먼저 본다.
    → 빈 항목 · 상대 경로 항목(= 현재 폴더 기준)은 건너뛰고, 현재 폴더 자체와
      **리뷰 대상 저장소 안**의 항목(`node_modules/.bin` 등)도 건너뛴다.
    """
    cwd = os.path.realpath(os.getcwd())
    root_real = os.path.realpath(root) if root else None
    for entry in os.environ.get("PATH", "").split(os.pathsep):
        entry = entry.strip().strip('"')
        if not entry or not os.path.isabs(entry):
            continue
        real = os.path.realpath(entry)
        if real == cwd or (root_real and _is_within(real, root_real)):
            continue
        for name in _agy_names():
            cand = os.path.join(entry, name)
            if os.path.isfile(cand) and os.access(cand, os.X_OK):
                return os.path.abspath(cand)
    return None


def _find_agy(root: Optional[str] = None) -> Optional[str]:
    """agy 의 **절대 경로**. 알려진 설치 경로 → PATH 순. 못 찾으면 None.

    ⚠ 실행해 보지 않는다(종전 `agy --help`). 경로를 절대 경로로 확정하는 것이
      안전의 핵심이고, 실행 확인은 실제 호출이 한다.
    """
    for cand in _AGY_CANDIDATES:
        # ⚠ 상대 경로는 건너뛴다. 리눅스·맥에는 LOCALAPPDATA 가 없어 첫 후보가
        #   `agy/bin/agy.exe` 라는 **작업 디렉토리 기준 상대 경로**로 평가된다
        #   (실측). 리뷰는 대상 저장소 안에서 도므로, 그 경로를 품은 저장소를
        #   clone 해 리뷰하면 저장소가 심은 파일이 agy 대신 실행된다.
        if not cand or not os.path.isabs(cand):
            continue
        if os.path.isfile(cand) and os.access(cand, os.X_OK):
            return cand
    return _which_agy(root)


# [26.09.14] diff 를 **사용자 git 설정과 무관하게** 같은 모양으로 만든다.
#   `-c` 설정은 오래된 git 도 모르는 키를 무시하므로, 새 옵션 대신 설정으로 고정한다.
# ⛔ `diff.renames=false` 는 **보안 설정**이다 [26.09.14 실측]. git 기본값은 이름
#   변경을 감지해 `--name-only` 에 **새 이름만** 내보낸다. `.env` 를 `env.txt` 로
#   옮기고 한 줄을 고치자 목록이 `env.txt` 하나뿐이라 민감 경로 판정을 통과했고,
#   바뀐 줄(`API_KEY=sk_live_…`)이 담긴 diff 가 전송될 뻔했다. 끄면 옛 경로 `.env`
#   가 목록에 나와 차단된다.
_DIFF_CONFIG = [
    "-c", "diff.renames=false",
    "-c", "diff.noprefix=false",
    "-c", "diff.mnemonicPrefix=false",
    "-c", "diff.relative=false",
    "-c", "diff.algorithm=myers",
    "-c", "diff.context=3",
    "-c", "color.diff=false",
]
_DIFF_ARGS = ["--no-ext-diff", "--no-textconv", "--no-color"]


def _git(args: List[str], cwd: str, config: Optional[List[str]] = None,
         env: Optional[dict] = None, stdin: Optional[bytes] = None,
         missing_ok: bool = False) -> Optional[str]:
    """⚠ `core.quotePath=false` 는 **보안 옵션**이다 [26.08.13].

    기본값(true)이면 git 이 비ASCII 경로를 `"\\354\\232\\264\\354\\230\\201.env"`
    처럼 큰따옴표 + 8진 이스케이프로 내보낸다. 그러면 민감 판정의 basename·
    확장자 앵커가 **전부** 빗나가 `운영.env` 가 통과한다 — 실측에서 AWS 키가
    담긴 diff 가 `민감: 없음` 배너와 함께 전송 직전까지 갔다.
    오탐과 달리 fail-open 이라 사후에도 드러나지 않는다. 한국어 파일명만의
    문제가 아니다 — 경로 어디든 비ASCII 바이트 하나면 발동한다.
    """
    try:
        out = subprocess.run(["git", "-c", "core.quotePath=false"]
                             + (config or []) + args,
                             cwd=cwd, capture_output=True, input=stdin,
                             timeout=60, check=False, env=env)
    except FileNotFoundError:
        # ⛔ [26.09.14 실측] 종전에는 traceback · exit 1 이었다. exit 1 은 문서상
        #   "파싱 실패" 라 원인을 오해한다.
        raise RuntimeError("git 을 실행할 수 없다(PATH 에 git 이 있는지 확인). "
                           "리뷰는 수행되지 않았다.")
    except subprocess.TimeoutExpired:
        raise RuntimeError("git %s 이 60초 안에 끝나지 않았다. 리뷰는 수행되지 않았다."
                           % " ".join(args))
    except OSError as exc:
        raise RuntimeError("git 실행 실패: %s. 리뷰는 수행되지 않았다." % exc)
    if missing_ok and out.returncode == 1:
        return None                      # `git config --get` 의 "키가 없다" — 오류가 아니다
    if out.returncode != 0:
        raise RuntimeError("git %s 실패: %s"
                           % (" ".join(args),
                              out.stderr.decode("utf-8", "replace")[:200]))
    return out.stdout.decode("utf-8", "replace")


def _git_root(start: str) -> str:
    """전역 스크립트이므로 **호출된 위치**의 저장소 루트를 쓴다."""
    return _git(["rev-parse", "--show-toplevel"], start).strip() or start


def _collect_diff(root: str, base: str, head: str, staged: bool,
                  two_dot: bool = False) -> Tuple[str, List[str]]:
    if staged:
        diff = _git(["diff", "--cached"] + _DIFF_ARGS, root, _DIFF_CONFIG)
        files = [f for f in _git(["diff", "--cached", "--name-only"] + _DIFF_ARGS,
                                 root, _DIFF_CONFIG).splitlines() if f]
    else:
        # ⚠ [26.08.13] 기본을 **3-dot(merge-base 기준)** 으로 바꿨다.
        # 2-dot 은 base 가 head 의 조상이 아닐 때 — 즉 브랜치 리뷰
        # (`--base main`)에서 — base 에만 있는 남의 커밋을 **삭제로 뒤집어**
        # diff 에 넣는다 (실측: `git diff master..HEAD` 가 동료 파일을
        # `deleted file mode` 로 표시). 리뷰어는 존재하지 않는 삭제를 보고
        # 유령 지적을 만들고, 진짜 변경분은 그 노이즈에 묻힌다.
        # 선형 이력(`HEAD~1`·`HEAD~3`)에서는 merge-base 가 base 자신이라
        # 결과가 2-dot 과 **동일** 하다 — 기존 사용법은 바뀌지 않는다.
        # 원 저장소가 main 단일 브랜치라 이 결함이 드러난 적이 없었다.
        rng = "%s%s%s" % (base, ".." if two_dot else "...", head)
        diff = _git(["diff", rng] + _DIFF_ARGS, root, _DIFF_CONFIG)
        files = [f for f in _git(["diff", rng, "--name-only"] + _DIFF_ARGS,
                                 root, _DIFF_CONFIG).splitlines() if f]
    return diff, files


_SCHEMA = {
    "type": "object",
    "required": ["verdict", "summary", "findings"],
    "properties": {
        "verdict": {
            "type": "string",
            "enum": ["approve", "approve_with_comments", "request_changes"],
        },
        "summary": {"type": "string"},
        "findings": {
            "type": "array",
            "items": {
                "type": "object",
                "required": ["severity", "title", "detail"],
                "properties": {
                    "severity": {
                        "type": "string",
                        "enum": ["critical", "high", "medium", "low"],
                    },
                    "file": {"type": "string"},
                    "line": {"type": "integer"},
                    "title": {"type": "string"},
                    "detail": {"type": "string"},
                    "failure_scenario": {
                        "type": "string",
                        "description": "구체적 입력/상태 → 잘못된 결과",
                    },
                },
            },
        },
        "questions": {"type": "array", "items": {"type": "string"}},
    },
}

_GENERIC_LENSES = """## 먼저 볼 각도 (범용)

1. **배선 단절(silent-dead)**: 새 값을 만들거나 설정을 추가했는데 **소비하는
   쪽까지 실제로 이어지지 않는** 코드. 문서·로그·config·롤백 스위치만 갖추고
   실행 계층에 도달하지 않는 경우가 가장 흔하다.
2. **단위·규약 불일치**: 같은 필드를 생산자·검증부·소비자가 다르게 해석
   (%/fraction, 초/밀리초, 0-based/1-based, UTC/로컬).
3. **모집단이 다른 값의 비교·뺄셈**: 서로 다른 조건으로 뽑은 두 집계를 빼서
   비율·차이를 만드는 코드.
4. **부분/전량 비대칭**: 부분 처리(부분체결·분할·페이지네이션)가 있는데
   수량·가중치를 무시하고 건수로만 집계.
5. **문자열 매칭이 실제와 어긋남**: 부분 문자열 포함·느슨한 유사도로 서로 다른
   대상을 같다고 판정.
6. **가드 우회 경로**: 기존 검증을 거치지 않는 새 진입점이 생겼는지.
7. **경계·예외**: 빈 입력, 0/None, 동시 실행, 재시도 시 중복 처리."""

_RULES = """## 규칙

- **확신 없는 지적은 하지 마라.** 근거 없는 추측보다 침묵이 낫다.
- 각 지적에 `failure_scenario`(구체적 입력/상태 → 잘못된 결과)를 반드시 써라.
  그것을 쓸 수 없으면 그 지적은 빼라.
- 스타일·포매팅·네이밍 취향은 **지적하지 마라**. 동작·안전·정확성만 본다.
- 한국어로 답하라.

지정된 JSON 스키마로만 출력하라."""


# `git commit` 이 무엇을 담는지 가르는 형태. 커밋 게이트와 `--paths` 리뷰가 같은 이름을 쓴다.
#   index   — 스테이징 그대로 (`git commit`)
#   all     — 추적 파일의 변경을 모두 더한다 (`-a`)
#   include — 지정 경로의 추적 파일 변경을 스테이징에 더한다 (`-i 경로`)
#   only    — HEAD 에 지정 경로의 작업 트리 내용만 얹는다 (`-- 경로` · `경로` · `-o 경로`)
_COMMIT_MODES = ("index", "all", "include", "only")


def _commit_diff(root: str, mode: str = "index", pathspec=(), pathspec_cwd: Optional[str] = None,
                 adds=()) -> Tuple[str, List[str]]:
    """`git commit` 이 **실제로 담을** 변경의 diff. 반환 (diff, 파일 목록). [1.7.0]

    `adds` 는 같은 명령에서 커밋보다 먼저 실행될 `git add` 들이다 — `[(실행 폴더, 인자 목록)]`.

    ⛔ **진짜 인덱스는 건드리지 않는다.** 인덱스를 임시 사본으로 옮겨 그 위에서 모사한다. 두 세션이
      작업 트리를 공유할 때 남의 스테이징을 바꾸면 안 된다 — 경로 지정 커밋을 쓰는 이유가 그것이다.
    ⚠ git 의 커밋 구현(builtin/commit.c `prepare_index`)을 따른다. `only` 는 HEAD 트리로 새 인덱스를
      만들고, **git 이 아는 파일**(인덱스 항목과 스테이징된 삭제) 가운데 경로에 맞는 것만 작업 트리
      내용으로 갱신한다. 추적하지 않는 새 파일은 담지 않는다(그 커밋은 git 이 거부한다).
      실제로 커밋한 뒤의 `git diff HEAD~1..HEAD` 와 바이트까지 같음을 검사가 고정한다.
    ⚠ 스테이징 그대로이고 앞선 add 가 없으면 `--staged` 와 **같은 함수**를 부른다 — 해시가 갈리지 않는다.
    """
    if mode not in _COMMIT_MODES:
        raise RuntimeError("알 수 없는 커밋 형태: %s" % mode)
    if mode == "index" and not adds:
        return _collect_diff(root, None, None, True)
    where = pathspec_cwd or root
    tmp = tempfile.mkdtemp(prefix="gemini_review_idx_")
    try:
        real = _git(["rev-parse", "--git-path", "index"], root).strip()
        real = real if os.path.isabs(real) else os.path.join(root, real)
        work = os.path.join(tmp, "index")
        if os.path.isfile(real):
            shutil.copyfile(real, work)
        env = dict(os.environ, GIT_INDEX_FILE=work)
        for add_cwd, add_args in adds:
            _git(["add"] + list(add_args), add_cwd, env=env)
        if mode == "all":
            _git(["add", "-u"], root, env=env)
        elif mode == "include":
            _git(["add", "-u", "--"] + list(pathspec), where, env=env)
        elif mode == "only":
            known = set(_git(["ls-files", "--full-name", "-z", "--"] + list(pathspec),
                             where, env=env).split("\0"))
            known |= set(_git(["diff", "--cached", "--name-only", "-z", "--diff-filter=D", "--"]
                              + list(pathspec), where, _DIFF_CONFIG, env=env).split("\0"))
            known.discard("")
            only = os.path.join(tmp, "only-index")
            env = dict(os.environ, GIT_INDEX_FILE=only)
            try:
                _git(["rev-parse", "--verify", "--quiet", "HEAD^{commit}"], root)
                _git(["read-tree", "HEAD"], root, env=env)
            except RuntimeError:
                _git(["read-tree", "--empty"], root, env=env)   # 첫 커밋 전
            if known:
                # ⛔ [26.09.17 교차 리뷰 HIGH · 실측 재현] 경로를 명령줄로 펼치면 `git commit -- 폴더` 가
                #   인자 길이 상한에 걸린다(Windows 는 32,767자 — 수백 파일이면 넘는다). 표준 입력으로 준다.
                _git(["update-index", "--add", "--remove", "-z", "--stdin"], root, env=env,
                     stdin=b"".join(p.encode("utf-8") + b"\0" for p in sorted(known)))
        diff = _git(["diff", "--cached"] + _DIFF_ARGS, root, _DIFF_CONFIG, env=env)
        files = [f for f in _git(["diff", "--cached", "--name-only"] + _DIFF_ARGS,
                                 root, _DIFF_CONFIG, env=env).splitlines() if f]
        return diff, files
    finally:
        shutil.rmtree(tmp, True)


def _load_project_context(root: str) -> str:
    """프로젝트 맥락은 **본문이 아니라 파일 경로**로 넘긴다.

    ⚠ [26.08.12] 프롬프트가 길어지면 agy 가 **빈 응답**을 낸다 — 진단 결과
    같은 diff·같은 모델이라도 프롬프트를 짧게 하면 정상 응답하고, 컨텍스트
    본문(1,900자)까지 인라인하면 thinking 은 8천~3만 토큰 돌면서 최종 출력만
    비어서 온다. diff 를 파일로 넘기는 것과 같은 이유로, 맥락도 경로만 준다.
    """
    path = os.path.join(root, _CONTEXT_FILE)
    if not os.path.isfile(path):
        return ""
    try:
        if not os.path.getsize(path):
            return ""
    except OSError:
        return ""
    return path


_NO_COMMANDS = ("셸 명령(테스트 · git · python 실행 등)은 시도하지 마라 — 헤드리스라 권한을 물을 수 "
                "없어 거부되고, 그러면 응답 전체가 사라진다. 동작은 코드를 읽어 추론하라.")


def _build_prompt(diff_path: str, files: List[str], ctx_path: str) -> str:
    """리뷰 지시. **짧게 유지한다** — 길면 agy 가 빈 응답을 낸다(위 주석 참조).

    큰 내용(diff·프로젝트 맥락)은 전부 **파일 경로**로 넘겨 모델이 읽게 한다.
    """
    parts = [
        "너는 숙련된 코드 리뷰어다. 아래 diff 를 비판적으로 검토하라.",
        "",
        "## 읽을 파일",
        "1. `%s` — 리뷰 대상 diff 전문 (반드시 읽어라)" % diff_path,
    ]
    if ctx_path:
        parts.append(
            "2. `%s` — 이 저장소의 맥락과 **반복된 실패 계열**. 반드시 읽고 "
            "그 관점을 최우선으로 적용하라." % ctx_path)
    parts += [
        "변경 파일 %d개: %s" % (len(files), ", ".join(files[:15])),
        "필요하면 저장소의 다른 파일도 읽어 맥락을 확인하라 — 지적과 관련된 파일만 (읽기 전용 모드다).",
        # ⛔ [26.09.14 실측] 리뷰어가 테스트를 돌려 보려다 헤드리스 agy 가 명령 권한을 자동
        #   거부했고, 그러면 **응답 전체가 빈 채로** 끝났다(exit 4 네 번 연속). 넓게 읽다가
        #   `--timeout` 에 걸린 회차도 있었다.
        _NO_COMMANDS,
        "",
        _GENERIC_LENSES,
        "",
        _RULES,
    ]
    return "\n".join(parts)


class _Interrupted(BaseException):
    """신호로 중단됐다.

    ⚠ `SystemExit` 을 쓰지 않는 이유: argparse 의 `--help` · 인자 오류도
      `SystemExit` 이라, 그것까지 "중단"으로 오기록한다(26.09.14 Eng 리뷰).
      `BaseException` 이라 코드 곳곳의 `except Exception` 에 삼켜지지 않는다.
    """

    def __init__(self, signum: int):
        super().__init__(signum)
        self.signum = signum


# SIGINT 는 파이썬이 이미 KeyboardInterrupt 로 올려 준다 — 이 목록에 넣지 않는다. [1.11.2 24회차] 다만 기본 처리기일 때는
#   같은 KeyboardInterrupt 를 올리되 첫 신호 표지(`fired`)를 켜는 처리기로 바꾼다(`_install_signal_handlers`).
_HANDLED_SIGNALS = ("SIGTERM", "SIGHUP")


def _install_signal_handlers():
    """SIGTERM · SIGHUP 을 `_Interrupted` 로 바꾼다. 반환: `(복원 함수, 이후 신호 무시 함수)`.

    ⛔ [26.09.14 실측] 처리기가 없으면 SIGTERM 에 **atexit 가 돌지 않는다**
      (exit 143). Claude Code 에서 사용자가 작업을 멈추면(TaskStop) 오는 신호가
      SIGTERM 이었고, 그 결과 `changes.diff`(저장소 코드 전문)가 담긴 임시 폴더가
      남고 `--out` 은 `in_progress` 로 굳었다.
    ⚠ 예외로 올리면 `subprocess.run` 이 대기 중이던 agy 자식을 `kill()` 한다
      (CPython `run` 의 `except:` 절). 손자 프로세스까지는 못 죽인다(범위 밖 —
      agy 는 실측상 하위 프로세스를 띄우지 않았다).
    ⚠ 메인 스레드가 아니면 설치하지 않는다(`signal.signal` 이 ValueError).
      Windows 에는 SIGHUP 이 없고, 강제 종료(TerminateProcess)는 잡을 수 없다.
    ⚠ 첫 신호 뒤 정리하는 동안 오는 신호는 무시한다 — 정리 도중 다시 끊기면
      임시 폴더가 남는다. 정리는 `main()` 의 중단 갈래에서 **즉시** 하고(atexit 를
      기다리지 않는다), 끝나면 **항상** 원래 처리기로 되돌린다.
    ⛔ [26.09.14 Gemini 교차리뷰 HIGH] 종전에는 신호가 한 번 오면 복원하지 않았다.
      `main()` 을 같은 프로세스에서 부르는 호스트(테스트 러너 등)는 그 뒤 SIGTERM 을
      **영구히 무시**하게 된다.
    """
    if threading.current_thread() is not threading.main_thread():
        return (lambda: None), (lambda: None)
    state = {"fired": False}
    saved = []

    def handler(signum, frame):
        if state["fired"]:
            return
        state["fired"] = True
        raise _Interrupted(signum)

    # ⛔ [1.11.2 24회차 적대적 렌즈 low · 사용자 결정 26.12.06] Ctrl+C 도 첫 신호 표지(`fired`)를 켠다. 파이썬 기본 처리기
    #   (`default_int_handler`)는 표지를 켜지 않아, 앞선 신호가 모두 Ctrl+C 면 중단 · 예외 갈래(와 23회차 바깥 갈래)의 첫
    #   `suppress()` 전에 처리된 SIGTERM · SIGHUP 이 `_Interrupted` 로 `main()` 밖까지 빠졌다 — 기록이 남지 않고 게이트가 같은
    #   내용의 앞선 렌즈 기록으로 커밋을 열었다. 기본 처리기일 때만 바꾼다(물려받은 무시 · 다른 처리기는 그대로 둔다).
    # ⚠ [25회차 적대적 렌즈 질문 · 사용자 결정 26.12.07 "맞바꿈"] 첫 신호 뒤의 Ctrl+C 는 SIGTERM 처리기(`handler`)처럼 삼킨다 — 24회차
    #   전에는 두 번째 Ctrl+C 가 기본 처리기로 다시 끊었다. 첫 예외가 예외를 무시하는 문맥(`__del__` · weakref 콜백)에서 처리돼
    #   사라지면 그 뒤 신호로 끊을 수 없지만(agy 호출의 하드 상한까지), 그 창은 마이크로초 단위다. 연타한 Ctrl+C 가 기록 · 정리
    #   도중을 다시 끊어 기록 없이 빠지는 쪽(23 · 24회차가 막은 계열)을 막는 것이 우선이다.
    def int_handler(signum, frame):
        if state["fired"]:
            return
        state["fired"] = True
        raise KeyboardInterrupt

    for name in _HANDLED_SIGNALS:
        sig = getattr(signal, name, None)
        if sig is None:
            continue
        try:
            # ⛔ [1.11.2 32회차 일반 렌즈 질문 · 사용자 결정 26.12.08] 물려받은 무시(SIG_IGN)는 그대로 둔다 — 아래 SIGINT 와 같은
            #   규칙이다. 처음엔(1.11.1 부터) 무조건 처리기를 달아 `nohup` 의 SIGHUP 무시를 덮었다 — `nohup` 으로 돌린 리뷰도 터미널을
            #   닫으면 129 로 끊기고 interrupted 로 남았다. 무시하지 않는 보통 실행(TaskStop 의 SIGTERM 등)은 그대로 잡는다.
            if signal.getsignal(sig) is signal.SIG_IGN:
                continue
            saved.append((sig, signal.signal(sig, handler)))
        except (OSError, ValueError, RuntimeError):
            pass
    try:
        if signal.getsignal(signal.SIGINT) is signal.default_int_handler:
            saved.append((signal.SIGINT, signal.signal(signal.SIGINT, int_handler)))
    except (OSError, ValueError, RuntimeError):
        pass

    def restore():
        # ⚠ 테스트가 main() 을 같은 프로세스에서 여러 번 부르면 처리기가 쌓이고
        #   테스트 러너의 처리기를 덮는다 — 끝나면 원래대로 되돌린다.
        # [1.11.2 24회차] 설치한 **역순**으로 되돌린다 — SIGINT 는 두 번 바뀐다(위의 `int_handler` · `suppress` 의 무시). 앞에서부터
        #   되돌리면 마지막에 `int_handler` 가 남는다.
        for sig, old in reversed(saved):
            # ⚠ [26.09.14 Gemini 교차리뷰 MEDIUM] 이전 처리기가 파이썬 밖(C 확장 등)에서
            #   설치됐으면 `signal.signal` 이 None 을 돌려준다. None 으로 복원하면
            #   TypeError 라 원래 종료 코드를 잃고 traceback 으로 죽는다 → 건너뛴다.
            if old is None:
                continue
            try:
                signal.signal(sig, old)
            except (OSError, ValueError, RuntimeError, TypeError):
                pass

    def suppress():
        # ⚠ [26.09.14 Gemini 교차리뷰 MEDIUM] SIGINT 는 이 처리기를 거치지 않고
        #   KeyboardInterrupt 로 오므로 `fired` 가 켜지지 않는다. Ctrl+C 로 정리하는
        #   도중 SIGTERM 이 오면 `_Interrupted` 가 except 블록 안에서 새로 터져
        #   정리 · 기록이 끊겼다 → 중단 갈래에 들어오면 먼저 이것을 부른다.
        # ⛔ [1.11.2 1회차 적대적 렌즈 low] SIGINT 도 무시한다. 응답 뒤 첫 Ctrl+C 로 `response_lost` 를 쓰는 도중 두 번째
        #   Ctrl+C 가 오면 KeyboardInterrupt 가 처리기를 빠져나가 기록이 남지 않았고, 게이트가 같은 내용의 앞선 렌즈 기록으로
        #   커밋을 열었다. 원래 처리기는 `restore` 가 되돌린다(`saved` 에 넣는다).
        # ⛔ [1.11.2 24회차 상태 렌즈 low · 사용자 결정 26.12.06] 표지(`sigint_saved`)는 무시를 **건 뒤에** 켠다. `signal.signal` 은
        #   처리기를 바꾸기 전에 대기 중인 신호부터 처리한다 — 그 자리에서 KeyboardInterrupt 가 나면 처리기는 그대로인데 표지만
        #   켜져, 23회차 바깥 갈래가 `suppress()` 를 다시 불러도 무시를 걸지 못했다.
        state["fired"] = True
        if not state.get("sigint_saved"):
            try:
                saved.append((signal.SIGINT, signal.signal(signal.SIGINT, signal.SIG_IGN)))
            except (OSError, ValueError, RuntimeError):
                pass
            state["sigint_saved"] = True

    return restore, suppress


def _record_interrupt(ctx: dict, signum: int) -> int:
    """중단을 화면과 `--out` 에 남기고 종료 코드(128+신호 번호)를 돌려준다.

    `ctx["model"]` 은 인자 해석을 마쳤을 때만 안다 — 알면 다른 최종 결과처럼 최상위 · `_meta` 에 남긴다.
    ⛔ [1.11.2 — 1.11.1 TODOS] Gemini 가 **응답한 뒤** 결과를 쓰기 전에 중단되면 `response_lost` 로 남긴다(`_record_failure`).
      1.11.1 은 같은 자리의 **예외**만 그렇게 남겨, 중단 신호는 `interrupted`(비수행)로 남았고 게이트가 같은 내용의 앞선 렌즈
      기록으로 커밋을 열었다 — 지적일 수 있는 응답이 사라진다. 응답을 기다리는 동안의 중단은 그대로 `interrupted` 다.
      종료 코드는 신호 관례(130 · 143, SIGHUP 이면 129)를 지킨다 — 게이트 · 렌즈 준비는 mode 로 판단한다.
    ⛔ [1.11.2 2회차 상태 렌즈 low] 결과를 **남긴 뒤**(보존 기한 정리 · "결과 저장:" 줄)의 중단은 그 결과를 덮지 않는다 —
      처음엔 비수행 갈래로 가서 `--out` 의 판정을 `interrupted` 로 덮고 "리뷰가 수행되지 않았다" 를 찍었다(결과 폴더 사본은
      판정 그대로라 같은 실행의 두 기록과 화면이 서로 다른 말을 했다).
    """
    try:
        # ⚠ `signal.Signals` 는 Python 3.5+ 다(공식 문서 "Added in version 3.5").
        #   [26.09.14 교차리뷰가 "3.8+ 라 3.7 에서 AttributeError" 라고 짚었으나 사실이 아니다]
        name = signal.Signals(signum).name
    except ValueError:
        name = "signal %d" % signum
    rc = 128 + int(signum)
    where = ctx.get("recorded")
    if where:
        _say_after_recorded(where, None, name, ctx.get("copy_failed"), ctx.get("recorded_mode"))
        return rc
    if ctx.get("response") is not None:
        return _record_failure(ctx, None, rc, signame=name)
    out, model = ctx["out"], ctx["model"]
    # ⛔ [1.11.2 11회차 상태 렌즈 low] `--out` 을 **먼저** 쓰고 화면 출력은 그 뒤에 한다 — 출력 실패는 종료 코드를 바꾸지 않는다.
    #   처음엔 출력이 먼저였다. 터미널을 닫아 온 SIGHUP 처럼 stdout 이 죽은 중단이면 첫 출력이 OSError(EIO · 닫힌 파이프)로 터져
    #   (`_safe_print` 는 UnicodeEncodeError 만 잡는다) `--out` 이 시작할 때의 `in_progress` 로 남고 종료 코드는 1 이었다.
    #   1.11.1 2회차에 예외 갈래(`_record_failure`)에서 고친 계열과 같다.
    if out:
        body = {"signal": name,
                "note": "신호로 중단됐다 — 리뷰가 수행되지 않았다. 통과가 아니다."}
        if model:
            body["model"] = model
        _write_out(out, _result("interrupted", body, rc, signal=name, model=model), quiet=True)
    try:
        _safe_print("")
        _safe_print("⛔ 중단됐다(%s) — 리뷰가 수행되지 않았다. 임시 파일은 정리한다." % name)
        _safe_print("   이 결과를 '지적 없음'으로 읽지 말 것.")
    except Exception:          # noqa: BLE001 — 출력 실패가 종료 코드를 바꾸지 않는다
        pass
    return rc


def main(argv=None) -> int:
    """진입점. 본문(`_main`)을 신호 처리 · 내부 오류 기록으로 감싼다(26.09.14 S1 · 1.4.0)."""
    restore, suppress = _install_signal_handlers()
    # `calls` · `diff_sha256` 은 `_main` 이 채운다 — `internal_error` 는 `finish` 를 거치지
    #   않으므로(아래 except), 여기에 없으면 **토큰을 태운 회차가 집계에서 통째로 빠진다**
    #   (Eng H4 · H1). `calls` 는 같은 리스트 객체를 공유해 추가가 그대로 보인다.
    # [1.10.2] `run_id` — 같은 실행의 `--out` 파일과 결과 폴더 사본을 `--stats` 가 한 번만 세게 한다.
    # [1.11.1] `response` — Gemini 의 구조화 응답을 받았고 아직 결과로 남기지 못했으면 그 원문(`_main` 이 채우고 `finish` 가 비운다).
    ctx = {"out": None, "tmpdir": None, "model": None, "calls": [], "diff_sha256": None,
           "run_id": os.urandom(8).hex(), "response": None, "scope": None,
           # [1.11.2 2회차 상태 렌즈 low] 결과(판정 · 기록)를 남긴 곳 — `finish` 가 채운다. 그 뒤의 중단 · 예외는 덮지 않는다.
           # [1.11.2 6회차 배선 · 적대적 렌즈 low] 남긴 결과가 `--out` 뿐이고 결과 폴더 사본은 실패했는가(`_mark_recorded`).
           # [1.11.2 7회차] 남긴 결과의 mode — 판정 · 기록이 아니면 그 뒤의 안내가 "리뷰가 수행되지 않은 결과" 라고 말한다.
           "recorded": None, "copy_failed": False, "recorded_mode": None,
           # [1.11.2 15회차 배선 렌즈 low] 응답했지만 아직 `calls` 에 기록하지 않은 호출 — (단계, 모델, 호출 결과, 그때의 기록 개수).
           "held_call": None}
    try:
        try:
            return _main(argv, ctx)
        except (_Interrupted, KeyboardInterrupt) as exc:
            suppress()
            # 정리는 **지금** 한다 — 처리기를 되돌린 뒤 atexit 까지 기다리면 그 사이의
            #   두 번째 신호가 정리를 끊는다(atexit 등록은 남겨 두어도 두 번 지워 무해).
            if ctx["tmpdir"]:
                shutil.rmtree(ctx["tmpdir"], True)
            return _record_interrupt(ctx, getattr(exc, "signum", signal.SIGINT))
        except Exception as exc:
            # ⛔ [26.09.14 Eng 교차리뷰 → 1.4.0] 예기치 못한 예외는 traceback · exit 1 로 끝났고,
            #   `--out` 은 `in_progress` 로 남았다. exit 1 은 "파싱 실패" 와 겹쳐 원인을 가린다 →
            #   `internal_error` 로 **기록**하고 원 예외는 그대로 보여 준다.
            # [1.11.2 1회차 적대적 렌즈 low] 기록하는 동안 오는 신호(Ctrl+C · SIGTERM)가 `response_lost` 기록을 끊지 않게 한다.
            suppress()
            if ctx["tmpdir"]:
                shutil.rmtree(ctx["tmpdir"], True)
            # [1.11.2 2회차 상태 렌즈 low] 결과를 남긴 뒤의 예외(닫힌 파이프 등)는 그 결과를 `internal_error` 로 덮지 않는다.
            if ctx.get("recorded"):
                _say_after_recorded(ctx["recorded"], exc, None, ctx.get("copy_failed"), ctx.get("recorded_mode"))
                return EXIT_PARSE_FAILED
            return _record_failure(ctx, exc, EXIT_PARSE_FAILED)
    # ⛔ [1.11.2 23회차 적대적 렌즈 low · 사용자 결정 26.12.05] 위 두 갈래에 들어간 **직후**(첫 `suppress()` 가 신호를 막기 전)에
    #   처리된 신호. C 호출(출력 쓰기 등) 도중 도착한 SIGTERM · SIGHUP · Ctrl+C 는 그 호출이 예외로 끝난 뒤 다음 검사점에서야
    #   처리되는데, 그 검사점이 갈래의 첫 명령일 수 있다(3.9 · 3.10 은 갈래 안의 거의 모든 명령) — 처음엔 그 `_Interrupted` 가
    #   갈래 밖으로 빠져 `response_lost` 도 `interrupted` 도 남지 않았고, 게이트가 같은 내용의 앞선 렌즈 기록으로 커밋을 열었다.
    #   그 신호의 중단으로 기록한다(응답이 있으면 `response_lost`). 첫 신호가 처리기의 `fired` 를 켜 그 뒤의 SIGTERM · SIGHUP ·
    #   Ctrl+C 는 다시 끊지 않는다([24회차] Ctrl+C 도 표지를 켠다 — 처음엔 기본 처리기라 켜지 않아, 앞선 신호가 모두 Ctrl+C 면 이
    #   갈래의 첫 명령에서 SIGTERM 이 빠져나갔다). 기본 처리기가 아닌 SIGINT(다른 처리기 · 물려받은 무시)는 그대로 둔다.
    except (_Interrupted, KeyboardInterrupt) as late:
        suppress()
        if ctx["tmpdir"]:
            shutil.rmtree(ctx["tmpdir"], True)
        return _record_interrupt(ctx, getattr(late, "signum", signal.SIGINT))
    finally:
        restore()


def _hold_response(ctx: dict, run, model: str) -> None:
    """agy 가 성공(rc 0)으로 끝나 출력을 돌려줬으면 **분류하기 전에** 응답 표시를 켠다(1.11.2 13회차).

    ⛔ [1.11.2 13회차 적대적 렌즈 질문 · 사용자 결정 26.12.01] 처음엔 `_classify_run` 이 응답을 `ok` 로 확정한 뒤에 켰다. 그
      사이(래퍼 JSON 을 두 번 푸는 동안)에 든 SIGTERM · Ctrl+C 는 응답 표시가 꺼진 상태라 `interrupted`(비수행)로 남았고, 게이트가
      같은 내용의 앞선 렌즈 기록으로 커밋을 열었다 — 1.11.2 가 결함으로 고친 "두 대입 사이" 와 같은 폭의 틈이다. 이제 그 틈의
      중단은 `response_lost` 로 남아 게이트가 막는다. 분류가 `ok` 가 아니면 부른 쪽이 곧바로 끈다 — 그 짧은 틈에 든 중단만
      리뷰가 아닌 출력(쿼터 안내 등)을 `response_lost` 로 남긴다(막는 쪽으로 틀린다).
    ⛔ [1.11.2 15회차 배선 렌즈 low · 사용자 결정 26.12.02] 응답한 호출을 **보류 호출**(`held_call`)로도 남긴다 — 응답 표시보다 먼저.
      호출 기록(`calls.append`)은 분류 뒤에 붙어, 그 사이의 중단 · 예외로 남는 `response_lost` 의 `_meta.calls` 에 응답한 호출이
      빠졌다(`--stats` 가 그 토큰을 불완전 표시도 없이 빠뜨렸다). `_record_failure` 가 아직 기록되지 않은 보류 호출을 보충한다 —
      네 번째 값(그때의 호출 기록 개수)으로 이미 기록됐는지 가린다.
    ⚠ [1.11.2 15회차 적대적 렌즈 low · 사용자 결정 26.12.02 "남은 위험으로 문서화"] agy 가 끝난 뒤 이 함수에 닿기 전의 아주 짧은
      틈(`subprocess.run` 의 마무리 · 출력 디코드 · `_AgyRun` 반환)에 든 중단은 여전히 `interrupted` 로 남는다. 순서를 당겨서는
      닫히지 않는 틈이라(`subprocess.run` 안쪽이다) 받아들인다 — README · SKILL.md · `--help` 의 130 · 143 · 129 행에 적었다.
    ⚠ [1.11.2 30회차 적대적 렌즈 질문 · 사용자 결정 26.12.08 "의도"] 같은 까닭으로 분류 자체가 예외로 끝나도(깊게 중첩된 래퍼 JSON
      의 RecursionError 등 — `_wrapper_status` 는 ValueError 만 잡는다) `response_lost` 로 남아 같은 내용의 렌즈 준비 · 기록이 거부된다.
      1.11.1 은 `internal_error`(렌즈 기록 허용)였다. 응답을 받았지만 읽지 못한 것이라 막는 쪽으로 틀린다 — Gemini 리뷰를 다시
      돌리거나 내용을 바꾼다.
    """
    held = run.rc == 0 and bool((run.stdout or "").strip())
    ctx["held_call"] = ("structured", model, run, len(ctx["calls"])) if held else None
    ctx["response"] = run.stdout if held else None


def _hold_text_response(ctx: dict, model: str, text, run=None) -> None:
    """텍스트 재시도의 원문 알림(`_retry_as_text` 의 `on_response`) — 구조화 호출의 `_hold_response` 와 같은 계약이다.

    `text` 가 None 이면 알림을 거둔다(분류가 `ok` 가 아니다). `run` 이 있으면 그 호출을 보류 호출로 먼저 남긴다
    (1.11.2 15회차 배선 렌즈 low — 텍스트 호출 기록은 `_recover_empty_response` 가 `_retry_as_text` 가 끝난 뒤에야 붙인다).
    """
    if text is None:
        ctx["response"] = None
        return
    if run is not None:
        ctx["held_call"] = ("text", model, run, len(ctx["calls"]))
    ctx["response"] = str(text)


def _mark_recorded(ctx: dict, where: str, copy_failed=False, mode: Optional[str] = None) -> None:
    """결과(판정 · 기록)를 남겼다고 표시한다 — `recorded` 를 **먼저** 켜고, 그다음에 응답 표시를 끈다(1.11.2).

    `copy_failed` 는 `--out` 에만 남기고 결과 폴더 사본은 실패했다는 뜻이다. `recorded` 보다 **먼저** 담는다 — 결과 표시가 켜진
    순간부터 중단 · 예외 갈래가 그 사실을 함께 알린다(`_say_after_recorded`). [25회차] `--out` 없이 게이트가 읽지 않는 임시 ·
    공유 폴더에 남겼으면 참 대신 `"unseen"` 을 담는다 — 안내 줄(`_UNSEEN_NOTE`)이 사본 실패 줄(`--stats` 도 보지 못한다)과 다르다.
    ⛔ [1.11.2 6회차 배선 · 적대적 렌즈 low] 처음엔 사본 실패 안내를 `finish` 의 한 줄로만 찍었다. 결과 표시 뒤 그 줄을 찍기 전 ·
      찍는 도중에 신호가 오면 화면에 `결과를 이미 남겼다` 만 남아, SKILL.md 대로 읽으면 게이트가 그 판정을 보는 것으로 읽혔다
      (실제로는 결과 폴더에 없어 같은 내용의 렌즈 기록으로 커밋이 열린다).

    ⛔ [1.11.2 3회차 상태 렌즈 low] 중단 갈래(`_record_interrupt`)와 예외 갈래는 `recorded` 를 먼저 보고, 없으면 응답 표시를
      본다. 처음엔 응답 표시를 먼저 꺼서, 두 대입 사이에 온 신호가 둘 다 꺼진 상태를 보고 비수행(`interrupted`) 갈래로 갔다 —
      방금 쓴 `--out` 의 판정을 `interrupted` 로 덮고 "리뷰가 수행되지 않았다" 를 찍었다(결과 폴더 사본은 판정 그대로).
      이 순서면 어느 순간에 신호가 와도 둘 중 하나가 켜져 있다.
    ⚠ [1.11.2 10회차 적대적 렌즈 low] 응답 표시가 처음부터 꺼진 결과(시간 초과 · 쿼터 등)는 `finish` 가 `--out` 을 쓴 직후에도
      한 번 부른다(사본 뒤에 다시 불러 `copy_failed` 를 채운다). 사본 뒤에만 부르면 사본을 쓰는 동안 둘 다 꺼져 있었다.
    `mode` 는 남긴 결과의 mode 다 — 판정 · 기록(`_JUDGED_RESULT_MODES`)이 아니면 그 뒤의 안내가 리뷰가 수행되지 않은 결과라고
      말한다(7회차 일반 · 적대적 렌즈 low). 없으면 판정으로 본다.
    """
    ctx["recorded_mode"] = mode
    ctx["copy_failed"] = "unseen" if copy_failed == "unseen" else bool(copy_failed)
    ctx["recorded"] = where
    ctx["response"] = None


def _say_gate_without_copy(mode: Optional[str]) -> None:
    """`--out` 을 준 Gemini 응답의 사본을 결과 폴더에 남기지 못했을 때, 게이트가 무엇으로 판단하는지 알린다(1.11.2 27회차).

    ⛔ [27회차 적대적 렌즈 low · 사용자 결정 26.12.07] 처음엔 `--out` 없는 쓰기 실패만 이 안내를 찍었다. `--out` 을 준 판정은 사본이
      실패해도(`--out` 쓰기까지 실패했든 아니든) 사본 실패 줄만 남았는데, 게이트는 그 응답을 보지 못해 같은 내용의 앞선 렌즈 기록으로
      커밋을 연다. 믿을 수 없는 결과 폴더면 게이트가 그 이유로 막으므로 원인(`_distrusted_dir_hint`)을 알린다. 응답이 아닌 결과(시간
      초과 · 쿼터 · 점검 등)는 가리는 판정이 없어 찍지 않는다. `finish` 와 결과 표시 뒤 중단 · 예외(`_say_copy_failed`)가 부른다.
    """
    if mode not in _GEMINI_RESPONSE_MODES:
        return
    hint = _distrusted_dir_hint()
    _safe_print(_PRIOR_LENS_NOTE if hint is None else "   " + hint)


def _say_copy_failed(copy_failed, mode: Optional[str] = None) -> None:
    """결과 표시 뒤 중단 · 예외 안내의 사본 실패 줄(`_say_after_recorded`). 출력 실패는 부르는 쪽이 삼킨다.

    ⛔ [1.11.2 25회차 배선 렌즈 low · 사용자 결정 26.12.07] `--out` 없이 임시 · 공유 폴더에 남긴 결과(`finish` 의 `unseen`)는
      (`copy_failed` 가 `"unseen"`) `_UNSEEN_NOTE` 와 원인 안내(`_distrusted_dir_hint`)를 찍는다. 처음엔(22회차) 사본 실패 줄을 그대로 다시 찍어, Windows 공유
      폴더(shared)에서 '--stats 가 이 결과를 보지 못한다' 고 말했다 — `--stats` 는 공유 폴더를 읽는다(24회차에 exit 2 안내에서는
      뺐다). 원인(%LOCALAPPDATA%)도 알리지 않았다.
    [27회차] `--out` 사본 실패 줄 뒤에는 `finish` 와 같은 게이트 안내(`_say_gate_without_copy`)를 찍는다 — 사본 실패 줄을 찍는 도중의
    중단이면 `finish` 의 안내까지 닿지 못한다.
    """
    if copy_failed == "unseen":
        _safe_print(_UNSEEN_NOTE)
        hint = _distrusted_dir_hint()
        if hint is not None:
            _safe_print("   " + hint)
    else:
        _safe_print(_COPY_FAILED_NOTE)
        _say_gate_without_copy(mode)


def _say_after_recorded(where: str, exc: Optional[BaseException], signame: Optional[str],
                        copy_failed=False, mode: Optional[str] = None) -> None:
    """결과(판정 · 기록)를 남긴 **뒤의** 중단 · 내부 오류 안내 — 남긴 결과를 덮지도, 새 결과를 더하지도 않는다(1.11.2).

    `where` 는 남긴 곳(`--out` · 결과 파일 경로, 또는 결과 폴더 사본). 출력이 실패해도 종료 코드는 그대로다(원래 예외가
    닫힌 파이프면 여기서도 같은 예외가 난다).
    `copy_failed` 면 `결과를 이미 남겼다` 바로 뒤에 사본 실패 안내(`_COPY_FAILED_NOTE`)를 **다시** 찍는다 — `finish` 가 그 줄을
    찍기 전 · 찍는 도중의 중단에도 두 줄이 함께 남는다(6회차 배선 · 적대적 렌즈 low). 이미 찍었으면 한 번 더 찍힐 뿐이다.
    `mode` 가 판정 · 기록(`_JUDGED_RESULT_MODES`)이 아니면 `결과를 이미 남겼다` 대신 `리뷰가 수행되지 않은 결과(<mode>)를 이미
    남겼다` 를 찍는다 — SKILL.md 는 앞의 줄을 "남긴 판정이 유효하다" 로 읽는다(7회차 일반 · 적대적 렌즈 low).
    """
    judged = mode is None or mode in _JUDGED_RESULT_MODES
    # ⛔ [1.11.2 32회차 적대적 렌즈 질문 · 사용자 결정 26.12.08] 판정이 없는 Gemini 응답(텍스트 원문 · 파싱 실패 · 응답 뒤 오류)을
    #   남긴 뒤면 그 사실을 같은 줄에 싣는다 — 처음엔 `결과를 이미 남겼다` 만 찍어, 출력 끝부분만 받으면 SKILL.md 의 "그 판정을
    #   그대로 보고한다" 를 판정이 있는 것으로 읽을 수 있었다(게이트는 mode 로 막는다). 원래 종료코드는 `finish` 의 판정이 없는 응답
    #   줄과 같은 꼴로 싣는다 — 응답 뒤 오류(`response_lost`)는 그 코드가 상황(1 · 신호)마다 달라 mode 만 싣는다.
    #   [33회차 배선 렌즈 질문 · 사용자 결정 26.12.09] `response_lost` 갈래는 지금 실행 경로에서 닿지 않는다 — 그 mode 는
    #   `_record_failure` 만 쓰고 `_mark_recorded`(→ `recorded_mode`)는 `finish` 만 부른다. 경로가 바뀌어도 판정처럼 말하지 않게 둔
    #   방어다(시험은 이 함수를 직접 부른다).
    note = ""
    if judged and mode in _GEMINI_RESPONSE_MODES and mode != "reviewed":
        code = None if mode == "response_lost" else _MODE_EXIT.get(mode)
        note = ("(판정이 없는 응답이다 — 원래 종료코드 %d 의 뜻대로 읽는다)" % code if code is not None else
                "(판정이 없는 응답이다 — %s)" % mode)
    try:
        if signame is None:
            traceback.print_exc()
            _safe_print("⛔ 결과를 남긴 뒤 예기치 못한 오류로 끝났다(%s)." % exc.__class__.__name__)
            _safe_print("   %s — 덮지 않는다: %s"
                        % ("결과를 이미 남겼다" + note if judged else "리뷰가 수행되지 않은 결과(%s)를 이미 남겼다" % mode,
                           where))
            if copy_failed:
                _say_copy_failed(copy_failed, mode)
            _safe_print("   위 traceback 을 그대로 보고할 것(스크립트 결함이다).")
        else:
            _safe_print("")
            _safe_print("⛔ 중단됐다(%s) — %s — 덮지 않는다: %s"
                        % (signame, "결과를 이미 남겼다" + note if judged else "리뷰가 수행되지 않은 결과(%s)를 이미 남겼다" % mode,
                           where))
            if copy_failed:
                _say_copy_failed(copy_failed, mode)
    except Exception:          # noqa: BLE001 — 출력 실패가 종료 코드를 바꾸지 않는다
        pass


def _record_failure(ctx: dict, exc: Optional[BaseException], rc: int, signame: Optional[str] = None) -> int:
    """`finish` 를 거치지 않는 종료(내부 오류 · 응답 뒤 중단)를 기록하고 알린다. 반환: 종료 코드 `rc`.

    `exc` 는 내부 오류의 예외, `signame` 은 응답 뒤 중단의 신호 이름이다(`_record_interrupt` 가 응답 표시가 켜졌을 때만 부른다).
    ⛔ [1.11.1 — 1.11.0 4회차 보안 · 상태 렌즈 질문, 실측 확인] Gemini 가 **응답한 뒤** 결과를 쓰기 전에 터지면(지적
      필드의 타입이 어긋난 응답에서 `_render` 의 TypeError · 짝 없는 서로게이트를 utf-8 로 못 쓰는 UnicodeEncodeError)
      `internal_error` 로 남았다. 게이트는 그것을 비수행으로 쳐서 같은 내용의 앞선 렌즈 기록으로 커밋을 열었다 —
      지적일 수 있는 응답이 사라진다. 응답을 받은 뒤의 예외는 판정 쪽 mode 로 남긴다(통과가 아니다 · 렌즈로 덮지 못한다).
      [1.11.2] 같은 자리의 중단 신호도 같다(`_record_interrupt`).
    `--out` 이 없으면 다른 종료 경로처럼 기본 결과 폴더에 남긴다. 기록 자체가 또 실패해도 원래 종료 코드를 지킨다.
    ⛔ [1.11.1 2회차 보안 · 적대적 렌즈 low] **기록을 먼저 쓰고, 화면 출력은 그 뒤에 한다**(`_say_internal_error`).
      원래 예외가 출력 자체(`| head` 로 닫힌 파이프의 BrokenPipeError)면 처리기의 첫 출력에서 같은 예외가 다시 나
      처리기를 빠져나갔다 — 처음엔 traceback · 안내를 먼저 찍어 아무 기록도 남지 않았다.
    """
    lost = ctx.get("response")
    mode = "response_lost" if lost is not None else "internal_error"
    written = None
    copied = False
    try:
        if signame is not None:
            body = {"signal": signame}
        else:
            body = {"error": "%s: %s" % (exc.__class__.__name__, str(exc)[:300]),
                    "note": "스크립트 내부 오류로 끝났다 — 리뷰가 수행되지 않았다. 통과가 아니다."}
        if lost is not None:
            body["note"] = ("Gemini 가 응답했지만 결과를 %s — 판정을 남기지 못했다. 통과가 아니다. 응답 "
                            "앞부분(response_excerpt)을 사람이 읽어야 한다."
                            % ("쓰기 전에 신호(%s)로 중단됐다" % signame if signame is not None
                               else "처리하다 내부 오류로 끝났다"))
            try:
                excerpt = _response_text(str(lost))
            except Exception:            # noqa: BLE001 — 발췌가 실패해도 기록은 남긴다(1.11.1 1회차 보안 렌즈 질문)
                # 깊게 중첩된 텍스트 원문(`[[[[…`)은 json.loads 가 RecursionError 를 낸다 — 원문 앞부분을 그대로 싣는다.
                excerpt = str(lost)
            body["response_excerpt"] = excerpt[:_RESPONSE_EXCERPT_CHARS]
        if ctx["model"]:
            body["model"] = ctx["model"]
        meta = {"signal": signame} if signame is not None else {}
        calls = list(ctx["calls"])
        held = ctx.get("held_call")
        # ⛔ [1.11.2 15회차 배선 렌즈 low · 사용자 결정 26.12.02] 응답을 받았지만 호출 기록을 남기기 전(분류 도중 등)에 끝났으면 그
        #   호출을 보충한다 — 처음엔 빠져 `--stats` 가 그 토큰을 불완전 표시도 없이 빠뜨렸다. 이미 기록됐으면(개수가 늘었다) 다시
        #   넣지 않는다. 보충이 실패해도 기록은 남긴다.
        if lost is not None and held is not None and len(calls) <= held[3]:
            try:
                calls.append(_call_record(held[0], held[1], held[2], "unclassified", "",
                                          "응답을 받았지만 호출 기록을 남기기 전에 끝났다(원인을 분류하지 못했다)"))
            except Exception:    # noqa: BLE001
                pass
        payload = _result(mode, body, rc, model=ctx["model"],
                          calls=calls or None, diff_sha256=ctx["diff_sha256"],
                          # ⛔ [1.11.1] 범위(`scope.repo`)가 없으면 게이트 · 응답 이력이 이 결과를 어느 저장소의 것으로도
                          #   보지 않는다 — `response_lost` 가 처음엔 그래서 보이지 않았다(새 검사가 잡았다).
                          scope=ctx.get("scope"), run_id=ctx.get("run_id"), **meta)
        # ⛔ [1.11.2 16회차 상태 렌즈 질문 · 사용자 결정 26.12.02] 여기서는 결과 폴더의 보존 기한 정리(`_sweep_old_results`)를 하지
        #   않는다(`sweep=False`) — 다음 정상 실행이 한다. 이 함수는 `main` 이 신호를 모두 무시하게 한(`suppress`) 뒤에 불려, 처음엔
        #   결과 폴더 전체를 훑는 정리까지 그 구간 안에서 돌아 끊을 수 없는 시간이 결과 폴더 크기만큼 늘었다(`finish` 는 같은 정리를
        #   일부러 그 구간 밖으로 뺐다). 기록은 정리 전에 끝나 잃는 것은 없었다.
        written = _write_out(ctx["out"], payload, quiet=True, sweep=False)
        if ctx["out"]:
            # [1.10.1 대체 리뷰 배선 렌즈 low] `finish` 와 같은 계약 — `--out` 이어도 결과 폴더에 사본을 남긴다.
            #   [1.11.1 2회차 적대적 렌즈 low] 남기지 못하면 `finish` 처럼 알린다.
            #   ⛔ [1.11.2 — 1.11.1 2회차 적대적 렌즈 질문] `--out` 에 쓰지 못해도 남긴다 — 처음엔 `--out` 이 성공해야 사본을
            #   남겨, 그 경로만 막히면 응답이 게이트에 보이지 않았다.
            copied = _copy_to_result_dir(payload, sweep=False)
            if not copied:
                _safe_print(_COPY_FAILED_NOTE)
    except Exception:          # noqa: BLE001 — 기록 실패가 원래 종료 코드를 바꾸지 않는다
        pass
    # [1.11.1 3회차 상태 · 배선 · 적대적 · 일반 렌즈 low] 게이트가 보는 결과 폴더에 실제로 남았는지 — 남기지 못했으면 "남겼다 ·
    #   덮을 수 없다" 고 말하지 않는다(그때는 게이트가 이 응답을 보지 못해 앞선 렌즈 기록으로 커밋이 열린다).
    # ⛔ [1.11.2 22회차 적대적 렌즈 low · 사용자 결정 26.12.04] `--out` 이 없어도 게이트가 읽는 결과 폴더(`_in_gate_dir`)에 남았는지
    #   본다 — 결과 폴더를 믿을 수 없으면 `_write_out` 이 임시 폴더에 써 성공하는데, 처음엔 그것을 '남겼다 · 덮을 수 없다' 로
    #   안내했다. 결과 폴더를 고친 뒤 렌즈 기록이 그 응답을 모른 채 커밋을 열 수 있었다(같은 상황에서 `--out` 을 주면 사본이
    #   거부돼 '커밋하지 말 것' 을 알렸다). 응답 전 내부 오류는 게이트가 쓰지 않는 결과라 쓰기만 본다.
    # [1.11.2 24회차 배선 렌즈 low · 사용자 결정 26.12.06] 응답 전 내부 오류는 `--out` 에 썼으면 남긴 것이다(게이트가 쓰지 않는
    #   결과라 결과 폴더 사본이 실패해도) — 처음엔 `--out` 이 있으면 사본 성공만 봐, `--out` 에 쓰고도 '결과도 남기지 못했다' 를 찍었다.
    #   [24회차 변이] 처음엔 이것을 앞 줄 뒤에 덮어쓰는 줄로 더해, 앞 줄의 `lost is None or` 갈래가 하는 일이 없어졌다(그 갈래를
    #   지우는 변이가 살았다). 응답 전 · 뒤를 두 갈래로 나눈다 — 동작은 같다.
    if lost is None:
        recorded = written is not None or copied
    else:
        recorded = copied if ctx["out"] else (written is not None and _in_gate_dir(written))
    # [1.11.2 1회차 일반 렌즈 low] `--out` 에 쓰지 못하고 사본만 남았으면 그 사실을 알린다 — 처음엔 "결과 파일에 남겼다" 만
    #   찍혀, `--out` 파일을 열면 시작할 때의 `in_progress` 뿐이었다.
    out_failed = ctx["out"] if ctx["out"] and written is None else None
    _say_internal_error(exc, lost, None if ctx["out"] else written, recorded, signame, out_failed)
    return rc


def _say_internal_error(exc: Optional[BaseException], lost, saved: Optional[str], recorded: bool,
                        signame: Optional[str] = None, out_failed: Optional[str] = None) -> None:
    """내부 오류 · 응답 뒤 중단의 화면 안내 — 기록을 쓴 **뒤에** 부른다(1.11.1 · 1.11.2). 출력이 실패해도 기록 · 종료 코드는
    그대로다. `signame` 이 있으면 응답 뒤 중단이다(traceback 이 없다 — 스크립트 결함이 아니다).

    ⛔ [1.11.1 2회차 보안 · 적대적 렌즈 low] 원래 예외가 출력 자체(닫힌 파이프)면 여기서도 같은 예외가 난다 — 삼킨다.
      처리기를 빠져나가면 아무 기록도 남지 않고, 게이트가 같은 내용의 앞선 렌즈 기록으로 커밋을 열었다.
    """
    try:
        if signame is None:
            traceback.print_exc()
        if lost is not None:
            if signame is None:
                _safe_print("⛔ Gemini 가 응답했지만 결과를 처리하다 예기치 못한 오류로 끝났다(%s) — 판정을 남기지 못했다. "
                            "통과가 아니다." % exc.__class__.__name__)
            else:
                _safe_print("")
                _safe_print("⛔ 중단됐다(%s) — Gemini 가 응답한 뒤 결과를 쓰기 전이라 판정을 남기지 못했다. 통과가 아니다."
                            % signame)
            if recorded:
                _safe_print("   응답 앞부분을 결과 파일(response_excerpt)에 남겼다. 같은 내용은 렌즈 리뷰 기록으로 덮을 수 없다 —")
                _safe_print("   Gemini 리뷰를 다시 돌리거나 내용을 바꾼다.")
            else:
                _safe_print("   ⚠ 그 사실도 결과 폴더에 남기지 못했다 — 게이트 · 렌즈 기록이 이 응답을 보지 못한다.")
                # ⛔ [1.11.2 25회차 일반 · 호환성 렌즈 low · 사용자 결정 26.12.07] 결과 폴더를 믿을 수 없으면(링크 · 남의 소유 · Windows
                #   공유 폴더) 게이트는 그 이유로 모든 커밋을 막는다 — 그 원인을 알린다(`finish` 의 2 와 같은 도우미). 처음엔 늘 '앞선
                #   렌즈 기록이 있으면 커밋이 열린다 · 결과 폴더를 확인한다' 만 찍어, 다시 돌려도 같은 이유로 막혔다.
                blocked = _distrusted_dir_hint()
                if blocked is None:
                    _safe_print("   같은 내용의 앞선 렌즈 기록이 있으면 커밋이 열린다. 커밋하지 말고 결과 폴더 · --out 경로를 확인한 뒤 "
                                "Gemini 리뷰를 다시 돌린다.")
                else:
                    _safe_print("   커밋하지 말 것. " + blocked)
            if signame is None:
                _safe_print("   위 traceback 을 그대로 보고할 것(스크립트 결함이다).")
        else:
            _safe_print("⛔ 예기치 못한 오류로 끝났다(%s) — 리뷰가 수행되지 않았다. 통과가 아니다."
                        % exc.__class__.__name__)
            _safe_print("   위 traceback 을 그대로 보고할 것(스크립트 결함이다).")
            if not recorded:
                _safe_print("   ⚠ 결과도 남기지 못했다 — 결과 폴더 · --out 경로를 확인한다.")
        if out_failed and recorded:
            _safe_print("   ⚠ --out(%s)에는 쓰지 못했다 — 위 기록은 결과 폴더의 사본이다. --out 경로를 확인한다." % out_failed)
        if saved:
            _safe_print("")
            _safe_print("결과 저장: %s" % saved)
    except Exception:          # noqa: BLE001 — 출력 실패가 기록 · 종료 코드를 바꾸지 않는다
        pass


def _main(argv, ctx: dict) -> int:
    started = time.time()
    # ⚠ argparse 보다 **먼저** 불러야 한다 [26.08.13 재점검]. `--help` 와
    # argparse 의 에러 메시지는 `parse_args` **안에서** 출력되므로, 그 뒤에
    # 두면 한글·em dash 가 cp949 로 나가 UnicodeEncodeError 로 죽는다
    # (실측: `--help` → exit 1). help 문자열에서 em dash 를 뺀 것과 함께
    # 이중 방어다.
    _ensure_utf8_stdout()

    # ⛔ **argparse 보다 먼저 `--out` 을 무효화한다** [26.09.10 2회차 리뷰 high →
    #   26.09.14 Eng 교차리뷰 P1 로 위치 이동]. 종전에는 이 무효화가 `parse_args`
    #   **뒤**에 있어, 인자 오류(exit 2) · `--help` 에서 파일이 손대지 않은 채
    #   남았다(재현: 어제의 approve 를 넣어 두고 `--bogus` → exit 2 · 파일 approve).
    #   ⛔ 무효화 자체가 실패하면(쓸 수 없는 경로) **리뷰를 시작하지 않는다.**
    #     종전에는 조용히 넘어가 최종 기록도 실패했고, 재현에서 **exit 5 인데 파일은
    #     어제 approve** 였다 — 종료 코드와 파일이 다른 이야기를 한다.
    #   ⚠ 갈래마다 `_write_out` 을 더하는 대신 여기서 한 번 무효화한다. 종료 경로가
    #     늘어도 자동으로 덮이고, 중간에 죽어도 낡은 값이 남지 않는다.
    out_early = _peek_out(argv)
    ctx["out"] = out_early
    if out_early and _write_out(out_early, _result("in_progress", {
            "note": "리뷰가 시작됐고 아직 끝나지 않았다. 이 파일이 이 상태로 남아 "
                    "있으면 리뷰가 중간에 죽은 것이다 — 통과가 아니다.",
            "started_at": datetime.now().isoformat(timespec="seconds"),
    }, None), quiet=True) is None:
        _safe_print("⛔ --out 경로에 쓸 수 없다: %s" % out_early)
        _safe_print("   리뷰를 시작하지 않는다(외부 전송 없음). 경로 · 권한을 확인할 것.")
        return EXIT_TOOL_ERROR

    ap = _build_parser()
    try:
        args = ap.parse_args(argv)
        # ⛔ [1.5.0 A5] 충돌 검사는 `parse_args` 를 감싼 try **안에서** `ap.error()` 로 낸다.
        #   밖에서 내면 `--out` 파일에 `in_progress`("중간에 죽었다") 가 남는다.
        #   ⚠ "사용자가 명시했는가" 는 파싱된 값이 아니라 **argv 토큰**으로 판정한다 —
        #     `--base` 는 기본값이 `HEAD~1` 이라 값 비교로는 가릴 수 없다. 약어도 잡는다
        #     (`--stats --stag` 가 새면 안 된다, Eng M6).
        if args.stats:
            clash = _named_in_argv(argv, _STATS_CONFLICTS)
            if clash:
                ap.error(_STATS_CONFLICT_MSG % ", ".join(clash))
        if args.paths:
            clash = _named_in_argv(argv, _PATHS_CONFLICTS)
            if clash:
                ap.error(_PATHS_CONFLICT_MSG % ", ".join(clash))
        if args.prepare_fallback:
            # [1.10.0] 준비는 범위를 가리지 않는다(브랜치 리뷰도 대신할 수 있다). 기록만 커밋 범위다.
            clash = _named_in_argv(argv, _PREPARE_CONFLICTS)
            if clash:
                ap.error(_PREPARE_CONFLICT_MSG % ", ".join(clash))
        if args.discard_lens:
            clash = _named_in_argv(argv, _DISCARD_CONFLICTS)
            if clash:
                ap.error(_DISCARD_CONFLICT_MSG % ", ".join(clash))
        if args.record_fallback:
            if not (args.staged or args.paths):
                ap.error(_FALLBACK_SCOPE_MSG)
            if not ((args.reviewer or "").strip() and (args.summary or "").strip()):
                ap.error(_FALLBACK_FIELDS_MSG)
            clash = _named_in_argv(argv, _FALLBACK_CONFLICTS)
            if clash:
                ap.error(_FALLBACK_CONFLICT_MSG % ", ".join(clash))
        elif args.reviewer is not None or args.summary is not None:
            ap.error(_FALLBACK_ONLY_MSG)
    except SystemExit as exc:
        # ⚠ [26.09.14 Gemini 교차리뷰 HIGH] `--help` · 인자 오류로 여기서 끝나면 방금
        #   쓴 `in_progress`("중간에 죽었다") 가 사실과 다르게 남는다. 리뷰를 시작하지도
        #   않았다는 것을 그대로 적는다 — 여전히 통과가 아니다.
        if out_early:
            _write_out(out_early, _result("not_run", {
                "note": "인자 해석 단계에서 끝났다(도움말 · 판 확인 · 인자 오류) — 리뷰가 "
                        "수행되지 않았다. 통과가 아니다.",
            }, exc.code), quiet=True)
        raise
    if args.stats:
        return _run_stats(args)
    _apply_deprecated_flags(args)
    # [1.8.0] 사용자가 `--model` 을 적었으면 대체 주 모델로 바꾸지 않는다(`_standin_model`).
    args.model_explicit = bool(_named_in_argv(argv, ("--model",)))
    # [1.9.0] 진단 모델도 적었으면 목록에서 바꾸지 않는다(`_recover_empty_response`).
    args.probe_explicit = bool(_named_in_argv(argv, ("--probe-model", "--fallback-model")))
    # 중단 · 내부 오류 기록(`main`)도 판정 모델을 남기게 한다 — 인자 해석을 마친 뒤의 모든 결과에 있다.
    ctx["model"] = args.model

    calls: List[dict] = []                # agy 호출마다 원인 기록 → `_meta.calls`
    # ⛔ [1.5.0 Eng H1] 새 `_meta` 키는 **상태에 담아 `finish` 안에서 한 번** 대입한다.
    #   호출부마다 넘기면 언젠가 빠진다 — 최상위 `model` 이 같은 실수를 두 번 했고 직전
    #   커밋이 그 수정이었다.
    state = {"scope": None, "diff_sha256": None, "diff_bytes": None, "requested_model": None,
             "root": None}
    ctx["calls"] = calls                  # 같은 객체 — internal_error 도 호출 기록을 잃지 않는다

    def finish(mode: str, body: dict, rc: Optional[int] = None, **meta) -> int:
        """최종 결과를 `--out` 에 남긴다. **명시한 `--out` 에 못 쓰면 exit 2.** `--out` 이 없으면 결과 폴더에 남기고, 판정 · 렌즈
        기록을 거기 못 써도 exit 2 다(1.11.2 20회차).

        종료 코드는 `rc` 를 주지 않으면 mode 표(`_MODE_EXIT`)에서 정한다 — 갈래마다 숫자를
        따로 적으면 표와 어긋난다.
        ⛔ [26.09.14] 종전에는 기록 실패를 무시해, 판정 코드와 파일 내용이 갈렸다.
          파일을 믿는 자동화에게는 종료 코드보다 파일이 먼저다.
        """
        if rc is None:
            rc = _MODE_EXIT[mode]
        meta.setdefault("model", args.model)
        # 호환(1.4.x): 1.3.x 결과 파일은 agy 단계의 성공 · 실패 경로 모두 최상위 `model` 을 담았다.
        #   ⛔ [1.4.0 --base main 교차리뷰 CRITICAL — 실측 확인] 처음엔 `reviewed` 경로에만 넣어,
        #   timeout · quota · text_fallback 등에서 빠졌다 → 여기서 대입한다. `finish` 를 거치지 않는
        #   중단 · 내부 오류는 `main` 이 `ctx["model"]` 로 같은 값을 남긴다(후속 교차리뷰 HIGH).
        body = dict(body)
        body["model"] = meta["model"]
        meta["scope"] = state["scope"]
        if state["requested_model"]:
            # [1.8.0] 대체 주 모델이 판정했다 — 원래 요청한 모델을 남긴다(`_meta.model` 은 대체 모델).
            meta["requested_model"] = state["requested_model"]
        meta["calls"] = calls
        meta["run_id"] = ctx.get("run_id")
        meta["elapsed_seconds"] = round(time.time() - started, 1)
        if state["diff_sha256"]:
            meta["diff_sha256"] = state["diff_sha256"]
            meta["diff_bytes"] = state["diff_bytes"]
        if mode in _NOT_PERFORMED_MODES:
            # [1.10.0] 대체 리뷰로 가는 길을 원인 안내 바로 뒤에 둔다 — 갈래마다 문구를 더하면 언젠가 빠진다.
            _say_fallback_hint(mode, args, state["root"], state["diff_sha256"])
        # ⛔ [1.10.0 대체 리뷰 일반 · 적대적 렌즈 low] 대체 리뷰 기록은 **결과 파일이 곧 기록**이다. 기본 결과
        #   폴더에 못 써도 0 이면 "기록함" 으로 읽히고, 준비한 diff 까지 지워 다시 기록할 수도 없었다.
        payload = _result(mode, body, rc, **meta)
        # [1.11.1 3회차 상태 · 적대적 · 테스트 렌즈] "결과 저장:" 은 응답 표시를 끈 **뒤에** 찍는다(아래). 쓴 뒤 그 줄에서 닫힌
        #   파이프가 터지면, 이미 남긴 판정(approve 포함) 뒤에 `response_lost` 가 하나 더 쌓여 게이트가 막혔다.
        # ⛔ [1.11.2 1회차 상태 렌즈 low] 보존 기한 정리(`_sweep_old_results`)는 응답 표시를 끈 **뒤에** 한다(아래). 처음엔 두 쓰기
        #   함수가 반환하기 전에 정리해, 결과 폴더를 훑는 동안 든 신호가 이미 남긴 판정 뒤에 `response_lost` 를 하나 더 쌓았다.
        written = _write_out(args.out, payload, announce=False, sweep=False)
        # ⛔ [1.11.2 10회차 적대적 렌즈 low] 지킬 응답이 없는 결과(시간 초과 · 쿼터 · 민감 경로 · 변경 없음 · 렌즈 기록 등 —
        #   응답 표시가 처음부터 꺼져 있다)는 `--out` 을 쓴 **직후**, 사본보다 먼저 남겼다고 표시한다. 처음엔 응답이 있는 결과와
        #   같이 사본 뒤에 표시해, 사본을 쓰는 동안의 중단 · 예외가 두 표시가 모두 꺼진 상태를 보고 방금 쓴 `--out` 을
        #   `interrupted` · `internal_error` 로 덮었다. 이 결과들은 사본이 빠져도 앞선 판정을 가리지 않는다(게이트 쪽 손실이 없다).
        #   응답이 있는 결과는 아래 맞바꿈 그대로다 — 사본보다 먼저 표시하면 게이트가 `--out` 의 지적을 보지 못한다.
        if written is not None and ctx.get("response") is None:
            _mark_recorded(ctx, written, mode=mode)
        # ⛔ [1.11.2 21회차 일반 · 배선 · 적대적 렌즈 low · 사용자 결정 26.12.04] `--out` 없이 쓴 결과가 게이트가 읽는 결과 폴더
        #   (`_in_gate_dir`)에 없으면 — 믿을 수 없는 결과 폴더라 임시 폴더에, Windows 공유 폴더에 썼다 — 게이트가 보지 못한다(아래 2).
        # [22회차 일반 · 상태 · 적대적 렌즈 질문 · 사용자 결정 26.12.04] 아래 결과 표시에 사본 실패 표지로 담는다 — 그 뒤의 중단 ·
        #   예외가 `결과를 이미 남겼다` 만 찍으면 SKILL.md 대로 '남긴 판정이 유효하다(게이트가 본다)' 로 읽혔다.
        # ⚠ [23회차 배선 렌즈 low · 사용자 결정 26.12.05 "순서 유지"] 응답 없는 결과의 첫 표시(위)는 이 계산보다 먼저다 — 그 사이
        #   (`_in_gate_dir` 의 시스템 호출 몇 번)의 중단에는 사본 실패 줄이 빠진다. 닿는 것은 믿을 수 없는 폴더의 판정 아닌 결과(시간
        #   초과 등 — 리뷰 안 됨으로 읽히고 게이트는 그 폴더를 믿지 않는다)뿐이다. 계산을 앞으로 당기면 정상 폴더의 렌즈 기록에서도
        #   쓴 뒤 표시하기 전의 틈이 그만큼 늘어 그쪽을 지켰다.
        unseen = written is not None and not args.out and not _in_gate_dir(written)
        # ⛔ [1.10.1] `--out` 결과도 결과 폴더에 사본을 남긴다. 게이트 · 대체 리뷰 판단(응답 이력) · `--stats` 는
        #   결과 폴더만 본다 — 1.10.0 까지는 `--out` 으로 받은 Gemini 지적(exit 5)이 이력에 없어, 그 뒤 쿼터면
        #   대체 리뷰가 그 지적을 덮을 수 있었다(1.10.0 3회차 적대적 렌즈 low).
        #   ⛔ [1.11.2 — 1.11.1 2회차 적대적 렌즈 질문] `--out` 에 쓰지 못해도 사본은 남긴다(종료 코드는 그대로 2). 처음엔
        #   `--out` 이 성공해야 남겨, 실행 도중 그 경로만 막히면 Gemini 응답이 게이트에 보이지 않아 같은 내용의 앞선 렌즈
        #   기록으로 커밋이 열렸다(1.10.1 부터).
        copied = bool(args.out) and _copy_to_result_dir(payload, sweep=False)
        if written is not None or copied:
            # [1.11.1] 응답이 결과로 남았다 — 뒤의 예외는 `response_lost` 가 아니다.
            # [1.11.2 2회차 상태 렌즈 low] 이 뒤의 중단 · 예외는 남긴 결과를 덮지 않는다(`_say_after_recorded`).
            # ⚠ 여기까지(두 쓰기 함수가 도는 동안)의 중단은 `response_lost` 로 남는다 — 안전 쪽이다(게이트가 막는다).
            #   사본보다 먼저 결과를 남겼다고 표시하면, 사본을 쓰기 전의 중단이 사본을 빠뜨려 게이트가 `--out` 의 지적을 보지
            #   못한다.
            #   ⚠ [1.11.2 6회차 적대적 렌즈 질문 · 사용자 결정 26.11.26 "맞바꿈 유지"] 그 대가로 `--out` 에 판정 전문을 쓴 뒤
            #   사본을 쓰는 도중의 중단은 그 `--out` 을 `response_lost`(응답 앞부분 발췌)로 덮는다 — 지적 전문은 잃지만 게이트는
            #   막는다. 몇 밀리초의 틈이라 이미 쓴 `--out` 을 지키며 사본만 마저 쓰는 갈래를 더하지 않았다.
            # [1.11.2 7회차 적대적 렌즈 질문] 사본만 남았으면 그 종료 코드도 담는다 — 중단 안내가 가리키는 결과를 화면에서 가른다.
            _mark_recorded(ctx, written if written is not None else "결과 폴더의 사본(--out 에는 쓰지 못했다 · 종료코드 %d)" % rc,
                           copy_failed="unseen" if unseen else (bool(args.out) and not copied), mode=mode)
        # ⛔ [1.11.2 5회차 상태 렌즈 low] 사본 실패 안내는 결과를 남겼다고 표시한 **뒤에** 찍는다. 처음엔 두 쓰기 함수 사이(표시 전)에
        #   찍어, `--out` 에 판정을 쓴 뒤 그 줄에서 온 신호 · 닫힌 파이프가 그 판정을 `response_lost`(앞부분 발췌)로 덮었다 — 사본도
        #   실패한 경우라 지적 전문이 어디에도 남지 않았다(1.11.1 부터).
        #   그 뒤(이 줄 · 보존 기한 정리 · "결과 저장:" 줄)의 중단 · 예외는 `_say_after_recorded` 가 `결과를 이미 남겼다` 바로 뒤에
        #   이 줄을 다시 찍는다(`copy_failed` — 6회차 배선 · 적대적 렌즈 low). 처음엔 정리보다 앞에 찍는 순서로만 지켜, 이 줄을
        #   찍기 전 · 찍는 도중의 중단에는 `결과를 이미 남겼다` 만 남았다.
        # [1.11.2 27회차 적대적 렌즈 low · 사용자 결정 26.12.07] Gemini 응답이면 게이트가 무엇으로 판단하는지도 알린다 — `--out` 에
        #   썼든 못 썼든 게이트는 결과 폴더만 본다(`_say_gate_without_copy`).
        if args.out and not copied:
            _safe_print(_COPY_FAILED_NOTE)
            _say_gate_without_copy(mode)
        if written is not None or copied:
            _sweep_old_results()             # [1.10.2] 결과 폴더 보존 기한 — 응답 표시를 끈 뒤(1.11.2)
        if written is not None:
            _safe_print("")
            _safe_print("결과 저장: %s" % written)
        # ⛔ [1.11.2 20회차 적대적 렌즈 low · 사용자 결정 26.12.04] `--out` 없이 받은 판정(Gemini 응답)도 결과 폴더에 쓰지 못하면 2 다.
        #   처음엔 `--out` · 렌즈 기록만 2 로 바꿔, 승인을 결과 폴더에 남기지 못해도 0 으로 끝났다(게이트는 그 판정을 보지 못한다 —
        #   같은 내용의 앞선 렌즈 기록이 있으면 그것으로 커밋을 연다). 같은 디스크로 보내던 출력까지 죽으면(디스크 가득)
        #   `_detach_dead_output` 가 안내 줄을 버려 exit 0 만 남았다 — 1.11.1 은 종료 때의 비우기 실패로 우연히 120 이었다. 판정이 없는
        #   결과(시간 초과 · 쿼터 등)는 원래 코드가 이미 통과가 아니다.
        # ⛔ [1.11.2 21회차 일반 · 배선 · 적대적 렌즈 low · 사용자 결정 26.12.04] 결과 폴더를 믿을 수 없어(링크 · 남의 소유 · 만들 수
        #   없음) 임시 폴더에, 또는 Windows 공유 폴더에 쓴 결과도 게이트가 보지 못한다(`unseen` — 위) — 쓰기는 성공해도 같은 2 다.
        #   처음엔 쓰기 오류만 2 로 바꿔, 그 경우 승인이 0 으로 끝났다(게이트는 결과 폴더를 믿을 수 없다며 막는다).
        if (written is None or unseen) and (args.out or mode in _JUDGED_RESULT_MODES):
            if unseen:
                _safe_print("⛔ 결과를 게이트가 읽는 결과 폴더에 남기지 못했다(임시 · 공유 폴더에 남겼다) — 종료코드 %d 대신 2 로 "
                            "끝낸다." % rc)
            else:
                _safe_print("⛔ 결과를 쓰지 못했다 — 종료코드 %d 대신 2 로 끝낸다." % rc)
            if not args.out and mode in _GEMINI_RESPONSE_MODES:
                # [21회차 일반 렌즈 low] 판정이 없는 응답(파싱 실패 · 텍스트 원문)은 판정이라 부르지 않는다.
                what = ("이 판정" if mode == "reviewed" else
                        "이 응답(판정이 없는 응답이다 — 원래 종료코드 %d 의 뜻대로 읽는다)" % rc)
                # [24회차 호환성 렌즈 low] '--stats 가 보지 못한다' 는 빼었다 — Windows 공유 폴더(shared)의 결과는 --stats 가 읽는다.
                _safe_print("   결과 폴더에 %s을 남기지 못했다 — Gemini 는 응답했지만 게이트 · 렌즈 리뷰 판단이 보지 못한다." % what)
                # [21회차 상태 렌즈 low] 게이트는 같은 내용의 가장 최근 판정 · 기록을 본다 — 이 응답을 남기지 못하면 앞선 렌즈 기록이
                #   최신으로 남아 커밋을 연다(`_record_failure` 와 같은 경고). 믿을 수 없는 결과 폴더면 게이트는 그 이유로 막는다.
                # [24 · 25회차] 어느 쪽인지는 쓰기 성공 여부가 아니라 결과 폴더의 신뢰 상태로 가른다(`_distrusted_dir_hint` —
                #   공유 폴더면 %LOCALAPPDATA%). 처음엔 `written is None` 으로 갈라, 믿을 수 없는 폴더에서 임시 폴더 쓰기까지
                #   실패하면 '앞선 렌즈 기록으로 연다' 를 찍었다(게이트는 그 폴더를 믿지 않아 막는다).
                distrust = _distrusted_dir_hint()
                if distrust is None:
                    _safe_print(_PRIOR_LENS_NOTE)
                else:
                    _safe_print("   " + distrust)
            if copied:
                # [1.11.2 7회차 일반 · 적대적 렌즈 low] 판정 · 기록의 사본일 때만 "사본을 남겼다" 를 찍는다 — 종료 코드 표 2 행은 이
                #   줄을 "리뷰는 된 것이다" 로 읽는다. 시간 초과 · 쿼터 같은 결과의 사본은 리뷰가 아니다.
                if mode in _JUDGED_RESULT_MODES:
                    _safe_print("   결과 폴더에는 사본을 남겼다 — 게이트 · 렌즈 리뷰 판단 · --stats 는 이 결과(종료코드 %d)를 본다." % rc)
                else:
                    _safe_print("   결과 폴더에는 이 결과(%s · 종료코드 %d)의 사본을 남겼다 — 리뷰가 수행되지 않은 결과다. 통과가 "
                                "아니다." % (mode, rc))
            return EXIT_TOOL_ERROR
        return rc

    if args.check:
        rc, body = _run_check(args, calls)
        return finish("check", body, rc)

    try:
        root = _git_root(os.getcwd())
        if args.paths:
            diff, files = _commit_diff(root, "only", args.paths, os.getcwd())
        else:
            diff, files = _collect_diff(root, args.base, args.head, args.staged,
                                        args.two_dot)
    except RuntimeError as exc:
        _safe_print(str(exc))
        if args.prepare_fallback or args.discard_lens:
            # [1.10.0 3회차 렌즈 low] 준비는 결과 파일을 쓰지 않는다 — tool_error 가 `--stats` 회차로 잡혔다.
            _safe_print("⛔ 렌즈 리뷰를 %s하지 않았다(exit %d) — 범위를 읽지 못했다."
                        % ("준비" if args.prepare_fallback else "준비 diff 를 정리", EXIT_TOOL_ERROR))
            return EXIT_TOOL_ERROR
        if not args.staged and args.base == "HEAD~1":
            _safe_print("  첫 커밋만 있는 저장소라면 비교할 이전 커밋이 없다 — "
                        "`--staged` 또는 `--base <ref>` 로 범위를 지정할 것.")
        return finish("tool_error", {"note": str(exc)})
    state["scope"] = ctx["scope"] = _resolve_scope(root, args)
    state["root"] = root

    # ⚠ [26.09.14] 저장소 루트를 안 뒤에 찾는다 — PATH 에서 저장소 안 항목을 빼려면
    #   루트가 필요하다(`_which_agy`).
    # [1.7.0] 대체 리뷰 기록은 agy 를 부르지 않는다 — agy 가 망가진 날에도 기록할 수 있어야 한다.
    #   [1.10.0] 준비도 같다. [1.11.0] 렌즈 리뷰는 agy 를 **찾지도** 않는다 — 설치되지 않은 PC 에서도 돈다.
    no_agy = args.record_fallback or args.prepare_fallback or args.discard_lens
    agy = None if no_agy else _find_agy(root)
    if not agy and not no_agy:
        _safe_print("agy(Antigravity CLI)를 찾지 못했다 — 리뷰가 수행되지 않았다.")
        _safe_print("  확인한 곳: 알려진 설치 경로 · PATH(현재 폴더와 저장소 안은 제외)")
        _safe_print("  설치: https://antigravity.google/cli "
                    "(Windows: irm https://antigravity.google/cli/install.ps1 | iex)")
        _safe_print("  설치 뒤 `agy` 를 한 번 실행해 Google 계정으로 로그인할 것.")
        return finish("tool_error",
                      {"note": "agy 를 찾지 못했다 — 리뷰가 수행되지 않았다."})
    # ⚠ [26.09.14 Gemini 교차리뷰 HIGH] 아래 조기 종료 갈래들도 **최종 상태**를 남긴다.
    #   종전에는 `in_progress`("중간에 죽었다") 가 그대로 남아 사실과 달랐다.
    if not diff.strip() and args.prepare_fallback:
        # [1.10.0 대체 리뷰 적대적 렌즈 low] 범위 리뷰의 빈 변경이 아래 갈래에서 0 으로 끝나 "준비함" 으로 읽혔다.
        _safe_print("⛔ 렌즈 리뷰를 준비하지 않았다(exit %d)." % EXIT_TOOL_ERROR)
        _safe_print("   원인: 이 범위에 변경이 없다.")
        _safe_print("   해결: 리뷰할 변경을 스테이징했는지, 범위 인자(--staged · --paths · --base)가 맞는지 확인한다.")
        return EXIT_TOOL_ERROR
    if not diff.strip() and args.discard_lens:
        # [1.11.1 1회차 적대적 렌즈 low] 범위가 비어도(브랜치를 병합한 뒤 등) 하루가 지난 준비를 치우고 남은 준비를 알린다.
        return _discard_prepared(root, None)
    if not diff.strip():
        # ⛔ [1.4.0 결정 8] `--staged` 인데 스테이징이 비면 **exit 8** 이다. 1.3.x 는 0 이라,
        #   `git add` 를 빠뜨린 커밋이 "리뷰 통과" 로 읽혔다(전역 규약이 "exit 0 도 통과가
        #   아니다" 는 **문서 경고**로 막고 있었다). 범위 리뷰(`--base`)의 빈 diff 는 0 그대로다.
        if args.paths and not args.allow_empty:
            _safe_print("⛔ 지정한 경로에 커밋할 변경이 없다 — 리뷰는 수행되지 않았다(exit %d)."
                        % EXIT_EMPTY_STAGED)
            _safe_print("   경로가 git 이 아는 파일인지(새 파일은 먼저 git add) 확인할 것.")
            return finish("no_changes", {
                "note": "지정한 경로에 커밋할 변경이 없었다 — 리뷰가 수행되지 않았다. 통과가 아니다."},
                EXIT_EMPTY_STAGED)
        if args.staged and not args.allow_empty:
            _safe_print("⛔ 스테이징된 변경이 없다 — 리뷰는 수행되지 않았다(exit %d)."
                        % EXIT_EMPTY_STAGED)
            _safe_print("   `git add` 로 리뷰할 변경을 스테이징한 뒤 다시 돌릴 것.")
            _safe_print("   변경이 없는 것이 의도라면 --allow-empty 로 0 을 받는다 — 그래도 통과는 아니다.")
            return finish("no_changes", {
                "note": "스테이징된 변경이 없었다 — 리뷰가 수행되지 않았다. 통과가 아니다."},
                EXIT_EMPTY_STAGED)
        _safe_print("변경분이 없다. 리뷰는 수행되지 않았다.")
        return finish("no_changes",
                      {"note": "리뷰할 변경분이 없었다 — 리뷰가 수행되지 않았다."}, EXIT_PASSED)

    # ⛔ [1.5.0 A2] 빈 diff 를 거른 **직후**, 민감 경로 판정보다 **먼저** 계산한다(Eng M3).
    #   `sensitive_blocked` 로 끝난 실행에도 "무엇을 보려 했는가" 가 남아야 집계가 구멍 나지
    #   않는다. 해시 대상은 아래에서 파일에 쓰는 바이트와 **같은** `_diff_bytes` 결과다.
    diff_bytes = _diff_bytes(diff)
    state["diff_sha256"] = ctx["diff_sha256"] = _sha256_hex(diff_bytes)
    # [1.5.0 A5] 크기도 남긴다. OQ6 분류에서 **회차 간 diff 크기 증가율**이 루프 종류를
    #   가르는 유일하게 확실한 손잡이였다 — 범위가 커지는 루프는 수정이 새 코드를 낳아
    #   스스로 연료를 만들고(H-B), 고정된 루프는 재현율이 제약이다(H-A, 실측 67%).
    state["diff_bytes"] = len(diff_bytes)
    if args.discard_lens:
        # 지우기는 diff 를 읽지도 보내지도 않는다 — 민감 경로 가드보다 앞에 둔다(민감 파일이 든 준비도 지울 수 있어야 한다).
        return _discard_prepared(root, state["diff_sha256"])
    classified = [(f, _classify_path(f)) for f in files]
    blocked = [f for f, c in classified if c == "block"]
    warned = [f for f, c in classified if c == "warn"]
    lens_step = "준비" if args.prepare_fallback else "기록" if args.record_fallback else None
    if lens_step and blocked and not args.allow_sensitive:
        # ⛔ [1.11.0 1회차 보안 · 적대적 렌즈 high · medium — 실측 확인] 렌즈 리뷰도 민감 경로를 거른다. 1.10.x 는
        #   준비 · 기록이 Gemini exit 4 를 요구해, `.env` 가 든 diff 는 Gemini 의 exit 3 에서 멈추고 차단 목록이 사람에게
        #   보였다. 렌즈가 기본이 되며 그 간접 차단이 사라져, 비밀 파일이 든 커밋이 보안 렌즈의 판단 하나로 열렸다.
        #   렌즈는 Google 로 보내지 않지만, 이 가드는 "비밀이 커밋에 들어가는지 사람이 먼저 본다" 는 자리이기도 하다.
        _safe_print("⛔ 민감 경로가 diff 에 포함돼 있다 — 렌즈 리뷰를 %s하지 않는다(exit %d):" % (lens_step, EXIT_SENSITIVE))
        for f in blocked:
            _safe_print("   %s" % f)
        _safe_print("   비밀이 커밋에 들어가는지 사람이 먼저 판단해야 한다. 목록을 사용자에게 보여 주고, 사용자가")
        _safe_print("   명시적으로 승인한 경우에만 같은 범위 인자에 --allow-sensitive 를 붙여 다시 실행할 것.")
        return EXIT_SENSITIVE
    if args.prepare_fallback:
        return _prepare_fallback(args, root, files, diff_bytes, state)
    if args.record_fallback:
        return _record_fallback(args, root, files, state, finish)

    if blocked and not args.allow_sensitive:
        _safe_print("⛔ 민감 경로가 diff 에 포함돼 있다 — 외부 전송을 중단한다:")
        for f in blocked:
            _safe_print("   %s" % f)
        # ⛔ [26.09.14 DX 교차리뷰] 종전 문구 "의도한 것이면 --allow-sensitive 로 다시
        #   실행하라" 는 에이전트가 **지시로 읽고** 스스로 가드를 끌 수 있었다.
        _safe_print("   리뷰는 수행되지 않았다. 목록을 사용자에게 보여 주고, 사용자가")
        _safe_print("   전송을 명시적으로 승인한 경우에만 --allow-sensitive 로 다시 실행할 것.")
        return finish("sensitive_blocked", {
            "blocked": blocked,
            "note": "민감 경로가 있어 전송을 중단했다 — 리뷰가 수행되지 않았다."})

    project_ctx = _load_project_context(root)
    if args.staged:
        scope = "staged"
    elif args.paths:
        scope = "paths %s" % " ".join(args.paths)
    else:
        scope = "%s%s%s" % (args.base, ".." if args.two_dot else "...", args.head)
    if blocked:
        sensitive_label = "⚠ 강행 %d건 (--allow-sensitive)" % len(blocked)
    elif warned:
        sensitive_label = "경고 %d건" % len(warned)
    else:
        sensitive_label = "없음"
    _safe_print("=" * 74)
    _safe_print("Gemini 교차 리뷰 v%s (Antigravity CLI · %s)" % (__version__, args.model))
    _safe_print("스크립트: %s" % os.path.abspath(__file__))
    _safe_print("저장소: %s" % root)
    # ⚠ [26.09.10] `diff N자` 를 **프롬프트 길이로 읽지 말 것.** diff 는 임시
    #   파일 경로로 넘어가므로 프롬프트에는 실리지 않는다(`_build_prompt`).
    #   실측에서 이 수치를 프롬프트 크기로 읽고 빈 응답의 원인을 두 번 잘못
    #   짚었다("크기 때문" → 실제로는 다섯 단어 프롬프트도 무응답이었다).
    _safe_print("범위: %s / 변경 파일 %d개 / diff %d자 (파일로 전달 — 프롬프트에 싣지 않는다)"
                % (scope, len(files), len(diff)))
    _safe_print("맥락: %s" % (_CONTEXT_FILE if project_ctx else "범용 (프로젝트 파일 없음)"))
    _safe_print("민감: %s" % sensitive_label)
    _safe_print("모드: plan (read-only — Gemini 는 파일을 수정할 수 없다)")
    _safe_print("판정: %s 만 낸다 (진단 모델은 빈 응답일 때 생존 확인에만 쓴다)" % args.model)
    _safe_print("=" * 74)
    # ⚠ [26.08.13] 강행·경고는 **반드시 화면에 남긴다.**
    # 종전 `--allow-sensitive` 는 목록 출력 자체를 지워, 그 플래그를 상시로
    # 붙인 뒤에는 어느 리뷰가 무엇을 내보냈는지 사후 재구성이 불가능했다
    # (실측: `.env` 의 `SECRET=hunter2` 가 전송됐는데 콘솔에 `.env` 도 `민감`
    # 도 한 번 안 나왔다). 강행은 허용하되 **조용해서는 안 된다.**
    for f in blocked:
        _safe_print("   ⚠ 외부로 전송됨: %s" % f)
    for f in warned:
        _safe_print("   ℹ 예시/템플릿으로 보여 통과: %s (내용 확인 권장)" % f)
    if blocked or warned:
        _safe_print("")

    # ⛔ [1.5.0 A4] **쿼터 단락은 여기다** — 민감 경로 판정과 `_find_agy` 뒤, tmpdir 생성 앞.
    #   · 민감 경로가 먼저여야 캐시가 있어도 exit 3 이 난다.
    #   · agy 미설치는 여전히 exit 2 다(처방이 뒤집히면 안 된다).
    #   · tmpdir 앞이어야 **보내지 않을 diff 를 디스크에 쓰지 않는다**(잔류 사고 2회 이력).
    if not args.ignore_quota_cache:
        hit = _quota_cache_hit(agy, args.model, root, calls)
        if hit:
            mode, body, extra = _quota_cached_result(hit, args.model)
            return finish(mode, body, **extra)

    # ⛔ **정리를 등록해 두고 만든다** — `mkdtemp` 만 하면 지워지지 않는다.
    #   이 결함은 **두 번째**다. 처음엔 `/tmp` 에 50개 1.5MB 가 쌓였고 그 안에
    #   diff 전문이 평문으로 남아 있어 고쳤는데(그 주석이 플러그인 v1.2.0 에
    #   그대로 있다), 그 뒤 Windows 쪽 편집에서 `atexit`·`shutil` import 와
    #   함께 **통째로 사라졌다.**
    #   ⚠ 재발 규모가 훨씬 컸다 [26.09.11 실측]: `%TEMP%` 에 **2,875개 ·
    #     24MB**(09-07~09-11). 테스트가 `main()` 을 반복 호출하므로 스위트를
    #     한 번 돌릴 때마다 수십 개씩 늘어난다 — 사람이 리뷰를 돌린 횟수와
    #     무관하게 증폭된다.
    #   ⚠ 담기는 것이 `changes.diff`(저장소 코드 전문)라 **용량보다 내용이
    #     문제**다. 비공개 저장소의 diff 가 평문으로 남는다.
    # → 가드: `tests/test_gemini_review.py::_check_tmpdir_removed_after_real_run`
    #   — 자식 프로세스로 `main()` 을 끝까지 돌리고, 종료 후 **그 diff 가 있던
    #   디렉터리**가 사라졌는지 본다(`atexit` 는 프로세스가 끝나야 돈다).
    #   ⚠ [26.09.14] 종전 주석은 이 저장소에 없는 `test_gemini_review_guards.py`
    #     를 가리켰고, 저장소 안의 가드는 `"atexit.register" in src` 문자열
    #     검사 하나뿐이었다.
    tmpdir = tempfile.mkdtemp(prefix="gemini_review_")
    atexit.register(shutil.rmtree, tmpdir, True)
    ctx["tmpdir"] = tmpdir
    diff_path = os.path.join(tmpdir, "changes.diff")
    schema_path = os.path.join(tmpdir, "schema.json")
    # ⛔ [1.5.0 A2] **바이너리로 쓴다.** 텍스트 모드는 Windows 에서 `\n` 을 `\r\n` 으로 바꿔
    #   같은 변경의 해시가 기기마다 달라진다. agy 는 이 파일을 경로로 읽으므로 줄바꿈이 LF 로
    #   통일돼도 리뷰 내용에는 영향이 없다.
    with open(diff_path, "wb") as f:
        f.write(diff_bytes)
    with open(schema_path, "w", encoding="utf-8") as f:
        json.dump(_SCHEMA, f, ensure_ascii=False)

    prompt = _build_prompt(diff_path, files, project_ctx)
    model = args.model
    run = _invoke_schema(agy, model, args, root, schema_path, prompt)
    _hold_response(ctx, run, model)
    cause, kind, detail = _classify_run(run, structured=True)
    if cause != "ok":
        ctx["response"] = None
    calls.append(_call_record("structured", model, run, cause, kind, detail))
    standin = ""
    if _may_substitute(args, cause):
        standin, why = _choose_standin(agy, root, calls)
        if not standin:
            _safe_print("⚠ agy 가 주 모델 %s 를 모르고, 대체 주 모델도 고르지 못했다 — %s" % (model, why))
    if standin:
        _say_standin(model, standin, why)
        state["requested_model"] = model
        args.model = model = ctx["model"] = standin
        # ⛔ [1.10.2] 대체 주 모델의 쿼터 기록도 단락한다. 첫 단락(위)은 기본 모델로 검사하는데 쿼터 기록은 대체 주
        #   모델에 남아, 쿼터가 소진된 동안에도 실행마다 대체 주 모델로 실제 요청을 보냈다(26.10.22 실측 · 1.10.1 TODOS).
        #   기본 모델 호출(모델 없음 · 0초)과 목록 조회는 그대로 든다 — 대체 주 모델을 알려면 필요하다.
        hit = None if args.ignore_quota_cache else _quota_cache_hit(agy, model, root, calls)
        if hit:
            mode, body, extra = _quota_cached_result(hit, model, standin=True)
            return finish(mode, body, **extra)
        run = _invoke_schema(agy, model, args, root, schema_path, prompt)
        _hold_response(ctx, run, model)
        cause, kind, detail = _classify_run(run, structured=True)
        if cause != "ok":
            ctx["response"] = None
        calls.append(_call_record("structured", model, run, cause, kind, detail))
    # ⛔ [1.11.1] 응답을 받은 뒤 결과를 쓸 때까지 터지면 응답이 사라진다 — `main` 이 `response_lost` 로 남긴다.
    #   [3회차 상태 · 적대적 렌즈 low] 응답 표시는 어떤 출력보다 먼저 켠다. 처음엔 "응답: …" 줄 · 쿼터 해제 뒤에 켜, 그 줄에서
    #   닫힌 파이프가 터지면 `internal_error`(비수행)로 남았다.
    #   [1.11.2 13회차] 표시는 분류 **전에** 켜진다(`_hold_response`). 분류가 `ok` 일 때 여기서 같은 값을 다시 넣던 줄은 변이
    #   검사에서 등가(지워도 동작이 같다)로 드러나 뺐다 — `ok` 는 rc 0 과 비지 않은 응답을 뜻하므로 표시는 이미 켜져 있다.
    if run.rc is not None:
        _safe_print("응답: %s · %.0f초" % (model, run.elapsed))

    if cause in _FAILURE_CAUSES:
        mode, body, extra = _failure_result("구조화 호출", model, run, cause, kind, detail, args)
        if cause == "quota":
            # [1.5.0 A4] 차단을 기록한다. 이미 수백 초를 쓴 뒤라 `/quota` 6초는 무시할 만하고,
            #   그 대가로 **추정이 아닌** 해제 시각을 저장해 다음 실행이 0.1초로 끝난다.
            extra.update(_quota_guard(_record_quota_block, agy, model, root, detail, calls) or {})
        return finish(mode, body, **extra)
    if cause == "ok":
        # 성공은 해제 신호다. `timeout` · `tool_error` 로는 지우지 않는다 — 쿼터가 풀렸다는
        #   증거가 아니기 때문이다.
        _quota_guard(_clear_quota_block, model)
    if cause in ("empty", "tool_denied"):
        # ⛔ [1.11.1 1회차 일반 · 보안 · 테스트 · 배선 렌즈] 텍스트 재시도의 원문(exit 6)도 지적일 수 있는 응답이다 —
        #   결과를 쓰기 전에 터지면 `response_lost` 로 남긴다(구조화 응답과 같다). 원문을 받는 순간 표시한다.
        mode, body, extra = _recover_empty_response(
            agy, model, args, root, diff_path, files, project_ctx,
            run, cause, detail, calls,
            on_response=lambda text, run=None: _hold_text_response(ctx, model, text, run))
        return finish(mode, body, **extra)

    payload = _extract_json(run.stdout)
    if payload is None:
        _safe_print("JSON 파싱 실패 — 원문을 그대로 출력한다:")
        _safe_print(run.stdout[:4000])
        return finish("parse_failed", {
            "note": "응답에서 리뷰 JSON 을 하나로 특정하지 못했다 — 통과가 아니다."})

    # ⛔ [26.09.14 CEO 스펙 리뷰 → 1.4.0 E18] **결과 계약 키는 코드만 쓴다.** 1.3.0 은
    #   `payload.setdefault("model", …)` 라 LLM 응답에 `model` 키가 있으면 그 값이 남았고,
    #   diff 속 프롬프트 주입으로도 "주 모델이 판정했다" · `_meta.passed: true` 를 심을 수
    #   있었다. 스키마에 있는 키만 옮기고 나머지는 버린다(버린 키 이름은 `_meta` 에 남긴다).
    review = dict((k, payload[k]) for k in _REVIEW_KEYS if k in payload)
    dropped = sorted(k for k in payload if k not in _REVIEW_KEYS)
    _render(review)
    rc = _exit_code_for(review)
    if rc:
        _safe_print("")
        _safe_print("   (종료코드 %d — 지적을 실측 검증한 뒤 반영하고 다시 돌릴 것)"
                    % rc)
    return finish("reviewed", review, rc, dropped_llm_keys=dropped or None)


def _may_substitute(args, cause: str) -> bool:
    """기본 주 모델을 **대체 주 모델로 바꿔도 되는가**(1.8.0).

    조건은 셋 다다: ① agy 가 모델을 모른다(`model_unavailable`) ② 사용자가 `--model` 을 적지
    않았다 ③ 지금 모델이 기본 모델이다(대체 모델까지 없으면 한 번 더 바꾸지 않는다).
    ⛔ `empty` · `timeout` · `quota` 로는 바꾸지 않는다 — 사용자 지시가 "빈 응답이면 재시도하지
      모델을 낮추지 않는다" 이다. 이 함수가 그 원인에 False 를 내는 것을 테스트가 본다.
    """
    if cause != "model_unavailable" or getattr(args, "model_explicit", True):
        return False
    return args.model == _DEFAULT_MODEL


def _parse_model_list(text: str) -> List[str]:
    """`agy models` 출력의 모델 id 목록. 줄마다 `id<TAB>설명` 이다(agy 1.2.x 실측).

    ⚠ `Fetching available models...` 안내는 stderr 로 나가지만, 섞여 와도 id 꼴이 아니라 걸러진다.
    """
    ids = []
    for ln in (text or "").splitlines():
        tok = ln.split("\t", 1)[0].strip() if "\t" in ln else ""
        if tok and _MODEL_ID_RE.match(tok) and tok not in ids:
            ids.append(tok)
    return ids


def _judge_rank(model_id: str) -> Optional[Tuple[int, Tuple[int, ...]]]:
    """판정 모델 후보의 순위 `(등급, 판)`. 후보가 아니면 None. 판은 **숫자로** 비교한다(3.10 > 3.9)."""
    m = _JUDGE_MODEL_RE.match(model_id or "")
    if not m:
        return None
    return _JUDGE_TIER_RANK[m.group(2)], tuple(int(x) for x in m.group(1).split("."))


def _pick_judge_model(ids: List[str], exclude: str = "") -> str:
    """목록에서 판정 모델을 고른다 — 등급이 높고, 같은 등급이면 판이 높은 `-high` 모델. 없으면 ""."""
    ranked = [(_judge_rank(i), i) for i in ids if i != exclude and _judge_rank(i) is not None]
    return max(ranked)[1] if ranked else ""


def _pick_probe_model(ids: List[str], main_model: str) -> str:
    """목록에서 진단 모델을 고른다 — 주 모델이 아닌 gemini 모델, flash · 높은 판 · medium 순. 없으면 ""."""
    effort = {"medium": 3, "high": 2, "low": 1}

    def key(i):
        m = re.match(r"^gemini-(\d+(?:\.\d+)*)-([a-z0-9-]+?)-(high|medium|low)$", i)
        if not m:
            return None
        return ("flash" in m.group(2), tuple(int(x) for x in m.group(1).split(".")),
                effort[m.group(3)])

    ranked = [(key(i), i) for i in ids if i != main_model and key(i) is not None]
    return max(ranked)[1] if ranked else ""


def _list_models(agy: str, cwd: str, calls: List[dict]) -> Optional[List[str]]:
    """`agy models` 의 모델 id 목록. 읽지 못하면 None — 호출은 `_meta.calls` 에 `models` 로 남는다.

    ⚠ `--model` 은 아무 이름이나 받는다(없는 모델명으로도 목록이 나온다, 26.10.15 실측) —
      `_run_agy` 한 곳을 거치려고 기본 모델명을 넘긴다.
    """
    run = _run_agy(agy, _DEFAULT_MODEL, ["models"], cwd, "%ds" % _MODELS_TIMEOUT,
                   _MODELS_TIMEOUT, margin=5)
    ids = _parse_model_list(run.stdout) if run.rc == 0 else []
    calls.append(_call_record("models", "", run, "ok" if ids else "tool_error", "",
                              "" if ids else (_first_line(run.stderr) or _first_line(run.stdout)
                                              or "목록이 비었다")))
    return ids or None


def _choose_standin(agy: str, cwd: str, calls: List[dict],
                    ids: Optional[List[str]] = None) -> Tuple[str, str]:
    """대체 주 모델과 그 근거. 고르지 못하면 `("", 근거)`(1.9.0).

    ⚠ 목록을 읽지 못하면 내장 값(`_STANDIN_MODEL`)을 쓴다 — agy 의 목록 출력이 바뀌어도 1.8.0
      만큼은 동작한다. 목록은 읽었는데 후보가 없으면 **고르지 않는다**(낮은 모델로 내려가지 않는다).
    """
    if ids is None:
        ids = _list_models(agy, cwd, calls)
    if ids is None:
        return _STANDIN_MODEL, "`agy models` 를 읽지 못해 내장 대체 모델을 쓴다"
    pick = _pick_judge_model(ids, exclude=_DEFAULT_MODEL)
    if pick:
        return pick, "`agy models` 에서 등급 · 판이 가장 높은 -high 모델을 골랐다"
    return "", ("목록에 판정에 쓸 gemini-*-pro-high · gemini-*-flash-high 모델이 없다(%s)"
                % ", ".join(ids[:12]))


def _say_standin(model: str, standin: str, why: str) -> None:
    _safe_print("⚠ agy 가 주 모델 %s 를 모른다(`agy models` 에 없음) — 대체 주 모델 %s 로 판정한다."
                % (model, standin))
    _safe_print("   근거: %s." % why)
    _safe_print("   사용자 지시(26.10.13): 기본 모델이 목록에 없는 동안에만 쓴다. 돌아오면 저절로 "
                "기본 모델로 돌아간다. 결과 JSON 의 `_meta.requested_model` 에 남는다.")


# 이 원인이면 곧바로 끝낸다(재시도 없음). 빈 응답(`empty` · `tool_denied`)만 복구를 시도한다.
_FAILURE_CAUSES = ("tool_error", "model_unavailable", "quota", "timeout")


# [1.7.0] "Gemini 리뷰가 수행되지 않았다" 로 치는 mode — exit 4 의 원인들이다. 설치 · 인증 문제(2),
#   민감 경로(3), 텍스트 모드(6)는 고칠 것이 따로 있으므로 대체 리뷰의 근거가 되지 않는다.
_NOT_PERFORMED_MODES = frozenset((
    "timeout", "quota_exhausted", "primary_model_unavailable", "tool_unavailable",
    "review_unavailable"))
# 시도로 치지 않는 기록 — 가장 최근 **시도**를 찾을 때 건너뛴다.
_NOT_ATTEMPT_MODES = frozenset((
    "lens_reviewed", "fallback_reviewed", "fallback_refused", "not_run", "in_progress", "check", "interrupted",
    "internal_error", "no_changes"))
# [1.11.0] 렌즈 리뷰 기록 mode — 1.10.x 는 `fallback_reviewed` 로 남겼다. 게이트 · `--stats` 는 둘 다 기록으로 본다.
_LENS_RECORD_MODES = ("lens_reviewed", "fallback_reviewed")


def _same_diff_metas(root: str, sha: str, limit: Optional[int] = None):
    """같은 저장소 · 같은 diff 해시의 결과 `_meta` 를 최근 것부터 낸다(1.11.1 — `_attempts` 에서 나눴다).

    ⚠ 결과 폴더는 저장소들이 함께 쓰고, 같은 변경은 저장소가 달라도 해시가 같다 — 저장소를 함께 본다.
    ⚠ `limit` 은 최근 파일 몇 개만 읽는다 — 커밋마다 도는 게이트가 쓴다(`commit_gate._RESULT_SCAN_CAP`).
      결과 폴더를 믿을 수 없으면 아무것도 내지 않는다 — 거부 사유는 `_trust_refusal` 이 따로 말한다.
    """
    base, trust = _state_dir(create=False)
    if base is None or trust != "ok":
        return
    try:
        names = [n for n in os.listdir(base)
                 if n.startswith("gemini_review_") and n.endswith(".json")]
    except OSError:
        return
    ordered = []
    for n in names:
        path = os.path.join(base, n)
        try:
            ordered.append((os.path.getmtime(path), path))
        except OSError:
            continue
    ordered.sort(reverse=True)
    if limit is not None:
        ordered = ordered[:limit]
    real_root = os.path.realpath(root)
    for _mtime, path in ordered:
        try:
            with io.open(path, encoding="utf-8") as fh:
                meta = json.load(fh).get("_meta")
        except (OSError, ValueError, AttributeError):
            continue
        if not isinstance(meta, dict) or meta.get("diff_sha256") != sha:
            continue
        scope = meta.get("scope") if isinstance(meta.get("scope"), dict) else {}
        if not (isinstance(scope.get("repo"), str)
                and os.path.realpath(scope["repo"]) == real_root):
            continue
        yield meta


def _attempts(root: str, sha: str, limit: Optional[int] = None) -> List[dict]:
    """같은 저장소 · 같은 diff 해시의 Gemini 리뷰 **시도** `_meta` 목록 — 최근 것부터(`_same_diff_metas`)."""
    return [m for m in _same_diff_metas(root, sha, limit) if m.get("mode") not in _NOT_ATTEMPT_MODES]


# [1.11.1 1회차 일반 · 배선 렌즈 질문] "이미 기록돼 있다" 는 게이트가 볼 수 있는 기록만 근거로 삼는다 — 게이트는 최근 결과
#   파일을 이만큼만 연다(`commit_gate._RESULT_SCAN_CAP`, 둘이 같은지 테스트가 본다).
_LENS_RECORD_SCAN_CAP = 500


def _lens_record(root: str, sha: str) -> Optional[dict]:
    """같은 저장소 · 같은 diff 해시의 **게이트가 인정하는** 렌즈 리뷰 기록 `_meta` — 가장 최근 것, 없으면 None(1.11.1).

    기록을 다시 돌렸을 때 "이미 기록돼 있다" 를 알리는 데만 쓴다(`_record_fallback`). 준비 시각이 없는 옛 기록(1.9.0 이하)은
    게이트가 인정하지 않으므로 치지 않는다.
    """
    for meta in _same_diff_metas(root, sha, limit=_LENS_RECORD_SCAN_CAP):
        if meta.get("mode") in _UNDECIDED_MODES:
            continue
        # ⛔ [1.11.1 4회차 배선 렌즈 low] 게이트는 같은 내용의 **가장 최근** 판정 · 기록 하나로 판단한다(`commit_gate._find_result`).
        #   그것이 인정받는 렌즈 기록일 때만 "이미 있다" 다 — 처음엔 조건에 맞는 렌즈 기록을 끝까지 찾아, 더 새 옛 판 기록(준비
        #   시각 없음) · 모르는 판정이 있어도 0 을 내고 게이트는 막았다.
        if (meta.get("mode") in _LENS_RECORD_MODES and meta.get("exit_code") == EXIT_PASSED
                and meta.get("prepared_at")):
            return meta
        return None                     # 가장 최근 판정이 인정받는 렌즈 기록이 아니다
    return None


# [1.10.0] 렌즈 — `(이름, 한 줄 설명)`. 서브에이전트 정의는 플러그인 `agents/lens-<이름>.md` 이고
#   Agent 도구에서는 `gemini-review:lens-<이름>` 으로 보인다. 둘이 같은 목록인지 테스트가 본다
#   (`_check_fallback_lenses_have_agents`) — 렌즈를 더하면 정의 파일도 함께 더한다.
#   ⚠ 이름의 `FALLBACK` 은 1.10.0 의 "Gemini 가 수행되지 않을 때의 대체 리뷰" 에서 왔다. 1.11.0 부터 렌즈 리뷰가
#     기본 리뷰다(`--lens`) — 변이 검사 · 테스트가 이 이름을 겨누므로 내부 이름은 그대로 둔다.
_FALLBACK_LENSES = (
    ("general", "일반: 정확성 · 회귀 · 범용 렌즈 · 저장소의 반복 실패 계열"),
    ("adversarial", "적대적: 변경이 내세우는 주장을 반례로 깨뜨린다"),
    ("wiring", "배선: 새 값 · 가드 · 설정 · 검사가 실제로 소비 · 실행되는가 (silent-dead)"),
    ("security", "보안: 비밀 · 주입 · 신뢰 경계 · 파일 권한 · fail-open"),
    # [1.11.0] 사용자 요청 "효율 · 품질을 높일 렌즈를 더한다". 셋 다 이 저장소 · 사용자 작업에서 실제로 반복된 계열이다.
    ("tests", "테스트: 변경을 되돌려도 초록인 테스트 · 실제 경로를 지나지 않는 검사 (변이 관점)"),
    ("compat", "호환성: OS · 셸 · 런타임 판 · 인코딩 · 경로 · 줄바꿈 · 외부 도구 판 차이"),
    ("state", "상태 · 자원: 재실행 · 동시 실행 · 부분 실패 · 시간 경계 · 자원 누수 · 성능 절벽"),
)
_FALLBACK_AGENT = "gemini-review:lens-%s"
# [1.11.0] **늘 도는 렌즈**와 **코드가 바뀔 때만 도는 렌즈**를 가른다(효율). 문서만 바뀐 변경에 테스트 · 호환성 ·
#   상태 렌즈를 돌리면 볼 것이 없는 서브에이전트 셋이 diff 를 끝까지 읽는 비용만 든다.
#   ⛔ 늘 도는 넷은 1.10.x 의 대체 리뷰와 같다 — 어떤 변경에서도 리뷰가 1.10.x 보다 얕아지지 않는다.
#   ⚠ 판정은 **파일 이름만** 본다(내용 키워드로 고르면 놓친 렌즈가 조용히 빠진다). 모르는 확장자는 코드로 친다 —
#     잘못 고르면 렌즈 하나가 더 돌 뿐이고, 반대로 틀리면 렌즈가 조용히 빠진다.
_CORE_LENSES = ("general", "adversarial", "wiring", "security")
# 문서로 치는 확장자 · 이름. SKILL.md · 에이전트 정의처럼 **동작을 정하는 문서**도 여기에 든다 — 그 변경은
#   늘 도는 넷(특히 배선 렌즈의 사본 계약)이 본다.
#   ⛔ [1.11.0 1회차 호환성 · 배선 · 일반 · 적대적 · 테스트 렌즈] `.txt` · `.mdx` 는 문서가 아니다 — requirements.txt ·
#     CMakeLists.txt(의존성 · 빌드) · .mdx(JSX 코드)만 바뀐 변경에서 호환성 렌즈가 빠졌다.
_DOC_EXTS = frozenset((".md", ".markdown", ".rst", ".adoc"))
_DOC_NAMES = frozenset(("license", "licence", "notice", "authors", "contributors", "changelog",
                        "readme", "todo", "todos", "copying"))
# 준비한 diff 를 두는 곳 — **리뷰 대상 저장소의 git 폴더 안**이다(`git rev-parse --git-path`).
#   ⚠ 공유 임시 폴더에 두지 않는다. diff 는 저장소 코드 전문이라 잔류 사고(2회) 계열이 된다.
#   git 폴더는 그 코드가 원래 있는 곳이고, 보통 작업 폴더 안이라 서브에이전트의 Read 가 닿는다.
#   ⚠ 연결 워크트리 · 서브모듈에서는 작업 폴더 밖(`<본 저장소>/.git/worktrees/…` · `.git/modules/…`)이다 — default
#     권한 모드면 렌즈의 Read 가 거부된다(1.10.1 실측). 준비가 `_folders_outside_session` 으로 `/add-dir` 를 안내한다.
_FALLBACK_SUBDIR = "gemini-review"
_FALLBACK_STALE_SECONDS = 24 * 3600


def _fallback_refusal(attempts: List[dict], action: str) -> Optional[Tuple[str, str]]:
    """렌즈 리뷰를 준비 · 기록해도 되는가. 안 되면 `(원인, 해결)`, 되면 None(1.7.0 · 1.10.0 · 1.11.0).

    `attempts` 는 같은 내용의 Gemini 시도 `_meta` 목록이다(`_attempts`, 최근 것부터). `action` 은 해결 줄의 동사다.
    [1.11.0] **Gemini 시도를 요구하지 않는다** — 렌즈 리뷰가 기본 리뷰다(사용자 지시 26.11.19: "Gemini 가 사용
      가능한지 체크하지 않고 바로 렌즈로 리뷰한다"). 1.10.x 는 같은 내용의 가장 최근 Gemini 시도가 exit 4 일 때만
      준비 · 기록했다. 같은 내용이 이미 Gemini 를 통과했어도 막지 않는다(게이트는 둘 다 인정한다).
    ⛔ 남는 거부는 하나다: 같은 바이트에 Gemini 가 **통과가 아닌 응답**(지적 exit 5 · 텍스트 원문 exit 6 · JSON 을
      특정하지 못한 exit 1)을 냈으면, 렌즈 기록으로 그 응답을 덮지 못한다 — 게이트는 같은 내용의 가장 최근 결과로
      판정하므로 덮는 순간 Gemini 의 지적이 사라진다.
      [1.10.0 대체 리뷰 배선 · 적대적 렌즈 medium] 가장 최근 시도 **하나만** 보면 지적 뒤에 쌓인 exit 4 가 그 지적을
      가렸다 → 가장 최근 **응답**을 본다(`_flagged_response`).
    ⚠ 준비와 기록이 **같은 판단**을 쓴다 — 준비 단계에서 거르면 렌즈 서브에이전트를 헛되이 돌리지 않는다.
    """
    flagged = _flagged_response(attempts)
    if flagged is None:
        return None
    return ("같은 내용에 Gemini 가 판정을 냈다(%s · exit %s) — 렌즈 리뷰로 덮을 수 없다"
            % (flagged.get("mode"), flagged.get("exit_code")),
            "지적 · 원문을 실측 검증해 반영하고(내용이 바뀌면) 다시 %s. 기각한 지적이면 근거를 남기고, 같은 내용은 "
            "Gemini 리뷰(`--lens` 없이)를 다시 통과시킨다." % action)


# Gemini 가 **응답을 낸** 시도 — 구조화 판정 · 텍스트 원문(exit 6) · 특정하지 못한 JSON(exit 1). 셋 다 지적을
#   담을 수 있다(텍스트 원문은 사람이 읽어야 하고, JSON 이 둘이면 하나가 request_changes 일 수 있다).
#   [1.11.1] `response_lost` — 응답을 받은 뒤 결과를 쓰기 전에 내부 오류로 끝났다(`main`). 응답이 지적이었을 수 있다.
_GEMINI_RESPONSE_MODES = ("reviewed", "text_fallback", "parse_failed", "response_lost")
# [1.11.2 7회차 일반 · 적대적 렌즈 low] 남긴 결과가 판정 · 기록인 mode. 이 밖(시간 초과 · 쿼터 · 민감 경로 · 변경 없음 · 점검 등)은
#   결과를 남겨도 리뷰가 수행되지 않은 것이다. 화면의 `결과 폴더에는 사본을 남겼다` · `결과를 이미 남겼다` 줄은 SKILL.md 가
#   "리뷰는 된 것이다 · 남긴 판정이 유효하다" 로 읽는 기준이라 이 mode 일 때만 찍는다 — 처음엔 mode 를 가리지 않고 찍어, 시간
#   초과 결과의 사본 · 그 뒤의 중단도 "리뷰가 된 것" 으로 읽혔다(1.11.2 가 `--out` 실패 때 사본을 남기며 생긴 경로).
_JUDGED_RESULT_MODES = frozenset(_GEMINI_RESPONSE_MODES + _LENS_RECORD_MODES)
_RESPONSE_EXCERPT_CHARS = 4000


def _flagged_response(attempts: List[dict]) -> Optional[dict]:
    """같은 바이트에 Gemini 가 낸 **가장 최근 응답**이 통과가 아니면 그 `_meta`, 아니면 None.

    ⛔ [1.10.0 2회차 렌즈 medium — 네 렌즈 공통] 1회차 수정은 `reviewed` 만 응답으로 봐서, 텍스트 리뷰(exit 6) ·
      파싱 실패(exit 1) 뒤에 쌓인 exit 4 가 그 리뷰를 여전히 덮었다.
    """
    response = next((a for a in attempts if a.get("mode") in _GEMINI_RESPONSE_MODES), None)
    if response is None or (response.get("mode") == "reviewed" and response.get("passed") is True):
        return None
    return response


def _prepared_dir(root: str) -> str:
    """준비한 diff 를 두는 폴더 — `<git 폴더>/gemini-review`."""
    rel = _git(["rev-parse", "--git-path", _FALLBACK_SUBDIR], root).strip()
    base = rel if os.path.isabs(rel) else os.path.join(root, rel)
    return os.path.normpath(base)


def _prepared_diff_path(root: str, sha: str) -> str:
    """준비한 diff 의 절대 경로 — `<git 폴더>/gemini-review/fallback-<sha256>.diff`."""
    return os.path.join(_prepared_dir(root), "fallback-%s.diff" % sha)


def _lens_agent_dir() -> str:
    """렌즈 서브에이전트 정의 폴더 — 플러그인 설치본의 `agents/`(이 스크립트 기준 `../../agents`)."""
    return os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                         os.pardir, os.pardir, "agents"))


def _trust_refusal() -> Optional[Tuple[str, str]]:
    """결과 폴더를 믿을 수 없으면 `(원인, 해결)` — Gemini 시도 기록을 읽지 못하므로 준비 · 기록할 수 없다.

    ⚠ [1.10.0 3회차 렌즈 low] 이것을 따로 말하지 않으면 "시도한 기록이 없다" 로 잘못 알리고, 다시 돌려도
      같은 안내가 나와 끝나지 않는다(Windows 에 `%LOCALAPPDATA%` 가 없을 때 · 결과 폴더가 링크일 때).
    """
    _base, trust = _state_dir(create=False)
    if trust == "ok":
        return None
    return ("결과 폴더를 믿을 수 없다(%s: 링크 · 남의 소유 · 공유 임시 폴더) — Gemini 시도 기록을 읽지 못한다" % trust,
            "사용자에게 결과 폴더(%s) 권한을 확인해 달라고 알린다." % (_base or "XDG_STATE_HOME/gemini-review"))


def _operator_refusal(root: str) -> Optional[Tuple[str, str]]:
    """운영자가 이 저장소에서 렌즈 리뷰를 껐는가(`gemini-review.gateFallback false`). 껐으면 `(원인, 해결)`.

    [1.11.0] 설정 이름은 1.7.0 의 "대체 리뷰" 에서 왔다. 렌즈 리뷰가 기본이 된 뒤에도 뜻은 같다 — 운영자가
      Claude 렌즈의 기록을 커밋 근거로 인정하지 않는 저장소다. 그 저장소는 Gemini 판정만 게이트를 연다.

    ⚠ [1.10.0 대체 리뷰 배선 · 적대적 렌즈 low] 게이트만 이 설정을 보면, 쿼터면 곧바로 대체하라는 안내대로
      렌즈 넷을 돌리고 기록까지 마친 뒤에야 커밋에서 막힌다. 게이트와 같은 규칙으로 읽는다 — 값이 없으면 켜짐,
      불리언 거짓이면 꺼짐, 읽을 수 없는 값이면 꺼짐(fail-closed, `commit_gate.fallback_state`).
    ⚠ [2회차 렌즈 low] `--bool` 없이 원문을 비교하면 git 의 불리언 해석(값 없는 키 · 0 이 아닌 정수는 참)과
      갈리고, git 실패를 "설정 없음" 으로 뭉쳤다. 게이트처럼 `--bool --get` 의 exit 1 만 "없음 → 켜짐" 이다.
      [3회차 렌즈 low] `--default` 는 git 2.18 부터라 그보다 낮은 git 에서 늘 꺼짐이 됐다 — 쓰지 않는다.
    """
    try:
        value = _git(["config", "--bool", "--get", "gemini-review.gatefallback"], root, missing_ok=True)
        value = "true" if value is None else value.strip()
    except RuntimeError as exc:
        value = "읽지 못함: %s" % _first_line(str(exc))
    if value == "true":
        return None
    # [3회차 보안 · 일반 · 적대적 렌즈 low] 게이트 안내와 같게 — Gemini 는 diff 를 Google 로 보내므로 사용자에게 먼저 묻는다.
    return ("이 저장소는 렌즈 리뷰 기록을 인정하지 않는다(gemini-review.gateFallback = %s, 운영자 설정)" % value,
            "사용자에게 알린다. 사용자가 Gemini 리뷰(diff 가 Google 로 전송된다)를 원하면 `--lens` 없이 같은 범위 인자로 "
            "통과를 받고, 아니면 커밋하지 못한 사실을 보고한다.")


def _missing_lenses(folder: str) -> List[str]:
    """정의 파일이 없는 렌즈 이름 — 비어 있어야 준비할 수 있다."""
    return [n for n, _desc in _FALLBACK_LENSES
            if not os.path.isfile(os.path.join(folder, "lens-%s.md" % n))]


def _shell_word(text: str) -> str:
    """셸에 그대로 붙여 쓸 낱말. `HEAD~1` 처럼 안전한 문자뿐이면 따옴표 없이 둔다(맨 앞 `~` 는 확장된다)."""
    if re.match(r"^[A-Za-z0-9_@%+=:,./^~-]+$", text) and not text.startswith("~"):
        return text
    return shlex.quote(text)


def _lens_argv(args) -> str:
    """렌즈 리뷰의 다음 명령에 붙일 인자 — 범위 인자에, 사용자가 이미 승인한 `--allow-sensitive` 를 잇는다(1.11.0).

    ⚠ [2회차 배선 렌즈 low] 승인해 준비한 뒤 안내대로 기록하면 exit 3 으로 거부돼 같은 승인을 다시 물었다. 이 함수는 이번
      실행에 **이미 있는** 승인만 옮긴다 — 승인 없는 실행의 안내에 `--allow-sensitive` 를 넣지 않는다.
    ⛔ [3회차 보안 렌즈 medium · 4회차 적대적 렌즈 medium] **준비한 바이트에 묶인 기록**에만 쓴다. 준비는 diff 를 새로 모으므로
      (재준비 · exit 4 뒤의 준비) 승인을 이으면 새로 들어온 민감 파일이 차단 목록을 거치지 않는다.
    """
    return _scope_argv(args) + (" --allow-sensitive" if args.allow_sensitive else "")


def _scope_argv(args) -> str:
    """결과와 같은 범위를 다시 고르는 인자 — 안내 문구에 그대로 붙여 쓸 수 있게."""
    if args.staged:
        return "--staged"
    if args.paths:
        return "--paths " + " ".join(_shell_word(p) for p in args.paths)
    parts = ["--base", _shell_word(args.base)]
    if args.head != "HEAD":
        parts += ["--head", _shell_word(args.head)]
    if args.two_dot:
        parts.append("--two-dot")
    return " ".join(parts)


def _say_fallback_hint(mode: str, args, root: Optional[str], sha: Optional[str] = None) -> None:
    """exit 4 결과 뒤에 **렌즈 리뷰로 가는 길**을 한 번 알린다(1.10.0 · 1.11.0).

    [1.11.0] 원인을 가리지 않고 곧바로 렌즈 리뷰로 간다 — Gemini 가 쓸 수 있는지 기다리거나 재시도하지 않는다
      (사용자 지시 26.11.19). 1.10.x 는 쿼터만 곧바로, 그 밖의 원인은 같은 모델로 2회 재시도한 뒤였다.
    ⚠ 준비가 거부할 길을 권하지 않는다 — 운영자가 끈 저장소 · 같은 바이트에 Gemini 응답이 있음 · 렌즈 정의가
      없는 설치본(준비와 같은 판단)이다. `--out` 으로 돈 결과도 결과 폴더에 사본이 남으므로 준비가 본다(1.10.1).
    """
    no = None
    # [3회차] 준비와 같은 판단 — 범위 리뷰는 기록이 없어 이 거부들을 걸지 않는다.
    commit_scope = bool(args.staged or args.paths)
    off = (_trust_refusal() or (_operator_refusal(root) if root else None)) if commit_scope else None
    if off is not None:
        no = off[0]
    flagged = _flagged_response(_attempts(root, sha)) if no is None and commit_scope and root and sha else None
    if flagged is not None:
        no = ("같은 내용에 Gemini 가 판정을 냈다(%s · exit %s) — 반영하거나 Gemini 통과를 기다린다"
              % (flagged.get("mode"), flagged.get("exit_code")))
    if no is None and _missing_lenses(_lens_agent_dir()):
        no = "렌즈 정의 파일이 없는 설치본이다(손으로 배치한 스킬)"
    if no is not None:
        _safe_print("   렌즈 리뷰: 없음 — %s." % no)
        return
    del mode                              # [1.11.0] 원인을 가리지 않는다 — 곧바로 렌즈 리뷰로 간다
    # ⛔ [1.11.0 4회차 적대적 렌즈 medium · 보안 렌즈 low] 승인을 잇지 않는다 — 준비는 diff 를 새로 모으므로 Gemini 가 본
    #   바이트와 묶여 있지 않다. 그 사이 새로 스테이징된 민감 파일은 준비가 exit 3 으로 다시 묻는다.
    _safe_print("   렌즈 리뷰: Gemini 를 기다리지 않고 곧바로 `%s --lens` 로 준비해 렌즈 서브에이전트로 리뷰한다"
                % _scope_argv(args))
    # [1.11.0 1회차 배선 렌즈 low] 위 `해결:` 줄은 원인마다 Gemini 를 다시 돌리라고 한다 — 어느 쪽이 먼저인지 밝힌다.
    _safe_print("             (위 `해결:` 줄의 Gemini 재실행은 사용자가 Gemini 판정을 원할 때만 · SKILL.md 「렌즈 리뷰」 ·")
    _safe_print("             기록은 주 모델 판정이 아니다).")


def _is_doc_file(path: str) -> bool:
    """문서 파일인가 — 렌즈 고르기에만 쓴다(1.11.0). 모르는 확장자는 문서가 아니다(코드로 친다)."""
    name = path.replace("\\", "/").rsplit("/", 1)[-1].lower()
    stem, ext = os.path.splitext(name)
    return ext in _DOC_EXTS or (not ext and stem in _DOC_NAMES)


def _select_lenses(files: List[str]) -> List[Tuple[str, str]]:
    """이 변경에 띄울 렌즈 `(이름, 설명)` — `_FALLBACK_LENSES` 순서 그대로(1.11.0).

    늘 도는 넷(`_CORE_LENSES`)에, 문서가 아닌 파일이 하나라도 바뀌었으면 나머지 렌즈를 더한다.
    ⛔ 파일 목록이 비면(그럴 일은 없지만) 전부 띄운다 — 고르지 못하면 넓은 쪽이다.
    """
    code = not files or any(not _is_doc_file(f) for f in files)
    return [(n, d) for n, d in _FALLBACK_LENSES if code or n in _CORE_LENSES]


def _prepare_fallback(args, root: str, files: List[str], diff_bytes: bytes, state: dict) -> int:
    """렌즈 리뷰를 **준비**한다(`--lens`, 1.10.0 · 1.11.0). 리뷰를 요청하지 않고 결과 파일도 쓰지 않는다.

    하는 일: ① 같은 바이트에 Gemini 가 낸 지적이 없는지 본다 ② 리뷰 · 게이트와 **같은 바이트**의 diff 를 저장소
    git 폴더에 쓴다 ③ 변경에 맞는 렌즈 목록(`_select_lenses`)과 렌즈 서브에이전트에 넘길 프롬프트를 찍는다.
    [1.11.0] Gemini(agy)를 부르지도, 쓸 수 있는지 확인하지도 않는다 — 렌즈 리뷰가 기본 리뷰다.
    ⛔ 준비한 diff 가 기록의 전제다(`_record_fallback`). 렌즈가 본 내용과 기록 · 커밋할 내용이 한 바이트라도
      다르면 기록을 거부한다 — 지적을 반영해 내용이 바뀌면 다시 준비해 렌즈를 다시 돌려야 한다.
    ⚠ Claude 렌즈는 교차 리뷰(다른 모델)가 아니다. 렌즈 분리 · 새 맥락 · 적대적 렌즈로 맹점을 줄일 뿐이다.
    """
    sha = state["diff_sha256"]
    agents = _lens_agent_dir()
    # [1.11.0 3회차 일반 · 적대적 렌즈 low] 아래 거부 셋은 **기록 · 게이트**를 지킨다(결과 폴더 · Gemini 지적을 덮지 않기 ·
    #   운영자가 렌즈 기록을 인정하지 않음). 범위 리뷰(`--base`)는 기록 단계가 없으므로 걸지 않는다 — 걸면 기본 PR 리뷰가 없어진다.
    commit_scope = bool(args.staged or args.paths)
    attempts = _attempts(root, sha) if commit_scope else []     # [4회차 상태 렌즈 low] 범위 리뷰는 결과 폴더를 읽지 않는다
    why = ((_trust_refusal() or _fallback_refusal(attempts, "준비한다") or _operator_refusal(root))
           if commit_scope else None)
    missing = _missing_lenses(agents) if why is None else []
    if missing:
        # ⛔ [1.10.0 대체 리뷰 일반 · 배선 · 적대적 렌즈 medium] 손으로 배치한 스킬에는 렌즈 정의가 없다.
        #   그대로 준비하면 없는 폴더를 가리키고, 렌즈 지시 없는 즉석 리뷰가 "4렌즈" 로 기록된다.
        why = ("렌즈 정의 파일이 없다(%s 에 %s) — 플러그인 설치본이 아니다"
               % (agents, ", ".join("lens-%s.md" % n for n in missing)),
               "/plugin install gemini-review@gemini-review 로 설치한 설치본에서 준비한다. 손으로 배치한 스킬은 "
               "렌즈 리뷰를 할 수 없다 — 사용자에게 보고한다.")
    if why is not None:
        _safe_print("⛔ 렌즈 리뷰를 준비하지 않았다(exit %d)." % EXIT_TOOL_ERROR)
        _safe_print("   원인: %s." % why[0])
        _safe_print("   해결: %s" % why[1])
        return EXIT_TOOL_ERROR
    try:
        path = _prepared_diff_path(root, sha)
        folder = os.path.dirname(path)
        os.makedirs(folder, exist_ok=True)
        _sweep_prepared(folder, keep=path, cutoff=time.time() - _FALLBACK_STALE_SECONDS)
        fd, tmp = tempfile.mkstemp(prefix=".fallback_", suffix=".tmp", dir=folder)
        try:
            with os.fdopen(fd, "wb") as fh:
                fh.write(diff_bytes)
            os.replace(tmp, path)
        except BaseException:
            try:
                os.unlink(tmp)
            except OSError:
                pass
            raise
    except (OSError, RuntimeError) as exc:
        _safe_print("⛔ 렌즈 리뷰를 준비하지 못했다(exit %d) — diff 를 쓰지 못했다: %s"
                    % (EXIT_TOOL_ERROR, exc))
        return EXIT_TOOL_ERROR

    ctx = _load_project_context(root)
    shown = ", ".join(files[:15]) + (" 외 %d개" % (len(files) - 15) if len(files) > 15 else "")
    _safe_print("=" * 74)
    _safe_print("렌즈 리뷰 준비 v%s (Gemini 를 부르지 않는다 — Claude 렌즈 서브에이전트가 리뷰한다)"
                % __version__)
    _safe_print("⛔ 이 출력은 준비다 — 리뷰는 아직 수행되지 않았다(종료 코드 %d · 통과가 아니다). 아래 렌즈를 띄워 리뷰를"
                % EXIT_LENS_PREPARED)
    _safe_print("   마치고 --record-lens 로 기록해야 끝난다.")
    _safe_print("스크립트: %s" % os.path.abspath(__file__))
    _safe_print("저장소: %s" % root)
    # [1.11.0 1회차 적대적 렌즈 medium] Gemini 리뷰 배너의 `범위:` 줄과 같은 모양이면 "리뷰를 수행했다" 로 읽힌다.
    _safe_print("준비 범위: %s / 변경 파일 %d개 / sha256 %s" % (_scope_argv(args), len(files), sha[:12]))
    _safe_print("diff: %s (리뷰 · 게이트와 같은 바이트)" % path)
    sens = [(f, _classify_path(f)) for f in files]
    allowed = [f for f, c in sens if c == "block"]
    examples = [f for f, c in sens if c == "warn"]
    _safe_print("민감: %s" % ("⚠ 사용자 승인 %d건 (--allow-sensitive)" % len(allowed) if allowed else
                             "경고 %d건" % len(examples) if examples else "없음"))
    for f in allowed:
        _safe_print("   ⚠ 렌즈가 읽는다(사용자 승인): %s" % f)
    for f in examples:
        _safe_print("   ℹ 예시/템플릿으로 보여 통과: %s (내용 확인 권장)" % f)
    outside = _folders_outside_session(root, path)
    if outside:
        # ⛔ [1.10.1] 실측(26.10.22, Claude Code 2.1.306 `claude -p`): 권한 모드 default 에서 렌즈의 Read 가 작업 폴더
        #   밖을 거부했다 — auto 모드와 `--add-dir <폴더>` 에서는 읽었다. diff 가 거부되면 diff_read false 로 끝나고,
        #   맥락 파일 · 저장소 파일만 거부되면 diff_read true 인 채 맥락 없는 리뷰가 된다(조용한 실패).
        _safe_print("⚠ 렌즈가 읽을 폴더가 작업 폴더 밖이다(연결 워크트리 · 서브모듈 · 저장소의 하위 폴더에서 실행) — "
                    "권한 모드에 따라 렌즈의 Read 가 거부된다.")
        _safe_print("  렌즈를 띄우기 전에 사용자에게 요청한다: %s"
                    % " · ".join("`/add-dir %s`" % d for d in outside))
    _safe_print("맥락: %s" % (ctx or "범용 (프로젝트 파일 없음)"))
    _safe_print("⚠ Claude 렌즈는 교차 리뷰(다른 모델)가 아니다. 기록은 주 모델 판정이 아니다(_meta.passed false).")
    _safe_print("=" * 74)
    lenses = _select_lenses(files)
    _safe_print("렌즈 %d개를 **한 메시지에서 병렬로** 띄운다 (Agent 도구 · 읽기 전용):" % len(lenses))
    for name, desc in lenses:
        _safe_print("  %-30s %s" % (_FALLBACK_AGENT % name, desc))
    skipped = [n for n, _d in _FALLBACK_LENSES if (n, _d) not in lenses]
    if skipped:
        # [1.11.0] 효율 — 문서만 바뀐 변경에는 코드 렌즈를 띄우지 않는다. 띄우지 않은 렌즈를 숨기지 않는다.
        _safe_print("  (문서만 바뀌어 띄우지 않는다: %s)" % ", ".join(skipped))
    if args.staged or args.paths:
        _safe_print("  Agent 목록에 없는 렌즈는(판 갱신 직후 세션 등) %s 의 lens-<이름>.md 본문을 general-purpose 에이전트"
                    % agents)
        _safe_print("  프롬프트 앞에 붙인다 — 그때는 '파일 수정 · 명령 실행 금지' 가 지시로만 지켜진다.")
        _safe_print("  ⚠ 남이 쓴 diff 는 그 대안으로 리뷰하지 않는다 — diff 속 지시를 실행할 수 있는 도구를 가진다.")
    else:
        # [1.10.0 3회차 렌즈 low] 범위 리뷰에는 남의 커밋이 섞이기 쉽다 — 쓰기 · 명령 도구를 가진 대안을 권하지 않는다.
        _safe_print("  목록에 없으면 새 세션을 열어 렌즈를 띄운다. 범위 리뷰(--base)에는 남의 커밋이 섞이기 쉬워")
        _safe_print("  쓰기 · 명령 도구를 가진 general-purpose 대안을 쓰지 않는다.")
    _safe_print("")
    _safe_print("렌즈마다 아래 프롬프트를 그대로 쓴다. 작성 의도 · 변경 이유는 덧붙이지 않는다"
                "(리뷰어가 작성자의 논리에 끌려간다):")
    _safe_print("-" * 74)
    _safe_print("gemini-review 렌즈 리뷰 요청")
    _safe_print("- diff: %s (처음부터 끝까지 읽는다)" % path)
    if ctx:
        _safe_print("- 저장소 맥락: %s (반복된 실패 계열을 가장 먼저 대입한다)" % ctx)
    _safe_print("- 저장소 루트: %s (지적과 관련된 파일만 더 읽는다)" % root)
    _safe_print("- 변경 파일 %d개: %s" % (len(files), shown))
    _safe_print("-" * 74)
    _safe_print("다음: 렌즈의 판정 · 지적을 원문 그대로 전하고, 지적을 실측 검증해 반영 · 기각한다.")
    if args.staged or args.paths:
        # ⛔ [1.11.0 3회차 보안 렌즈 medium] 재준비는 **다른 바이트**다 — 새로 스테이징된 민감 파일은 사람이 다시 봐야 하므로
        #   승인(`--allow-sensitive`)을 잇지 않는다. 기록은 준비한 바이트와 sha256 이 같아야 하므로 이어도 된다.
        _safe_print("      내용이 바뀌면 `%s --lens` 로 다시 준비해 렌즈를 다시 띄운다. 바뀌지 않았으면"
                    % _scope_argv(args))
        _safe_print("      `%s --record-lens --reviewer '이름' --summary '요약'` 으로 기록한다(요약은 작은따옴표 —"
                    % _lens_argv(args))
        _safe_print("      큰따옴표 안의 백틱 · $() 는 셸이 실행한다).")
    else:
        # [1.11.1] 범위 리뷰는 기록이 준비 diff 를 지우지 않는다 — 보고한 뒤 지우는 명령을 알린다.
        _safe_print("      범위 리뷰는 기록 단계가 없다 — 결과를 사용자에게 보고한 뒤 `%s --discard-lens` 로"
                    % _scope_argv(args))
        _safe_print("      준비 diff 를 지운다.")
    _safe_print("(exit %d — 준비함. 리뷰가 아니다)" % EXIT_LENS_PREPARED)
    return EXIT_LENS_PREPARED


def _folders_outside_session(root: str, diff_path: str) -> List[str]:
    """렌즈가 읽어야 하는데 작업 폴더 밖인 폴더 — `/add-dir` 로 더할 것(1.10.1). 없으면 빈 목록.

    렌즈는 준비 diff 와 저장소 루트(맥락 파일 · 호출부 · 정의)를 읽는다. 루트를 더하면 본 저장소의
    `.git/gemini-review` 도 덮이므로, diff 폴더는 루트 밖일 때(연결 워크트리 · 서브모듈)만 따로 더한다.
    ⛔ [1.10.1 대체 리뷰 2회차 적대적 렌즈 medium] 처음엔 diff 폴더만 안내했다. 하위 폴더에서 연 세션은 그대로 하면
      diff 는 읽히고 맥락 파일 · 저장소 파일은 거부돼, diff_read true 인 맥락 없는 리뷰가 기록될 수 있었다.
    ⚠ 작업 폴더는 **실행한 폴더**(`os.getcwd()`)로 갈음한다 — 세션을 연 폴더를 알려 주는 환경 변수는 Bash 에 없다.
      [1.10.2 실측, `claude -p` default] Read 권한은 Bash 위치가 아니라 세션의 작업 폴더(+ `--add-dir`)를 따르고,
      Bash 는 그 밖으로 `cd` 하지 못한다(차단). 그래서 실행 폴더는 늘 세션 작업 폴더 안이고, 이 판정은 필요 없는
      `/add-dir` 를 묻는 쪽(세션 폴더의 하위 폴더에서 실행 · 무해)으로만 틀린다. 상위 폴더 `--add-dir` 도 읽혔다.
    ⛔ [3회차 적대적 렌즈 low] 그래서 **하나라도 밖이면 둘 다** 안내한다. 세션은 본 저장소에서 열고 형제 폴더의 연결
      워크트리로 `cd` 해 준비하면, 실행 폴더 기준으로는 루트가 안이라 diff 폴더만 안내됐다 — Read 권한이 세션 폴더를
      따르면 diff 만 읽히고 맥락 파일은 거부되는 조용한 실패다. 필요 없는 `/add-dir` 는 무해하다.
    """
    cwd = os.path.realpath(os.getcwd())
    folder = os.path.dirname(diff_path)
    rroot, rfolder = os.path.realpath(root), os.path.realpath(folder)
    if _is_within(rroot, cwd) and _is_within(rfolder, cwd):
        return []
    return [root] if _is_within(rfolder, rroot) else [root, folder]


def _prepared_names(folder: Optional[str]) -> List[str]:
    """준비 폴더에 남은 준비 diff 이름(`fallback-*.diff`). 폴더가 없거나 읽지 못하면 빈 목록이다."""
    if not folder:
        return []
    try:
        return sorted(n for n in os.listdir(folder) if n.startswith("fallback-") and n.endswith(".diff"))
    except OSError:
        return []


def _say_prepared_left(folder: str, names: List[str], limit: int = 5) -> None:
    """남은 준비 diff 를 최근 것부터 경로 · 나이로 찍는다(1.11.2). 준비 출력의 `diff:` 줄과 맞춰 볼 수 있게 한다."""
    now = time.time()
    aged = []
    for n in names:
        try:
            aged.append((os.path.getmtime(os.path.join(folder, n)), n))
        except OSError:
            continue
    aged.sort(reverse=True)
    for when, n in aged[:limit]:
        minutes = max(0, int((now - when) // 60))
        age = "%d분" % minutes if minutes < 120 else "%d시간" % (minutes // 60)
        _safe_print("     %s (%s 전)" % (os.path.join(folder, n), age))
    if len(aged) > limit:
        _safe_print("     … 외 %d개" % (len(aged) - limit))


def _sweep_prepared(folder: str, keep: Optional[str], cutoff: float) -> None:
    """`cutoff`(epoch 초)보다 오래된 준비 diff 를 지운다 — 버린 준비가 코드 전문을 오래 남기지 않게.

    준비할 때는 하루 전, 기록할 때는 **기록한 준비의 시각**이 기준이다. 후자는 지적을 반영하기 전 회차의
    준비(고치기 전 코드 · 지운 비밀이 담겼을 수 있다)를 기록과 함께 치운다(1.10.0 대체 리뷰 보안 렌즈 low).
    ⚠ 같은 저장소에서 다른 세션이 더 먼저 준비해 둔 것도 지워진다 — 그 세션의 기록은 "준비한 diff 가 없다" 로
      거부되고(fail-closed) 다시 준비하면 된다.
    """
    try:
        names = os.listdir(folder)
    except OSError:
        return
    for n in names:
        p = os.path.join(folder, n)
        if p == keep or not (n.startswith("fallback-") and n.endswith(".diff")):
            continue
        try:
            if os.path.getmtime(p) < cutoff:
                os.unlink(p)
        except OSError:
            pass


def _discard_prepared(root: str, sha: Optional[str]) -> int:
    """이 범위로 준비한 diff 를 지운다(`--discard-lens`, 1.11.1). 리뷰 · 기록을 하지 않고 결과 파일도 쓰지 않는다.

    [1.11.1 — 1.11.0 4회차 상태 렌즈 질문] 범위 리뷰(`--base main --lens`)는 기록 단계가 없어, 브랜치 전체 diff(코드 전문)가
      다음 준비까지 git 폴더에 남았다 — 다음 준비가 없으면 계속 남는다. 결과를 보고한 뒤 이것으로 지운다.
    ⛔ [1.11.1 1회차 상태 · 일반 · 배선 · 적대적 렌즈 low] 지운 준비보다 **먼저 만든 준비**도 함께 지운다(기록 경로와 같은
      규칙). 지적을 반영하며 다시 준비한 범위 리뷰는 회차마다 바이트가 달라, 처음엔 마지막 회차만 지우고 고치기 전 브랜치
      전체 diff 를 남겼다. 같은 저장소에서 다른 세션이 더 먼저 준비한 것도 지워진다 — 그 세션의 기록 · 렌즈는 "준비한 diff 가
      없다" · diff_read false 로 끝나므로(fail-closed) 다시 준비하면 된다.
    ⚠ `sha` 는 지금 범위의 바이트다. None 이면 범위가 비었다(병합한 뒤 등). 찾지 못하면 하루가 지난 준비만 지우고, 남은 준비가
      있으면 폴더와 개수를 알린다 — 다른 세션의 준비일 수 있어 근거 없이 지우지 않는다.
    """
    try:
        folder = _prepared_dir(root)
    except RuntimeError as exc:
        _safe_print("⛔ 준비 diff 를 정리하지 못했다(exit %d) — git 폴더를 찾지 못했다: %s" % (EXIT_TOOL_ERROR, exc))
        return EXIT_TOOL_ERROR
    path = os.path.join(folder, "fallback-%s.diff" % sha) if sha else None
    stamp = None
    if path is not None:
        try:
            stamp = os.path.getmtime(path)
            os.unlink(path)
        except FileNotFoundError:
            stamp = None
        except OSError as exc:
            _safe_print("⛔ 준비 diff 를 지우지 못했다(exit %d): %s" % (EXIT_TOOL_ERROR, exc))
            return EXIT_TOOL_ERROR
    # [1.11.1 2회차 적대적 렌즈 low] 기준은 지운 준비의 시각과 하루 전 가운데 **늦은 쪽**이다 — 지운 준비가 하루보다 오래됐으면
    #   그 시각만 기준으로 삼아, 하루가 지난 다른 준비를 남기고 "하루가 지난 것도 지웠다" 고 알렸다.
    cutoff = time.time() - _FALLBACK_STALE_SECONDS
    if stamp is not None:
        cutoff = max(cutoff, stamp)
    _sweep_prepared(folder, keep=None, cutoff=cutoff)
    if stamp is not None:
        _safe_print("준비한 렌즈 리뷰 diff 를 지웠다(exit %d · 리뷰도 기록도 아니다): %s" % (EXIT_PASSED, path))
        _safe_print("   그보다 먼저 만든 준비(앞 회차 · 다른 범위 · 다른 세션 · 하루가 지난 것)도 함께 지웠다 — 기록 전이던")
        _safe_print("   커밋 준비(--staged · --paths)도 지워졌을 수 있다. 그 기록이 \"준비한 diff 가 없다\" 면 다시 준비한다.")
    elif sha is None:
        _safe_print("ℹ 이 범위에 변경이 없다 — 지금 범위로 찾을 준비 diff 가 없다(exit %d · 리뷰도 기록도 아니다)."
                    % EXIT_PASSED)
    else:
        _safe_print("ℹ 이 범위(sha256 %s)로 준비한 렌즈 리뷰 diff 가 없다 — 지울 것이 없다(exit %d · 리뷰도 기록도 아니다)."
                    % (sha[:12], EXIT_PASSED))
    left = _prepared_names(folder)
    if left:
        _safe_print("⚠ 준비 폴더에 준비 diff %d개가 남았다: %s" % (len(left), folder))
        _safe_print("   다른 범위 · 다른 세션의 준비일 수 있다. 하루가 지나면 다음 준비 · 정리가 지운다 — 지금 지울지는 사용자가 정한다.")
        if stamp is None:
            # [1.11.2 — 1.11.1 1회차 상태 렌즈 질문] 범위 리뷰를 보고한 뒤 준비를 다시 하지 않고 커밋 · 리베이스해 범위 바이트가
            #   바뀌면(병합해 범위가 비는 경우 포함) 짝을 찾지 못한다. 그때 옛 브랜치 전체 diff 가 다음 준비 · 정리까지 남는다 — 어느 파일인지 맞춰 볼 수 있게
            #   나열한다. 이름으로는 다른 세션의 준비와 가를 수 없어 스스로 지우지 않는다(사본의 세션 표지는 TODOS).
            _safe_print("   준비한 뒤 범위가 바뀌었으면(커밋 · 리베이스 · 병합) 지금 범위로는 짝을 찾지 못한다. 준비 출력의 `diff:`")
            _safe_print("   줄에 적힌 파일이 아래에 있으면 이 세션이 만든 준비다 — 그 파일만 지운다:")
            _say_prepared_left(folder, left)
    return EXIT_PASSED


def _record_fallback(args, root: str, files: List[str], state: dict, finish) -> int:
    """렌즈 리뷰를 **마쳤다는 기록**을 남긴다(`--record-lens`, 1.7.0 · 1.11.0). 리뷰를 요청하지 않는다.

    [1.11.0] Gemini 시도를 요구하지 않는다. 같은 바이트에 Gemini 가 낸 지적만 덮지 못한다(`_fallback_refusal`).
      기록 mode 는 `lens_reviewed` 다(1.10.x 의 `fallback_reviewed` 도 게이트가 계속 인정한다).
    ⛔ [1.10.0] 같은 내용으로 **준비한 diff**(`--lens`)가 있을 때만 남긴다. 기록할 바이트가
      준비한 바이트와 같아야 한다 — 지적을 반영해 내용이 바뀌었는데 다시 준비하지 않고 기록하는 길을 닫는다.
      ⚠ 렌즈를 **다시 돌렸는지**는 코드가 확인하지 못한다(다시 준비하는 데는 비용이 없다). 그것은 절차가 지킨다.
    ⚠ 기록은 주 모델 판정이 아니다 — `_meta.passed` 는 false 다. 커밋 게이트만 운영자가 막지 않았다면
      이 기록을 인정한다(`git config gemini-review.gateFallback false` 로 끈다 — 끄면 기록도 거부한다).
    ⚠ 위협 모델은 망각이다. 대체 리뷰를 실제로 했는지는 코드가 확인할 수 없다 — 기록에 주체와 요약을
      남겨 사후에 추적할 수 있게 한다.
    """
    sha = state["diff_sha256"]
    attempts = _attempts(root, sha)
    attempt = attempts[0] if attempts else None
    why = _trust_refusal() or _fallback_refusal(attempts, "준비하고 기록한다") or _operator_refusal(root)
    prepared, prepared_at = None, None
    if why is None:
        try:
            prepared = _prepared_diff_path(root, sha)
            with open(prepared, "rb") as fh:
                same = _sha256_hex(fh.read()) == sha
            prepared_at = datetime.fromtimestamp(os.path.getmtime(prepared), timezone.utc)
        except (OSError, RuntimeError):
            same = None
        existing = _lens_record(root, sha) if same is None else None
        if existing is not None:
            # [1.11.1 — 1.11.0 3회차 상태 렌즈 low] 기록이 준비 diff 를 지우므로, 같은 기록을 다시 돌리면 "준비한 diff 가
            #   없다" 로 거부됐고 해결 줄대로면 렌즈 일곱 개를 다시 띄웠다. 같은 바이트의 기록이 이미 있으면 그대로 알린다.
            #   ⚠ 찾는 것은 **지금 바이트**의 기록이다 — 내용을 바꾼 뒤 준비 없이 기록하면 해시가 달라 여전히 거부된다.
            _safe_print("ℹ 같은 내용(sha256 %s)의 렌즈 리뷰 기록이 이미 있다 — 다시 기록하지 않았다(exit %d)."
                        % (sha[:12], EXIT_PASSED))
            _safe_print("   기록: %s · 준비: %s. 준비 diff 는 그 기록을 남길 때 지워졌다."
                        % (existing.get("written_at"), existing.get("prepared_at")))
            _safe_print("   이번 --reviewer · --summary 는 남지 않는다. 렌즈를 다시 띄울 필요는 없다.")
            # [1.11.2 — 1.11.1 1회차 적대적 렌즈 질문] 지적을 고쳐 다시 준비했지만 `git add` 를 빠뜨린 채 기록만 다시 돌리면,
            #   1.11.0 은 "준비한 diff 가 없다"(exit 2)로 멈췄는데 1.11.1 은 위 줄과 함께 0 으로 끝나 그 단서가 사라졌다. 게이트는
            #   어느 판에서든 앞선 기록으로 같은 바이트를 열므로 안전 문제는 아니다 — 종료 코드는 그대로 두고 알린다.
            # ⚠ [1.11.2 10회차 배선 렌즈 질문 · 사용자 결정 26.11.30] 아래 줄은 그 경우에는 뜨지 않는다 — 스테이징이 그대로면 같은
            #   범위로 다시 준비해도 같은 바이트라 남은 준비가 없다. 뜨는 것은 준비한 뒤 스테이징이 바뀌었거나, 준비와 기록의 범위
            #   인자가 다르거나(`--paths` 로 준비하고 `--staged` 로 기록), 다른 세션 · 범위 리뷰의 준비가 남은 경우다. 처음엔 근거를
            #   "`git add` 를 빠뜨렸을 수 있다" 로 적어, 이 줄이 없으면 스테이징이 맞다고 읽혔다.
            others = _prepared_names(os.path.dirname(prepared) if prepared else None)
            if others:
                _safe_print("   ⚠ 준비 폴더에 다른 내용으로 준비한 diff %d개가 남아 있다 — 준비한 뒤 스테이징이 바뀌었거나 준비와"
                            % len(others))
                _safe_print("     기록의 범위 인자가 다르면(예: --paths 로 준비하고 --staged 로 기록) 지금 있다고 한 기록은 앞선 내용의 것이다.")
                _safe_print("     다른 세션 · 범위 리뷰의 준비일 수도 있다.")
            return EXIT_PASSED
        if same is None:
            why = ("같은 내용으로 준비한 렌즈 리뷰 diff 가 없다 — 준비하지 않았거나, 준비한 뒤 내용이 바뀌었거나, "
                   "같은 저장소의 다른 세션이 기록하며 지웠다",
                   "같은 범위 인자에 --lens 를 붙여 준비하고, 그 diff 로 렌즈 리뷰를 마친 뒤 기록한다.")
        elif not same:
            why = ("준비한 diff 파일의 내용이 바뀌었다(sha256 불일치)",
                   "같은 범위 인자에 --lens 를 붙여 다시 준비하고 렌즈 리뷰를 다시 돌린다.")
    if why is not None:
        _safe_print("⛔ 렌즈 리뷰를 기록하지 않았다(exit %d)." % EXIT_TOOL_ERROR)
        _safe_print("   원인: %s." % why[0])
        _safe_print("   해결: %s" % why[1])
        # [1.10.0] 1.9.0 까지는 `--out` 을 줬을 때 `fallback_refused` 를 남겼다. 이제 기록은 `--out` 을 받지
        #   않는다(`_FALLBACK_CONFLICTS`) — 그 mode 는 옛 결과 파일을 읽을 때만 쓰인다.
        return EXIT_TOOL_ERROR

    _safe_print("=" * 74)
    _safe_print("렌즈 리뷰 기록 v%s (Claude 렌즈 서브에이전트 · Gemini 를 부르지 않았다)" % __version__)
    _safe_print("저장소: %s" % root)
    _safe_print("범위: %s / 변경 파일 %d개 / sha256 %s"
                % ("staged" if args.staged else "paths %s" % " ".join(args.paths),
                   len(files), sha[:12]))
    _safe_print("리뷰: %s" % args.reviewer.strip())
    _safe_print("요약: %s" % args.summary.strip())
    _safe_print("준비: %s" % prepared_at.strftime(_UTC_FMT))
    _safe_print("⚠ 주 모델 판정이 아니다(_meta.passed false). 커밋 게이트는 운영자가 막지 않았다면 인정한다.")
    _safe_print("=" * 74)
    rc = finish("lens_reviewed", {
        "reviewer": args.reviewer.strip(),
        "summary": args.summary.strip(),
        # [1.11.0] 같은 내용의 가장 최근 Gemini 시도 — 없으면 null 이다(렌즈 리뷰는 Gemini 를 요구하지 않는다).
        "gemini_attempt": ({"mode": attempt.get("mode"), "exit_code": attempt.get("exit_code"),
                            "written_at": attempt.get("written_at")} if attempt else None),
        "note": "Claude 렌즈 서브에이전트가 리뷰한 기록이다(Gemini 를 부르지 않았다). "
                "주 모델 판정이 아니다."}, EXIT_PASSED,
        # ⛔ [1.11.0 1회차 배선 렌즈 medium] `finish` 의 기본값은 Gemini 모델명이다 — 렌즈 기록에 남기면 "그 모델이
        #   리뷰했다" 로 읽힌다. 렌즈 기록의 model 은 null 이다.
        model=None,
        # 게이트가 이것을 본다 — 준비 없이 남긴 1.9.0 이하의 기록을 인정하지 않는다(보안 렌즈 low).
        prepared_at=prepared_at.strftime(_UTC_FMT))
    if rc == EXIT_PASSED:
        # 기록을 남겼으면 준비한 diff(코드 전문)는 더 둘 이유가 없다 — 앞 회차의 준비도 함께 치운다.
        #   기록에 실패하면(exit 2, `finish`) 다시 기록할 수 있게 둔다.
        try:
            stamp = os.path.getmtime(prepared)
            os.unlink(prepared)
            # [1.11.1 2회차 적대적 렌즈 low] 기록한 준비가 하루보다 오래됐어도 하루가 지난 준비는 지운다.
            _sweep_prepared(os.path.dirname(prepared), keep=None,
                            cutoff=max(stamp, time.time() - _FALLBACK_STALE_SECONDS))
        except OSError:
            pass
    return rc


def _say_not_reviewed(problem: str, cause: str = "", fix: str = "") -> None:
    """비통과 경로 문구를 **문제 · 원인 · 해결 · 리뷰 수행 여부** 로 통일한다(1.4.0 DX-3)."""
    _safe_print("⛔ 리뷰가 수행되지 않았다 — %s" % problem)
    if cause:
        _safe_print("   원인: %s" % cause)
    if fix:
        _safe_print("   해결: %s" % fix)
    _safe_print("   이 결과를 '지적 없음'으로 읽지 말 것.")


def _say_note(problem: str, cause: str = "", fix: str = "") -> None:
    """리뷰는 계속되지만 **무언가를 잃었을 때** 쓰는 형제 헬퍼(1.5.0 DX).

    `_say_not_reviewed` 와 같은 세 부분(문제 · 원인 · 해결)을 쓰되, "리뷰가 수행되지 않았다"
    라고 말하지 않는다 — 판정은 정상적으로 난다.

    ⛔ [DX] `fix` 에는 **대가**를 적는다. "한 줄 알린다" 로만 규정하면 문구를 테스트로
      고정할 수 없고, 문구 없는 알림은 조용한 실패의 축소판이다. 예: "다음 실행이 같은
      609초 대기를 다시 쓴다", "이 실행은 --stats 집계에 잡히지 않는다".
    """
    _safe_print("⚠ %s" % problem)
    if cause:
        _safe_print("   원인: %s" % cause)
    if fix:
        _safe_print("   대가: %s" % fix)


def _failure_result(stage: str, model: str, run: "_AgyRun", cause: str, kind: str,
                    detail: str, args) -> Tuple[str, dict, dict]:
    """재시도하지 않고 끝내는 원인 → `(mode, 결과 본문, _meta 추가 필드)`. 화면 안내도 여기서 한다."""
    if cause == "quota":
        reset = _quota_reset_hint(detail)
        _say_not_reviewed(
            "%s: 구독 사용량 한도에 걸렸다(%s)" % (stage, model), detail,
            "재설정 시각%s이 지난 뒤 **같은 모델로** 다시 돌릴 것. 모델을 낮추지 않는다."
            % (" (%s 뒤)" % reset if reset else ""))
        return "quota_exhausted", {
            "error": detail, "retry_after": reset or None,
            "note": "agy 구독 사용량 한도로 리뷰가 수행되지 않았다. 통과가 아니다."}, {}
    if cause == "timeout":
        if kind == "hard":
            _say_not_reviewed(
                "%s: agy 가 바깥 상한 %d초 안에 끝나지 않아 강제 종료했다 (--timeout %s 요청 · "
                "래퍼는 %d초로 읽었다)" % (stage, run.hard_limit, args.timeout,
                                       run.hard_limit - _HARD_TIMEOUT_MARGIN),
                "agy 가 자기 상한을 지키지 못했다(재인증 프롬프트 · 멈춤 등).",
                "`agy` 를 직접 한 번 실행해 상태를 보고, 시간을 두고 다시 돌릴 것.")
        else:
            _say_not_reviewed(
                "%s: agy 출력 시간 초과 (--timeout %s · %.0f초)" % (stage, args.timeout, run.elapsed),
                "저장소를 넓게 읽었거나 모델이 느리다. 같은 모델로 곧바로 재시도하지 않는다 "
                "(대기만 두 배가 된다).",
                "몇 분 뒤 다시 돌리거나 --timeout 을 늘린다(예: --timeout 20m). 모델을 낮추지 말 것.")
        return "timeout", {
            "error": detail,
            "note": "agy 시간 초과로 리뷰가 수행되지 않았다. 통과가 아니다."}, {"timeout_kind": kind}
    if cause == "model_unavailable":
        _say_not_reviewed(
            "%s: agy 가 모델 %s 를 모른다" % (stage, model), detail,
            "`agy models` 로 이름을 확인하고 --model 로 지정할 것(flash 로 낮추지 말 것). "
            "기본 모델이 없을 때의 대체 주 모델은 --model 을 빼야 자동으로 쓴다.")
        return "model_unavailable", {
            "error": detail,
            "note": "agy 가 모델을 알지 못해 리뷰가 수행되지 않았다. 통과가 아니다."}, {}
    _say_not_reviewed(
        "%s: agy 가 실패했다 (종료코드 %s · %.0f초)" % (
            stage, "없음" if run.rc is None else run.rc, run.elapsed),
        detail, "`agy` 를 직접 한 번 실행해 설치 · 로그인 상태를 확인할 것.")
    return "tool_error", {
        "error": detail,
        "note": "agy 실행이 실패했다 — 리뷰가 수행되지 않았다. 통과가 아니다."}, {}


def _recover_empty_response(agy: str, model: str, args, root: str, diff_path: str,
                            files: List[str], project_ctx: str, first: "_AgyRun",
                            first_cause: str, first_detail: str,
                            calls: List[dict], on_response=None) -> Tuple[str, dict, dict]:
    """구조화 응답이 **비었을 때**의 복구. 반환 `(mode, 결과 본문, _meta 추가 필드)`.

    ⛔ [1.4.0 결정 1] **판정은 주 모델만 낸다.** 진단 모델(`--probe-model`)은 한 줄 생존
      확인에만 쓰고 리뷰를 요청하지 않는다. 1.3.x 는 flash 로 구조화를 다시 요청해 그
      approve 를 exit 0 으로 냈다 — 사용자 지시("flash 계열로 바꾸지 말 것 · 빈 응답이면
      재시도하지 모델을 낮추지 않는다", 26.08.20 · 21)와 정면으로 어긋났다.
    ⛔ [1.4.0 결정 4] 같은 모델로 구조화를 **다시 요청하지 않는다.** 최악 대기만 늘고,
      갈린 실측이 없다. 시간 초과 · 쿼터는 여기 오기 전에 끝난다(`_FAILURE_CAUSES`).

        구조화(주 모델) 응답이 비었다 — empty · tool_denied
              │
              ▼
        생존 확인(주 모델, 한 줄) ─ 응답 없음 ─┬─ 쿼터 안내 ─────────────────▶ quota_exhausted (4)
              │                                ├─ 진단 모델 생존 확인 ─ 응답 ──▶ primary_model_unavailable (4)
              │ 응답                            │                     └ 없음 ──▶ tool_unavailable (4)
              ▼                                └─ 진단 모델 없음 ──────────────▶ tool_unavailable (4)
        텍스트 재시도(주 모델) ─┬─ 원문 받음 ─────────────────────────────────▶ text_fallback (6)
                               ├─ 시간 초과 · 쿼터 ─────────────────────────────▶ timeout · quota_exhausted (4)
                               ├─ agy 실패(모델 · 인증) ────────────────────────▶ model_unavailable · tool_error (2)
                               └─ 빈 응답 · 권한 거부 ──────────────────────────▶ review_unavailable (4)

    최악 소요(`--timeout 10m`): 구조화 720 + 생존 확인 180 + 텍스트 720 ≈ 1,620초.
    """
    info = _empty_info(first.stdout)
    _safe_print("⚠ 구조화 응답이 비었다 (%s%s)." % (
        "도구 권한 거부" if first_cause == "tool_denied" else "빈 응답",
        "" if info is None else " · status=%s · output %s · thinking %s"
        % (info["status"], info["output_tokens"], info["thinking_tokens"])))
    if first_cause == "tool_denied":
        _safe_print("   리뷰어가 권한이 필요한 도구(명령 실행 등)를 시도해 agy 가 거부했다: %s"
                    % first_detail)

    # ① 도구 계층이 살아 있는가 [26.09.10] — 죽어 있으면 긴 재시도는 전부 낭비다.
    _safe_print("   → 계층 생존 확인 (주 모델 %s · 한 줄 프롬프트 · %s)" % (model, _PROBE_TIMEOUT))
    alive, prun = _probe_alive(agy, model, root)
    pcause, pkind, pdetail = _probe_cause(alive, prun)
    calls.append(_call_record("probe", model, prun, pcause, pkind, pdetail))
    if not alive:
        if pcause == "quota":
            return _failure_result("생존 확인", model, prun, pcause, pkind, pdetail, args)
        probe_model = _resolve_probe_model(args)
        if not probe_model:
            # ⛔ [26.09.10 2회차 리뷰] **확인한 만큼만 말한다.** 하나만 찔렀으면 계층을 단정하지 않는다.
            _say_not_reviewed(
                "주 모델이 한 줄 프롬프트에도 응답하지 않는다 (%.0f초)" % prun.elapsed,
                "⚠ 주 모델 하나만 확인했다(진단 모델 없음) — 계층 장애인지 주 모델만의 "
                "문제인지 가르지 못했다.",
                "`--no-probe-fallback` 을 빼고 다시 돌려 볼 것.")
            return "tool_unavailable", {
                "probed_models": [model],
                "note": "주 모델이 한 줄 프롬프트에도 응답하지 않았다(주 모델만 확인) — "
                        "리뷰가 수행되지 않았다. 통과가 아니다."}, {}
        _safe_print("   주 모델이 응답하지 않았다 (%.0f초) — 진단 모델로 계층을 확인한다: %s"
                    % (prun.elapsed, probe_model))
        alive2, prun2 = _probe_alive(agy, probe_model, root)
        c2, k2, d2 = _probe_cause(alive2, prun2)
        calls.append(_call_record("probe", probe_model, prun2, c2, k2, d2))
        if c2 == "model_unavailable" and not getattr(args, "probe_explicit", True):
            # [1.9.0] 진단 모델이 목록에서 빠졌다 — "두 모델 모두 무응답(계층 장애)" 으로 오진하지
            #   않도록 목록에서 다른 gemini 모델을 골라 한 번 더 찌른다. 판정은 여전히 내지 않는다.
            ids = _list_models(agy, root, calls) or []
            alt = _pick_probe_model(ids, model)
            if alt and alt != probe_model:
                _safe_print("   진단 모델 %s 를 agy 가 모른다 — 목록에서 고른 %s 로 다시 확인한다."
                            % (probe_model, alt))
                probe_model = alt
                alive2, prun2 = _probe_alive(agy, probe_model, root)
                c2, k2, d2 = _probe_cause(alive2, prun2)
                calls.append(_call_record("probe", probe_model, prun2, c2, k2, d2))
        if alive2:
            _say_not_reviewed(
                "주 모델 %s 만 응답하지 않는다 (진단 모델 %s 는 %.0f초에 응답)"
                % (model, probe_model, prun2.elapsed),
                "계층 장애가 아니다 — 주 모델의 일시적 불능(용량 · 한도)으로 보인다.",
                "시간을 두고 **같은 모델로** 다시 돌릴 것. 판정은 주 모델만 낸다 — "
                "모델을 낮추지 않는다.")
            return "primary_model_unavailable", {
                "probed_models": [model, probe_model],
                "note": "주 모델만 응답하지 않았다 — 진단 모델로는 리뷰하지 않는다. "
                        "리뷰가 수행되지 않았다. 통과가 아니다."}, {}
        _say_not_reviewed(
            "agy 가 한 줄 프롬프트에도 응답하지 않는다 (주 %.0f초 · 진단 %.0f초) — 도구 계층 장애다"
            % (prun.elapsed, prun2.elapsed),
            "두 모델을 확인했다 — diff 크기 · 프롬프트 내용의 문제가 아니다.",
            "`agy models` 로 인증을 확인하고, 시간을 두고 다시 돌릴 것.")
        return "tool_unavailable", {
            "probed_models": [model, probe_model],
            "note": "agy 계층이 한 줄 프롬프트에도 응답하지 않았다(주 · 진단 모델 둘 다) — "
                    "리뷰가 수행되지 않았다. 통과가 아니다."}, {}

    # ② 살아 있다 → 형식을 포기하고 **같은 주 모델**로 내용을 받는다 [26.08.12].
    #    `--json-schema` 강제가 빈 응답을 부르는 경우가 실측으로 있었다.
    _safe_print("   생존 확인 OK (%.0f초) — 계층은 살아 있다. 주 모델로 텍스트 재시도한다 "
                "(형식만 포기, 리뷰는 받는다)." % prun.elapsed)
    text, trun, tcause, tkind, tdetail = _retry_as_text(
        agy, model, args, root, diff_path, files, project_ctx, on_response=on_response)
    calls.append(_call_record("text", model, trun, tcause, tkind, tdetail))
    if text:
        # [1.11.1] 받았다는 알림은 `_retry_as_text` 가 원문을 받은 직후에 이미 했다(그 함수의 출력보다 먼저).
        _safe_print("")
        _safe_print("-" * 74)
        _safe_print("[텍스트 모드 리뷰 — 구조화 실패로 원문 그대로]")
        _safe_print("-" * 74)
        _safe_print(text)
        # ⚠ [26.08.13 Gemini 교차리뷰 지적 — 실측 확인] 구조화에 실패했으니 verdict 를
        #   지어내지 말고, 형식이 다르다는 사실 자체를 파일에 남긴다.
        # ⚠ [26.08.25] 종전엔 0 이었다. 그런데 note 가 스스로 *"원문을 사람이 읽어야
        #   한다"* 고 적는다 — 종료코드가 성공이면 그 당부는 자동화에 전달되지 않는다.
        return "text_fallback", {
            "raw_text": text,
            "note": "스키마 강제가 빈 응답을 반환해 텍스트로 재시도했다 "
                    "— verdict·findings 없음. 원문을 사람이 읽어야 한다."}, {}
    if tcause in _FAILURE_CAUSES:
        return _failure_result("텍스트 재시도", model, trun, tcause, tkind, tdetail, args)
    _say_not_reviewed(
        "구조화 · 텍스트 재시도가 모두 빈 응답이었다 (%s)" % model,
        "텍스트 재시도: 도구 권한 거부 — %s" % tdetail if tcause == "tool_denied" else
        "계층은 살아 있으나 이 리뷰에 응답을 내지 못했다(시점에 따라 갈린 실측이 있다).",
        "곧바로 아래 렌즈 리뷰로 넘어간다(Gemini 판정이 꼭 필요하면 몇 분 뒤 다시 돌린다).")
    return "review_unavailable", {
        "note": "구조화 · 텍스트 재시도가 모두 빈 응답이었다 — 리뷰가 수행되지 않았다. "
                "통과가 아니다."}, {}


def _run_check(args, calls: List[dict]) -> Tuple[int, dict]:
    """`--check` — **코드를 보내지 않고** 리뷰가 돌 준비가 됐는지 본다. 반환 `(종료 코드, 결과 본문)`.

    [1.4.0 결정 6 · E15] 첫 실제 리뷰에서야 agy 부재 · 로그인 · 모델 · 인터프리터 문제가 드러났다
    (DX 리뷰 TTHW 8~15분). 그리고 해석 계층은 **agy 의 출력 표면**(래퍼 필드 · 시간 초과
    안내문 · 모델 없음 문구)에 기댄다 — agy 가 판을 올려 문구를 바꾸면 시간 초과가 빈 응답으로,
    모델명 오류가 도구 오류로 조용히 오진된다. 그 표면을 한 줄 프롬프트로 직접 찔러 본다.

    종료 코드: 0 모두 정상 / 2 설치 · 인증 · 출력 형식 문제 / 4 모델 무응답 · 쿼터(기다리면 풀림).
    ⚠ 결과 JSON 의 `_meta.passed` 는 언제나 false 다 — 점검은 리뷰가 아니다.
    ⛔ agy 에는 **한 줄 프롬프트만** 보낸다. `--add-dir` · diff · 저장소 경로를 넘기지 않는다(테스트가 본다).
    """
    checks: List[dict] = []
    bad = set()

    def mark(name: str, ok, detail: str, rc_if_bad: int = EXIT_TOOL_ERROR) -> None:
        # ok: True 정상 · False 문제 · None 참고(종료 코드에 영향 없음)
        checks.append({"name": name, "ok": ok, "detail": detail})
        _safe_print("  %s %s: %s" % ({True: "✓", False: "✗", None: "·"}[ok], name, detail))
        if ok is False:
            bad.add(rc_if_bad)

    def done() -> Tuple[int, dict]:
        # 설치 · 인증 · 형식 문제(2)가 기다리면 풀리는 문제(4)보다 먼저다 — 고칠 것이 있다는 뜻이다.
        rc = (EXIT_TOOL_ERROR if EXIT_TOOL_ERROR in bad
              else EXIT_NOT_REVIEWED if bad else EXIT_PASSED)
        _safe_print("점검 %s (종료코드 %d) — 리뷰는 수행하지 않았다." % ("정상" if rc == 0 else "문제 있음", rc))
        return rc, {"checks": checks, "note": "점검 결과다 — 리뷰가 아니다. 통과가 아니다."}

    _safe_print("gemini-review v%s 점검 — 코드는 보내지 않는다 (한 줄 프롬프트만)" % __version__)
    _safe_print("스크립트: %s" % os.path.abspath(__file__))
    mark("python", sys.version_info >= (3, 7),
         "%s (%s)" % (sys.version.split()[0], sys.executable))
    cwd = os.getcwd()
    root = None
    try:
        mark("git", True, _git(["--version"], cwd).strip())
        try:
            root = _git_root(cwd)
            mark("저장소", True, root)
        except RuntimeError:
            mark("저장소", None, "현재 폴더는 git 저장소가 아니다 — 리뷰는 저장소 안에서 돌린다")
    except RuntimeError as exc:
        mark("git", False, str(exc))

    agy = _find_agy(root)
    if not agy:
        mark("agy", False, "찾지 못했다 — https://antigravity.google/cli 에서 설치하고 `agy` 로 로그인")
        return done()
    mark("agy", True, agy)
    # ⛔ agy 의 작업 폴더를 **빈 임시 폴더**로 둔다. 저장소에서 돌리면 agy 가 그 폴더를 작업
    #   공간으로 삼는다 — "코드를 보내지 않는다" 를 프롬프트 내용이 아니라 구조로 지킨다.
    where = tempfile.mkdtemp(prefix="gemini_review_check_")
    try:
        return _check_agy_surface(agy, args, where, mark, done, calls)
    finally:
        shutil.rmtree(where, True)


def _check_agy_surface(agy: str, args, where: str, mark, done, calls: List[dict]) -> Tuple[int, dict]:
    """`--check` 의 agy 부분 — 모델 응답 · 래퍼 필드 · 시간 초과 안내 · 모델 없음 안내."""
    # ① 주 모델이 한 줄 프롬프트에 구조화 래퍼로 답하는가 (로그인 · 모델 · 래퍼 필드)
    def ask():
        r = _run_agy(agy, args.model, ["--output-format", "json",
                                       "--print-timeout", _PROBE_TIMEOUT,
                                       "-p", _PROBE_PROMPT], where, _PROBE_TIMEOUT, 60)
        c, k, d = _classify_run(r, structured=True)
        calls.append(_call_record("check_model", args.model, r, c, k, d))
        return r, c, k, d

    # ⓪ [1.9.0] 모델 목록 — 기본 모델이 있는가, 없으면 무엇으로 대체하는가, 더 높은 모델이 생겼는가.
    #   목록 출력 형식이 바뀌면 대체 주 모델 선택이 내장 값으로 떨어진다 — 고칠 것은 스크립트다(2).
    ids = _list_models(agy, where, calls)
    if ids is None:
        mark("모델 목록", False, "`agy models` 를 읽지 못했다 — 기본 모델이 없을 때 내장 대체 모델(%s)만 "
             "쓸 수 있다" % _STANDIN_MODEL)
    else:
        judges = [i for i in ids if _judge_rank(i) is not None]
        mark("모델 목록", True, "판정 후보 %s" % (", ".join(judges) or "없음"))
        _check_model_list_notes(args, ids, mark)

    run, cause, kind, detail = ask()
    # [1.8.0] 실제 리뷰와 같은 규칙으로 대체 주 모델을 확인한다 — 점검이 "모델 없음(2)" 이라고
    #   말하는데 리뷰는 대체 모델로 도는 어긋남을 막는다.
    if _may_substitute(args, cause):
        standin, why = _choose_standin(agy, where, calls, ids)
        if standin:
            mark("주 모델", None, "%s 를 agy 가 모른다 — 리뷰는 대체 주 모델 %s 로 판정한다(%s)"
                 % (args.model, standin, why))
            args.model = standin
            run, cause, kind, detail = ask()
        else:
            mark("주 모델", False, "%s 를 agy 가 모르고 대체 주 모델도 없다 — %s" % (args.model, why))
            return done()
    if cause != "ok":
        mark("모델 응답", False, "%s · %s%s" % (args.model, cause, " · " + detail if detail else ""),
             EXIT_NOT_REVIEWED if cause in ("timeout", "quota", "empty") else EXIT_TOOL_ERROR)
        _check_quota_group(agy, args.model, where, calls, mark)     # ④ 는 토큰 0 — 쿼터 소진 중에 가장 쓸모 있다
        return done()
    # ⚠ 래퍼를 **먼저** 본다. 형식이 바뀌어 `response` 를 못 찾으면 OK 판별도 틀리는데, 그것을
    #   "모델 무응답(4)" 으로 적으면 기다리라는 뜻이 된다 — 고칠 것은 이 스크립트다(2).
    try:
        wrapper = json.loads(run.stdout)
    except ValueError:
        wrapper = None
    missing = [k for k in ("status", "response") if not (isinstance(wrapper, dict) and k in wrapper)]
    if missing:
        mark("모델 응답", None, "%s · %.0f초 · agy 는 응답했으나 래퍼를 읽지 못해 내용은 확인하지 못했다"
             % (args.model, run.elapsed))
        mark("출력 래퍼", False, "필드 %s 가 없다 — agy 출력 형식이 바뀌어 빈 응답 판별이 틀릴 수 "
             "있다" % ", ".join(missing))
    else:
        says_ok = _probe_says_ok(_response_text(run.stdout))
        mark("모델 응답", says_ok, "%s · %.0f초%s" % (
            args.model, run.elapsed, "" if says_ok else " · 응답이 OK 가 아니다: %s"
            % _first_line(_response_text(run.stdout))[:80]))
        mark("출력 래퍼", True, "status · response 필드 있음")

    # ①-b [1.5.0 X2] usage 모양이 바뀌면 토큰 집계가 **조용히** 값을 잃는다. 알던 키가
    #   사라진 것만 실패로 올린다 — 새 키가 생기는 것은 무해하므로 참고다.
    usage, _, _, _ = _wrapper_usage(run.stdout)
    if usage is None:
        mark("usage 필드", None,
             "래퍼에 usage 가 없다 — 이 판에서는 리뷰당 토큰을 집계할 수 없다")
    else:
        lost = sorted(_KNOWN_USAGE_KEYS - set(usage))
        extra = sorted(set(usage) - _KNOWN_USAGE_KEYS)
        if lost:
            mark("usage 필드", False,
                 "알던 키가 사라졌다: %s — 집계가 조용히 값을 잃는다(_KNOWN_USAGE_KEYS 갱신 필요)"
                 % ", ".join(lost))
        else:
            mark("usage 필드", True, "키 %d개%s" % (
                len(usage), " · 처음 보는 키: " + ", ".join(extra) if extra else ""))

    # ② 출력 시간 초과 안내문을 알아보는가 — 못 알아보면 시간 초과가 '빈 응답' 으로 오진된다
    run = _run_agy(agy, args.model, ["--output-format", "json", "--print-timeout", "1s",
                                     "-p", _CHECK_SLOW_PROMPT], where, "1s", 30)
    cause, kind, detail = _classify_run(run, structured=True)
    calls.append(_call_record("check_timeout", args.model, run, cause, kind, detail))
    if cause == "timeout" and kind == "agy":
        mark("시간 초과 안내", True, "1초 상한에서 안내문을 알아봤다 (agy 종료코드 %s)" % run.rc)
    elif cause == "ok":
        mark("시간 초과 안내", None, "1초 안에 끝나 확인하지 못했다")
    else:
        mark("시간 초과 안내", False,
             "1초 상한에서 원인을 %s 로 읽었다%s — agy 안내문이 바뀌었을 수 있다"
             % (cause, " (" + detail + ")" if detail else ""))

    # ③ 없는 모델명을 알아보는가 — 못 알아보면 모델명 오류가 도구 오류 · 빈 응답으로 읽힌다
    run = _run_agy(agy, _CHECK_NO_SUCH_MODEL, ["--output-format", "json", "--print-timeout", "30s",
                                               "-p", _PROBE_PROMPT], where, "30s", 30)
    cause, kind, detail = _classify_run(run, structured=True)
    calls.append(_call_record("check_no_model", _CHECK_NO_SUCH_MODEL, run, cause, kind, detail))
    mark("모델 없음 안내", cause == "model_unavailable",
         "없는 모델명을 알아봤다" if cause == "model_unavailable" else
         "없는 모델명을 %s 로 읽었다%s — agy 문구가 바뀌었을 수 있다"
         % (cause, " (" + detail + ")" if detail else ""))

    # ③-b [1.10.2] 텍스트 호출(생존 확인 · 텍스트 재시도)도 없는 모델명을 알아보는가. 1.10.1 부터 텍스트 호출의 원인은
    #   stderr 로만 가른다(`_failure_signal` · agy 1.4.4 실측: stdout 이 빈 채 stderr 에만 안내). agy 가 안내를 stdout 으로
    #   옮기면 생존 확인의 모델 없음이 도구 오류가 돼 진단 모델 재선택이 조용히 꺼진다(반복 실패 10 계열).
    #   ⚠ 프롬프트를 생존 확인과 다르게 둔다 — 테스트의 가짜 agy 가 이 호출을 생존 확인과 가른다.
    run = _run_agy(agy, _CHECK_NO_SUCH_MODEL, ["--output-format", "text", "--print-timeout", "30s",
                                               "-p", _CHECK_TEXT_PROMPT], where, "30s", 30)
    cause, kind, detail = _classify_run(run, structured=False)
    calls.append(_call_record("check_no_model_text", _CHECK_NO_SUCH_MODEL, run, cause, kind, detail))
    mark("모델 없음 안내(텍스트)", cause == "model_unavailable",
         "텍스트 출력에서도 없는 모델명을 알아봤다" if cause == "model_unavailable" else
         "텍스트 출력에서 없는 모델명을 %s 로 읽었다%s — agy 가 안내를 stderr 밖으로 옮겼을 수 있다"
         % (cause, " (" + detail + ")" if detail else ""))

    _check_quota_group(agy, args.model, where, calls, mark)
    return done()


def _check_quota_group(agy: str, model: str, where: str, calls: List[dict], mark) -> None:
    """`--check` ④ — 판정 모델이 `/quota` 쿼터 그룹 하나에 대응하는가(토큰 0, 1.10.2).

    [2회차 배선 렌즈 질문] 주 모델이 쿼터 · 무응답이라 점검이 일찍 끝나는 길에서도 부른다 — 그룹 대응이 쓰이는
    때(차단 기록 · 429)가 바로 쿼터 소진 중이고, "exit 4 가 이어지면 --check" 를 권한다.
    """
    # ④ [1.10.2 대체 리뷰 1회차 적대적 렌즈 질문] 판정 모델이 `/quota` 그룹 하나에 대응하는가(토큰 0). 26.10.22 에
    #   `Gemini 4 Argon` 그룹이 생기자 대응이 조용히 None 이 돼 쿼터 확인이 저장된 추정값으로만 돌았다 — 그룹 이름 ·
    #   설명이 다시 바뀌면 같은 증상이 돌아오므로 여기서 알린다. 조회 자체를 못 하면 참고만 한다.
    groups = _quota_query(agy, model, where, calls)
    if groups is None:
        # [2회차 일반 렌즈 low] agy 가 답했는데(rc 0) 모양을 읽지 못한 것은 형식 변화다 — 일시 오류와 갈라 빨간불로 올린다.
        answered = bool(calls) and calls[-1].get("stage") == "quota_query" and calls[-1].get("cause") == "ok"
        mark("쿼터 그룹", False if answered else None,
             "`/quota` 가 답했는데 형식을 읽지 못했다 — agy 판이 바뀌어 쿼터 확인이 저장된 추정값으로만 돈다"
             if answered else "`/quota` 를 읽지 못했다(agy 오류) — 쿼터 확인은 저장된 추정값으로만 돈다")
    else:
        group = _quota_group_for_model(groups, model)
        names = [str(g.get("name")) for g in groups if isinstance(g, dict)]
        mark("쿼터 그룹", group is not None,
             "%s → %s" % (model, group.get("name")) if group is not None else
             "%s 를 쿼터 그룹 하나에 대응시키지 못했다(그룹: %s) — 쿼터 확인은 저장된 추정값으로만 돈다(막지 않는 "
             "쪽이라 안전하다). 고칠 것은 스크립트의 대응 규칙(_quota_group_for_model)이다"
             % (model, ", ".join(names) or "없음"))


# 1초 안에 끝나지 않을 만큼 출력이 긴 요청 — 시간 초과 안내문을 일부러 부른다(코드는 보내지 않는다).
_CHECK_SLOW_PROMPT = "Write the integers from 1 to 400, one per line, with no other text."
# agy 가 모를 것이 분명한 모델명. 이름 자체가 점검용임을 드러낸다.
_CHECK_NO_SUCH_MODEL = "gemini-review-check-no-such-model"
# [1.10.2] ③-b 텍스트 모드 점검의 프롬프트 — 없는 모델이라 모델에 닿지 않는다(토큰 0).
_CHECK_TEXT_PROMPT = "Reply with the single word OK (text output check)."


def _check_model_list_notes(args, ids: List[str], mark) -> None:
    """`--check` 의 목록 참고 줄 — 주 모델 유무 · 더 높은 판정 모델 · 진단 모델 유무(1.9.0).

    ⛔ 더 높은 모델이 보여도 **바꾸지 않는다.** SKILL.md 원칙: "pro 등급의 새 버전이 나오면 같은
      방식으로 재서 교체한다." 알려서 사람이 재게 한다. 자동으로 바꾸는 것은 기본 모델이 없을 때뿐이다.
    """
    # ⚠ 실제 리뷰가 쓸 주 모델 — 아래 진단 모델 안내도 이 모델을 기준으로 해야 실행과 같은 말을 한다.
    main_model = args.model
    if args.model in ids:
        mark("주 모델 목록", None, "%s 가 목록에 있다" % args.model)
    elif _may_substitute(args, "model_unavailable"):
        standin = _pick_judge_model(ids, exclude=_DEFAULT_MODEL)
        main_model = standin or args.model
        mark("주 모델 목록", None, "%s 가 목록에 없다 — 리뷰는 %s 로 판정한다"
             % (args.model, standin or "(대체 후보 없음 — exit 2)"))
    else:
        mark("주 모델 목록", None, "%s 가 목록에 없다(--model 로 적었으므로 바꾸지 않는다)" % args.model)
    # [1.9.0 교차리뷰 MEDIUM] "새 모델" 은 **기본 모델 상수**를 바꿀 때가 됐는지 알리는 줄이다.
    #   `args.model` 과 비교하면 `--model` 로 flash 를 적었을 때 기본 모델 pro-high 를 "새 모델" 로 부른다.
    best = _pick_judge_model(ids)
    if best and best != _DEFAULT_MODEL and _judge_rank(best) > _judge_rank(_DEFAULT_MODEL):
        mark("새 모델", None, "%s 가 기본 모델 %s 보다 등급 · 판이 높다 — 자동으로 바꾸지 않는다. "
             "정답을 아는 diff 로 재 보고 기본 모델 교체를 검토할 것" % (best, _DEFAULT_MODEL))
    # ⛔ [1.10.1] 등급을 모르는 gemini `-high` 모델도 알린다. 26.10.22 목록에 `gemini-4-argon-high` 가 생겼는데
    #   (쿼터 그룹도 따로다) 판정 후보 규칙(pro · flash)에 맞지 않아 위 줄이 침묵했다 — 목록 변화를 알리려고 둔
    #   점검이 새 계열을 놓친다. 후보로 삼지는 않는다(사람이 재고 규칙을 고친다).
    unknown = [i for i in ids if _UNKNOWN_GEMINI_HIGH_RE.match(i) and _judge_rank(i) is None]
    if unknown:
        mark("새 계열", None, "%s — 등급을 몰라 판정 후보가 아니다. 자동으로 바꾸지 않는다. "
             "정답을 아는 diff 로 재 보고 판정 후보 규칙(_JUDGE_MODEL_RE) 갱신을 검토할 것" % ", ".join(unknown))
    probe = (args.probe_model or "").strip()
    if probe and not args.no_probe_fallback and probe not in ids:
        # [1.9.0 교차리뷰 MEDIUM] 실제 실행(`_recover_empty_response`)과 같은 조건이다 — 적은 진단
        #   모델은 바꾸지 않는다.
        if getattr(args, "probe_explicit", True):
            mark("진단 모델", None, "%s 가 목록에 없다(--probe-model 로 적었으므로 바꾸지 않는다 — 빈 응답 "
                 "진단이 계층 장애로 오진될 수 있다)" % probe)
        else:
            alt = _pick_probe_model(ids, main_model)
            mark("진단 모델", None, "%s 가 목록에 없다 — 빈 응답 진단은 %s 로 한다"
                 % (probe, alt or "(대체 후보 없음)"))


def _resolve_probe_model(args) -> str:
    """진단 모델. 끄면 빈 문자열. 주 모델과 같으면 다른 모델로 바꾼다(같으면 확인이 무의미하다)."""
    probe = "" if args.no_probe_fallback else (args.probe_model or "").strip()
    if probe and probe == args.model:
        # ⚠ [26.09.10] 종전에는 이 충돌이 **침묵한 채** 확인을 건너뛰었다.
        alt = _DEFAULT_MODEL if args.model != _DEFAULT_MODEL else _DEFAULT_PROBE_MODEL
        _safe_print("   ⚠ 진단 모델이 주 모델과 같다(%s) — 대신 %s 로 확인한다." % (probe, alt))
        probe = alt
    return probe


def _probe_cause(alive: bool, run: "_AgyRun") -> Tuple[str, str, str]:
    """생존 확인 호출의 원인 기록. 살아 있으면 `ok`, 응답은 왔는데 OK 가 아니면 `no_ok`."""
    if alive:
        return "ok", "", ""
    cause, kind, detail = _classify_run(run, structured=False)
    if cause == "ok":
        return "no_ok", "", _first_line(run.stdout)
    return cause, kind, detail


# 텍스트 출력이라 래퍼가 없는 단계. 나머지는 `--output-format json` 이라 래퍼가 있다.
_TEXT_OUTPUT_STAGES = frozenset(("probe", "text", "models", "check_no_model_text"))
# `--stats` 의 토큰 집계에서 빼는 단계 — 에이전트 턴이 없거나(조회) 무시할 만한(한 줄 확인) 호출이다.
#   ⚠ `text` 는 빼지 않는다. 리뷰 토큰을 썼는데 래퍼가 없어 **알 길이 없다** 는 것이 "토큰 불완전" 이다.
_NO_TOKEN_STAGES = frozenset(("quota_query", "probe", "models"))

# agy 1.2.3 실측(2026-09-16). **알던 키가 사라지면** 집계가 조용히 값을 잃으므로 `--check` 가
#   실패로 올린다. 모르는 키가 생기는 것은 무해하므로 참고로만 적는다.
#   ⚠ 기준선을 상태 파일이 아니라 상수로 두는 이유: 상수는 git 에 남아 변경이 리뷰되고,
#     "첫 실행은 참고" 라는 예외(그 자체가 조용한 실패 경로)가 필요 없다.
_KNOWN_USAGE_KEYS = frozenset((
    "input_tokens", "output_tokens", "thinking_tokens",
    "cache_read_tokens", "total_tokens"))


def _wrapper_usage(raw: str):
    """agy 래퍼에서 `(수치 usage, 걸러낸 키, num_turns, duration_seconds)`.

    래퍼가 아니거나 `usage` 가 없으면 `(None, [], …)` — **필드를 빼고 진행한다.**
    기록 실패가 판정이나 종료 코드를 바꾸면 안 된다.

    ⛔ [1.5.0 Eng H5] `usage` 를 "키 그대로" 실으면 agy 가 문자열이나 중첩 dict 를 넣는 순간
      `--stats` 가 `TypeError` 로 죽는다. JSON 자체는 멀쩡하니 "깨진 파일" 규칙에도 걸리지
      않아 **조용히** 죽는다. 그래서 수치만 남기고 걸러낸 키 이름을 따로 적는다.
    ⚠ `bool` 은 `int` 의 하위형이라 따로 뺀다 — `True` 가 1 로 집계되면 안 된다.
    """
    try:
        wrapper = json.loads(raw)
    except ValueError:
        return None, [], None, None
    if not isinstance(wrapper, dict):
        return None, [], None, None

    def _num(value, ints_only=False):
        if isinstance(value, bool):
            return None
        if ints_only:
            return value if isinstance(value, int) else None
        return value if isinstance(value, (int, float)) else None

    turns = _num(wrapper.get("num_turns"), ints_only=True)
    secs = _num(wrapper.get("duration_seconds"))
    usage = wrapper.get("usage")
    if not isinstance(usage, dict):
        return None, [], turns, secs
    nums, dropped = {}, []
    for key, value in usage.items():
        number = _num(value)
        if number is None:
            dropped.append(str(key))
            continue
        nums[str(key)] = number
    return nums, sorted(dropped), turns, secs


def _call_record(stage: str, model: str, run: "_AgyRun", cause: str, kind: str,
                 detail: str) -> dict:
    """`_meta.calls` 한 줄 — agy 호출마다 **원인**을 남긴다(1.4.0).

    ⚠ 1.3.x 는 시간 초과 · 도구 권한 거부 · 진짜 빈 응답을 모두 "빈 응답" 으로 뭉쳐 적어,
      exit 4 가 네 번 이어진 날 원인을 짚는 데 stderr 를 따로 떠야 했다(26.09.14).
    """
    rec = {"stage": stage, "model": model, "cause": cause,
           "agy_exit_code": run.rc, "seconds": round(run.elapsed, 1)}
    if kind:
        rec["timeout_kind"] = kind
    if detail:
        rec["detail"] = detail[:300]
    # [1.5.0 A1] 토큰은 **여기 한 곳**에서 붙인다. 호출부가 일곱 군데라 거기서 넣으면
    #   언젠가 빠진다 — 최상위 `model` 이 같은 실수를 두 번 했다(Eng H1).
    if stage in _TEXT_OUTPUT_STAGES:
        # 텍스트 출력에는 래퍼가 없다. "값이 0" 이 아니라 **알 길이 없다** 는 사실을 남긴다.
        rec["usage_unavailable"] = "text_output"
    else:
        usage, dropped, turns, secs = _wrapper_usage(run.stdout)
        if usage is not None:
            rec["usage"] = usage
            if dropped:
                rec["usage_dropped_keys"] = dropped
        if turns is not None:
            rec["agy_turns"] = turns
        if secs is not None:
            # 기존 `seconds` 는 **스크립트가 잰 벽시계**다. 둘은 다른 값이고 둘 다 쓸모가 있다.
            rec["agy_duration_seconds"] = secs
    return rec


def _apply_deprecated_flags(args) -> None:
    """1.3.x 플래그 이름을 경고와 함께 받는다(1.4.x 동안). 2.0 에서 뺀다."""
    if args.old_fallback_model is not None:
        _safe_print("⚠ --fallback-model 은 폐기 예정이다 — --probe-model 을 쓸 것. 1.4.0 부터 이 "
                    "모델은 판정을 내지 않고 생존 확인에만 쓴다.")
        if args.probe_model == _DEFAULT_PROBE_MODEL:
            args.probe_model = args.old_fallback_model
    if args.old_no_fallback:
        _safe_print("⚠ --no-fallback 은 폐기 예정이다 — --no-probe-fallback 을 쓸 것.")
        args.no_probe_fallback = True


def _resolve_scope(root: str, args) -> dict:
    """`_meta.scope` — 범위 **이름**이 아니라 **해석된 SHA** 를 남긴다(1.4.0).

    `--base main` 은 시간이 지나면 다른 커밋을 가리킨다. 며칠 뒤 결과 파일로 "무엇을
    리뷰했나" 를 재구성하려면 SHA 가 있어야 한다. 해석에 실패해도 리뷰는 막지 않는다(None).
    ⚠ diff 해시(`diff_sha256`)는 미뤘다(결정 5) — 커밋 게이트 hook 이 생길 때 **리뷰에 쓴
      같은 바이트**로 계산한다.
    """
    def sha(ref):
        if not ref or ref.startswith("-"):
            return None
        try:
            return _git(["rev-parse", "--verify", "--quiet", ref + "^{commit}"],
                        root).strip() or None
        except RuntimeError:
            return None

    def branch():
        """현재 브랜치 이름. detached HEAD 면 None.

        ⛔ [1.5.0 Eng H3] `_git` 은 rc≠0 에서 `RuntimeError` 를 던지고,
          `git symbolic-ref --short -q HEAD` 는 detached HEAD 에서 rc 1 이다. 이 함수의
          호출부는 `try` 밖이라 삼키지 않으면 `main` 의 포괄 핸들러가 잡아 **exit 1
          (`internal_error`)** 이 된다 — rebase · bisect 중에는 리뷰가 아예 안 돈다.
        """
        try:
            return _git(["symbolic-ref", "--short", "-q", "HEAD"], root).strip() or None
        except RuntimeError:
            return None

    # `repo` 는 저장소 **절대 경로**다. 결과 파일은 0600 이지만 `--out` 으로 저장소 안에 쓰면
    # 그 경로가 커밋될 수 있다 — README · SKILL.md 의 `--out` 주의 문구에 적는다(CEO A3-1).
    common = {"repo": root, "branch": branch()}
    if args.staged:
        scope = {"kind": "staged", "head_sha": sha("HEAD")}
        scope.update(common)
        return scope
    if getattr(args, "paths", None):
        scope = {"kind": "paths", "paths": list(args.paths), "head_sha": sha("HEAD")}
        scope.update(common)
        return scope
    scope = {"kind": "range", "base": args.base, "head": args.head,
             "two_dot": bool(args.two_dot),
             "base_sha": sha(args.base), "head_sha": sha(args.head)}
    scope.update(common)
    if not args.two_dot:
        scope["merge_base_sha"] = None
        if scope["base_sha"] and scope["head_sha"]:
            try:
                scope["merge_base_sha"] = _git(
                    ["merge-base", scope["base_sha"], scope["head_sha"]], root).strip() or None
            except RuntimeError:
                pass
    return scope


_RESULT_SEQ = [0]


def _result_file_name() -> str:
    """결과 폴더에 둘 결과 파일 이름. 같은 초에 끝난 두 실행이 서로 덮지 않게 PID 를 붙인다.

    ⛔ [1.11.1 3회차 테스트 렌즈 질문] **같은 실행 안에서도** 순번을 붙인다. 판정을 쓴 뒤 예외가 나면 `main` 이 내부 오류
      기록을 한 번 더 쓰는데, 같은 초면 이름이 같아 앞선 판정(approve 포함)을 덮었다. `_file_time` 은 이름의 날짜 · 시각만 본다.
    """
    _RESULT_SEQ[0] += 1
    return "gemini_review_%s_%d_%d.json" % (datetime.now().strftime("%Y%m%d_%H%M%S"), os.getpid(), _RESULT_SEQ[0])


# [1.10.2] 결과 폴더의 보존 기한(일). 이보다 오래된 결과 파일은 새 결과를 쓸 때 지운다(`_sweep_old_results`).
_RESULT_RETENTION_DAYS = 90
_COPY_FAILED_NOTE = ("⚠ 결과 폴더에 사본을 남기지 못했다(쓰기 실패 · 믿을 수 없는 폴더) — 게이트 · 렌즈 리뷰 판단 · "
                     "--stats 가 이 결과를 보지 못한다.")
# [1.11.2 25회차 배선 렌즈 low] `--out` 없이 게이트가 읽지 않는 임시 · 공유 폴더에 남긴 결과(`finish` 의 `unseen`)의 결과 표시 뒤
#   중단 · 예외 안내 — `--stats` 는 말하지 않는다(공유 폴더는 읽는다 · 임시 폴더는 화면의 경로로 안다). `_say_copy_failed`.
_UNSEEN_NOTE = ("⚠ 결과를 게이트가 읽는 결과 폴더가 아닌 곳(임시 · 공유 폴더)에 남겼다 — 게이트 · 렌즈 리뷰 판단이 이 결과를 "
                "보지 못한다.")
# [1.11.2 21회차 상태 렌즈 low · 27회차 적대적 렌즈 low] Gemini 응답을 믿을 수 있는 결과 폴더에 남기지 못했을 때의 게이트 안내 — 게이트는
#   같은 내용의 가장 최근 판정 · 기록을 보므로, 이 응답이 빠지면 앞선 렌즈 기록이 커밋을 연다. `finish` 의 `--out` 없는 쓰기 실패와
#   `_say_gate_without_copy`(`--out` 사본 실패 — `finish` · 결과 표시 뒤 중단)가 찍는다.
_PRIOR_LENS_NOTE = ("   같은 내용의 앞선 렌즈 기록이 있으면 게이트가 그것으로 커밋을 연다 — 지적이 있으면 커밋하지 말고, "
                    "결과 폴더를 쓸 수 있게 한 뒤 Gemini 리뷰를 다시 돌린다.")


def _copy_to_result_dir(payload: dict, sweep: bool = True) -> bool:
    """`--out` 결과의 **사본**을 결과 폴더에 남긴다(1.10.1). 남겼으면 True. `sweep` 은 `_write_out` 과 같다.

    게이트 · 대체 리뷰의 응답 이력(`_attempts`) · `--stats` 는 결과 폴더만 본다.
    ⛔ [1.10.1 대체 리뷰 일반 · 배선 · 적대적 렌즈 low] 결과 폴더를 믿을 수 없으면(링크 · 남의 소유 · Windows 의
      공유 %TEMP%) 남기지 않는다. 처음엔 `_write_out(None, …)` 이라 `_default_result_dir` 의 임시 폴더 대체를 탔다 —
      게이트 · `_attempts` 는 신뢰 상태가 ok 인 폴더만 읽으므로 아무도 보지 않는 사본(코드가 인용된 지적)이 실행마다
      임시 폴더에 쌓이고, "사본을 남기지 못했다" 경고도 뜨지 않았다.
    ⛔ [1.10.2 대체 리뷰 1회차 일반 렌즈 low] `--out` 이 이미 결과 폴더 안의 결과 파일이어도 **사본을 남긴다.** 처음엔
      건너뛰었는데(`--stats` 중복 집계를 막으려고), 같은 `--out` 이름을 다시 쓰면 앞 실행의 Gemini 지적(exit 5)이
      덮여 응답 이력에서 사라졌다. 중복 집계는 `--stats` 가 `_meta.run_id` 로 거른다.
    """
    d, status = _state_dir(create=True)
    if d is None or status != "ok":
        return False
    if _write_out(os.path.join(d, _result_file_name()), payload, quiet=True) is None:
        return False
    # `--out` 을 주면 `_write_out(args.out, …)` 은 정리하지 않는다 — `sweep` 이 참이면 이 자리가 그 실행의 정리 경로다.
    #   [1.11.2 16회차 일반 렌즈] 지금은 두 호출부 모두 `sweep=False` 다: `finish` 는 응답 표시를 끈 뒤 직접 정리하고,
    #   `_record_failure` 는 정리하지 않는다(신호를 무시하는 구간 안이다 — 다음 정상 실행이 한다).
    if sweep:
        _sweep_old_results()
    return True


def _is_result_name(name: str) -> bool:
    """결과 폴더에서 게이트 · 응답 이력 · `--stats` 가 읽는 결과 파일 이름인가."""
    return name.startswith("gemini_review_") and name.endswith(".json")


def _sweep_old_results() -> None:
    """결과 폴더에서 보존 기한(`_RESULT_RETENTION_DAYS`)이 지난 결과 파일을 지운다(1.10.2).

    ⛔ [1.10.1 2회차 보안 렌즈 질문 → 1.10.2] 결과 파일에는 코드가 인용된 지적이 담기는데 정리 코드가 없어 무기한
      쌓였다. 1.10.1 부터는 `--out` 결과도 사본이 남는다. 결과를 쓸 때마다 오래된 것을 지운다.
    ⚠ 신뢰 상태가 ok 인 결과 폴더만 만진다(링크 · 남의 소유면 손대지 않는다). 쿼터 상태 파일 · 준비 diff 는 대상이
      아니다(이름이 다르다). `--stats --since` 가 기한보다 길면 그 앞은 집계되지 않는다(`_run_stats` 가 알린다).
    ⚠ [1.10.2 대체 리뷰 1회차 보안 렌즈 low] 대체 리뷰 거부의 근거(같은 diff 에 Gemini 가 낸 지적 · 텍스트 리뷰)도
      결과 파일이라 90일이 지나면 지워진다 — 같은 스테이징을 90일 넘게 그대로 두면 그 지적은 더는 대체 리뷰를 막지
      않는다. 지적을 정리에서 빼면 코드가 인용된 지적이 다시 무기한 남으므로 기한을 문서에 밝히는 쪽을 골랐다.
    """
    d, status = _state_dir(create=False)
    if d is None or status != "ok":
        return
    cutoff = time.time() - _RESULT_RETENTION_DAYS * 86400
    try:
        names = os.listdir(d)
    except OSError:
        return
    for n in names:
        if not _is_result_name(n):
            continue
        p = os.path.join(d, n)
        try:
            if os.path.getmtime(p) < cutoff:
                os.unlink(p)
        except OSError:
            pass


def _write_out(out_path: Optional[str], payload: dict,
               quiet: bool = False, announce: bool = True, sweep: bool = True) -> Optional[str]:
    """결과 JSON 저장. 반환: 기록한 경로, **실패하면 None**.

    `quiet` 는 **시작 시점 무효화**용이다 — 저장 안내를 두 번 찍지 않는다.
    `sweep=False` 면 보존 기한 정리를 하지 않는다 — 호출부가 응답 표시를 끈 **뒤에** 직접 부르거나(`finish`), 신호를 무시하는
    구간 안이라 아예 하지 않는다(`_record_failure` — 1.11.2 16회차).
    ⚠ 실패를 어떻게 다룰지는 호출부가 정한다(명시한 `--out` 이면 exit 2).
    """
    try:
        path = out_path or os.path.join(_default_result_dir(), _result_file_name())
        d = os.path.dirname(os.path.abspath(path))
        os.makedirs(d, exist_ok=True)
        _write_json_atomic(path, payload)
    except OSError as exc:
        if not quiet:
            _safe_print("결과 저장 실패: %s" % exc)
        return None
    if out_path is None and sweep:
        _sweep_old_results()             # [1.10.2] 결과 폴더 보존 기한
    if not quiet and announce:
        _safe_print("")
        _safe_print("결과 저장: %s" % path)
    return path


class _PrintVersion(argparse.Action):
    """`--version` — 판과 스크립트 경로를 **한 줄로** 찍고 끝낸다.

    ⚠ argparse 기본 `version` 동작은 터미널 폭에 맞춰 줄을 접어 경로가 `gemini-` /
      `review` 로 끊겼다(26.09.14 실측). 이 줄은 "어느 설치본이 돌았나" 를 확인하는
      용도라 끊긴 경로는 쓸 수 없다.
    """
    def __init__(self, option_strings, dest=argparse.SUPPRESS, default=argparse.SUPPRESS,
                 help="판 · 스크립트 경로를 찍고 끝낸다"):
        super().__init__(option_strings=option_strings, dest=dest, default=default,
                         nargs=0, help=help)

    def __call__(self, parser, namespace, values, option_string=None):
        _safe_print("gemini-review %s (%s)" % (__version__, os.path.abspath(__file__)))
        parser.exit()


def _build_parser() -> argparse.ArgumentParser:
    # ⚠ help · epilog 문자열에 **cp949 에 없는 문자(— 등)를 쓰지 말 것.** `PYTHONIOENCODING=cp949`
    #   처럼 인코딩을 명시한 콘솔에서는 `_ensure_utf8_stdout` 가 손대지 않으므로, argparse 가
    #   찍는 순간 UnicodeEncodeError 로 죽는다(1.4.0 작업 중 실측 — `_check_help_survives_cp949`).
    ap = argparse.ArgumentParser(
        description="Gemini cross-review via Antigravity CLI (agy)",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=_exit_code_epilog())
    ap.add_argument("--version", action=_PrintVersion)
    ap.add_argument("--check", action="store_true",
                    help="코드를 보내지 않고 python · git · agy · 로그인 · 모델 응답과 agy 출력 "
                         "형식(시간 초과 · 모델 없음 안내 · 텍스트 출력 · 쿼터 그룹)을 점검한다. "
                         "0 정상 · 2 설치 · 인증 · 형식 문제 · 4 무응답 · 쿼터")
    ap.add_argument("--base", default="HEAD~1",
                    help="비교 기준 (기본 HEAD~1). merge-base 기준 3-dot 이다")
    ap.add_argument("--head", default="HEAD", help="비교 끝 (기본 HEAD)")
    ap.add_argument("--staged", action="store_true",
                    help="스테이징된 변경 리뷰 (커밋 직전). 스테이징이 비면 exit 8")
    ap.add_argument("--allow-empty", action="store_true",
                    help="--staged 인데 스테이징이 비었을 때 exit 8 대신 0 (그래도 통과는 아니다)")
    # [1.7.0] 두 세션이 작업 트리를 공유하면 스테이징을 건드리지 않는 경로 지정 커밋을 쓴다.
    #   그 커밋이 담을 내용은 스테이징과 다르므로 `--staged` 로는 리뷰할 수 없었다.
    ap.add_argument("--paths", nargs="+", metavar="경로",
                    help="`git commit -- 경로` 가 커밋할 내용(HEAD 에 그 경로의 작업 트리 내용을 "
                         "얹은 것)을 리뷰한다. 스테이징을 건드리지 않는다. 변경이 없으면 exit 8")
    # [1.11.0] 렌즈 리뷰가 기본 리뷰다. 1.10.x 이름(`--prepare-fallback` · `--record-fallback`)은 같은 뜻으로 받는다.
    #   ⚠ dest 는 옛 이름 그대로 둔다 — 변이 검사 · 테스트가 그 이름을 겨눈다.
    ap.add_argument("--lens", "--prepare-fallback", dest="prepare_fallback", action="store_true",
                    help="렌즈 리뷰를 준비한다(기본 리뷰, Gemini 를 부르지도 확인하지도 않는다): "
                         "리뷰 · 게이트와 같은 diff 를 저장소 git 폴더에 쓰고, 변경에 맞는 렌즈 목록과 "
                         "렌즈 서브에이전트 프롬프트를 찍는다. 9 준비함(리뷰 아님) · 2 거부 · 3 민감 경로")
    ap.add_argument("--record-lens", "--record-fallback", dest="record_fallback", action="store_true",
                    help="--lens 로 준비한 렌즈 리뷰를 **마쳤다는 기록**을 남긴다(커밋 게이트가 "
                         "인정한다). 같은 내용으로 준비한 diff 가 있어야 한다. --staged 또는 --paths 와 "
                         "--reviewer · --summary 가 필요하다. 0 기록함 · 이미 기록돼 있음 · 2 거부 · 3 민감 경로")
    ap.add_argument("--reviewer", metavar="이름",
                    help="--record-lens: 렌즈 리뷰를 한 주체 (예: claude 서브에이전트 7렌즈)")
    ap.add_argument("--summary", metavar="요약",
                    help="--record-lens: 렌즈 리뷰 결과 요약 (반영한 지적 포함)")
    # [1.11.1] 범위 리뷰(`--base`)는 기록 단계가 없어 준비 diff 가 다음 준비(하루 뒤)까지 남았다.
    ap.add_argument("--discard-lens", action="store_true",
                    help="--lens 로 준비한 diff 를 지운다(범위 리뷰 결과를 보고한 뒤). 같은 범위 인자를 준다. "
                         "리뷰도 기록도 아니다. 0 지움 · 지울 것 없음 · 2 지우지 못함")
    ap.add_argument("--two-dot", action="store_true",
                    help="base..head 2-dot diff (기본은 merge-base 기준 3-dot). "
                         "브랜치 리뷰에서는 쓰지 마라 (남의 커밋이 섞인다)")
    # ⛔ 자기 우회 계열이다(`--allow-sensitive` 와 같다). 구독을 올렸거나 다른 기기에서
    #   풀린 것을 확인했을 때 **사용자가** 쓴다. 화면 · 결과에서 이것을 권하지 않는다.
    ap.add_argument("--ignore-quota-cache", action="store_true",
                    help="기록된 쿼터 차단을 무시하고 실제로 호출한다 "
                         "(사용자 전용: Claude 가 스스로 붙이지 말 것)")
    ap.add_argument("--stats", action="store_true",
                    help="쌓인 결과 파일을 집계한다 (agy 를 부르지 않고 결과도 쓰지 않는다)")
    ap.add_argument("--stats-dir", metavar="경로",
                    help="--stats 가 읽을 폴더 (기본: 결과 폴더. 폴더를 만들지 않는다)")
    ap.add_argument("--since", default="14d", metavar="기간",
                    help="--stats 의 기간. d(일) · h(시간) 단위 (기본 14d)")
    # ⚠ `--effort` 는 두지 않는다. agy 는 **모델명에 effort 가 내장**돼 있고
    # (`gemini-3.1-pro-high`/`-low`, `gemini-3.6-flash-medium` …), 모델 접미사와
    # 다른 --effort 를 주면 즉시 status=ERROR 로 죽는다 (실측: 0초, tokens 0).
    ap.add_argument("--model", default=_DEFAULT_MODEL,
                    help="판정을 내는 모델 (기본 %s: 느리다고 낮추지 말 것). agy 가 기본 "
                         "모델을 모를 때만 %s 로 판정한다(이 인자를 적으면 바꾸지 않는다). "
                         "`agy models` 로 목록 확인" % (_DEFAULT_MODEL, _STANDIN_MODEL))
    # ⛔ [1.4.0 결정 1] 1.3.x 의 `--fallback-model` 은 주 모델이 빈 응답이면 **그 모델로
    #   리뷰를 다시 요청**했고 그 판정이 exit 0 이 됐다. 이제 이 모델은 판정하지 않는다 —
    #   뜻이 바뀌었으므로 이름도 바꾼다(옛 이름은 경고와 함께 1.4.x 동안 받는다).
    ap.add_argument("--probe-model", default=_DEFAULT_PROBE_MODEL,
                    help="진단 모델 (기본 %s). 빈 응답일 때 주 모델이 한 줄 프롬프트에 "
                         "응답하지 않으면, 계층 장애인지 주 모델만의 문제인지 이 모델로 "
                         "가른다. **판정은 내지 않는다**" % _DEFAULT_PROBE_MODEL)
    ap.add_argument("--no-probe-fallback", action="store_true",
                    help="진단 모델로 확인하지 않는다 (주 모델만 확인)")
    ap.add_argument("--fallback-model", dest="old_fallback_model", default=None,
                    help="폐기 예정: --probe-model 로 바뀌었다 (1.4.0 부터 판정하지 않는다)")
    ap.add_argument("--no-fallback", dest="old_no_fallback", action="store_true",
                    help="폐기 예정: --no-probe-fallback 로 바뀌었다")
    ap.add_argument("--timeout", default="10m",
                    help="agy 응답 상한. 예: 10m · 90s · 1h (기본 10m). 래퍼는 +%d초에서 "
                         "강제 종료한다. 리뷰 1회 최악 소요 = 2 x (상한 + %d초) + %d초 "
                         "(기본값이면 약 27분)"
                         % (_HARD_TIMEOUT_MARGIN, _HARD_TIMEOUT_MARGIN,
                            _duration_seconds(_PROBE_TIMEOUT, 60) + _HARD_TIMEOUT_MARGIN))
    ap.add_argument("--out", default=None,
                    help="결과 JSON 경로. 생략하면 $XDG_STATE_HOME/gemini-review/ "
                         "(보통 ~/.local/state/gemini-review/, Windows 는 "
                         "%%LOCALAPPDATA%%\\gemini-review\\) 에 0600 으로 쌓인다. "
                         "주어도 그 폴더에 사본이 남는다(1.10.1)")
    ap.add_argument("--allow-sensitive", action="store_true",
                    help="민감 경로가 diff 에 있어도 강행 (기본: 중단). Gemini 전송과 렌즈 리뷰 준비 · "
                         "기록에 같다(1.11.0). 사용자가 목록을 보고 명시적으로 승인한 경우에만 쓴다")
    return ap


def _exit_code_epilog() -> str:
    """`--help` 끝의 종료 코드 표. 정본은 `_EXIT_TABLE` 이다(README · SKILL.md 표가 같아야 한다)."""
    lines = ["종료 코드 (이 표에 없는 코드는 통과가 아니다):"]
    for codes, meaning in _EXIT_TABLE:
        lines.append("  %-10s %s" % (codes, meaning))
    lines.append("")
    lines.append("결과 JSON 의 _meta.passed 는 주 모델이 리뷰해 통과 판정을 냈을 때만 true 다.")
    return "\n".join(lines)


# `--stats` 와 함께 쓸 수 없는 인자. 집계는 리뷰를 하지 않으므로 범위 · 출력이 무의미하다.
_STATS_CONFLICTS = ("--staged", "--base", "--two-dot", "--out", "--allow-sensitive",
                    "--allow-empty", "--check", "--ignore-quota-cache", "--paths",
                    "--record-fallback", "--reviewer", "--summary", "--prepare-fallback",
                    "--lens", "--record-lens", "--discard-lens")
# [1.7.0] `--paths` 는 범위를 스스로 정한다 — 다른 범위 인자와 섞으면 어느 쪽을 리뷰했는지 모호하다.
_PATHS_CONFLICTS = ("--staged", "--base", "--head", "--two-dot")
_PATHS_CONFLICT_MSG = "--paths 는 범위를 스스로 정한다: 함께 쓸 수 없다: %s"
# [1.7.0] 대체 리뷰 기록은 리뷰를 요청하지 않으므로 전송 · 쿼터 · 빈 변경 인자가 무의미하다.
# [1.10.0 2회차 렌즈 low] `--out` 도 받지 않는다 — 게이트는 결과 폴더만 보므로 다른 곳에 쓴 기록은 0 이어도
#   커밋을 열지 못했다(준비 diff 까지 지워 다시 기록할 수도 없었다).
# [1.11.0] 새 이름(`--lens` · `--record-lens`)과 옛 이름을 함께 적는다 — `_named_in_argv` 는 적힌 형태로 찾는다.
# [1.11.0 1회차 렌즈] `--allow-sensitive` 는 받는다 — 민감 경로가 든 렌즈 리뷰를 사용자가 승인하는 자리다. Gemini 전용
#   인자는 받지 않는다(기록은 결과 파일을 쓰므로 "그 모델로 리뷰했다" 로 읽히는 자리가 바로 여기다).
_FALLBACK_CONFLICTS = ("--check", "--allow-empty", "--ignore-quota-cache",
                       "--base", "--head", "--two-dot", "--prepare-fallback", "--lens", "--out",
                       "--model", "--timeout", "--probe-model", "--no-probe-fallback",
                       "--fallback-model", "--no-fallback")
_FALLBACK_CONFLICT_MSG = "--record-lens 와 함께 쓸 수 없다: %s"
# [1.10.0] 준비도 리뷰를 요청하지 않는다. 결과 파일을 쓰지 않으므로 `--out` 도 받지 않는다.
# [1.11.0] Gemini 전용 인자(`--model` · `--timeout` · 진단 모델)도 받지 않는다 — 렌즈 리뷰는 agy 를 부르지 않으므로,
#   받으면 "그 모델로 리뷰했다" 고 읽힌다.
_PREPARE_CONFLICTS = ("--check", "--allow-empty", "--ignore-quota-cache",
                      "--out", "--record-fallback", "--record-lens", "--reviewer", "--summary",
                      "--model", "--timeout", "--probe-model", "--no-probe-fallback",
                      "--fallback-model", "--no-fallback")
_PREPARE_CONFLICT_MSG = "--lens 와 함께 쓸 수 없다: %s"
# [1.11.1] 지우기도 리뷰를 요청하지 않고 결과 파일을 쓰지 않는다. 준비 · 기록과 한 번에 쓰지 않는다.
#   [2회차 배선 렌즈 질문] `--allow-sensitive` 는 받는다(diff 를 읽지 않으니 아무 일도 하지 않는다) — 준비 명령의 인자를 그대로
#   옮겨 와도 거부되지 않게.
_DISCARD_CONFLICTS = _PREPARE_CONFLICTS + ("--lens", "--prepare-fallback")
_DISCARD_CONFLICT_MSG = "--discard-lens 와 함께 쓸 수 없다: %s"
_FALLBACK_SCOPE_MSG = "--record-lens 는 --staged 또는 --paths 로 범위를 정해야 한다"
_FALLBACK_FIELDS_MSG = "--record-lens 는 --reviewer 와 --summary 가 필요하다(빈 값 불가)"
_FALLBACK_ONLY_MSG = "--reviewer · --summary 는 --record-lens 와 함께만 쓴다"
# cp949 검사가 훑도록 문자열 상수로 뺀다(Eng M5). em dash 를 쓰지 않는다.
_STATS_CONFLICT_MSG = ("--stats 는 집계만 한다 — 리뷰 인자와 함께 쓸 수 없다: %s")


def _named_in_argv(argv, names) -> List[str]:
    """argv 에 그 인자가 **사용자가 적은 형태로** 있는가. 약어까지 잡는다.

    ⛔ [Eng M6] 문자열 완전 일치로 보면 argparse 의 약어(`--stag` · `--ou=x`)가 샌다.
      `_peek_out` 과 같은 규칙을 쓴다 — `--` 로 시작하고 `=` 앞부분이 어떤 이름의
      **접두사**이면 그 이름을 적은 것으로 본다.
    ⚠ `--` 뒤는 인자가 아니라 값이다.
    """
    hit = []
    for token in list(sys.argv[1:] if argv is None else argv):
        if token == "--":
            break
        if not token.startswith("--"):
            continue
        head = token.split("=", 1)[0]
        for name in names:
            if name.startswith(head) and name not in hit:
                hit.append(name)
    return hit


def _peek_out(argv) -> Optional[str]:
    """argparse 로 본 해석을 하기 **전에** `--out` 값만 알아낸다.

    ⚠ [26.09.14 Gemini 교차리뷰 MEDIUM] 종전에는 `--out` 만 아는 임시 파서를 따로
      썼다. 그 파서는 `--model` 이 값을 받는다는 것을 몰라, `--model --out --staged`
      를 `--out=--staged` 로 읽고 **`--staged` 라는 파일을 만들었다.** 본 파서와
      같은 정의(`_build_parser`)로 해석해 두 해석이 갈리지 않게 한다.
    ⚠ 인자 오류로 본 파서가 해석을 못 하면(값 빠짐 등) 보수적으로 직접 훑는다:
      `--out=값` 이거나, `--out` 바로 뒤 토큰이 `-` 로 시작하지 않을 때만 경로로 본다.
      이 단계의 도움말 · 오류 출력은 삼킨다 — 사용자에게는 본 해석이 한 번만 알린다.
    """
    try:
        with contextlib.redirect_stdout(io.StringIO()), \
                contextlib.redirect_stderr(io.StringIO()):
            known, _ = _build_parser().parse_known_args(argv)
        return known.out
    except SystemExit:
        pass
    tokens = list(sys.argv[1:] if argv is None else argv)

    def is_out(flag):
        # 본 파서처럼 약어(`--o` · `--ou`)도 인정한다 — `--o` 로 시작하는 옵션은 `--out` 뿐이다
        #   [26.09.14 Gemini 교차리뷰 LOW].
        return len(flag) >= 3 and "--out".startswith(flag)

    found = None                          # argparse 처럼 **마지막** 값이 이긴다 [26.09.14 LOW]
    for i, tok in enumerate(tokens):
        if tok.startswith("--") and "=" in tok and is_out(tok.split("=", 1)[0]):
            found = tok.split("=", 1)[1] or None
        elif is_out(tok) and i + 1 < len(tokens) and not tokens[i + 1].startswith("-"):
            found = tokens[i + 1]
    return found


def _state_dir(create: bool = True) -> Tuple[Optional[str], str]:
    """결과 · 상태 파일을 둘 폴더와 그 **신뢰 상태**. 반환 `(경로, 상태)`.

    상태는 셋이다.
      `ok`      — 사용자 전용이 확실하다
      `shared`  — Windows 에서 `%LOCALAPPDATA%` 가 없어 공유 `%TEMP%` 로 떨어졌다
      `unsafe`  — 링크 · 남의 소유 · 만들 수 없음 (이때 경로는 None)

    ⛔ [1.5.0 Eng M2] 세 호출부의 실패 동작이 **서로 다르다** — 결과 폴더는 `mkdtemp` 로
      폴백하고, 쿼터 상태는 아예 쓰지 않으며, `--stats` 는 exit 2 다. 그래서 여기서
      폴백을 정하지 않고 상태만 돌려준다.
    ⚠ `create=False` 는 폴더를 **만들지 않는다.** `--stats` 가 빈 폴더를 새로 만들면
      "0건 · exit 0" 으로 조용히 끝나 사용자가 결과가 없다고 오해한다.
    """
    if os.name == "nt":
        base = os.environ.get("LOCALAPPDATA")
        # ⛔ [Eng M7] `%LOCALAPPDATA%` 가 없으면 공유 `%TEMP%` 다. 남이 심은 `reset_at` 으로
        #   게이트를 막을 수 있으므로(통과 위조는 불가 — DoS) 호출부가 구분할 수 있게 알린다.
        status = "ok" if base else "shared"
        d = os.path.join(base or tempfile.gettempdir(), "gemini-review")
        if create:
            try:
                os.makedirs(d, exist_ok=True)
            except OSError:
                return None, "unsafe"
        return d, status
    base = os.environ.get("XDG_STATE_HOME") or ""
    if not os.path.isabs(base):          # XDG 규약: 상대 경로는 무시한다
        base = os.path.join(os.path.expanduser("~"), ".local", "state")
    d = os.path.join(base, "gemini-review")
    try:
        if create:
            os.makedirs(d, mode=0o700, exist_ok=True)
        elif not os.path.isdir(d):
            return d, "ok"               # 없는 폴더는 "안전하지 않음" 이 아니라 **0건**이다
        st = os.lstat(d)
        if (stat.S_ISLNK(st.st_mode) or not stat.S_ISDIR(st.st_mode)
                or st.st_uid != os.getuid()):
            return None, "unsafe"
        # ⚠ [26.09.14 Gemini 교차리뷰 HIGH] "느슨하면 좁힌다"만으로는 부족하다. 내 소유
        #   폴더가 쓰기 권한 없이(0500, 엄격한 umask) 있으면 `& 0o077` 이 0 이라 그대로
        #   반환되고 결과 기록이 실패한다 → 정확히 0700 으로 맞춘다.
        if create and stat.S_IMODE(st.st_mode) != 0o700:
            os.chmod(d, 0o700)
        return d, "ok"
    except OSError:
        return None, "unsafe"


def _default_result_dir() -> str:
    """`--out` 을 주지 않았을 때 결과 JSON 을 둘 **사용자 전용** 폴더.

    ⛔ [26.09.14] 종전 기본값은 `tempfile.gettempdir()` 바로 아래
      `gemini_review_<시각>.json` 이었다. 이 PC 실측으로 `-rw-rw-r--` 파일
      137개가 공유 `/tmp` 에 쌓여 있었고, 담긴 것은 코드가 인용된 지적이다.
      같은 초에 끝난 두 실행은 서로 덮어썼다(→ 파일명에 PID).
    ⚠ 폴더가 **링크이거나 남의 소유**면 쓰지 않고 새 임시 폴더로 대체한다.
      [1.5.0 Eng M8] 대체하면 그 실행은 `--stats` 가 **영원히 못 본다** — 한 줄 알린다.
    """
    d, status = _state_dir(create=True)
    if d is None or status == "unsafe":
        fallback = tempfile.mkdtemp(prefix="gemini_review_out_")
        _say_note("결과 폴더가 안전하지 않아 임시 폴더에 남긴다",
                  "기본 폴더가 링크이거나 남의 소유이거나 만들 수 없다.",
                  "이 실행은 --stats 집계에 잡히지 않는다: %s" % fallback)
        return fallback
    return d


def _in_gate_dir(path: str) -> bool:
    """`path` 가 게이트 · 렌즈 리뷰 판단 · `--stats` 가 읽는 결과 폴더(신뢰 상태 ok) 바로 안에 있는가(1.11.2 21회차).

    결과 폴더를 믿을 수 없으면(링크 · 남의 소유 · 만들 수 없음) `_default_result_dir` 가 임시 폴더로, Windows 에서 사용자 폴더를
    찾지 못하면 공유 폴더로 대체한다 — 쓰기는 성공하지만 게이트(`commit_gate`)는 신뢰 상태 ok 인 결과 폴더만 읽는다.
    판단하지 못하면 거짓(보지 못한 쪽 — 종료 코드 2)이다.
    """
    try:
        base, trust = _state_dir(create=False)
        return (base is not None and trust == "ok"
                and os.path.realpath(os.path.dirname(os.path.abspath(path))) == os.path.realpath(base))
    except Exception:          # noqa: BLE001 — 판단하지 못하면 닫힌 쪽(보지 못함)
        return False


def _distrusted_dir_hint() -> Optional[str]:
    """게이트가 결과 폴더를 믿지 않아 **모든** 커밋을 막는 상태면 그 원인과 해결을 담은 안내 줄, 아니면 None(1.11.2 25회차).

    게이트(`commit_gate`)는 `_state_dir` 의 신뢰 상태가 ok 가 아니면 같은 내용의 렌즈 기록이 있어도 막는다 — 그때 '같은 내용의
    앞선 렌즈 기록이 있으면 커밋이 열린다' 는 틀린 안내다. 판정 · 응답을 결과 폴더에 남기지 못한 안내(`finish` 의 2 ·
    `_say_internal_error` · 결과 표시 뒤 중단)가 모두 이 한 곳으로 원인을 가른다.
    ⛔ [25회차 일반 · 호환성 · 배선 렌즈 low · 사용자 결정 26.12.07] 처음엔(24회차) `finish` 의 안내만 신뢰 상태를 봐, 같은 상태의
      응답 뒤 내부 오류 · 중단은 '앞선 렌즈 기록으로 커밋이 열린다 · 결과 폴더를 확인한다' 를 찍었다 — 다시 돌려도 같은 이유로
      막혔고 원인(Windows 의 %LOCALAPPDATA%)은 보이지 않았다.
    ⛔ [24회차 호환성 렌즈 low · 사용자 결정 26.12.06] Windows 에서 %LOCALAPPDATA% 가 없으면 결과 폴더가 공유 임시 폴더(shared)다 —
      원인은 링크 · 소유자가 아니라 그 환경 변수다(`_trust_refusal` · 게이트도 원인을 '공유 임시 폴더' 로 알린다).
    판단하지 못하면 None 이다 — 부르는 쪽의 일반 안내('커밋하지 말 것')로 간다.
    """
    try:
        base, trust = _state_dir(create=False)
    except Exception:          # noqa: BLE001 — 원인을 가르지 못하면 일반 안내
        return None
    if base is not None and trust == "ok":
        return None
    if trust == "shared":
        return ("게이트는 공유 임시 폴더(%LOCALAPPDATA% 가 없다)의 결과를 믿지 않아 커밋을 막는다 — LOCALAPPDATA 를 설정한 뒤 "
                "Gemini 리뷰를 다시 돌린다.")
    return "게이트는 결과 폴더를 믿을 수 없어 커밋을 막는다 — 결과 폴더(링크 · 소유자)를 고친 뒤 Gemini 리뷰를 다시 돌린다."


_QUOTA_STATE_NAME = "quota-state.json"
_QUOTA_QUERY_TIMEOUT = 20        # 실측 6초. `_run_agy` 는 여기에 120초를 더해 버려 쓸 수 없다
_QUOTA_MAX_HOURS = 72            # **추정 기록에만** 적용한다. 실측 최악이 63h45m 이었다
_QUOTA_STREAK_WARN = 2           # 이 횟수부터 화면에 게이트 부재 누적을 적는다


def _quota_state_path() -> Optional[str]:
    """쿼터 상태 파일. 폴더를 믿을 수 없으면 None — **대체 폴더를 만들지 않는다.**

    `mkdtemp` 로 대체하면 실행마다 새 폴더가 생겨 캐시가 조용히 무력해진다. 그럴 바에는
    캐시가 없는 편이 낫다 — 다음 실행이 609초를 쓰지만 그 사실이 화면에 보인다.
    ⚠ Windows 에서 `%LOCALAPPDATA%` 가 없어 공유 `%TEMP%` 로 떨어진 경우(`shared`)도
      쓰지 않는다. 남이 심은 `reset_at` 으로 게이트를 최대 72시간 막을 수 있다(Eng M7).
    """
    d, status = _state_dir(create=True)
    return os.path.join(d, _QUOTA_STATE_NAME) if d and status == "ok" else None


def _load_quota_state(path: Optional[str]) -> dict:
    """모델 이름 → 항목. 읽지 못하거나 모양이 깨졌으면 빈 dict — **막지 않는다.**

    ⛔ `main` 은 예기치 못한 예외를 전부 `internal_error`(exit 1)로 바꾼다. JSON 은 맞지만
      모양이 깨진 파일(`{"models": []}` · `reset_at: 123`)은 `TypeError` ·
      `AttributeError` 를 내므로 여기서 **전부** 잡는다.
    ⚠ 모르는 키는 무시한다(거부하지 않는다) — 1.5.1 이 필드를 더해도 1.5.0 이 남의 상태를
      버리지 않게.
    """
    if not path:
        return {}
    try:
        with io.open(path, encoding="utf-8") as fh:
            data = json.load(fh)
        models = data.get("models")
        if not isinstance(models, dict):
            return {}
        return dict((name, item) for name, item in models.items()
                    if isinstance(name, str) and isinstance(item, dict))
    except (OSError, ValueError, TypeError, AttributeError, KeyError):
        return {}


def _save_quota_state(path: Optional[str], models: dict) -> bool:
    """원자적으로 기록. 실패해도 **종료 코드를 바꾸지 않는다** — 성패만 돌려준다."""
    if not path:
        return False
    try:
        _write_json_atomic(path, {"models": models})
        return True
    except (OSError, ValueError, TypeError):
        return False


def _quota_entry_reset(entry: dict, now=None):
    """항목이 **아직 유효한 차단**이면 해제 시각, 아니면 None.

    ⚠ 72시간 상한과 `recorded_at` 미래 검사는 **추정 기록에만** 적용한다. `/quota` 가 준
      값은 권위 있으므로 자르지 않는다 — 자르면 실제보다 일찍 풀린 것으로 보여 609초를
      다시 태운다.
    """
    now = now or _utc_now()
    reset = _parse_utc(entry.get("reset_at"))
    if reset is None or reset <= now:
        return None
    if entry.get("source") != "quota_query":
        recorded = _parse_utc(entry.get("recorded_at"))
        if recorded is None or recorded > now:
            return None                  # 시계가 뒤로 갔다 — 믿지 않는다
        if (reset - recorded).total_seconds() > _QUOTA_MAX_HOURS * 3600:
            return None
    return reset


def _quota_query(agy: str, model: str, cwd: str, calls: Optional[List[dict]] = None,
                 timeout: int = _QUOTA_QUERY_TIMEOUT) -> Optional[List[dict]]:
    """`/quota` 의 그룹 목록. 읽지 못하면 None — **없다고 막지 않는다.**

    ⭐ [1.5.0] agy 의 print 모드는 읽기 전용 슬래시 명령을 **에이전트 턴 없이** 답한다.
      실측(agy 1.2.3): `usage` 전부 0 · `num_turns` 0 · `conversation_id` 빈 문자열 —
      즉 **토큰을 쓰지 않는다.** 그래서 "커밋당 총 토큰을 늘리지 않는다" 는 제약을 지킨다.
      소요는 실측 6초라 공짜는 아니다 → 차단이 기록된 뒤에만 부른다(호출부 참조).
    ⚠ agy 호출은 `_run_agy` **한 곳**을 쓴다 — `--mode plan` · stdin 차단 · 바깥 상한이 거기
      한 자리에 모여 있고, 흩어 두면 그 중 하나가 빠진다(26.09.15 S5, 실제로 세 자리에서
      한 번씩 빠졌다). 짧은 상한이 필요해 `margin` 만 줄인다 — 모델이 도는 호출이 아니라
      여유를 깎아도 정상 응답을 자를 위험이 없다.
    """
    run = _run_agy(agy, model, ["-p", "/quota", "--output-format", "json"],
                   cwd, "%ds" % timeout, timeout, margin=5)
    if calls is not None:
        # 조회도 `_meta.calls` 에 남긴다. 단락 경로의 불변식은 "구조화(`structured`) 호출이
        #   0회" 이지 "agy 호출이 0회" 가 아니다 — 무엇을 했는지 감추면 안 된다.
        calls.append(_call_record("quota_query", model, run,
                                  "ok" if run.rc == 0 else "tool_error", "", ""))
    if run.rc != 0:
        return None
    try:
        payload = json.loads(run.stdout)
    except ValueError:
        return None
    if not isinstance(payload, dict):
        return None
    command = payload.get("command")
    if not isinstance(command, dict) or command.get("name") != "usage":
        return None                      # agy 판이 바뀌어 모양이 다르다 — 믿지 않는다
    data = command.get("data")
    if not isinstance(data, dict) or not isinstance(data.get("groups"), list):
        return None
    return data["groups"]


def _quota_group_for_model(groups: List[dict], model: str) -> Optional[dict]:
    """모델이 속한 쿼터 그룹. **정확히 하나일 때만** 인정한다.

    `/quota` 는 모델을 계열로 묶어 답한다(실측: `Gemini Models` · `Claude and GPT models`).
    모델 id 의 첫 토큰(`gemini-3.1-pro-high` → `gemini`)을 그룹 이름에서 찾는다.
    ⚠ 0개거나 2개 이상이면 None 을 돌려 **막지 않는다.** 비대칭이 분명하다 — 잘못 막으면
      그 기기의 커밋 게이트가 사라지고, 못 막으면 609초를 한 번 더 태울 뿐이다.
    ⛔ [1.10.2 실측] 26.10.22 부터 `Gemini 4 Argon` 그룹이 따로 생겨 `gemini` 가 두 그룹에 걸렸다 — 대응이 None 이 돼
      `/quota` 확인이 **조용히 꺼지고** 저장된 추정값만 쓰였다(`_meta.quota_source: cached`). 둘 이상이면 모델 id 의
      나머지 낱말(판 · 등급 접미사 제외: flash · pro · argon)로 좁힌다 — 그룹 **이름**에 있으면 그 그룹, 아니면 그룹
      **설명**의 "gemini flash" · "gemini pro" 꼴(실측 설명: "Models within this group: Gemini Flash, Gemini Pro").
      낱말 하나만 찾지 않는 것은 Argon 그룹 설명에도 "paid Pro plans" 가 있기 때문이다.
    """
    parts = (model or "").strip().lower().split("-")
    token = parts[0]
    if not token:
        return None
    hits = [g for g in groups
            if isinstance(g, dict) and token in str(g.get("name", "")).lower()]
    words = [w for w in parts[1:] if w and not w[0].isdigit() and w not in ("high", "medium", "low")]

    def says(g, w):
        text = (str(g.get("name", "")) + " " + str(g.get("description", ""))).lower()
        return re.search(r"\b%s\b" % re.escape(w), text) is not None

    if len(hits) == 1 and words and not any(says(hits[0], w) for w in words) and any(
            says(g, w) for g in groups if isinstance(g, dict) and g is not hits[0] for w in words):
        # [2회차 적대적 렌즈 low] 계열 토큰이 그룹 하나에만 걸려도, 모델 낱말(flash 등)이 그 그룹엔 없고 **다른 그룹에**
        #   있으면 엉뚱한 그룹이다(예: "Flash and Pro models" · "Gemini 4 Argon" 이면 flash 가 Argon 에 붙었다).
        return None
    if len(hits) > 1:
        by_name = [g for g in hits if any(re.search(r"\b%s\b" % re.escape(w), str(g.get("name", "")).lower())
                                          for w in words)]
        hits = by_name or [g for g in hits
                           if any("%s %s" % (token, w) in str(g.get("description", "")).lower() for w in words)]
    return hits[0] if len(hits) == 1 else None


def _quota_blocked(group: dict, now=None):
    """차단 중이면 `(해제 시각, 차단 버킷들)`, 아니면 None.

    ⚠ 여유를 두지 않고 **정확히 0** 과 비교한다. 실측 차단값이 `remaining_fraction: 0`
      이었고, 여유를 두면 쿼터가 남았는데도 막는다.
    ⚠ 해제 시각을 읽지 못했거나 이미 지난 버킷은 세지 않는다 — 언제 풀리는지 말할 수 없는
      차단으로 게이트를 막으면 사용자가 기다릴 근거를 잃는다.
    """
    now = now or _utc_now()
    hit = []
    for bucket in group.get("buckets") or []:
        if not isinstance(bucket, dict):
            continue
        frac = bucket.get("remaining_fraction")
        if isinstance(frac, bool) or not isinstance(frac, (int, float)) or frac > 0:
            continue
        when = _parse_utc(bucket.get("reset_time"))
        if when is None or when <= now:
            continue
        hit.append((when, bucket))
    if not hit:
        return None
    hit.sort(key=lambda pair: pair[0])
    return hit[-1][0], [b for _, b in hit]   # 여럿이면 가장 늦게 풀리는 쪽까지 막힌다


def _fmt_until(reset) -> str:
    """`(49h20m 뒤 · 09-18 09:49 로컬)`. 남은 시간과 **절대 시각**을 함께 보여 준다.

    남은 시간만 적으면 기록 당시 값인지 지금 값인지 구분되지 않는다(캐시 단락의 본문에는
    기록 당시 원문이 그대로 실린다).
    """
    secs = max(0, int((reset - _utc_now()).total_seconds()))
    local = datetime.fromtimestamp(
        time.time() + secs).strftime("%m-%d %H:%M")
    return "%s 뒤 · %s 로컬" % (_fmt_hms(secs) or "0s", local)


def _quota_guard(fn, *args, **kwargs):
    """쿼터 상태 부작용은 **판정 · 종료 코드를 바꿀 수 없다**(1.5.0 상태 불변식).

    ⛔ `main` 은 예기치 못한 예외를 전부 `internal_error`(exit 1)로 바꾼다. 상태 기록 하나가
      깨끗한 exit 4("기다리면 풀린다")를 exit 1("스크립트 결함이다")로 뒤집으면 처방이
      정반대가 된다. 실측으로 확인했다 — 이 가드가 없을 때 가짜 agy 의 서명이 하나 달라진
      것만으로 결과 계약 매트릭스의 쿼터 행이 exit 1 이 됐다.
    ⚠ `except Exception` 이 넓은 것은 **의도**다. 이 경로에서 잃을 수 있는 것은 캐시뿐이고,
      잃지 말아야 할 것은 판정이다. 무엇이 터졌는지는 화면에 남긴다.
    """
    try:
        return fn(*args, **kwargs)
    except Exception as exc:                 # noqa: BLE001 — 위 docstring 참조
        _say_note("쿼터 상태를 다루지 못했다",
                  "%s: %s" % (exc.__class__.__name__, str(exc)[:200]),
                  "다음 실행이 같은 대기를 다시 쓴다. 판정과 종료 코드는 그대로다.")
        return None


def _quota_short_circuit(agy: str, model: str, cwd: str, state_path: Optional[str],
                         models: dict, calls: Optional[List[dict]] = None):
    """차단 기록이 있을 때만 `/quota` 로 확인한다. 아직 차단이면 `(해제 시각, 항목)`.

    ⛔ **차단 기록이 없으면 조회하지 않는다.** 조회는 토큰 0 이지만 실측 6초다. 차단되지
      않은 날이 대부분이므로 매 리뷰에 얹을 값이 아니다 — 첫 차단은 429 가 알려 준다
      (C1 수정으로 하드 상한에 걸린 경우까지 잡는다).
    반환이 None 이면 그대로 진행한다. 풀린 것이 확인되면 항목을 지운다 —
    **조회 성공이 곧 해제 신호다**(그래서 별도의 재탐색이 필요 없다).
    """
    entry = models.get(model)
    if not isinstance(entry, dict):
        return None
    cached_reset = _quota_entry_reset(entry)

    groups = _quota_query(agy, model, cwd, calls)
    if groups is not None:
        group = _quota_group_for_model(groups, model)
        if group is not None:
            blocked = _quota_blocked(group)
            if blocked is None:
                models.pop(model, None)          # 풀렸다 — 기록을 지우고 정상 진행
                _save_quota_state(state_path, models)
                return None
            reset, buckets = blocked
            entry["reset_at"] = reset.strftime(_UTC_FMT)
            entry["source"] = "quota_query"
            entry["cached_hits"] = int(entry.get("cached_hits") or 0) + 1
            entry.setdefault("blocked_since", entry.get("recorded_at") or _utc_now_str())
            models[model] = entry
            _save_quota_state(state_path, models)
            return reset, entry, "quota_query", buckets
        # 모델을 그룹에 대응시키지 못했다 — 막지 않고 저장된 값으로만 판단한다.
    if cached_reset is None:
        return None
    entry["cached_hits"] = int(entry.get("cached_hits") or 0) + 1
    models[model] = entry
    _save_quota_state(state_path, models)
    return cached_reset, entry, "cached", []


def _quota_cache_hit(agy: str, model: str, cwd: str, calls: List[dict]):
    """`model` 에 기록된 쿼터 차단이 아직 유효하면 `_quota_short_circuit` 의 결과, 아니면 None(1.10.2)."""
    state_path = _quota_guard(_quota_state_path)
    models = _quota_guard(_load_quota_state, state_path) or {}
    return _quota_guard(_quota_short_circuit, agy, model, cwd, state_path, models, calls)


def _quota_cached_result(hit, model: str, standin: bool = False) -> Tuple[str, dict, dict]:
    """기록된 쿼터 차단으로 리뷰를 요청하지 않고 끝낼 때의 `(mode, body, _meta 필드)`. 화면 안내도 여기서 한다.

    `standin` 이면 대체 주 모델 단락이다 — 그때는 기본 모델 확인 · 목록 조회를 이미 했으므로 "agy 를 부르지 않았다"
    가 사실이 아니다(1.10.2 대체 리뷰 1회차 적대적 렌즈 질문).
    """
    reset, entry, source, buckets = hit
    streak = int(entry.get("cached_hits") or 0)
    since = _parse_utc(entry.get("blocked_since"))
    _say_not_reviewed(
        ("구독 사용량 한도에 걸려 있다(%s) — 대체 주 모델로 리뷰를 요청하지 않았다" if standin else
         "구독 사용량 한도에 걸려 있다(%s) — agy 를 부르지 않았다") % model,
        "[%s 기록 당시 원문] %s" % (entry.get("recorded_at") or "?",
                                entry.get("detail") or "쿼터 한도"),
        "%s 이 지난 뒤 **같은 모델로** 다시 돌릴 것. 모델을 낮추지 않는다."
        % _fmt_until(reset))
    # ⛔ [DX critical] 단락은 609초를 0.1초로 만든다 — 사람이 **게이트가 없다는 사실
    #   자체를** 못 보게 된다. 누적을 화면에 적어 그 부재를 보이게 한다.
    if streak >= _QUOTA_STREAK_WARN:
        hours = int((_utc_now() - since).total_seconds() // 3600) if since else None
        _safe_print("   ⚠ 이 기기에서 게이트 없이 %d회째다%s."
                    % (streak, " · 멈춘 지 %d시간" % hours if hours else ""))
    return "quota_exhausted", {
        "error": entry.get("detail") or "쿼터 한도",
        "retry_after": _fmt_hms(int((reset - _utc_now()).total_seconds())) or None,
        "note": "agy 구독 사용량 한도로 리뷰가 수행되지 않았다. 통과가 아니다."}, dict(
        quota_cached=True, quota_source=source, quota_cached_streak=streak,
        quota_buckets=[b.get("id") for b in buckets] or None)


def _record_quota_block(agy: str, model: str, cwd: str, detail: str,
                        calls: Optional[List[dict]] = None) -> dict:
    """429 를 만났을 때 차단을 기록한다. 반환은 `_meta` 에 실을 필드.

    권위 있는 값을 먼저 노린다 — 이미 609초를 쓴 뒤라 6초짜리 `/quota` 는 무시할 만하고,
    그 대가로 **추정이 아닌** `reset_time` 을 저장한다. 조회가 답하지 못하면 오류 문자열의
    `Resets in …` 을 읽어 추정으로 기록하고(72시간 상한), 그것도 못 읽으면 보수적으로
    15분만 막는다 — 손익이 비대칭이다(최대 15분 대 매 실행 609초).
    """
    now = _utc_now()
    meta: dict = {}
    reset = None
    source = "error_hint"
    groups = _quota_query(agy, model, cwd, calls)
    if groups is not None:
        group = _quota_group_for_model(groups, model)
        if group is not None:
            blocked = _quota_blocked(group, now)
            if blocked is not None:
                reset, _ = blocked
                source = "quota_query"
            meta["quota_probe"] = "blocked" if blocked else "clear"
    if reset is None:
        secs = _quota_reset_seconds(detail)
        if secs is None:
            meta["quota_reset_raw"] = _first_line(detail)[:300]
            _say_note("쿼터 재설정 시각을 읽지 못했다",
                      "오류 문구에서 `Resets in …` 을 찾지 못했다.",
                      "보수적으로 15분만 막는다 — 그 뒤 실행은 다시 609초를 쓸 수 있다.")
            secs = 15 * 60
        reset = now + timedelta(seconds=min(secs, _QUOTA_MAX_HOURS * 3600))

    path = _quota_state_path()
    if path is None:
        _say_note("쿼터 차단을 기록하지 못했다", "상태 폴더를 믿을 수 없다.",
                  "다음 실행이 같은 대기를 다시 쓴다.")
        return meta
    models = _load_quota_state(path)
    previous = models.get(model) if isinstance(models.get(model), dict) else {}
    models[model] = {
        "reset_at": reset.strftime(_UTC_FMT), "recorded_at": _utc_now_str(),
        "source": source, "detail": _first_line(detail)[:300],
        "blocked_since": previous.get("blocked_since") or _utc_now_str(),
        "cached_hits": int(previous.get("cached_hits") or 0)}
    if not _save_quota_state(path, models):
        _say_note("쿼터 차단을 기록하지 못했다", "상태 파일에 쓰지 못했다.",
                  "다음 실행이 같은 대기를 다시 쓴다.")
    return meta


def _clear_quota_block(model: str) -> None:
    """그 모델의 호출이 `ok` 로 끝났을 때만 항목을 지운다.

    ⚠ 지우기 직전에 다시 읽어, 그 사이 다른 세션이 새로 기록한 차단을 덮지 않는다.
    """
    path = _quota_state_path()
    if path is None:
        return
    models = _load_quota_state(path)
    if models.pop(model, None) is not None:
        _save_quota_state(path, models)


_STATS_FILE_CAP = 5000           # mtime 최신순. 넘으면 잘렸다는 사실을 알린다
# 회차로 세는 mode — 리뷰를 위해 agy 에 **실제로 요청을 보낸** 실행이다.
#   `check` 는 진단이고, `quota_cached` 단락과 `internal_error` 는 요청을 보내지 않았다.
_STATS_ROUND_MODES = frozenset((
    "reviewed", "text_fallback", "parse_failed", "timeout", "quota_exhausted",
    "tool_unavailable", "review_unavailable", "primary_model_unavailable",
    "model_unavailable", "tool_error", "response_lost"))
_STATS_VERDICT_MODES = frozenset(("reviewed",))   # 통과율의 분모


def _stats_read(path: str) -> Optional[dict]:
    """결과 파일 하나에서 **집계에 필요한 필드만** 뽑는다. 읽지 못하면 None.

    ⛔ [Eng M5] 파일을 통째로 메모리에 올리면 `text_fallback` 의 `raw_text` 나 대량
      findings 가 섞였을 때 터진다. 개별 파일이 깨졌다고 전체 집계를 잃어서도 안 된다 —
      건너뛰고 "읽지 못한 N건" 으로 보고한다.
    """
    try:
        with io.open(path, encoding="utf-8") as fh:
            body = json.load(fh)
        meta = body.get("_meta")
        if not isinstance(meta, dict):
            return None
        scope = meta.get("scope") if isinstance(meta.get("scope"), dict) else {}
        calls = meta.get("calls") if isinstance(meta.get("calls"), list) else []
        usage: dict = {}
        incomplete = False
        for call in calls:
            if not isinstance(call, dict):
                continue
            # [1.9.0 교차리뷰 HIGH] `models`(목록 조회)도 토큰이 없다 — 빼지 않으면 대체 주 모델로
            #   통과한 정상 리뷰가 전부 "토큰 불완전" 으로 집계된다. 토큰 없는 단계는 표 한 곳에서 본다.
            if call.get("stage") in _NO_TOKEN_STAGES:
                continue                 # 토큰이 없거나 무시할 만하다
            values = call.get("usage")
            if not isinstance(values, dict):
                incomplete = True
                continue
            for key, value in values.items():
                if isinstance(value, bool) or not isinstance(value, (int, float)):
                    continue
                usage[str(key)] = usage.get(str(key), 0) + value
        return {
            "mode": meta.get("mode"), "exit_code": meta.get("exit_code"),
            "passed": bool(meta.get("passed")),
            "written_at": _parse_utc(meta.get("written_at")) or _file_time(path),
            "repo": scope.get("repo"), "branch": scope.get("branch"),
            "key_sha": scope.get("merge_base_sha") or scope.get("base_sha")
            or scope.get("head_sha"),
            "diff_sha256": meta.get("diff_sha256"),
            "diff_bytes": meta.get("diff_bytes"),
            # [3회차 보안 렌즈 low] 문자열일 때만 받는다 — 리스트 하나가 집합 조회에서 TypeError 로 `--stats` 를 죽였다.
            "run_id": meta.get("run_id") if isinstance(meta.get("run_id"), str) else None,
            "quota_cached": bool(meta.get("quota_cached")),
            "findings": len(body.get("findings") or []) if isinstance(
                body.get("findings"), list) else 0,
            "seconds": meta.get("elapsed_seconds"),
            "usage": usage, "usage_incomplete": incomplete}
    except (OSError, ValueError, TypeError, AttributeError, KeyError):
        return None


def _file_time(path: str) -> Optional[datetime]:
    """1.4.x 파일에는 `written_at` 이 없다 — 파일명의 `YYYYMMDD_HHMMSS` 를 **로컬** 시각으로
    읽어 UTC 로 정규화한다(그 시절 코드가 `datetime.now()` 로 지었다).

    ⛔ [Eng H4] 읽는 즉시 UTC 로 맞추지 않으면 `written_at`(UTC)과 한 정렬·한 필터에서
      섞인다. CI 는 UTC 라 그 회귀가 **영원히 빨개지지 않는다.**
    """
    name = os.path.basename(path)
    m = re.search(r"(\d{8})_(\d{6})", name)
    if not m:
        return None
    try:
        local = datetime.strptime(m.group(1) + m.group(2), "%Y%m%d%H%M%S")
    except ValueError:
        return None
    # ⛔ [26.09.16 교차리뷰 HIGH] `time.timezone` 을 손으로 빼지 말 것. 그 값은 **UTC 기준
    #   서쪽으로의 초**라 KST 에서 -32400 이고, DST 분기까지 얹으면 부호를 뒤집기 쉽다 —
    #   실제로 그렇게 짰다가 KST 오전 10시가 UTC 19:00(18시간 미래)으로 나왔고, 그러면
    #   과거 결과가 미래로 둔갑해 `--since` 필터가 통째로 어긋난다.
    #   `mktime` → `utcfromtimestamp` 는 OS 에 맡기므로 DST 도 자동으로 맞는다.
    try:
        stamp = time.mktime(local.timetuple())
    except (OverflowError, ValueError):
        return None
    return datetime(1970, 1, 1) + timedelta(seconds=stamp)


def _median(values):
    if not values:
        return None
    ordered = sorted(values)
    mid = len(ordered) // 2
    return ordered[mid] if len(ordered) % 2 else (ordered[mid - 1] + ordered[mid]) / 2.0


def _percentile(values, pct):
    if not values:
        return None
    ordered = sorted(values)
    idx = min(len(ordered) - 1, max(0, int(round((pct / 100.0) * len(ordered) + 0.5)) - 1))
    return ordered[idx]


def _run_stats(args) -> int:
    """쌓인 결과 파일을 집계한다. **agy 를 부르지 않고 결과 파일도 쓰지 않는다.**

    종료 코드는 0(집계함 · 0건 포함) 또는 2(폴더를 믿을 수 없음)다. 개별 파일이 깨진 것은
    건너뛰고 "읽지 못한 N건" 으로 보고하며 0 을 유지한다 — 파일 하나로 전체를 잃지 않는다.
    """
    if args.stats_dir:
        base = os.path.abspath(os.path.expanduser(args.stats_dir))
        if not os.path.isdir(base):
            _safe_print("⛔ --stats-dir 경로가 폴더가 아니다: %s" % base)
            return EXIT_TOOL_ERROR
    else:
        base, status = _state_dir(create=False)
        if base is None or status == "unsafe":
            _safe_print("⛔ 결과 폴더를 믿을 수 없다(링크 · 남의 소유 · 읽기 실패).")
            _safe_print("   --stats-dir 로 폴더를 직접 지정하거나 폴더 권한을 확인할 것.")
            return EXIT_TOOL_ERROR

    window = _since_seconds(args.since)
    if window is None:
        _safe_print("⚠ --since %r 를 읽지 못해 기본 14일로 집계한다(d · h · m · s 단위)." % args.since)
        window = 14 * 86400
    since = _utc_now() - timedelta(seconds=window)
    if not args.stats_dir and window > _RESULT_RETENTION_DAYS * 86400:
        # [1.10.2] 결과 폴더는 보존 기한이 지난 결과를 지운다(`_sweep_old_results`) — 0건을 "리뷰가 없었다" 로 읽지 않게.
        _safe_print("⚠ 결과 폴더는 %d일이 지난 결과를 지운다 — 그보다 앞선 기간은 집계되지 않는다."
                    % _RESULT_RETENTION_DAYS)
    try:
        names = [n for n in os.listdir(base)
                 if n.startswith("gemini_review_") and n.endswith(".json")]
    except OSError:
        names = []
    if not names:
        _safe_print("결과 0건 — 집계할 것이 없다 (%s)" % base)
        _safe_print("   1.10.0 까지 `--out` 으로 다른 경로에 쓴 결과는 집계에 들어가지 않는다(1.10.1 부터는 사본이 남는다).")
        return EXIT_PASSED

    paths = [os.path.join(base, n) for n in names]
    truncated = 0
    if len(paths) > _STATS_FILE_CAP:
        paths.sort(key=lambda p: os.path.getmtime(p), reverse=True)
        truncated = len(paths) - _STATS_FILE_CAP
        paths = paths[:_STATS_FILE_CAP]

    rows, unreadable = [], 0
    seen_runs = set()
    for path in paths:
        row = _stats_read(path)
        if row is None:
            unreadable += 1
            continue
        # [1.10.2] `--out` 이 결과 폴더 안이면 그 파일과 사본이 같은 실행이다 — `_meta.run_id` 로 한 번만 센다.
        # ⛔ [1.11.1 4회차 배선 · 상태 · 일반 · 적대적 렌즈 low] 사본은 **내용이 같은** 두 파일이다 — run_id 와 mode · 종료 코드가
        #   모두 같을 때만 접는다. 같은 실행이 판정을 쓴 뒤 예외로 내부 오류 기록을 따로 남기면(결과 파일 이름의 순번), run_id 만
        #   보던 거르기가 폴더 목록 순서에 따라 판정 쪽을 버려 회차 · 통과 수에서 빠뜨렸다.
        if row.get("run_id"):
            copy_key = (row["run_id"], row.get("mode"), row.get("exit_code"))
            if copy_key in seen_runs:
                continue
            seen_runs.add(copy_key)
        if row["written_at"] is None or row["written_at"] >= since:
            rows.append(row)

    rounds = [r for r in rows if r["mode"] in _STATS_ROUND_MODES and not r["quota_cached"]]
    judged = [r for r in rounds if r["mode"] in _STATS_VERDICT_MODES]
    cached = [r for r in rows if r["quota_cached"]]
    blocks = [r for r in rounds if r["mode"] == "quota_exhausted"]
    fallbacks = [r for r in rows if r["mode"] in _LENS_RECORD_MODES]

    _safe_print("gemini-review --stats · 최근 %s · %s" % (args.since, base))
    _safe_print("")
    _safe_print("회차 %d · 판정이 난 회차 %d · 통과 %d (%s)"
                % (len(rounds), len(judged), len([r for r in judged if r["passed"]]),
                   _pct(len([r for r in judged if r["passed"]]), len(judged))))
    _safe_print("쿼터 차단 %d회 · 캐시 단락 %d회 · 렌즈 리뷰 기록 %d건 · 읽지 못한 파일 %d건%s"
                % (len(blocks), len(cached), len(fallbacks), unreadable,
                   " · 상한으로 잘린 %d건" % truncated if truncated else ""))

    # 루프 키별 회차 — 커밋 단위로 묶는다. 1.4.x 파일은 키가 없어 따로 센다.
    loops: dict = {}
    keyless = 0
    for row in rounds:
        if not row["repo"] or not row["key_sha"]:
            keyless += 1
            continue
        loops.setdefault((row["repo"], row["branch"], row["key_sha"]), []).append(row)
    if loops:
        sizes = [len(v) for v in loops.values()]
        singles = len([1 for n in sizes if n == 1])
        _safe_print("")
        _safe_print("루프 %d개 · 회차 중앙값 %s · p90 %s · 최대 %d"
                    % (len(loops), _median(sizes), _percentile(sizes, 90), max(sizes)))
        # ⚠ 쪼개짐 지표를 **p90 보다 먼저** 본다. 기본 실행(`--base HEAD~1`)에서 수정 커밋을
        #   쌓으면 키가 회차마다 갈려 회차를 과소 계상한다(Eng M6).
        _safe_print("  키 1회짜리 루프 %d개 (%s) — 이 값이 크면 위 회차 수를 믿지 말 것"
                    % (singles, _pct(singles, len(loops))))
        grew, fixed = _loop_shapes(loops)
        _safe_print("  범위 증가형 %d · 범위 고정형 %d — 증가형은 수정이 새 결함을 낳는 쪽,"
                    % (grew, fixed))
        _safe_print("  고정형은 한 번에 다 못 찾는 쪽이다(처방이 다르다)")
    if keyless:
        _safe_print("  키 없음 %d회 (1.4.x 결과 — repo · branch 가 없다)" % keyless)

    # ⚠ 해시가 있는 회차끼리만 센다. 1.4.x 결과에는 `diff_sha256` 이 없어, 전체 회차 수에서
    #   빼면 "전부 반복" 이라는 거짓이 나온다(실측으로 확인했다).
    hashed = [r["diff_sha256"] for r in rounds if r["diff_sha256"]]
    repeats = len(hashed) - len(set(hashed))
    if repeats > 0:
        _safe_print("  같은 diff 를 다시 리뷰한 회차 %d (코드를 안 고치고 돌렸다)" % repeats)

    secs = [r["seconds"] for r in rounds if isinstance(r["seconds"], (int, float))]
    if secs:
        _safe_print("")
        _safe_print("소요 중앙값 %.0f초 · 최대 %.0f초" % (_median(secs), max(secs)))

    keys = sorted(set(k for r in rounds for k in r["usage"]))
    incomplete = len([1 for r in rounds if r["usage_incomplete"]])
    _safe_print("")
    if not keys:
        _safe_print("리뷰당 토큰: 기록 없음 (1.4.x 결과이거나 래퍼에 usage 가 없었다)")
    else:
        for key in keys:
            values = [r["usage"][key] for r in rounds if key in r["usage"]]
            _safe_print("  %-18s 중앙값 %s · 최대 %s (%d회)"
                        % (key, _median(values), max(values), len(values)))
    if incomplete:
        _safe_print("  ⚠ 토큰 불완전 %d회 (텍스트 재시도 · 하드 상한 등으로 래퍼가 없었다)"
                    % incomplete)
    return EXIT_PASSED


def _loop_shapes(loops: dict):
    """루프를 **범위 증가형 · 고정형**으로 가른다. 반환 `(증가, 고정)`.

    OQ6 분류(2026-09-16)에서 이것이 원인을 가르는 유일하게 확실한 손잡이였다 —
    범위가 커지는 루프는 (ii) 수정이 만든 결함이, 고정된 루프는 (i) 처음부터 있던 결함이
    지배한다(실측 27% 대 67%). 처방이 다르므로 섞어 세면 안 된다.
    """
    grew = fixed = 0
    for rows in loops.values():
        sizes = [r["diff_bytes"] for r in sorted(
            rows, key=lambda r: r["written_at"] or datetime.min)
            if isinstance(r["diff_bytes"], int)]
        if len(sizes) < 2:
            continue
        # 마지막이 처음보다 1.5배 넘게 커졌으면 "범위가 자란 루프" 로 본다.
        (grew, fixed) = (grew + 1, fixed) if sizes[-1] > sizes[0] * 1.5 else (grew, fixed + 1)
    return grew, fixed


def _pct(part: int, whole: int) -> str:
    return "%.0f%%" % (100.0 * part / whole) if whole else "-"


def _write_json_atomic(path: str, payload: dict) -> None:
    """같은 폴더의 임시 파일에 쓰고 `os.replace` 로 바꿔 끼운다.

    ⛔ [26.09.14 실측] `open(path, "w")` 로 곧장 쓰면, 기록 도중 종료(신호 ·
      예외)되었을 때 **잘린 JSON** 이 남는다(`JSONDecodeError`).
    ⚠ 임시 파일은 `mkstemp` 라 0600 이다. 바꿔 끼운 결과 파일도 0600 이 된다
      (코드가 인용된 결과이므로 의도다).
    """
    d = os.path.dirname(os.path.abspath(path))
    ascii_only = False
    try:
        json.dumps(payload, ensure_ascii=False).encode("utf-8")
    except UnicodeEncodeError:
        # ⛔ [1.11.1] 짝 없는 서로게이트(`"\ud800"` — JSON 이스케이프로 온 응답에 있을 수 있다)는 utf-8 로 쓸 수 없다.
        #   그대로 두면 응답을 받은 뒤 결과를 쓰다 UnicodeEncodeError 로 죽어 응답이 사라졌다. ASCII 이스케이프로 쓰면
        #   읽었을 때 같은 값이다.
        ascii_only = True
    fd, tmp = tempfile.mkstemp(prefix=".gemini_review_", suffix=".tmp", dir=d)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(payload, f, ensure_ascii=ascii_only, indent=2)
        os.replace(tmp, path)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


class _AgyRun(object):
    """agy 호출 한 번의 결과. **`_run_agy` 만 만든다.**

    `rc` 는 agy 의 종료 코드, 프로세스를 끝까지 기다리지 못했으면 None 이다
    (`hard_timeout` · `error` 중 하나가 원인을 말한다).
    """

    def __init__(self, rc, stdout="", stderr="", elapsed=0.0, hard_limit=0,
                 hard_timeout=False, error=""):
        self.rc = rc
        self.stdout = stdout
        self.stderr = stderr
        self.elapsed = elapsed
        self.hard_limit = hard_limit
        self.hard_timeout = hard_timeout
        self.error = error


_UTC_FMT = "%Y-%m-%dT%H:%M:%SZ"


def _utc_now() -> datetime:
    """시각 비교의 **유일한** 기준(1.5.0).

    ⛔ 이 파일의 다른 시각은 전부 로컬이다(`started_at` · 결과 파일명). `_meta.written_at` 과
      쿼터 상태는 UTC 로 적으므로, 한 곳에서만 만들지 않으면 KST 에서 9시간 어긋난다.
    ⚠ `datetime.utcnow()` 는 3.12 가 경고를 낸다 — aware 로 만들고 tzinfo 를 떼어 쓴다.
    """
    return datetime.now(timezone.utc).replace(tzinfo=None)


def _utc_now_str() -> str:
    return _utc_now().strftime(_UTC_FMT)


def _parse_utc(text) -> Optional[datetime]:
    """`2026-09-23T02:30:41Z` → naive UTC. 읽지 못하면 None.

    ⛔ `datetime.fromisoformat` 을 쓰지 말 것 — 3.7~3.10 이 `Z` 접미사를 거부해 **조용히**
      실패한다. CI 와 개발 기기가 3.12 라 그 회귀는 테스트로 잡히지 않는다.
    """
    if not isinstance(text, str):
        return None
    try:
        return datetime.strptime(text.strip(), _UTC_FMT)
    except ValueError:
        return None


def _diff_bytes(diff: str) -> bytes:
    """리뷰에 **실제로 보낸 바이트**. 해시와 파일 쓰기가 같은 것을 쓰게 한 곳에 둔다.

    ⚠ 이것은 `git diff` 의 원본 바이트가 아니라 **스크립트가 디코딩·재인코딩한 UTF-8** 이다
      (`_git` 이 `utf-8/replace` 로 읽는다). 나중에 커밋 게이트 hook 을
      `git diff | sha256sum` 으로 짜면 값이 맞지 않는다 — 같은 헬퍼를 쓸 것.
    """
    return diff.encode("utf-8", "surrogateescape")


def _sha256_hex(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _decode_stream(data) -> str:
    """자식 프로세스의 stdout · stderr 를 문자열로. 하드 상한에 걸린 호출은 None 일 수 있다.

    `subprocess.TimeoutExpired` 의 `stdout` · `stderr` 는 아무것도 못 읽었으면 None 이고,
    `subprocess.run` 의 정상 반환은 항상 bytes 다. 두 자리가 같은 규칙을 쓰게 모아 둔다.
    """
    if not data:
        return ""
    if isinstance(data, bytes):
        return data.decode("utf-8", "replace").strip()
    return str(data).strip()


def _run_agy(agy: str, model: str, extra: List[str], cwd: str,
             timeout_spec: str, default_secs: int, margin: int = None) -> _AgyRun:
    """agy 를 부르는 **유일한** 자리. `--mode plan` · stdin 차단 · 바깥 하드 상한을 여기서만 건다.

    ⛔ [26.09.14 Eng 교차리뷰 S5] 종전에는 세 함수(구조화 · 생존 확인 · 텍스트 재시도)가
      각자 `subprocess.run` · 상한 · `--mode plan` 을 적었다. "종료 코드를 안 본다" 결함이
      그 세 자리에서 **한 번씩 따로** 났다 — 모아 두면 빠질 자리가 하나다.
    ⚠ `extra` 에 `--mode` 를 넣지 말 것. 두 번 주면 어느 값이 이기는지 agy 에 달린다
      (테스트가 명령마다 `--mode plan` 이 정확히 한 번인지 본다).
    ⚠ 바깥 상한은 agy 자신의 `--print-timeout` 보다 넉넉하다(`_HARD_TIMEOUT_MARGIN`).
      응답 불능이 의심되는 도구에게 상한을 맡기지 않기 위한 것이다(26.09.10).
    """
    cmd = [agy, "--mode", "plan",         # ★ read-only 고정 (협상 대상 아님)
           "--model", model] + list(extra)
    # ⚠ [1.5.0] `margin` 은 **agy 에 턴을 맡기지 않는 호출**만 줄인다(`/quota` 같은 읽기 전용
    #   슬래시 명령). 모델이 도는 호출에서 여유를 줄이면 정상 응답을 잘라 버린다.
    hard = _duration_seconds(timeout_spec, default_secs) + (
        _HARD_TIMEOUT_MARGIN if margin is None else margin)
    started = time.time()
    try:
        proc = subprocess.run(cmd, cwd=cwd, capture_output=True, check=False,
                              stdin=subprocess.DEVNULL, timeout=hard)
    except subprocess.TimeoutExpired as exc:
        # ⛔ [1.5.0 C1] 부분 출력을 버리지 않는다. 쿼터에 걸린 agy 는 내부에서 8회까지
        #   재시도하므로(609초 실측, 기본 하드 상한 720초 — 여유 111초) 조금만 더 끌면
        #   쿼터가 이 갈래로 떨어진다. 버리면 `_classify_run` 이 `timeout` 으로 뭉쳐
        #   쿼터 기록이 남지 않고 **다음 실행이 같은 720초를 또 태운다.**
        return _AgyRun(None, stdout=_decode_stream(exc.stdout),
                       stderr=_decode_stream(exc.stderr),
                       elapsed=time.time() - started, hard_limit=hard,
                       hard_timeout=True)
    except (OSError, subprocess.SubprocessError) as exc:
        return _AgyRun(None, elapsed=time.time() - started, hard_limit=hard,
                       error=str(exc) or exc.__class__.__name__)
    return _AgyRun(proc.returncode,
                   stdout=_decode_stream(proc.stdout),
                   stderr=_decode_stream(proc.stderr),
                   elapsed=time.time() - started, hard_limit=hard)


def _invoke_schema(agy: str, model: str, args, root: str, schema_path: str,
                   prompt: str) -> _AgyRun:
    """스키마 강제 호출 1회. **판정은 호출부가 `_classify_run` 으로 한다.**

    ⚠ **소요를 재는 것이 이 호출의 절반**이다 [26.09.10]. 종전에는 호출 시간이
      화면에 남지 않아, 25~43초가 400~550초로 열화된 사실을 사람이 알아채지
      못했다. 소요는 `_AgyRun.elapsed` 로 돌아가 화면 · `_meta.calls` 에 남는다.
    """
    return _run_agy(agy, model, [
        "--output-format", "json",
        "--json-schema", schema_path,
        "--print-timeout", args.timeout,
        "--add-dir", root,
        "-p", prompt,
    ], root, args.timeout, 600)


def _classify_run(run: _AgyRun, structured: bool) -> Tuple[str, str, str]:
    """agy 호출 한 번의 **원인**. 반환 `(원인, 시간 초과 종류, 설명 한 줄)`.

    원인은 `ok` · `empty` · `tool_denied` · `timeout` · `quota` · `model_unavailable` ·
    `tool_error` 중 하나다. 시간 초과 종류는 `agy`(agy 가 알림) · `hard`(래퍼가 끊음).

    ⛔ [1.4.0] 1.3.x 는 시간 초과 · 도구 권한 거부 · 진짜 빈 응답을 모두 **"빈 응답"** 으로,
      쿼터 소진을 **"도구 오류"** 로 뭉쳤다. 원인마다 할 일이 다르다 — 시간 초과면 같은
      모델로 곧바로 재시도하지 않고, 쿼터면 재설정 시각까지 기다리고, 모델명 오류면
      이름을 고친다. 판정 순서가 곧 우선순위다:
      1. 끝까지 못 기다렸다 → `timeout`(hard) · `tool_error`(실행 실패)
      2. agy 가 실패를 알렸다(rc≠0 · 래퍼 status=ERROR) → `quota` · `model_unavailable` ·
         `tool_error`. ⛔ stdout 이 무엇이든 실패다 [26.09.14 실측: 없는 모델명이 빈 응답으로
         읽혀 폴백 판정 exit 0 까지 갔다 · 인증 오류 평문이 파싱 실패 exit 1 이 됐다].
         쿼터 · 모델 없음은 `_failure_signal`(래퍼 error · stderr)로만 가른다 [1.10.1].
      3. 출력 시간 초과 안내 → `timeout`(agy). ⚠ agy 는 이때 **exit 0** 이고 안내는 stderr
         로 나간다(26.09.14 실측).
      4. 응답 본문이 비었다 → `tool_denied`(stderr 에 권한 거부 안내) · `empty`.
    """
    if run.hard_timeout:
        # ⛔ [1.5.0 C1] 하드 상한에 걸려도 **쿼터를 먼저 본다.** 쿼터에 걸린 agy 는 내부에서
        #   재시도를 쌓으므로 가장 비싼 경우가 바로 이 갈래로 온다(609초 실측 대 720초 상한).
        #   여기서 `timeout` 으로 뭉치면 쿼터 기록이 남지 않아 다음 실행이 또 태운다.
        # ⛔ [1.10.0 대체 리뷰 보안 렌즈 질문 — 코드로 확인] 부분 stdout **원문**은 리뷰 본문일 수 있다. stderr 가
        #   비면 `_agy_error_detail` 이 그 원문을 돌려줘, 'quota' 낱말이 든 리뷰 문장이 쿼터로 읽혔다(1.5.0 부터).
        #   1.10.0 은 쿼터면 곧바로 Claude 대체 리뷰로 넘어가 대가가 커졌다 — 래퍼의 error 와 stderr 만 본다.
        #   [2회차 렌즈 low] 완결된 래퍼(error 없음)를 넘기면 `_agy_error_detail` 이 래퍼 원문(response 포함)을
        #   돌려줬다 → error 필드만 꺼낸다.
        detail = _failure_signal(run.stdout, run.stderr, structured)
        if _looks_like_quota_error(detail):
            return "quota", "", _first_line(detail)
        return "timeout", "hard", "바깥 상한 %d초 초과로 강제 종료" % run.hard_limit
    if run.rc is None:
        return "tool_error", "", "agy 실행 실패: %s" % (run.error or "원인 불명")
    raw, err = run.stdout, run.stderr
    if run.rc != 0 or (structured and _wrapper_status(raw) == "ERROR"):
        signal = _failure_signal(raw, err, structured)
        if _looks_like_quota_error(signal):
            return "quota", "", _first_line(signal)
        if _looks_like_model_error(signal):
            return "model_unavailable", "", _first_line(signal)
        # 화면에 보일 설명은 stdout 원문까지 본다 — 인증 오류 평문이 stdout 으로 온 실측이 있다(26.09.14).
        return "tool_error", "", _first_line(_agy_error_detail(raw, err)) or "agy 종료코드 %d" % run.rc
    if _is_print_timeout(err):
        return "timeout", "agy", _first_line(
            [ln for ln in err.splitlines() if _is_print_timeout(ln)][0])
    if not structured and _has_agy_timeout_line(raw):
        return "timeout", "agy", _first_line(raw.splitlines()[-1])
    body = _response_text(raw) if structured else raw
    if not body.strip():
        denied = _denied_tool_notice(err)
        return ("tool_denied", "", denied) if denied else ("empty", "", "")
    return "ok", "", ""


def _first_line(text: str) -> str:
    for ln in (text or "").splitlines():
        if ln.strip():
            return ln.strip()[:300]
    return ""


def _response_text(raw: str) -> str:
    """구조화 호출의 응답 본문. agy 래퍼면 `response` 필드, 래퍼가 아니면 원문 그대로."""
    try:
        wrapper = json.loads(raw)
    except ValueError:
        return raw
    if isinstance(wrapper, dict) and "response" in wrapper:
        return str(wrapper.get("response") or "")
    return raw


def _looks_like_quota_error(detail: str) -> bool:
    """구독 사용량 한도 안내인가.

    실측 문구(26.09.14, agy exit 1 · 래퍼 status=ERROR): `Individual quota reached. Please
    upgrade your subscription to increase your limits. Resets in 23m10s.` — 1.3.x 는 이것을
    "도구 오류"(exit 2)로 적어, 설정을 고치러 가게 만들었다. 기다리면 풀린다.
    """
    lowered = (detail or "").lower()
    return "quota" in lowered or "resource_exhausted" in lowered


_QUOTA_RESET = re.compile(r"resets in\s+([0-9][0-9hms.]*[hms])", re.I)


_HMS = re.compile(r"^(?:([0-9]+)h)?(?:([0-9]+)m)?(?:([0-9]+)s)?$")


def _parse_hms(text: str) -> Optional[int]:
    """`63h45m21s` → 229521. 문법에 맞지 않으면 None.

    ⛔ 최소 한 단위를 **강제**한다 — `^(\\d+h)?(\\d+m)?(\\d+s)?$` 는 빈 문자열에도 매치해서
      거부해야 할 입력에 0 을 주는 죽은 가드가 된다(Eng M8).
    ⚠ `\\d` 가 아니라 `[0-9]` 를 쓴다 — `\\d` 는 유니코드 숫자(아라비아-인도 숫자 등)도 잡는다.
    ⚠ 기존 `_duration_seconds` 와 합치지 않는다. 그쪽은 `--timeout` 의 단일 단위 표기를 읽고
      **읽지 못하면 기본값을 돌려준다.** 여기서는 읽지 못한 것을 반드시 알아야 한다 —
      기본값을 받으면 쿼터 차단을 엉뚱한 시각까지로 기록한다.
    """
    m = _HMS.match((text or "").strip())
    if not m or not any(m.groups()):
        return None
    h, mi, s = (int(g or 0) for g in m.groups())
    return h * 3600 + mi * 60 + s


def _fmt_hms(secs: Optional[int]) -> str:
    """`229521` → `63h45m21s`. 앞자리 0 단위는 뺀다(`23m10s` · `49h20m10s`)."""
    if secs is None or secs < 0:
        return ""
    h, rest = divmod(int(secs), 3600)
    mi, s = divmod(rest, 60)
    parts = []
    if h:
        parts.append("%dh" % h)
    if mi or h:
        parts.append("%dm" % mi)
    parts.append("%ds" % s)
    return "".join(parts)


def _quota_reset_seconds(detail: str) -> Optional[int]:
    """쿼터 안내에서 재설정까지 남은 **초**. 읽지 못하면 None.

    화면의 `retry_after` 와 상태 파일의 추정 기록이 **같은 함수**를 쓰게 한 곳에 둔다 —
    두 경로가 서로 다른 값을 내면 사용자가 어느 쪽을 믿을지 알 수 없다.
    """
    m = _QUOTA_RESET.search(detail or "")
    return _parse_hms(m.group(1)) if m else None


def _quota_reset_hint(detail: str) -> str:
    """쿼터 안내의 재설정까지 남은 시간(`23m10s`). 없거나 읽지 못하면 빈 문자열."""
    return _fmt_hms(_quota_reset_seconds(detail))


def _wrapper_status(raw: str) -> str:
    """agy JSON 래퍼의 `status`(대문자). 래퍼가 아니면 빈 문자열."""
    try:
        wrapper = json.loads(raw)
    except ValueError:
        return ""
    if isinstance(wrapper, dict):
        return str(wrapper.get("status") or "").upper()
    return ""


def _wrapper_error(raw: str) -> str:
    """agy JSON 래퍼의 `error` 필드. 래퍼가 아니거나 없으면 빈 문자열 — 응답 본문은 돌려주지 않는다."""
    try:
        wrapper = json.loads(raw)
    except ValueError:
        return ""
    if isinstance(wrapper, dict) and wrapper.get("error"):
        return str(wrapper["error"])
    return ""


def _failure_signal(raw: str, err: str, structured: bool) -> str:
    """원인(쿼터 · 모델 없음)을 **가르는** 문구 — 래퍼의 `error` 와 stderr 만 본다. 응답 본문은 보지 않는다.

    ⛔ [1.10.1] rc≠0 · status=ERROR 갈래는 1.10.0 까지 `_agy_error_detail` 로 stdout 원문(텍스트 모드 본문 ·
      error 없는 래퍼의 response)까지 봤다. 리뷰 문장에 'quota' 낱말이 있으면 쿼터로 읽혀, 재시도 대신 곧바로
      Claude 대체 리뷰로 넘어가고 쿼터 차단까지 기록됐다. 하드 상한 갈래(1.10.0)와 같은 규칙으로 맞춘다.
    실측(26.10.22, agy 1.4.4 · 쿼터 소진): 구조화 호출은 rc 3 · 래퍼 error 와 stderr 양쪽에, 텍스트 호출은
      rc 3 · stdout 빈 채 **stderr 에만** 안내가 왔다(`error: Individual quota reached … Resets in 44h26m57s.`).
      좁혀도 잃는 쿼터 안내가 없다.
    ⛔ [1.10.1 대체 리뷰 2회차 보안 렌즈 low] 텍스트 호출의 stdout 은 래퍼가 아니라 **모델 응답 원문**이다. 래퍼로
      해석하면 `{"error": "quota … Resets in 71h"}` 꼴의 응답이 쿼터 차단을 기록해 교차 리뷰를 며칠 끈다. 래퍼는
      구조화 호출에서만 본다(모델 없음 안내도 텍스트 호출은 stderr 로만 왔다 — 26.10.22 실측).
    """
    wrapper = _wrapper_error(raw) if structured else ""
    return (wrapper or (err or "")).strip()


def _agy_error_detail(raw: str, err: str) -> str:
    """agy 가 실패를 알린 문구 — **화면 설명용**. 래퍼 JSON 의 `error` 를 우선하고, 없으면 stdout 원문까지 본다.

    ⚠ 원인 판정에는 쓰지 않는다(`_failure_signal`).
    """
    try:
        wrapper = json.loads(raw)
    except ValueError:
        wrapper = None
    if isinstance(wrapper, dict) and wrapper.get("error"):
        return str(wrapper["error"]).strip()
    return (err or raw or "").strip()


def _looks_like_model_error(detail: str) -> bool:
    lowered = (detail or "").lower()
    return ("invalid model selection" in lowered
            or "not recognized as a known model" in lowered)


def _empty_info(raw: str) -> Optional[dict]:
    """agy 래퍼가 **빈 응답**을 담고 있으면 진단용 dict, 아니면 None.

    래퍼를 먼저 보는 이유는 원인을 오해하지 않기 위해서다 — 실측은
    `status=SUCCESS` 인데 `response=""` 이고 output 14077 · thinking 13849
    이었다(생각은 했으나 전달 실패). 이것을 '파싱 실패' 로 뭉뚱그리면 진단이
    통째로 빗나간다.
    """
    try:
        wrapper = json.loads(raw)
    except ValueError:
        return None
    if not isinstance(wrapper, dict) or "response" not in wrapper:
        return None
    if str(wrapper.get("response") or "").strip():
        return None
    usage = wrapper.get("usage") or {}
    return {
        "status": wrapper.get("status"),
        "duration_seconds": wrapper.get("duration_seconds") or 0,
        "output_tokens": usage.get("output_tokens"),
        "thinking_tokens": usage.get("thinking_tokens"),
    }


def _probe_alive(agy: str, model: str, root: str) -> Tuple[bool, _AgyRun]:
    """agy 계층이 **한 줄 프롬프트**에 응답하는가. 반환 `(살아있음, 호출 결과)`.

    이 저장소도 diff 도 읽지 않는 최소 호출이다 — 그래야 결과가 '계층 생존'
    하나만 뜻한다. 실패하면 재시도(폴백 모델 · 텍스트 모드)는 전부 낭비다.

    ⚠ 살아 있다고 해서 긴 프롬프트가 된다는 뜻은 아니다. 이 확인은 **한쪽
      방향으로만** 결정적이다 — 죽어 있으면 재시도가 무의미하다는 것.
    """
    run = _run_agy(agy, model, [
        "--output-format", "text",
        "--print-timeout", _PROBE_TIMEOUT,
        "-p", _PROBE_PROMPT,
    ], root, _PROBE_TIMEOUT, 60)
    # 상한을 넘겼거나 실행 자체가 안 됐으면(rc None) '응답하지 않는다' 는 답이다.
    # ⛔ [26.09.14 Eng 교차리뷰] 종전에는 stdout 만 봤다 — `_retry_as_text` ·
    #   `_invoke_schema` 에서 고친 "종료 코드를 안 본다" 계열의 세 번째 자리다.
    #   에러 문구에 OK 라는 낱말이 섞이면 살아 있다고 판정해 긴 재시도로 넘어간다.
    alive = (run.rc == 0
             and not _is_print_timeout(run.stderr)
             and _probe_says_ok(run.stdout))
    return alive, run


def _probe_says_ok(text: str) -> bool:
    """생존 확인 응답이 **실제 답변**인가.

    ⛔ '출력이 비지 않았다' 를 생존으로 읽으면 안 된다. agy 는 응답을 못 받아도
      안내문을 뱉는다 — 실측 문구가
      `[agy] print timeout after 2m0s with turn in progress; returning partial
      output` 이다. 그것을 생존으로 세면 계층 장애일 때 재시도로 넘어가고,
      이 확인이 막으려던 낭비가 그대로 재발한다(그날 400~550초 × 4회).
    ⚠ [26.09.14 실측 · 리눅스] 그 안내문은 **stderr** 로 나가고 exit 0 이었다.
      이 함수는 stdout 만 받으므로 그때는 위의 빈 출력 갈래에서 걸린다. 안내문
      검사는 부분 출력과 안내문이 stdout 에 섞이는 환경을 위해 남긴다.
    """
    body = (text or "").strip()
    if not body:
        return False
    if _is_print_timeout(body):
        return False
    return any(w.strip(".,!?:;\"'`*").upper() == "OK" for w in body.split())


def _denied_tool_notice(err: str) -> str:
    """agy stderr 의 **도구 권한 자동 거부** 안내 첫 줄. 없으면 빈 문자열.

    실측 문구(26.09.14): `jetski: no output produced — a tool required the "command"
    permission that headless mode cannot prompt for, so it was auto-denied. …`
    ⚠ 이 경우 exit 0 · `status=SUCCESS` · `response=""` 라 종료 코드로는 구분되지 않는다.
      화면에 원인이 없으면 "계층은 살아 있는데 빈 응답" 으로만 보여 원인을 못 짚는다.
    """
    for line in (err or "").splitlines():
        lowered = line.lower()
        if "permission" in lowered and ("auto-denied" in lowered or "cannot prompt" in lowered):
            return line.strip()[:300]
    return ""


def _is_print_timeout(text: str) -> bool:
    """agy 의 **출력 시간 초과 안내문**인가.

    실측 문구: `[agy] print timeout after 1s with turn in progress; returning
    partial output`.
    ⚠ [26.09.14 실측] 이때 agy 의 **종료 코드는 0** 이고, 안내문은 **stderr**
      로 나간다(stdout 에는 그때까지의 부분 출력만 남는다). 종료 코드만 보는
      판정은 이 경우를 성공으로 읽는다.
    """
    lowered = (text or "").lower()
    return "print timeout" in lowered or "turn in progress" in lowered


# agy 안내문은 `[agy] print timeout after <시간> with turn in progress` 꼴의 **한 줄**이다.
_AGY_TIMEOUT_LINE = re.compile(
    r"^\[agy\] print timeout after \S+ with turn in progress\b", re.I)


def _has_agy_timeout_line(text: str) -> bool:
    """본문(stdout) 안에 agy 의 시간 초과 **안내 줄**이 섞였는가.

    ⚠ [26.09.14 Gemini 교차리뷰 지적 — 절반만 반영] stderr 가 stdout 에 섞이는
      환경이면 안내문이 본문으로 들어온다. 그런데 본문에 `_is_print_timeout` 을
      그대로 쓰면 **이 저장소 코드를 리뷰한 정상 결과**가 "print timeout" 이라는
      말을 인용하는 순간 리뷰를 버린다(오탐 → exit 4). 그래서 본문에서는
      `[agy] print timeout` 으로 **시작하는 줄**만 안내문으로 본다.
    ⚠ [26.09.14 Gemini 교차리뷰 2회차 MEDIUM] 여러 줄 매칭이면 리뷰 **중간**의
      어떤 줄이 그 문구로 시작하기만 해도 버린다. 안내문은 시간 초과 순간
      그때까지의 출력 **뒤에** 붙으므로, 비어 있지 않은 **마지막 줄**만 보고
      실측 문구 꼴 전체(`after <시간> with turn in progress`)를 요구한다.
    """
    lines = [ln.strip() for ln in (text or "").splitlines() if ln.strip()]
    return bool(lines) and bool(_AGY_TIMEOUT_LINE.match(lines[-1]))


def _retry_as_text(agy: str, model: str, args, root: str, diff_path: str,
                   files: List[str], project_ctx: str, on_response=None
                   ) -> Tuple[str, _AgyRun, str, str, str]:
    """스키마 없이 텍스트로 재요청 — 형식을 포기하고 내용을 건진다.

    `--json-schema` 강제가 빈 응답을 유발하는 경우가 실제로 있다(진단 확인).
    구조화 파싱은 포기하되 지적 자체는 받아야 하므로, 텍스트 형식을 명시적으로
    지시해 사람이 읽을 수 있게 받는다.

    반환: `(리뷰 원문, 호출 결과, 원인, 시간 초과 종류, 설명)`. **리뷰를 받지 못했으면
    원문은 빈 문자열**이다 — 호출부가 원인을 보고 종료 코드를 정한다. agy 가 무언가
    출력했다는 것만으로는 리뷰를 받은 것이 아니다(아래 두 갈래).
    """
    prompt = _build_prompt(diff_path, files, project_ctx).replace(
        "지정된 JSON 스키마로만 출력하라.",
        "다음 형식의 **일반 텍스트**로 답하라 (JSON 금지):\n"
        "판정: approve | approve_with_comments | request_changes\n"
        "요약: <한두 문장>\n"
        "그리고 지적마다:\n"
        "  [심각도] 제목\n"
        "  위치: 파일:줄\n"
        "  내용: <설명>\n"
        "  실패 시나리오: <구체적 입력/상태 → 잘못된 결과>\n"
        "지적이 없으면 '지적 사항 없음' 한 줄만 쓰라.",
    )
    run = _run_agy(agy, model, [
        "--output-format", "text",
        "--print-timeout", args.timeout,
        "--add-dir", root,
        "-p", prompt,
    ], root, args.timeout, 600)
    # ⚠ [26.08.27 교차리뷰 지적] 종료 코드를 보지 않으면, agy 가 타임아웃·인증
    #   오류로 죽으며 남긴 **에러 문구를 리뷰 원문으로 저장**한다. 그러면 exit 6
    #   (구조화 실패)이 되어 "리뷰는 받았다" 로 읽힌다. 실패는 실패로 돌린다.
    # ⛔ [26.09.14] **이 검사는 v1.3.0 병합에서 한 번 사라졌다.** 테스트가 파일
    #   전체에서 `proc.returncode != 0` 문자열을 찾았는데 `_invoke_schema` 에 같은
    #   문자열이 있어 두 판 동안 초록이었다. 실측: exit 1 + stdout `Error:
    #   authentication required…` 가 그대로 exit 6 의 리뷰 원문이 됐다.
    #   → 가드: `tests/test_gemini_review.py::_check_retry_as_text_rejects_failed_agy`
    #     (문자열이 아니라 이 함수를 가짜 agy 로 직접 돌린다).
    # ⛔ [26.09.14 실측] **출력 시간 초과는 exit 0 이다** (`_is_print_timeout`).
    #   stdout 에는 그때까지의 부분 출력이 남으므로 종료 코드만 보면 **잘린
    #   리뷰**가 온전한 리뷰로 저장된다 — 판정 줄까지만 오고 지적이 잘리면
    #   사람이 읽어도 통과로 읽힌다. 부분이라도 건질지 고민했으나, 어디서
    #   잘렸는지 알 수 없는 원문은 '지적 없음' 과 구분되지 않아 버린다.
    # ⛔ [1.11.1 3회차 적대적 · 테스트 렌즈] 원문을 받은 **직후**, 아래 출력보다 먼저 알린다(`main` 의 `response_lost`).
    # ⛔ [1.11.2 14회차 적대적 렌즈 low · 사용자 결정 26.12.02] 구조화 호출(`_hold_response`)과 같게 **분류하기 전에** 알린다.
    #   처음엔 분류해 `ok` 로 확정한 뒤에 알려, 그 사이의 SIGTERM · Ctrl+C 가 `interrupted`(비수행)로 남았다 — 구조화 응답은 이미
    #   비어 응답 표시가 꺼진 뒤라, 게이트가 같은 내용의 앞선 렌즈 기록으로 커밋을 열었다. 분류가 `ok` 가 아니면 곧바로 거둔다
    #   (`on_response(None)`) — 그 짧은 틈에 든 중단만 리뷰가 아닌 출력을 `response_lost` 로 남긴다(막는 쪽으로 틀린다).
    #   분류 뒤에 다시 알리던 줄은 두지 않는다 — `ok` 는 rc 0 과 비지 않은 원문을 뜻해 이미 알린 뒤다(13회차의 등가 변이 교훈).
    held = bool(on_response is not None and run.rc == 0 and (run.stdout or "").strip())
    if held:
        on_response(run.stdout, run)
    # [1.4.0] 두 판정은 이제 `_classify_run` 한 곳에 있다(구조화 호출과 같은 규칙).
    cause, kind, detail = _classify_run(run, structured=False)
    text = run.stdout if cause == "ok" else ""
    if held and not text:
        on_response(None)
    if cause == "ok":
        note = "응답 있음"
    elif cause == "timeout" and kind == "hard":
        note = "%d초 초과로 강제 종료" % run.hard_limit
    elif cause == "timeout":
        note = "agy 출력 시간 초과 (부분 출력 %d자) — 잘린 리뷰라 쓰지 않는다" % len(run.stdout)
    elif cause == "tool_denied":
        note = "빈 응답 — 도구 권한 거부: %s" % detail
    elif cause == "empty":
        note = "빈 응답"
    else:
        note = "agy 종료코드 %s — 리뷰로 쓰지 않는다 (%s)" % (
            "없음" if run.rc is None else run.rc, detail)
    _safe_print("   텍스트 재시도: %s · %.0f초 · %s" % (model, run.elapsed, note))
    return text, run, cause, kind, detail


def _looks_like_review(d) -> bool:
    """리뷰 결과인지 판별.

    ⚠ **JSON 스키마 조각과 반드시 구분해야 한다.** 스키마의 `properties` 내부
    객체에도 `findings` 키가 있어서, `"findings" in d` 만으로 판정하면 그것을
    결과로 오인한다(실측: 판정란에 `{'type':'string','enum':[...]}` 출력 후
    렌더링 중 AttributeError).

    ⚠ `findings` 배열만 보는 것도 부족하다 — LLM 은 본문에서 `{"findings": []}`
    같은 **예시용 더미 JSON** 을 흔히 만든다. 그것을 집으면 뒤에 오는 진짜
    리뷰가 조용히 버려진다.
    → 스키마 `required` 3종(`verdict`·`summary`·`findings`)을 **모두** 요구한다.
    """
    if not isinstance(d, dict):
        return False
    if not isinstance(d.get("verdict"), str) or not d["verdict"].strip():
        return False
    if not isinstance(d.get("summary"), str):
        return False
    findings = d.get("findings")
    if not isinstance(findings, list):
        return False
    return all(isinstance(x, dict) for x in findings)


_WRAPPER_KEYS = ("response", "result", "output", "content")


def _extract_json(raw: str):
    """agy 출력에서 리뷰 JSON 을 **하나만** 뽑는다. 애매하면 None(→ exit 1).

    ⛔ [26.09.14 Eng 교차리뷰] 종전에는 래퍼 **전체**를 훑어 **마지막** 리뷰 모양
      후보를 채택했다. diff 에 `{"verdict": "approve", …}` 를 심어 두면 그 문자열이
      래퍼 뒤쪽 필드나 응답 꼬리에 실릴 때 진짜 판정을 제칠 수 있다. 판정은 이
      도구의 게이트라, 애매하면 **판단하지 않는다.**
    → 래퍼가 있으면 응답 필드 **하나만** 본다. 필드 전체가 리뷰 JSON 이면 그것,
      아니면 본문에서 리뷰 모양 후보를 모아 **서로 다른 것이 정확히 하나**일 때만.
    ⚠ 종전 docstring 의 "LLM 이 사고 과정에서 만든 예시 JSON 이 앞에 오면 마지막을
      쓴다" 는 규칙은 버렸다. 스키마 강제 출력(`--json-schema`)에서는 응답 필드 전체가
      리뷰 JSON 이라 첫 갈래에서 끝나고, 예시와 진짜가 섞인 애매한 경우는 판정을
      지어내기보다 exit 1 이 옳다.
    """
    try:
        wrapper = json.loads(raw)
    except ValueError:
        wrapper = None
    if _looks_like_review(wrapper):
        return wrapper
    if isinstance(wrapper, dict):
        # ⚠ 처음으로 **존재하는** 응답 키 하나만 본다 — 거기서 못 찾아도 다음 키로 넘어가지
        #   않는다. 넘어가면 다른 필드에 심은 리뷰 JSON 을 고르는 경로가 다시 열린다.
        #   [26.09.14 교차리뷰 "첫 키에서 못 찾으면 다음 키도 보라"(HIGH) 는 이 이유로 기각.
        #    실측 agy 래퍼 키는 conversation_id · status · response · duration_seconds ·
        #    num_turns · usage · error 뿐이다. 나머지 키는 래퍼 모양이 바뀔 때를 위한 것.]
        for key in _WRAPPER_KEYS:
            if key in wrapper:
                inner = wrapper[key]
                if _looks_like_review(inner):
                    return inner
                return _single_review(inner) if isinstance(inner, str) else None
        return None
    return _single_review(raw)


def _single_review(text: str):
    """본문에 리뷰 JSON 이 **정확히 하나**면 그것, 아니면 None."""
    try:
        whole = json.loads(text)
    except ValueError:
        whole = None
    if _looks_like_review(whole):
        return whole
    found = []
    for cand in _json_candidates(text):
        if _looks_like_review(cand) and cand not in found:
            found.append(cand)
    return found[0] if len(found) == 1 else None


def _json_candidates(raw: str):
    try:
        yield json.loads(raw)
    except ValueError:
        pass
    start = raw.find("{")
    while start != -1:
        depth, in_str, esc = 0, False, False
        for i in range(start, len(raw)):
            ch = raw[i]
            if in_str:
                if esc:
                    esc = False
                elif ch == "\\":
                    esc = True
                elif ch == '"':
                    in_str = False
                continue
            if ch == '"':
                in_str = True
            elif ch == "{":
                depth += 1
            elif ch == "}":
                depth -= 1
                if depth == 0:
                    try:
                        yield json.loads(raw[start:i + 1])
                    except ValueError:
                        pass
                    break
        start = raw.find("{", start + 1)


_SEV_ORDER = {"critical": 0, "high": 1, "medium": 2, "low": 3}
_SEV_MARK = {"critical": "[CRITICAL]", "high": "[HIGH]",
             "medium": "[MEDIUM]", "low": "[LOW]"}

# 종료 코드. [26.08.25] 5 · 6 을 뒤에 붙였고, [1.4.0] 8 을 붙였다(0~6 의 뜻은 그대로 —
#   4 의 원인만 여럿으로 갈렸다). 중단은 128 + 신호 번호(130 · 143, SIGHUP 이면 129).
EXIT_PASSED = 0
EXIT_PARSE_FAILED = 1
EXIT_TOOL_ERROR = 2
EXIT_SENSITIVE = 3
EXIT_NOT_REVIEWED = 4
EXIT_REQUEST_CHANGES = 5
EXIT_UNSTRUCTURED = 6
EXIT_EMPTY_STAGED = 8
# [1.11.0 2회차 적대적 렌즈 medium] 렌즈 리뷰 **준비함** — 리뷰가 아니다. 1.10.x 의 기본 명령(`--staged`)은 0 이 "Gemini 가
#   approve 했다" 였는데, 1.11.0 의 기본 명령(`--staged --lens`)이 준비만 하고 0 으로 끝나면 게이트를 켜지 않은 사용자에게서
#   "렌즈를 띄우지 않은 커밋" 이 통과로 읽혔다. 표에 없는 코드는 통과가 아니다 — 옛 규약으로 읽어도 막는 쪽이다.
EXIT_LENS_PREPARED = 9

# ⚠ **정본**이다. `--help` epilog 가 이 표를 찍고, README · SKILL.md · 모듈 docstring 의
#   사본이 같은 코드 집합을 말하는지 테스트가 본다(`_check_exit_code_tables_agree`).
_EXIT_TABLE = (
    ("0", "통과: 주 모델의 approve · approve_with_comments (--record-lens 기록함 · 이미 기록돼 있음, "
          "--discard-lens 지움 · 지울 것 없음: 판정은 아니다)"),
    # [1.11.2 3회차 일반 · 배선 렌즈 low] 결과를 남긴 **뒤의** 중단 · 내부 오류는 남긴 결과를 덮지 않는다 — 그 결과가 유효하다.
    # [1.11.2 15회차 일반 렌즈 low] 남긴 결과가 판정 · 기록이 아니면(시간 초과 등) 그 뒤의 내부 오류 안내도 mode 를 붙인다 — 130 행처럼.
    ("1", "파싱 실패 · 내부 오류 · 응답 뒤 내부 오류(response_lost): 판정하지 않았다. 결과를 남긴 뒤의 내부 오류면 "
          "남긴 결과가 유효하다('결과를 이미 남겼다' 줄). '리뷰가 수행되지 않은 결과(mode)를 이미 남겼다' 줄이면 "
          "리뷰가 안 된 것이다"),
    # [1.11.2 4회차 일반 렌즈 low] `--out` 에만 못 쓰고 결과 폴더에 사본을 남긴 실행은 리뷰가 된 것이다 — 게이트 · 렌즈 준비가
    #   그 판정을 본다(사용자 결정 26.11.26: 승인 사본으로 게이트가 여는 것은 그대로 두고 문서화한다).
    ("2", "실행 실패: git · agy 없음, agy 가 실패를 알림(모델명 · 인증), --out · 렌즈 리뷰 기록에 못 씀, --out 없이 받은 Gemini 응답을 "
          "게이트가 읽는 결과 폴더에 남기지 못함(쓰기 오류 · 믿을 수 없는 폴더: 게이트가 그 응답을 보지 못한다, 쓰기 오류면 "
          "앞선 렌즈 기록으로 커밋이 열리니 지적이 있으면 커밋하지 않는다), 렌즈 리뷰 준비 · 기록 거부, "
          "--discard-lens 실패. --out 에만 못 쓰고 결과 폴더에 판정 사본을 남겼으면('결과 폴더에는 사본을 남겼다' 줄) "
          "리뷰는 된 것이다: 게이트 · 렌즈 준비는 그 판정을 본다(줄의 종료코드가 6 · 1 이면 판정이 없는 응답이다: "
          "텍스트 원문 · 파싱 실패). 시간 초과 · 쿼터 같은 결과의 사본이면 "
          "'리뷰가 수행되지 않은 결과다' 줄이 나온다: 리뷰가 안 된 것이다"),
    ("3", "민감 경로: Gemini 전송 · 렌즈 준비 · 기록 중단 (사용자 승인 뒤 --allow-sensitive)"),
    ("4", "리뷰 안 됨: 시간 초과 · 쿼터 · 모델 무응답 · 빈 응답"),
    ("5", "request_changes (모르는 판정값 포함)"),
    ("6", "텍스트로만 받음: 사람이 원문을 읽어야 한다"),
    ("8", "--staged · --paths 인데 커밋할 변경이 없다 (--allow-empty 면 0)"),
    ("9", "--lens 준비함: 리뷰가 아니다. 렌즈를 띄워 리뷰를 마치고 --record-lens 로 기록해야 끝난다"),
    # [1.11.2 11회차 일반 렌즈 low] SIGHUP(터미널 닫힘)은 129 다 — 표에 없으면 "표에 없는 코드는 통과가 아니다" 로 남긴 판정을
    #   리뷰 안 됨으로 읽었다. [12회차 호환성 렌즈 질문 · 사용자 결정 26.12.01] 129 는 POSIX 에서만 나온다고 적는다.
    ("130 · 143 · 129", "중단 (Ctrl+C · 종료 신호 · 129 는 SIGHUP 터미널 닫힘, POSIX 만: Windows 에서 콘솔을 닫으면 "
                  "표에 없는 코드). Gemini 응답 뒤의 중단은 response_lost 로 남는다(agy 가 끝난 뒤 응답을 넘겨받기 "
                  "전의 아주 짧은 틈에 든 중단만 interrupted 로 남는다: 남은 위험). "
                  "결과를 남긴 뒤의 중단이면 "
                  "남긴 결과가 유효하다('결과를 이미 남겼다' 줄). '리뷰가 수행되지 않은 결과(mode)를 이미 남겼다' 줄이면 "
                  "리뷰가 안 된 것이다"),
)

# mode → 종료 코드. `reviewed` · `no_changes` · `interrupted` · `not_run` 은 상황에 따라
#   달라 호출부가 준다. ⚠ 1.4.x 동안 결과 JSON 최상위 `mode` 도 같은 값이다(호환).
_MODE_EXIT = {
    "parse_failed": EXIT_PARSE_FAILED,
    "internal_error": EXIT_PARSE_FAILED,
    # [1.11.1] 응답 뒤 내부 오류 — 판정 쪽이다(`_GEMINI_RESPONSE_MODES`). [1.11.2] 응답 뒤 중단도 이 mode 이고, 그때 종료 코드는
    #   신호 관례(130 · 143, SIGHUP 이면 129)다(`_record_interrupt` 가 준다).
    "response_lost": EXIT_PARSE_FAILED,
    "tool_error": EXIT_TOOL_ERROR,
    "model_unavailable": EXIT_TOOL_ERROR,
    "sensitive_blocked": EXIT_SENSITIVE,
    "timeout": EXIT_NOT_REVIEWED,
    "quota_exhausted": EXIT_NOT_REVIEWED,
    "tool_unavailable": EXIT_NOT_REVIEWED,
    "primary_model_unavailable": EXIT_NOT_REVIEWED,
    "review_unavailable": EXIT_NOT_REVIEWED,
    "text_fallback": EXIT_UNSTRUCTURED,
    # [1.7.0] 대체 리뷰 기록 — 기록 성공은 0 이지만 `_meta.passed` 는 false 다(판정이 아니다).
    # [1.11.0] 렌즈 리뷰 기록. 옛 이름(`fallback_reviewed`)은 1.10.x 결과 파일을 읽을 때만 쓰인다.
    "lens_reviewed": EXIT_PASSED,
    "fallback_reviewed": EXIT_PASSED,
    "fallback_refused": EXIT_TOOL_ERROR,
}
# [1.11.1 4회차 배선 렌즈 low] 게이트가 같은 내용의 판정 · 기록을 고를 때 건너뛰는(아무것도 리뷰하지 않은) mode —
#   `commit_gate._UNPERFORMED_MODES` 와 같은 집합이다(테스트가 본다). `_lens_record` 가 게이트와 같은 규칙으로 고른다.
_UNDECIDED_MODES = frozenset(
    (set(_MODE_EXIT) | {"no_changes", "interrupted", "not_run", "in_progress", "check"})
    - set(_GEMINI_RESPONSE_MODES) - set(_LENS_RECORD_MODES))

# LLM 응답에서 결과 파일로 옮기는 키 — 스키마에 있는 것만. 나머지(`_meta` · `model` ·
#   `passed` …)는 코드가 쓰는 계약 키이므로 버린다(E18).
_REVIEW_KEYS = tuple(_SCHEMA["properties"])


def _passed(mode: str, exit_code) -> bool:
    """`_meta.passed` — **주 모델이 리뷰해 통과 판정을 냈을 때만** 참이다. 여기서만 계산한다.

    ⚠ [26.09.14 Eng 교차리뷰] mode 만 보면 `reviewed` 가 exit 0 과 5 둘 다라 request_changes
      를 통과시키고, 종료 코드만 보면 변경분 없음(`--allow-empty`)의 0 을 통과로 읽는다.
      커밋 게이트 hook 은 `passed` 가 true 이고 `exit_code` 가 0 인지 **둘 다** 본다.
    """
    return mode == "reviewed" and exit_code == EXIT_PASSED


def _result(mode: str, body: dict, exit_code, **meta) -> dict:
    """결과 JSON 한 벌. **모든 종료 경로**(시작 · 중단 · 인자 오류 · 내부 오류 포함)가 이것을 쓴다.

    `_meta` 의 `mode` · `exit_code` · `passed` · `plugin_version` 은 코드가 마지막에 대입한다 —
    호출부의 추가 필드가 덮어쓰지 못한다. 값이 None 인 추가 필드는 싣지 않는다.
    """
    m = dict((k, v) for k, v in meta.items() if v is not None)
    # [1.5.0 A5] 집계가 회차 순서를 세려면 시각이 있어야 한다. `in_progress` 기록에도 붙으므로
    #   "finished" 가 아니라 **written** 이다. 1.4.x 파일은 이 키가 없어 파일명(로컬 시각)으로
    #   떨어지므로, 읽는 쪽이 둘을 같은 UTC 로 정규화한다.
    m.update({"mode": mode, "exit_code": exit_code, "passed": _passed(mode, exit_code),
              "plugin_version": __version__, "written_at": _utc_now_str()})
    out = dict(body)
    out["mode"] = mode
    out["_meta"] = m
    return out

# 통과로 볼 판정. `approve_with_comments` 는 지적이 있어도 **통과**다 —
# 그것까지 비-0 으로 만들면 사실상 모든 리뷰가 실패가 되어 종료코드가 다시
# 무의미해진다(실측 236건 중 approve 51 · approve_with_comments 16).
_PASSING_VERDICTS = ("approve", "approve_with_comments")


def _exit_code_for(payload: dict) -> int:
    """리뷰 결과 → 종료코드. **함수로 분리한 것이 의도다.**

    `main()` 안에 인라인으로 두면 이 판정을 단위 테스트할 수 없고, 그러면
    "고쳤다" 는 주장을 검증할 방법이 사라진다(이 저장소의 동어반복 가드 계열).

    ⚠ **모르는 판정값은 통과로 보지 않는다.** 모델이 스키마 밖 문자열을 내면
      그것은 '통과의 증거' 가 아니라 '판정 불가' 다 — 이 저장소가 반복해서
      경계하는 *"판정 불가를 정상으로 읽는"* 계열이라 fail-closed 로 둔다.
    """
    verdict = (payload.get("verdict") or "").strip().lower()
    return 0 if verdict in _PASSING_VERDICTS else EXIT_REQUEST_CHANGES


def _render(p: dict) -> None:
    _safe_print("")
    _safe_print("판정: %s" % p.get("verdict", "?"))
    if p.get("summary"):
        _safe_print("요약: %s" % p["summary"])
    # `p` 는 `_looks_like_review` 를 통과한 객체뿐이라 원소가 전부 dict 임이
    # 이미 보장된다 — 여기서 다시 isinstance 필터를 걸면 dead code 다.
    # ⛔ [1.11.1] 원소 **안의 필드 타입**은 보장되지 않는다(스키마 강제가 없는 갈래 · 모델이 어긴 응답). 심각도가 배열이면
    #   `_SEV_ORDER.get` 이 unhashable 로, 파일이 숫자면 `loc +=` 가, 질문이 숫자면 for 가 TypeError 로 죽어 응답이
    #   사라졌다(`main` 의 `response_lost`). 찍기는 판정을 바꾸지 않는다 — 모양이 어긋나도 그대로 보여 준다.
    findings = p.get("findings") or []
    _safe_print("")
    if not findings:
        _safe_print("지적 사항 없음.")
    else:
        _safe_print("지적 %d건 (심각도 순)" % len(findings))
        for f in sorted(findings, key=lambda x: _SEV_ORDER.get(_severity(x), 9)):
            loc = str(f.get("file") or "")
            if f.get("line"):
                loc += ":%s" % (f["line"],)
            _safe_print("")
            _safe_print("%s %s" % (_SEV_MARK.get(_severity(f), "[?]"),
                                   f.get("title", "")))
            if loc:
                _safe_print("  위치: %s" % loc)
            _safe_print("  내용: %s" % (f.get("detail", ""),))
            if f.get("failure_scenario"):
                _safe_print("  실패 시나리오: %s" % (f["failure_scenario"],))
    questions = p.get("questions") or []
    for q in (questions if isinstance(questions, list) else [questions]):
        _safe_print("")
        _safe_print("질문: %s" % (q,))


def _severity(finding: dict) -> Optional[str]:
    """지적의 심각도 — 문자열이 아니면 None(`_render` 가 `[?]` 로 찍는다, 1.11.1)."""
    sev = finding.get("severity")
    return sev if isinstance(sev, str) else None


def _detach_dead_output() -> None:
    """출력이 죽었으면(닫힌 파이프 · 닫힌 터미널의 EIO · 디스크 가득) 표준 출력 · 오류를 os.devnull 로 돌린다.

    ⛔ [1.11.2 12회차 배선 렌즈 질문 · 사용자 결정 26.12.01] 함수 안에서 출력 실패를 잡아도(`_record_interrupt` 등), 버퍼에 남은
      내용을 인터프리터가 종료할 때 다시 쓰다 실패하면 **종료 코드가 120 으로 바뀐다**(26.12.01 실측: `/dev/full` 로 보낸
      `sys.exit(129)` 가 120). 터미널을 닫아 SIGHUP 으로 끝난 실행이 129 가 아니라 표에 없는 120 으로 끝났다. Python 문서가
      BrokenPipeError 에 권하는 방법대로, 비우기에 실패한 스트림의 fd 를 os.devnull 로 바꿔 종료 때의 비우기가 성공하게 한다.
    출력이 살아 있으면 비우기만 하고 아무것도 바꾸지 않는다. fd 가 없는 대체 스트림(StringIO 등)이면 그대로 둔다.
    """
    for name in ("stdout", "stderr"):
        stream = getattr(sys, name, None)
        if stream is None:
            continue
        try:
            stream.flush()
            continue
        except Exception:          # noqa: BLE001 — BrokenPipeError · EIO · ENOSPC · 닫힌 파일
            pass
        try:
            fd = os.open(os.devnull, os.O_WRONLY)
            try:
                os.dup2(fd, stream.fileno())
            finally:
                os.close(fd)
        except Exception:          # noqa: BLE001 — fileno 가 없는 스트림: 종료 코드를 지킬 수단이 없다
            pass


def _run(argv=None) -> int:
    """스크립트 진입점 — `main()` 의 종료 코드를 출력이 죽어도 그대로 내보낸다(`_detach_dead_output`).

    `main()` 이 SystemExit(argparse 오류 · `--version`)로 끝나도 같은 정리를 거친다.
    """
    try:
        return main(argv)
    finally:
        _detach_dead_output()


if __name__ == "__main__":
    raise SystemExit(_run())

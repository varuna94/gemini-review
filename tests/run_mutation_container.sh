#!/bin/sh
# 변이 검사를 일회용 컨테이너 안에서 돌린다 (1.11.2 — 26.11.22 홈 삭제 사고 뒤).
#
#   sh tests/run_mutation_container.sh                  # 변이 전부
#   sh tests/run_mutation_container.sh --only "이름"    # 고른 변이만(대조군은 늘 먼저 돈다)
#   sh tests/run_mutation_container.sh --shard 2/6      # 변이를 번호로 6조각 낸 둘째만(CI 가 조각마다 작업을 띄운다)
#   GR_MUTATION_PY=3.9 sh tests/run_mutation_container.sh
#
# · 홈 · 마운트는 컨테이너에 붙이지 않는다. 저장소만 읽기 전용(/src)으로 붙이고, 컨테이너 안에서 복사해 쓴다.
# · 네트워크를 끈다. 이미지를 처음 만들 때만 apt 가 네트워크를 쓴다.
# · 컨테이너는 끝나면 지워진다(--rm). docker CLI 가 SIGKILL 로 죽으면(바깥 timeout -s KILL · 강제 종료) 컨테이너는 끝까지 돈다
#   — 시작할 때 찍는 이 실행의 라벨로 찾아 멈춘다: docker stop $(docker ps -q --filter label=gr-mutation=<실행 값>)
#   (1.11.2 8회차 상태 렌즈 low). 변이 검사 컨테이너 전부는 docker ps --filter label=gr-mutation 으로 본다 — 값 없는 필터로
#   멈추지 않는다: 같은 호스트에서 돌던 다른 실행까지 멈춘다(1.11.2 15회차 상태 렌즈 low).
# · ⛔ 한 호스트에서 변이 검사는 한 번에 하나만 돌린다(1.11.2 15회차 상태 렌즈 질문 · 사용자 결정 26.12.02) — 동시에 돌리는 쓰임은
#   지원 범위가 아니다(시험하지 않았다). 나눠 돌리려면 --shard 조각을 차례로 돌린다.
# · 리눅스 · macOS 의 sh 용이다. macOS 는 docker VM 이 호스트 폴더를 virtiofs · 9p 로 붙이는 구성(Docker Desktop 등)
#   이어야 한다 — sshfs 로 붙이면(colima 의 sshfs · lima 의 reverse-sshfs) 저장소 마운트가 원격 마운트로 보여 격리 확인이 늘
#   거부한다(1.11.2 7회차 호환성 렌즈). Windows(Git Bash)는 지원하지 않는다 — 경로 변환이 -v 인자를 바꾸고, .sh 가 CRLF 로 체크아웃될
#   수 있다(1.11.2 2회차 호환성 렌즈 질문).
# · docker 로만 쟀다. podman(podman-docker)은 지원 범위가 아니다 — 실측하지 않았다(1.11.2 31회차 호환성 렌즈 질문 · 사용자 결정
#   26.12.08, TODOS).
#
# 종료 코드는 tests/mutation_check.py 와 같다: 0 모든 변이가 기대한 이유로 빨개짐 · 1 살아남은 변이 · 적용 실패 · 대조군 실패 ·
#   격리가 뚫림 · 감사 훅이 실리지 않음(1.11.2 25회차) · 2 돌리지 않음. ⛔ 이 스크립트가 변이 검사를 시작하지 못한 경우(docker 없음 · 데몬에 붙지 못함 · 이미지를 만들지
#   못함 · 저장소를 복사하지 못함)도 2 다(1.11.2 2회차 호환성 렌즈 low: 처음엔 docker 의 1 이 그대로 나가 "살아남은 변이" 와
#   겹쳤다). 125 · 126 · 127 은 docker 가 컨테이너를 띄우지 못한 것이다 — 역시 돌리지 않은 것이다.
set -eu
here=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
repo=$(dirname -- "$here")
py=${GR_MUTATION_PY:-3.12}
# ⛔ 베이스 이미지는 다이제스트로 고정한다 — 판마다 아래 표에서 고른다(1.11.2 14회차 보안 렌즈 질문 · 사용자 결정 26.12.02).
#   처음엔 태그(python:<판>-slim)만 받아, 베이스가 바뀐 날 변이 검사가 검증한 적 없는 환경에서 돌 수 있었다(거짓 초록) — 로컬은
#   처음 만든 날의 베이스에, CI 는 그날의 베이스에 묶여 둘이 갈렸다. 다이제스트는 여러 아키텍처를 묶은 목록(OCI 이미지 색인)의
#   것이라 arm64 에서도 같은 값으로 받는다. 판을 더하거나 베이스를 올리려면 이 표를 고친다 — `docker pull python:<판>-slim` 뒤
#   `docker image inspect python:<판>-slim --format '{{json .RepoDigests}}'` 의 sha256 값(태그로 받은 이미지 색인의 다이제스트다).
#   containerd 이미지 저장소면 `--format '{{json .Descriptor}}'` 의 digest 도 같은 값이다(26.12.02 실측: docker 29.6.2 에서 둘이
#   같았다). 기존 저장소(overlay2 등)에서는 .Descriptor 가 비어 있을 수 있어 RepoDigests 를 쓴다(1.11.2 15회차 호환성 렌즈 질문).
#   표에 없는 판은 2 로 끝난다.
#   ⚠ apt 로 받는 git · bash 는 고정하지 않는다 — 이미지를 처음 만드는 날의 데비안 패키지다.
case "$py" in
    3.12) base="python:3.12-slim@sha256:5b5fe805d367f8f5a359ded6ab2652b7f9a206453ee6ee789c0045ba6ec15016" ;;
    3.9) base="python:3.9-slim@sha256:2d97f6910b16bd338d3060f261f53f144965f755599aab1acda1e13cf1731b1b" ;;
    *) echo "⛔ Python $py 의 베이스 이미지 다이제스트를 모른다 — tests/run_mutation_container.sh 의 표에 줄을 더한다" >&2; exit 2 ;;
esac
# 이미지 이름에 Dockerfile 체크섬과 베이스 다이제스트(앞 12자)를 넣는다 — 어느 쪽이 바뀌어도 새로 만든다(1.11.2 1회차 상태 렌즈
#   low: 처음엔 있는지만 봐 옛 이미지로 돌았다). 옛 이미지는 지우지 않는다 — `docker image ls gr-mutation` 으로 보고 필요하면
#   직접 지운다.
sum=$(cksum < "$here/mutation.Dockerfile" | cut -d' ' -f1)
dig=$(printf '%s\n' "${base##*sha256:}" | cut -c1-12)
image="gr-mutation:$py-$sum-$dig"

command -v docker >/dev/null 2>&1 || { echo "⛔ docker 가 없다 — 변이 검사는 컨테이너 안에서만 돈다" >&2; exit 2; }
docker info >/dev/null 2>&1 || {
    echo "⛔ docker 데몬에 붙지 못했다(꺼져 있거나 소켓 권한이 없다) — 변이 검사를 돌리지 않았다" >&2
    echo "   확인: docker info" >&2
    exit 2
}
# 빌드 컨텍스트는 보내지 않는다 — Dockerfile 만 표준 입력(`-`)으로 넘긴다. Dockerfile 은 COPY · ADD 를 쓰지 않는다. 처음엔 tests/
#   폴더를 컨텍스트로 보내, 원격 docker(DOCKER_HOST · context)를 쓰면 tests/ 에 둔 추적하지 않는 파일(코드가 인용된 --out 결과
#   등)까지 원격 데몬으로 전송됐다(1.11.2 12회차 보안 렌즈 질문 · 사용자 결정 26.12.01).
if ! docker image inspect "$image" >/dev/null 2>&1; then
    echo "이미지 $image 를 만든다(Dockerfile 이 바뀌었거나 처음이다)" >&2
    docker build -q -t "$image" --build-arg BASE="$base" - < "$here/mutation.Dockerfile" >/dev/null || {
        echo "⛔ 이미지 $image 를 만들지 못했다 — 변이 검사를 돌리지 않았다" >&2
        exit 2
    }
    # [1.11.2 20회차 호환성 렌즈 low · 사용자 결정 26.12.04] 만든 뒤에도 로컬에 있는지 다시 본다. buildx 의 docker-container 드라이버
    #   빌더(`docker buildx create --use`)는 출력을 지정하지 않으면 결과를 빌드 캐시에만 남기고 0 으로 끝난다 — 처음엔 그대로
    #   `docker run` 으로 가 125(이미지를 찾지 못함 · pull 거부)로 끝나, 레지스트리 권한 문제처럼 보였다.
    #   [21회차 호환성 렌즈 low] 해결은 지금 context 의 docker 드라이버 빌더를 고르는 것이다 — 처음엔 `docker buildx use default` 를
    #   안내했는데, 그 이름은 context 가 default 일 때만 통한다(Docker Desktop 은 desktop-linux, colima 는 colima).
    docker image inspect "$image" >/dev/null 2>&1 || {
        echo "⛔ 이미지 $image 를 만들었지만 로컬에 없다 — 변이 검사를 돌리지 않았다" >&2
        echo "   지금 buildx 빌더가 이미지를 로컬에 적재하지 않는다(docker-container 드라이버). docker buildx ls 에서 DRIVER 가 docker 인" >&2
        echo "   빌더(보통 지금 docker context 이름 — 리눅스 기본 설치는 default, Docker Desktop 은 desktop-linux)를 docker buildx use <이름> 으로 고른다" >&2
        exit 2
    }
fi
# --init: PID 1 이 좀비를 거두게 한다. 없으면 python 이 PID 1 이 되어, 정리된 agy 자식이 좀비로 남고 신호 검사가
#   그것을 "살아 있음" 으로 본다(1.11.2 컨테이너 대조군에서 간헐적으로 빨개졌다).
# 복사는 tar 두 단계로 한다 — `tar | tar` 파이프는 앞쪽 tar 의 실패(읽지 못한 파일)를 삼킨다(1.11.2 1회차 일반 렌즈 low).
#   `.claude/` 는 빼고 복사한다 — git 이 무시하는 Claude Code 작업 폴더이고, 그 안의 700 폴더(.cc-writes)를 컨테이너
#   사용자가 읽지 못해 복사가 멈췄다(1.11.2, 두 단계로 나눈 뒤 드러났다).
# ⚠ 컨테이너 사용자는 uid 1000 이다. 호스트 uid 가 다르면 남이 읽을 수 없는 파일(0600 · 0700 — 예: 저장소 안에 둔 `--out` 결과)
#   하나로 복사가 멈춘다. 그때는 그 파일을 알리고 2 로 끝낸다(1.11.2 2회차 호환성 렌즈 low) — 그 파일을 저장소 밖으로 옮기거나
#   uid 1000 계정에서 돌린다.
#   ⛔ [1.11.2 30회차 보안 렌즈 low · 사용자 결정 26.12.08] 권한을 풀라고 안내하지 않는다. 결과 파일은 코드가 인용돼 일부러 0600
#   이고(`_write_json_atomic`), 무시된 `.env` 같은 비밀 파일도 같은 꼴로 걸린다. 처음엔 '남이 읽을 수 있게 한다' 고 안내해, 그대로
#   따르면 같은 호스트의 다른 계정이 그 파일을 읽을 수 있었다.
# [1.11.2 8회차 호환성 렌즈 low] docker 가 저장소 폴더를 붙이지 못하면(VM 공유 폴더 밖 · 원격 docker context) -v 는 빈 폴더를
#   붙인다 — 빈 /src 를 복사하고 python 의 영어 오류로 끝났다. 먼저 확인하고 원인을 알린다.
#   [1.11.2 19회차 호환성 렌즈 low · 사용자 결정 26.12.04] 컨테이너 사용자(uid 1000)가 /src(나 tests/)에 들어가지 못해도 위 파일이
#   없어 보인다 — 호스트 uid 가 1000 이 아니고 저장소 루트가 0700 · 0750 이거나(umask 077 · 027 로 clone), rootless docker 다. 처음엔
#   그때도 '붙지 않았다' 로 안내해 docker context · VM 공유 설정을 뒤지게 했다. 권한 원인을 따로 알린다.
# ⛔ [1.11.2 15회차 상태 렌즈 low · 사용자 결정 26.12.02] 라벨 값은 실행마다 다르다 — 정리 명령이 이 실행의 컨테이너만 멈춘다.
#   처음엔 모든 실행이 값 없는 같은 라벨(gr-mutation)을 달아, 안내한 정리 명령이 같은 호스트에서 돌던 다른 실행까지 멈췄다.
run_id=$(date +%Y%m%d%H%M%S)-$$
echo "컨테이너 라벨 gr-mutation=$run_id — docker CLI 가 죽어 컨테이너가 남으면: docker stop \$(docker ps -q --filter label=gr-mutation=$run_id)" >&2
# [1.11.2 25회차 보안 렌즈 질문 · 사용자 결정 26.12.07] 권한을 줄이고(모든 capability 를 버리고 setuid 로 권한을 얻지 못한다)
#   프로세스 수에 상한을 둔다 — 지금 변이는 파일을 지우는 쪽이라 컨테이너와 :ro 로 막히지만, 포크를 거듭하는 변이가 생기면
#   시간 상한(300초) 동안 호스트의 프로세스 수를 다 쓸 수 있었다. 메모리 · 디스크 상한은 호스트마다 알맞은 값이 달라 두지 않았다(TODOS).
# [1.11.2 30회차 보안 렌즈 질문 · 사용자 결정 26.12.08] 로컬 이미지만 쓴다(--pull never). 위 확인과 이 실행 사이에 이미지가 지워지면
#   (다른 세션의 docker image prune 등) docker 데몬이 이름만으로 레지스트리에서 받으려 한다 — docker.io 에서는 받을 수 없지만, podman 의
#   짧은 이름 검색이나 레지스트리 미러 환경에서는 다른 이미지가 받아질 여지가 있었다. 없으면 125 로 끝난다(Docker 20.10 이상 · podman 은 재지 않았다).
# [1.11.2 33회차 보안 렌즈 low · 사용자 결정 26.12.09] /src 에 들어가지 못할 때도 권한을 풀라고 하지 않는다 — 처음엔 저장소 폴더와
#   tests/ 에 남이 읽고 들어갈 수 있는 권한(o+rx)을 주라고 안내해, 일부러 잠근 저장소(git 이 무시하는 .env 포함)를 같은 호스트의
#   다른 계정에 열게 했다. 호스트 uid 로 띄워(--user) 권한 안내 자체를 없애는 방안은 TODOS 에 있다.
exec docker run --rm --init --network none --label "gr-mutation=$run_id" \
    --cap-drop ALL --security-opt no-new-privileges --pids-limit 1024 \
    --pull never \
    -v "$repo:/src:ro" \
    "$image" \
    sh -c 'if [ ! -f /src/tests/mutation_check.py ]; then
               if [ -d /src ] && { [ ! -r /src ] || [ ! -x /src ] || { [ -d /src/tests ] && { [ ! -r /src/tests ] || [ ! -x /src/tests ]; }; }; }; then
                   echo "⛔ 컨테이너 사용자(uid 1000 — tests/mutation.Dockerfile)가 저장소 폴더를 열지 못한다(/src 권한) — 변이 검사를 돌리지 않았다" >&2
                   echo "   uid 1000 계정에서 돌리거나, 그 계정이 읽을 수 있는 곳에 비밀 파일을 뺀 사본을 만들어 돌린다(저장소 폴더의 권한은 풀지 않는다)" >&2
                   exit 2
               fi
               echo "⛔ 저장소가 컨테이너에 붙지 않았다(/src 에 tests/mutation_check.py 가 없다) — 변이 검사를 돌리지 않았다" >&2
               echo "   docker 가 이 폴더를 붙이지 못했다: VM 형 docker 의 공유 폴더 밖이거나, 원격 docker(DOCKER_HOST · context)다" >&2
               exit 2
           fi
           if ! tar -C /src --exclude=./.git --exclude=./.claude -cf /tmp/src.tar .; then
               echo "⛔ 저장소를 컨테이너로 복사하지 못했다(위 tar 오류) — 변이 검사를 돌리지 않았다" >&2
               echo "   컨테이너 사용자(uid 1000 — tests/mutation.Dockerfile)가 읽지 못하는 파일이 있다 — 저장소 밖으로 옮기거나 uid 1000 계정에서 돌린다(결과 · 비밀 파일의 권한은 풀지 않는다)" >&2
               exit 2
           fi
           mkdir -p /home/tester/repo && tar -C /home/tester/repo -xf /tmp/src.tar && cd /home/tester/repo || {
               echo "⛔ 컨테이너 안에 저장소 사본을 풀지 못했다 — 변이 검사를 돌리지 않았다" >&2
               exit 2
           }
           rm -f /tmp/src.tar
           exec python -u tests/mutation_check.py "$@"' \
    sh "$@"

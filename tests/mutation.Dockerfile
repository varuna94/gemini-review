# 변이 검사 전용 이미지 — tests/run_mutation_container.sh 가 만든다(1.11.2).
# 스위트에 필요한 것만 넣는다: python · git(임시 저장소에 커밋한다) · bash(SKILL.md 실행 블록 검사).
# 루트가 아닌 사용자로 돈다 — 루트는 파일 권한을 무시해 권한 검사의 결과가 달라진다.
# 베이스는 다이제스트로 고정한 이미지다 — run_mutation_container.sh 의 표가 판(GR_MUTATION_PY)에 맞는 것을 BASE 로 넘긴다
#   (1.11.2 14회차 보안 렌즈 질문 · 사용자 결정 26.12.02). 기본값을 두지 않는다 — 없으면 빌드가 실패한다(고정하지 않은 베이스로
#   만들지 않는다).
ARG BASE
FROM ${BASE}
RUN apt-get update \
 && apt-get install -y --no-install-recommends git bash \
 && rm -rf /var/lib/apt/lists/*
RUN useradd -m -u 1000 tester
# 이 이미지 안이라는 표지 — tests/mutation_check.py 는 이 파일이 있어야 돈다(아무 컨테이너나 허락하지 않는다).
RUN echo "gemini-review mutation sandbox" > /etc/gr-mutation-sandbox
USER tester
RUN git config --global user.email tester@example.com && git config --global user.name tester
WORKDIR /home/tester

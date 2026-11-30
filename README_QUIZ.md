# EVSE 송년회 퀴즈왕 V2

독립 실행형 Python 3 웹 게임입니다. 기존 핀볼 또는 퀴즈 소스가 필요하지 않습니다. 외부 패키지가 필요 없습니다.

## Render 무료 배포 (Web Service)
- Repository: game 또는 별도 저장소
- Runtime: Python / Plan: Free / Region: Singapore
- Build Command: `python -m py_compile quiz_v2_server.py`
- Start Command: `python quiz_v2_server.py`
- Health Check Path: `/health`
- Environment: `QUIZ_ADMIN`에 추측하기 어려운 비밀번호를 설정하세요.
- 선택 사항: `QUIZ_QUESTIONS_JSON`에 별도로 제공된 8문제 JSON의 전체 내용을 설정하면 시작할 때 자동 등록됩니다. 해당 JSON은 공개 저장소에 올리지 마세요.

## 로컬 실행
`python quiz_v2_server.py` 후 http://localhost:10000/host 에 접속하세요. 환경 변수가 없으면 터미널에 사회자 비밀번호가 표시됩니다.

## 운영
사회자 화면의 문제 가져오기에서 별도로 제공된 JSON을 불러오거나 직접 문제를 편집할 수 있습니다. 참가 링크를 공유하고 게임을 시작하세요. 정답 공개 후 중간 순위, 다음 문제 순서로 진행합니다. 마지막에는 순차 시상식을 진행합니다. 효과음은 브라우저 제한 때문에 사용자 조작으로 활성화해야 합니다.

재접속은 같은 브라우저의 저장된 참가 토큰으로 복구됩니다. 서버 재시작 시 점수와 메모리 내 편집 내용이 초기화됩니다. 문제 JSON을 백업해 두세요.

핀볼과 같은 저장소에 업로드해도 기존 파일을 덮어쓰지 않습니다. 기존 Render 핀볼 서비스의 실행 명령은 바꾸지 마세요.

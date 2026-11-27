# 송년회 핀볼 레이스

Python 3 표준 라이브러리만 사용합니다. 서버에서 참가자별 순위를 균등 무작위 추첨한 후 핀볼 애니메이션으로 표시합니다. 실제 충돌 물리 엔진 기반의 실력 게임은 아닙니다. 최대 100명 설정, 동시 접속 부하 테스트는 별도로 필요합니다.

## 무료 Render 배포
1. 이 폴더의 파일들을 본인 GitHub 저장소(비공개 가능)에 업로드합니다.
2. Render에서 New > Web Service로 해당 저장소를 연결합니다.
3. Python / Free / Singapore, Build Command `python -m py_compile server.py`, Start Command `python server.py`, Health Check Path `/health`를 설정합니다.
4. Environment에서 PINBALL_ADMIN을 추측하기 어려운 긴 문자열로 설정합니다. 또는 render.yaml을 Blueprint로 배포하고 생성된 값을 Dashboard에서 확인합니다. 반드시 무료 플랜인지 확인합니다.
5. 배포 후 Render에서 받은 URL 뒤에 `/host`를 붙이고 사회자 비밀번호로 로그인합니다. 참가 링크는 대기실에서 복사합니다. 비밀번호는 참가자와 공유하지 않습니다.

무료 서버가 재시작되면 참가자, 참가 링크, 진행 상황은 초기화됩니다. 원래 사회자 비밀번호는 환경변수에 유지됩니다. 게임 전 테스트 후 새 참가 링크를 공유하세요.

로컬 테스트: `python server.py` 실행 후 http://localhost:10000/host 접속, 콘솔에 표시되는 사회자 비밀번호 입력.

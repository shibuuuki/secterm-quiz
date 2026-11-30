# 보안 용어 학습 퀴즈

정보보안 기본 용어(CIA, 인증·인가, 공격 기법, 암호)와 해사 사이버보안 용어(AIS·GNSS 스푸핑, IMO 결의 등)를 "뜻을 보고 용어 맞히기" 퀴즈로 익히는 웹앱입니다.
수업에서 새로 배운 용어를 직접 등록할 수 있고, 틀린 용어는 오답 노트에 모아 다시 풀 수 있습니다.

Flask + SQLite로 만들었고, 인터넷이나 외부 API 없이 동작합니다.

## 기능

| 기능 | 주소 | 설명 |
|---|---|---|
| 시작 | `/` | 분류(전체·기본 개념·공격 기법·암호·해사 보안)를 고르고 퀴즈 시작 |
| 용어 관리 | `/terms` | 분류별 용어 목록, 등록(`/terms/new`)·수정(`/terms/<id>/edit`)·삭제. 첫 실행 때 기본 용어 25개 자동 적재 |
| 랜덤 출제 | `/quiz` | 고른 분류에서 최대 10문제를 중복 없이 출제. 뜻을 보고 용어 4개 중 고르기. 오답 보기는 같은 분류에서 먼저 뽑음 |
| 채점과 해설 | `/quiz` | 정답·오답, 정답 용어(영문), 해설 표시. 고른 보기는 빨강, 정답은 초록 |
| 결과 | `/result` | 점수(100점 만점), 맞힌 개수, 이번 회차 오답 목록. 회차 기록을 한 번만 저장 |
| 오답 노트 | `/wrong` | 지금까지 틀린 용어를 많이 틀린 순으로 정리, [오답만 다시 풀기] |

## 폴더 구조

```
secterm-quiz/
├─ app.py              # create_app() 앱 팩토리, 화면 주소
├─ db.py               # DB 연결, 테이블 생성, 기본 용어 적재
├─ templates/          # 화면 템플릿
├─ static/style.css    # 화면 스타일
├─ data/terms.json     # 기본 용어 25개
├─ instance/quiz.db    # 실행하면 생기는 DB 파일
├─ tests/test_app.py   # pytest 테스트
└─ docs/               # 기능 기술서, 단계적 명령서
```

## 설치 (Windows PowerShell)

Python 3이 설치되어 있어야 합니다. 프로젝트 폴더에서 실행합니다.

```powershell
python -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements.txt
```

## 실행

```powershell
.\.venv\Scripts\python -m flask --app app run --debug
```

브라우저에서 http://127.0.0.1:5000 에 접속합니다. 끝낼 때는 PowerShell 창에서 `Ctrl + C`를 누릅니다.

- 처음 실행하면 `instance\quiz.db`가 생기고 기본 용어 25개가 들어갑니다.
- 처음 상태로 되돌리려면 서버를 끄고 `instance` 폴더를 지운 뒤 다시 실행합니다.
- `Activate.ps1`로 가상환경을 활성화할 때 실행 정책 오류가 나면 `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`를 한 번 실행합니다. (위 명령처럼 `.\.venv\Scripts\python`을 직접 쓰면 활성화하지 않아도 됩니다.)

## 테스트

```powershell
.\.venv\Scripts\python -m pytest -v
```

테스트는 임시 폴더의 DB를 쓰므로 `instance\quiz.db`를 건드리지 않습니다. 기능 기술서의 완료 기준 7가지를 확인합니다.

1. 기본 용어 25개 적재, 다시 켜도 중복 없음
2. 용어 등록·수정·삭제, 빈칸이면 저장하지 않고 안내
3. 중복 없이 최대 10문제, 분류별 출제, 서로 다른 보기 4개 중 정답 1개
4. 정답·오답 표시와 해설, 보기를 고르지 않으면 안내
5. 결과 점수·오답 목록, 새로고침해도 기록 한 번만 저장
6. 오답 노트 정렬, [오답만 다시 풀기]는 오답 용어로만 출제
7. SQL 파라미터 바인딩, `<script>` 입력이 실행되지 않음

## 15주 발표자료

- 발표자료: [`발표자료/15주_발표_2-21_보안용어학습퀴즈.pptx`](발표자료/15주_발표_2-21_보안용어학습퀴즈.pptx) (15장, 슬라이드마다 발표 메모 포함)
- 미니프로젝트 주제: **2-21 보안 | 보안 용어 학습 퀴즈**. 핵심 기능은 용어 문제 등록, 랜덤 출제, 점수와 오답 정리이며 기술 F(Flask + SQLite)로 만들었습니다.
- 발표자: 20230556 이동훈

### 개발 방법 (쉬운 Claude 코딩 방법02)

1. Claude 채팅으로 [기능 기술서](docs/01_기능기술서.md), [단계적 한글 명령서](docs/02_단계적_한글_명령서.md), 기본 용어 25개(`data/terms.json`)를 만들었습니다.
2. 명령서를 한 단계씩 Claude Code에 넣어 실행했습니다. 단계마다 넣은 명령과 Claude의 응답은 [`claude_log/`](claude_log)에 남겼습니다.
3. 단계가 끝날 때마다 브라우저(폭 520px)로 직접 확인하고 캡처했습니다([`captures/`](captures)).

**고쳐서 다시 실행한 단계 (9단계)**

8단계까지 마친 시점에 테스트 23개가 모두 통과했습니다. 그런데 직접 화면을 써 보니 두 가지 문제가 보였습니다.

- 오류 안내가 성공 알림과 같은 초록색으로 나왔습니다.
- 오답 노트 표의 분류 칸이 한 글자씩 세로로 끊겼습니다.

명령을 하나 더 만들어 두 문제를 고쳤고, 고친 뒤 테스트 24개가 모두 통과했습니다.

### 테스트 결과

`.\.venv\Scripts\python -m pytest -v` 실행 결과 **24 passed**입니다([`docs/pytest_결과.txt`](docs/pytest_결과.txt)).

| 시작 | 용어 관리 | 문제 | 오답·해설 | 결과 | 오답 노트 |
|---|---|---|---|---|---|
| ![](captures/web_start.jpg) | ![](captures/web_step3_terms.jpg) | ![](captures/web_step4_quiz.jpg) | ![](captures/web_step5_wrong.jpg) | ![](captures/web_step6_result.jpg) | ![](captures/web_step9_wrong_after.jpg) |

### 밝혀 둘 점 (한계)

- Claude Code는 VS Code 채팅창이 아니라 PowerShell에서 `claude -p`(자동 실행 모드)로 실행했습니다.
- 기본 용어 25개의 뜻과 해설은 Claude 채팅이 작성했습니다. 전공 교수님의 검수는 받지 않았습니다.
- 세션 암호화 키 `SECRET_KEY`가 코드에 `dev`로 적혀 있습니다. 실습용이라 그대로 두었지만, 실제로 공개하려면 환경 변수로 빼야 합니다.
- 선택 기능 F6(CSV 가져오기)과 F7(로그인)은 넣지 않았습니다. 로그인이 없어서 기록은 한 사람만 쓸 수 있습니다.

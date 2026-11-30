# 보안 용어 학습 퀴즈

## 프로젝트 목적

정보보안 기본 용어(CIA, 인증·인가, 공격 기법, 암호)와 해사 사이버보안 용어(AIS·GNSS 스푸핑, IMO 결의 등)를 "뜻을 보고 용어 맞히기" 퀴즈로 익히는 Flask + SQLite 웹앱이다.
용어를 직접 등록·수정·삭제할 수 있고, 회차 기록과 오답 노트를 남긴다.

- 기능 설명: `docs/01_기능기술서.md`
- 단계별 작업 순서: `docs/02_단계적_한글_명령서.md`

## 폴더 구조 계획

```
secterm-quiz/
├─ app.py              # create_app() 앱 팩토리, 라우트
├─ db.py               # SQLite 연결, 테이블 생성(terms, attempts, answers), 기본 용어 적재
├─ templates/          # Jinja2 화면 템플릿
├─ static/             # CSS
├─ data/terms.json     # 기본 용어 25개 (내용 수정 금지)
├─ instance/           # SQLite DB 파일 (git 제외)
├─ tests/test_app.py   # pytest 테스트 (임시 DB 사용)
├─ docs/               # 기능 기술서, 단계적 명령서
└─ requirements.txt    # Flask, pytest
```

## 규칙

- 실행 환경은 Windows PowerShell 기준으로 명령을 안내한다.
- 서버는 Claude가 실행하지 않는다. 실행 명령만 알려 준다.
  - 실행: `.\.venv\Scripts\python -m flask --app app run --debug`
  - 테스트: `.\.venv\Scripts\python -m pytest -v`
- 외부 패키지는 Flask와 pytest만 쓴다. 인터넷·외부 API 없이 동작해야 한다.
- SQL은 모두 `?` 파라미터 바인딩을 쓴다. 문자열 포맷팅·이어 붙이기로 SQL을 만들지 않는다.
- 사용자 입력은 Jinja2 자동 이스케이프를 유지한다. `|safe`, `Markup()`, `{% autoescape false %}`를 쓰지 않는다.
- 화면 문구와 코드 주석은 한글로 쓴다.
- 요청하지 않은 기능은 추가하지 않는다.

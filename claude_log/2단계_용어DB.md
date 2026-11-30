# 2단계_용어DB. 용어 DB (F1 일부)

- 실행: Claude Code, 모드: `acceptEdits`, 소요: 42초
- 실행 위치: C:\Users\oms20\secterm-quiz (Windows PowerShell)

## 프롬프트 (단계적 한글 명령서 그대로)

> data/terms.json에 기본 보안 용어 25개가 있어. 내용은 고치지 마.
> - db.py에 terms, attempts, answers 세 테이블을 만들어 줘 (기능 기술서 4. 데이터 항목 참고)
> - 앱이 시작될 때 테이블이 없으면 만들고, terms가 비어 있을 때만 terms.json을 읽어 넣어 줘 (CREATE TABLE IF NOT EXISTS)
> - app.py에 create_app() 앱 팩토리를 만들고, 첫 화면에는 "용어 25개 준비됨"처럼 용어 수만 보여 줘
> 서버는 실행하지 말고 실행 명령만 알려 줘. 끝나면 '용어 DB'로 커밋해 줘.

## Claude 응답

용어 DB 단계를 `용어 DB`로 커밋했습니다 (8e72fe9). 다만 이번 코드는 아직 한 번도 실행해 보지 못했습니다. 확인용 스크립트를 돌리려 했는데 이 세션에서 실행 권한이 승인되지 않았습니다. 서버를 켠 뒤 아래 항목을 직접 확인해 주세요.

**만든 것**
- **`db.py`**: `CREATE TABLE IF NOT EXISTS`로 terms, attempts, answers 세 테이블을 만듭니다. 컬럼은 기능 기술서 4절과 같습니다.
  - 앱이 시작될 때 `init_db()`가 돌아갑니다. terms가 비어 있을 때만 `data/terms.json`을 읽어 `?` 바인딩으로 넣습니다. 그래서 다시 켜도 같은 용어가 또 들어가지 않습니다.
  - `terms.json`은 고치지 않았습니다.
- **`app.py`**: `create_app(test_config=None)` 앱 팩토리입니다. DB 파일은 `instance/quiz.db`에 만들어지고, 8단계 테스트에서는 `test_config`로 임시 DB 경로를 넘길 수 있습니다.
- **`templates/index.html`**: 첫 화면에 "용어 N개 준비됨"만 보여 줍니다.

**실행 (PowerShell)**
```powershell
.\.venv\Scripts\python -m flask --app app run --debug
```
`http://127.0.0.1:5000`에 접속해서 다음을 확인해 주세요.
1. "용어 25개 준비됨"이 보이는지
2. `instance\quiz.db` 파일이 생겼는지
3. 서버를 껐다 다시 켜도 여전히 25개인지

**정리할 파일:** 확인용 스크립트 `C:\Users\oms20\AppData\Local\Temp\secterm_check\check.py`가 저장소 밖에 남아 있습니다. 실행하지 않았으니 지워도 됩니다.

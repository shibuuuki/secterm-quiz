"""기능 기술서 '6. 완료 기준' 7가지를 확인하는 테스트.
모든 테스트는 pytest 임시 폴더의 DB를 써서 실제 instance/quiz.db를 건드리지 않는다."""

import os
import re
import sqlite3
import sys

import pytest
from markupsafe import escape

# 프로젝트 폴더를 import 경로에 넣는다
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from app import MAX_QUESTIONS, create_app  # noqa: E402


@pytest.fixture
def db_path(tmp_path):
    return str(tmp_path / "test.db")


@pytest.fixture
def app(db_path):
    return create_app({"TESTING": True, "DATABASE": db_path})


@pytest.fixture
def client(app):
    return app.test_client()


def query(db_path, sql, params=()):
    """테스트에서 임시 DB를 직접 조회한다."""
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    try:
        return conn.execute(sql, params).fetchall()
    finally:
        conn.close()


def count_terms(db_path):
    return query(db_path, "SELECT COUNT(*) AS n FROM terms")[0]["n"]


def term_id(db_path, name):
    return query(db_path, "SELECT id FROM terms WHERE term = ?", (name,))[0]["id"]


def get_quiz(client):
    """세션에 저장된 퀴즈 정보를 꺼낸다."""
    with client.session_transaction() as sess:
        return sess["quiz"]


def answer_current(client, correct):
    """지금 문제에 정답 또는 오답을 제출하고, 제출 뒤 화면을 돌려준다."""
    data = get_quiz(client)
    question = data["questions"][data["current"]]
    if correct:
        chosen = question["term_id"]
    else:
        chosen = next(c for c in question["choices"] if c != question["term_id"])
    return client.post(
        "/quiz", data={"q": str(data["current"]), "choice": str(chosen)}, follow_redirects=True
    )


def go_next(client):
    data = get_quiz(client)
    client.post("/quiz/next", data={"q": str(data["current"])})


def new_term_form(**overrides):
    form = {
        "term": "테스트 용어",
        "english": "Test Term",
        "category": "기본 개념",
        "meaning": "테스트용 뜻",
        "explanation": "테스트용 해설",
    }
    form.update(overrides)
    return form


# 1. 처음 켜면 기본 용어 25개가 들어가고, 다시 켜도 중복으로 들어가지 않는다
def test_seed_terms_once(app, client, db_path):
    assert count_terms(db_path) == 25
    assert "용어 25개 준비됨" in client.get("/").get_data(as_text=True)

    # 같은 DB로 앱을 다시 만들어도 25개 그대로
    create_app({"TESTING": True, "DATABASE": db_path})
    assert count_terms(db_path) == 25


# 2. 용어 등록·수정·삭제, 빈칸이면 저장하지 않고 안내
def test_term_create_edit_delete(client, db_path):
    res = client.post("/terms/new", data=new_term_form(), follow_redirects=True)
    assert "저장했습니다" in res.get_data(as_text=True)
    assert count_terms(db_path) == 26
    new_id = term_id(db_path, "테스트 용어")

    res = client.post(
        f"/terms/{new_id}/edit", data=new_term_form(term="수정된 용어"), follow_redirects=True
    )
    assert "저장했습니다" in res.get_data(as_text=True)
    assert query(db_path, "SELECT term FROM terms WHERE id = ?", (new_id,))[0]["term"] == "수정된 용어"

    # 삭제는 POST로만 처리한다
    assert client.get(f"/terms/{new_id}/delete").status_code == 405
    res = client.post(f"/terms/{new_id}/delete", follow_redirects=True)
    assert "삭제했습니다" in res.get_data(as_text=True)
    assert count_terms(db_path) == 25


@pytest.mark.parametrize("blank", ["term", "category", "meaning"])
def test_term_required_fields(client, db_path, blank):
    res = client.post("/terms/new", data=new_term_form(**{blank: ""}), follow_redirects=True)
    assert "용어, 분류, 뜻은 꼭 입력해 주세요" in res.get_data(as_text=True)
    assert count_terms(db_path) == 25

    # 수정에서도 빈칸이면 저장하지 않는다
    first_id = term_id(db_path, "기밀성")
    res = client.post(
        f"/terms/{first_id}/edit", data=new_term_form(**{blank: ""}), follow_redirects=True
    )
    assert "용어, 분류, 뜻은 꼭 입력해 주세요" in res.get_data(as_text=True)
    assert query(db_path, "SELECT term FROM terms WHERE id = ?", (first_id,))[0]["term"] == "기밀성"


def test_term_optional_fields(client, db_path):
    # 영문과 해설은 비워도 저장된다
    client.post("/terms/new", data=new_term_form(english="", explanation=""))
    assert count_terms(db_path) == 26


# 3. 중복 없이 최대 10문제, 분류 선택, 보기 4개는 서로 다르고 하나가 정답
def test_quiz_all_categories(client, db_path):
    client.post("/quiz/start", data={"category": "전체"})
    data = get_quiz(client)
    term_ids = [q["term_id"] for q in data["questions"]]
    assert len(term_ids) == MAX_QUESTIONS
    assert len(set(term_ids)) == len(term_ids)

    for q in data["questions"]:
        assert len(q["choices"]) == 4
        assert len(set(q["choices"])) == 4
        assert q["term_id"] in q["choices"]

    res = client.get("/quiz")
    assert f"1 / {MAX_QUESTIONS}" in res.get_data(as_text=True)


@pytest.mark.parametrize("category", ["기본 개념", "공격 기법", "암호", "해사 보안"])
def test_quiz_by_category(client, db_path, category):
    expected = query(db_path, "SELECT COUNT(*) AS n FROM terms WHERE category = ?", (category,))[0]["n"]
    client.post("/quiz/start", data={"category": category})
    data = get_quiz(client)
    assert len(data["questions"]) == min(MAX_QUESTIONS, expected)

    for q in data["questions"]:
        row = query(db_path, "SELECT category FROM terms WHERE id = ?", (q["term_id"],))[0]
        assert row["category"] == category
        assert len(set(q["choices"])) == 4
        assert q["term_id"] in q["choices"]


def test_quiz_fills_choices_from_other_categories(client, db_path):
    # 같은 분류에 용어가 1개뿐이어도 보기 4개를 채운다
    client.post("/terms/new", data=new_term_form(category="암호"))
    conn = sqlite3.connect(db_path)
    conn.execute("DELETE FROM terms WHERE category = ? AND term != ?", ("암호", "테스트 용어"))
    conn.commit()
    conn.close()

    client.post("/quiz/start", data={"category": "암호"})
    q = get_quiz(client)["questions"][0]
    assert len(set(q["choices"])) == 4
    assert q["term_id"] in q["choices"]


# 4. 정답·오답 표시와 해설, 보기를 고르지 않으면 안내하고 넘어가지 않음
def test_answer_correct(client, db_path):
    client.post("/quiz/start", data={"category": "전체"})
    html = answer_current(client, correct=True).get_data(as_text=True)
    assert "정답" in html
    assert "오답" not in html


def test_answer_wrong_shows_answer_and_explanation(client, db_path):
    client.post("/quiz/start", data={"category": "전체"})
    question = get_quiz(client)["questions"][0]
    html = answer_current(client, correct=False).get_data(as_text=True)

    row = query(
        db_path, "SELECT term, english, explanation FROM terms WHERE id = ?", (question["term_id"],)
    )[0]
    assert "오답" in html
    assert str(escape(row["term"])) in html
    assert str(escape(row["english"])) in html
    assert str(escape(row["explanation"])) in html


def test_answer_without_choice(client):
    client.post("/quiz/start", data={"category": "전체"})
    res = client.post("/quiz", data={"q": "0"}, follow_redirects=True)
    assert "보기를 하나 골라 주세요" in res.get_data(as_text=True)

    data = get_quiz(client)
    assert data["answers"] == []
    assert data["current"] == 0


def test_answer_not_recorded_twice(client):
    client.post("/quiz/start", data={"category": "전체"})
    answer_current(client, correct=True)
    # 같은 문제에 다시 제출해도 기록이 늘지 않는다
    q = get_quiz(client)["questions"][0]
    wrong_choice = next(c for c in q["choices"] if c != q["term_id"])
    client.post("/quiz", data={"q": "0", "choice": str(wrong_choice)})
    client.get("/quiz")

    answers = get_quiz(client)["answers"]
    assert len(answers) == 1
    assert answers[0]["is_correct"] is True


# 5. 결과 점수와 오답 목록이 맞고, 새로고침해도 기록이 두 번 저장되지 않는다
def test_result_score_and_saved_once(client, db_path):
    client.post("/quiz/start", data={"category": "전체"})
    total = len(get_quiz(client)["questions"])
    # 앞의 7문제는 정답, 나머지는 오답
    for i in range(total):
        answer_current(client, correct=i < 7)
        if i < total - 1:
            go_next(client)

    data = get_quiz(client)
    wrong_ids = [a["term_id"] for a in data["answers"] if not a["is_correct"]]

    html = client.get("/result").get_data(as_text=True)
    assert "70점" in html
    assert f"{total}문제 중 7개 맞힘" in html
    for tid in wrong_ids:
        meaning = query(db_path, "SELECT meaning FROM terms WHERE id = ?", (tid,))[0]["meaning"]
        assert str(escape(meaning)) in html

    # 새로고침
    client.get("/result")
    client.get("/result")

    attempts = query(db_path, "SELECT * FROM attempts")
    assert len(attempts) == 1
    assert attempts[0]["total"] == total
    assert attempts[0]["correct"] == 7
    assert len(query(db_path, "SELECT * FROM answers")) == total


def test_result_all_correct(client):
    client.post("/quiz/start", data={"category": "해사 보안"})
    total = len(get_quiz(client)["questions"])
    for i in range(total):
        answer_current(client, correct=True)
        if i < total - 1:
            go_next(client)

    html = client.get("/result").get_data(as_text=True)
    assert "100점" in html
    assert "틀린 문제가 없습니다" in html


# 6. 오답 노트는 틀린 횟수 순, [오답만 다시 풀기]는 그 용어들로만 출제
def insert_answers(db_path, records):
    """(용어 id, 정답 여부) 목록을 한 회차 기록으로 넣는다."""
    conn = sqlite3.connect(db_path)
    cur = conn.execute(
        "INSERT INTO attempts (category, total, correct) VALUES (?, ?, ?)",
        ("전체", len(records), sum(1 for _, ok in records if ok)),
    )
    conn.executemany(
        "INSERT INTO answers (attempt_id, term_id, chosen_term_id, is_correct) VALUES (?, ?, ?, ?)",
        [(cur.lastrowid, tid, tid if ok else None, 1 if ok else 0) for tid, ok in records],
    )
    conn.commit()
    conn.close()


def test_wrong_note_order(client, db_path):
    assert "아직 틀린 용어가 없습니다" in client.get("/wrong").get_data(as_text=True)

    a = term_id(db_path, "기밀성")
    b = term_id(db_path, "무결성")
    c = term_id(db_path, "가용성")
    # a: 3번 틀림, b: 1번 틀림·1번 맞힘, c: 맞히기만 함
    insert_answers(db_path, [(a, False), (b, False), (c, True)])
    insert_answers(db_path, [(a, False), (b, True)])
    insert_answers(db_path, [(a, False)])

    html = client.get("/wrong").get_data(as_text=True)
    assert "기밀성" in html and "무결성" in html
    assert html.index("기밀성") < html.index("무결성")
    assert "가용성" not in html

    # 틀린 횟수 3·푼 횟수 3, 틀린 횟수 1·푼 횟수 2
    cells = re.findall(r"<td[^>]*>(\d+)</td>", html)
    assert cells == ["3", "3", "1", "2"]

    client.post("/wrong/retry")
    data = get_quiz(client)
    assert [q["term_id"] for q in data["questions"]] == [a, b]
    for q in data["questions"]:
        assert len(set(q["choices"])) == 4
        assert q["term_id"] in q["choices"]


def test_wrong_retry_max_ten(client, db_path):
    ids = [r["id"] for r in query(db_path, "SELECT id FROM terms ORDER BY id LIMIT 12")]
    insert_answers(db_path, [(tid, False) for tid in ids])

    client.post("/wrong/retry")
    data = get_quiz(client)
    assert len(data["questions"]) == MAX_QUESTIONS
    assert {q["term_id"] for q in data["questions"]} <= set(ids)


# 점검 후 추가: 오류 안내는 error 종류로, 저장 알림은 success 종류로 나온다
def test_flash_categories(client, db_path):
    res = client.post("/terms/new", data=new_term_form(meaning=""), follow_redirects=True)
    assert '<p class="flash error">용어, 분류, 뜻은 꼭 입력해 주세요</p>' in res.get_data(as_text=True)

    res = client.post("/terms/new", data=new_term_form(), follow_redirects=True)
    assert '<p class="flash success">저장했습니다</p>' in res.get_data(as_text=True)

    new_id = term_id(db_path, "테스트 용어")
    res = client.post(f"/terms/{new_id}/delete", follow_redirects=True)
    assert '<p class="flash success">삭제했습니다</p>' in res.get_data(as_text=True)

    client.post("/quiz/start", data={"category": "전체"})
    res = client.post("/quiz", data={"q": "0"}, follow_redirects=True)
    assert '<p class="flash error">보기를 하나 골라 주세요</p>' in res.get_data(as_text=True)


# 7. SQL은 ? 파라미터 바인딩, <script>를 넣어도 화면에서 실행되지 않음
def test_script_is_escaped(client, db_path):
    payload = "<script>alert(1)</script>"
    client.post(
        "/terms/new",
        data=new_term_form(term=payload, english=payload, meaning=payload, explanation=payload),
    )
    html = client.get("/terms").get_data(as_text=True)
    assert payload not in html
    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in html

    new_id = term_id(db_path, payload)
    html = client.get(f"/terms/{new_id}/edit").get_data(as_text=True)
    assert payload not in html


def test_sql_injection_is_stored_as_text(client, db_path):
    payload = "x'); DROP TABLE terms; --"
    client.post("/terms/new", data=new_term_form(term=payload))
    # 테이블이 지워지지 않고 입력이 글자 그대로 저장된다
    assert count_terms(db_path) == 26
    assert term_id(db_path, payload)


def test_sql_uses_parameter_binding():
    # SQL을 f-string, % 포맷, .format(), + 이어 붙이기로 만들지 않는다
    bad = re.compile(r"execute(many|script)?\(\s*(f[\"']|[^)]*(%\s*\(|\.format\(|\"\s*\+|'\s*\+))")
    for name in ("app.py", "db.py"):
        with open(os.path.join(ROOT, name), encoding="utf-8") as f:
            source = f.read()
        assert not bad.search(source), f"{name}에 파라미터 바인딩을 쓰지 않은 SQL이 있습니다"

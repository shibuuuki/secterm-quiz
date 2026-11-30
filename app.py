import os
import random

from flask import Flask, abort, flash, redirect, render_template, request, session, url_for

import db

# 용어 분류 (선택 상자와 목록 묶음 순서)
CATEGORIES = ["기본 개념", "공격 기법", "암호", "해사 보안"]

# 퀴즈 분류 선택에서 "전체"를 뜻하는 값
ALL_CATEGORY = "전체"

# 오답만 다시 풀기 회차를 기록할 때 쓰는 분류 이름
WRONG_CATEGORY = "오답 노트"

# 한 회차 최대 문제 수, 보기 수
MAX_QUESTIONS = 10
CHOICE_COUNT = 4

# 지금까지 한 번이라도 틀린 용어를 틀린 횟수가 많은 순으로 가져오는 SQL
WRONG_TERMS_SQL = """
SELECT t.id, t.term, t.english, t.category, t.meaning,
       SUM(CASE WHEN a.is_correct = 0 THEN 1 ELSE 0 END) AS wrong_count,
       COUNT(*) AS solved_count
FROM answers a
JOIN terms t ON t.id = a.term_id
GROUP BY t.id
HAVING wrong_count > 0
ORDER BY wrong_count DESC, t.id
LIMIT ?
"""

# SQLite에서 LIMIT -1은 개수 제한 없음
NO_LIMIT = -1


def make_choices(conn, term):
    """정답 1개와 오답 3개로 보기 id 목록을 만들어 섞어 돌려준다.
    오답은 같은 분류에서 먼저 뽑고, 모자라면 다른 분류에서 채운다."""
    need = CHOICE_COUNT - 1
    same = [
        r["id"]
        for r in conn.execute(
            "SELECT id FROM terms WHERE category = ? AND id != ?", (term["category"], term["id"])
        )
    ]
    wrong = random.sample(same, min(need, len(same)))
    if len(wrong) < need:
        others = [
            r["id"]
            for r in conn.execute("SELECT id FROM terms WHERE category != ?", (term["category"],))
        ]
        wrong += random.sample(others, min(need - len(wrong), len(others)))
    choices = [term["id"]] + wrong
    random.shuffle(choices)
    return choices


def start_quiz(conn, category, terms):
    """출제할 용어 목록으로 문제와 보기를 만들어 세션에 저장한다."""
    session["quiz"] = {
        "category": category,
        "questions": [
            {"term_id": t["id"], "choices": make_choices(conn, t)} for t in terms
        ],
        "current": 0,
        # 각 답: 문제 용어 id, 고른 용어 id, 정답 여부 (결과 화면에서 사용)
        "answers": [],
    }


def read_term_form():
    """폼 입력값을 읽어 앞뒤 공백을 없앤 사전으로 돌려준다."""
    return {
        "term": request.form.get("term", "").strip(),
        "english": request.form.get("english", "").strip(),
        "category": request.form.get("category", "").strip(),
        "meaning": request.form.get("meaning", "").strip(),
        "explanation": request.form.get("explanation", "").strip(),
    }


def is_valid_term(form):
    """용어·분류·뜻이 모두 채워져 있고 분류가 정해진 값인지 검사한다."""
    return bool(form["term"] and form["meaning"] and form["category"] in CATEGORIES)


def create_app(test_config=None):
    """Flask 앱을 만들어 돌려준다."""
    app = Flask(__name__, instance_relative_config=True)
    app.config.from_mapping(
        SECRET_KEY="dev",
        DATABASE=os.path.join(app.instance_path, "quiz.db"),
    )
    if test_config is not None:
        # 테스트에서는 임시 DB 경로 등을 넘겨받는다
        app.config.update(test_config)

    # DB 파일을 둘 instance 폴더가 없으면 만든다
    os.makedirs(app.instance_path, exist_ok=True)

    db.init_app(app)

    @app.route("/")
    def index():
        # 첫 화면: 준비된 용어 수만 보여 준다
        count = db.get_db().execute("SELECT COUNT(*) FROM terms").fetchone()[0]
        return render_template(
            "index.html", count=count, categories=CATEGORIES, all_category=ALL_CATEGORY
        )

    @app.route("/quiz/start", methods=["POST"])
    def quiz_start():
        # 고른 분류에서 최대 10문제를 중복 없이 무작위로 뽑아 세션에 저장한다
        category = request.form.get("category", ALL_CATEGORY)
        if category != ALL_CATEGORY and category not in CATEGORIES:
            category = ALL_CATEGORY

        conn = db.get_db()
        if category == ALL_CATEGORY:
            rows = conn.execute("SELECT id, category FROM terms").fetchall()
        else:
            rows = conn.execute(
                "SELECT id, category FROM terms WHERE category = ?", (category,)
            ).fetchall()
        if not rows:
            flash("출제할 용어가 없습니다", "error")
            return redirect(url_for("index"))

        picked = random.sample(rows, min(MAX_QUESTIONS, len(rows)))
        start_quiz(conn, category, picked)
        return redirect(url_for("quiz"))

    @app.route("/wrong")
    def wrong_note():
        # 오답 노트: 틀린 용어를 틀린 횟수가 많은 순으로 보여 준다
        rows = db.get_db().execute(WRONG_TERMS_SQL, (NO_LIMIT,)).fetchall()
        return render_template("wrong.html", rows=rows)

    @app.route("/wrong/retry", methods=["POST"])
    def wrong_retry():
        # 오답 노트의 용어(많이 틀린 순 최대 10개)로만 퀴즈를 시작한다
        conn = db.get_db()
        rows = conn.execute(WRONG_TERMS_SQL, (MAX_QUESTIONS,)).fetchall()
        if not rows:
            flash("아직 틀린 용어가 없습니다", "error")
            return redirect(url_for("wrong_note"))
        start_quiz(conn, WRONG_CATEGORY, rows)
        return redirect(url_for("quiz"))

    @app.route("/quiz", methods=["GET", "POST"])
    def quiz():
        # 문제 화면. 제출하면 채점하고 같은 화면에 해설을 보여 준다
        data = session.get("quiz")
        if not data or "answers" not in data:
            return redirect(url_for("index"))

        current = data["current"]
        question = data["questions"][current]
        answered = len(data["answers"]) > current

        if request.method == "POST":
            # 다른 문제의 화면에서 보낸 제출이거나 이미 답한 문제면 기록하지 않는다
            if request.form.get("q") != str(current) or answered:
                return redirect(url_for("quiz"))
            chosen = request.form.get("choice", "")
            if not chosen.isdigit() or int(chosen) not in question["choices"]:
                flash("보기를 하나 골라 주세요", "error")
                return redirect(url_for("quiz"))
            chosen_id = int(chosen)
            data["answers"].append(
                {
                    "term_id": question["term_id"],
                    "chosen_term_id": chosen_id,
                    "is_correct": chosen_id == question["term_id"],
                }
            )
            # 중첩된 값을 바꿨으므로 세션에 다시 넣어 저장되게 한다
            session["quiz"] = data
            # 새로고침해도 다시 제출되지 않도록 GET으로 돌려보낸다
            return redirect(url_for("quiz"))

        conn = db.get_db()
        term = conn.execute(
            "SELECT id, term, english, category, meaning, explanation FROM terms WHERE id = ?",
            (question["term_id"],),
        ).fetchone()
        if term is None:
            # 풀던 중에 문제 용어가 삭제된 경우
            session.pop("quiz", None)
            flash("문제를 불러올 수 없습니다. 퀴즈를 다시 시작해 주세요", "error")
            return redirect(url_for("index"))

        choices = []
        for choice_id in question["choices"]:
            row = conn.execute("SELECT id, term FROM terms WHERE id = ?", (choice_id,)).fetchone()
            if row is not None:
                choices.append(row)

        return render_template(
            "quiz.html",
            q=current,
            number=current + 1,
            total=len(data["questions"]),
            term=term,
            choices=choices,
            answer=data["answers"][current] if answered else None,
        )

    @app.route("/quiz/next", methods=["POST"])
    def quiz_next():
        # 답한 문제에서만 다음 문제로 넘어간다 (두 번 눌러도 한 문제만 넘어감)
        data = session.get("quiz")
        if not data or "answers" not in data:
            return redirect(url_for("index"))
        current = data["current"]
        if (
            request.form.get("q") == str(current)
            and len(data["answers"]) > current
            and current + 1 < len(data["questions"])
        ):
            data["current"] = current + 1
            session["quiz"] = data
        return redirect(url_for("quiz"))

    @app.route("/result")
    def result():
        # 결과 화면: 점수, 맞힌 개수, 이번 회차 오답 목록
        data = session.get("quiz")
        if not data or "answers" not in data:
            return redirect(url_for("index"))
        answers = data["answers"]
        total = len(data["questions"])
        if len(answers) < total:
            # 아직 다 풀지 않았으면 문제 화면으로 돌려보낸다
            return redirect(url_for("quiz"))

        correct = sum(1 for a in answers if a["is_correct"])
        # 100점 만점 정수 반올림 (0.5는 올림)
        score = (correct * 200 + total) // (total * 2)

        conn = db.get_db()
        if "attempt_id" not in data:
            # 처음 볼 때만 기록을 저장한다 (새로고침해도 다시 저장하지 않음)
            cur = conn.execute(
                "INSERT INTO attempts (category, total, correct) VALUES (?, ?, ?)",
                (data["category"], total, correct),
            )
            attempt_id = cur.lastrowid
            conn.executemany(
                "INSERT INTO answers (attempt_id, term_id, chosen_term_id, is_correct)"
                " VALUES (?, ?, ?, ?)",
                [
                    (attempt_id, a["term_id"], a["chosen_term_id"], 1 if a["is_correct"] else 0)
                    for a in answers
                ],
            )
            conn.commit()
            data["attempt_id"] = attempt_id
            session["quiz"] = data

        def find_term(term_id):
            return conn.execute(
                "SELECT term, english, meaning FROM terms WHERE id = ?", (term_id,)
            ).fetchone()

        # 이번 회차에 틀린 문제 목록 (풀던 뒤에 삭제된 용어는 표시만 바꾼다)
        wrong = []
        for a in answers:
            if a["is_correct"]:
                continue
            answer_term = find_term(a["term_id"])
            chosen_term = find_term(a["chosen_term_id"])
            wrong.append(
                {
                    "meaning": answer_term["meaning"] if answer_term else "(삭제된 용어)",
                    "chosen": chosen_term["term"] if chosen_term else "(삭제된 용어)",
                    "answer": answer_term["term"] if answer_term else "(삭제된 용어)",
                    "english": answer_term["english"] if answer_term else "",
                }
            )

        return render_template(
            "result.html",
            score=score,
            total=total,
            correct=correct,
            wrong=wrong,
            category=data["category"],
            is_wrong_retry=data["category"] == WRONG_CATEGORY,
        )

    @app.route("/terms")
    def term_list():
        # 용어 목록: 분류별로 묶어서 보여 준다
        rows = db.get_db().execute(
            "SELECT id, term, english, category FROM terms ORDER BY id"
        ).fetchall()
        groups = {c: [] for c in CATEGORIES}
        for row in rows:
            groups.setdefault(row["category"], []).append(row)
        return render_template("terms.html", groups=groups)

    @app.route("/terms/new", methods=["GET", "POST"])
    def term_new():
        # 새 용어 등록
        form = {"term": "", "english": "", "category": "", "meaning": "", "explanation": ""}
        if request.method == "POST":
            form = read_term_form()
            if is_valid_term(form):
                conn = db.get_db()
                conn.execute(
                    "INSERT INTO terms (term, english, category, meaning, explanation)"
                    " VALUES (?, ?, ?, ?, ?)",
                    (form["term"], form["english"], form["category"], form["meaning"], form["explanation"]),
                )
                conn.commit()
                flash("저장했습니다", "success")
                return redirect(url_for("term_list"))
            flash("용어, 분류, 뜻은 꼭 입력해 주세요", "error")
        return render_template("term_form.html", form=form, categories=CATEGORIES, title="새 용어 등록")

    @app.route("/terms/<int:term_id>/edit", methods=["GET", "POST"])
    def term_edit(term_id):
        # 용어 수정
        conn = db.get_db()
        row = conn.execute("SELECT * FROM terms WHERE id = ?", (term_id,)).fetchone()
        if row is None:
            abort(404)
        form = dict(row)
        if request.method == "POST":
            form = read_term_form()
            if is_valid_term(form):
                conn.execute(
                    "UPDATE terms SET term = ?, english = ?, category = ?, meaning = ?, explanation = ?"
                    " WHERE id = ?",
                    (form["term"], form["english"], form["category"], form["meaning"], form["explanation"], term_id),
                )
                conn.commit()
                flash("저장했습니다", "success")
                return redirect(url_for("term_list"))
            flash("용어, 분류, 뜻은 꼭 입력해 주세요", "error")
        return render_template("term_form.html", form=form, categories=CATEGORIES, title="용어 수정")

    @app.route("/terms/<int:term_id>/delete", methods=["POST"])
    def term_delete(term_id):
        # 용어 삭제 (POST로만 처리)
        conn = db.get_db()
        conn.execute("DELETE FROM terms WHERE id = ?", (term_id,))
        conn.commit()
        flash("삭제했습니다", "success")
        return redirect(url_for("term_list"))

    return app

import os
import random

from flask import Flask, abort, flash, redirect, render_template, request, session, url_for

import db

# 용어 분류 (선택 상자와 목록 묶음 순서)
CATEGORIES = ["기본 개념", "공격 기법", "암호", "해사 보안"]

# 퀴즈 분류 선택에서 "전체"를 뜻하는 값
ALL_CATEGORY = "전체"

# 한 회차 최대 문제 수, 보기 수
MAX_QUESTIONS = 10
CHOICE_COUNT = 4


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
            flash("출제할 용어가 없습니다")
            return redirect(url_for("index"))

        picked = random.sample(rows, min(MAX_QUESTIONS, len(rows)))
        session["quiz"] = {
            "category": category,
            "questions": [
                {"term_id": t["id"], "choices": make_choices(conn, t)} for t in picked
            ],
            "current": 0,
        }
        return redirect(url_for("quiz"))

    @app.route("/quiz", methods=["GET", "POST"])
    def quiz():
        # 문제 화면 (채점은 다음 단계에서 만든다)
        data = session.get("quiz")
        if not data:
            return redirect(url_for("index"))

        question = data["questions"][data["current"]]
        conn = db.get_db()
        term = conn.execute(
            "SELECT id, category, meaning FROM terms WHERE id = ?", (question["term_id"],)
        ).fetchone()
        if term is None:
            # 풀던 중에 문제 용어가 삭제된 경우
            session.pop("quiz", None)
            flash("문제를 불러올 수 없습니다. 퀴즈를 다시 시작해 주세요")
            return redirect(url_for("index"))

        choices = []
        for choice_id in question["choices"]:
            row = conn.execute("SELECT id, term FROM terms WHERE id = ?", (choice_id,)).fetchone()
            if row is not None:
                choices.append(row)

        return render_template(
            "quiz.html",
            number=data["current"] + 1,
            total=len(data["questions"]),
            term=term,
            choices=choices,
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
                flash("저장했습니다")
                return redirect(url_for("term_list"))
            flash("용어, 분류, 뜻은 꼭 입력해 주세요")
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
                flash("저장했습니다")
                return redirect(url_for("term_list"))
            flash("용어, 분류, 뜻은 꼭 입력해 주세요")
        return render_template("term_form.html", form=form, categories=CATEGORIES, title="용어 수정")

    @app.route("/terms/<int:term_id>/delete", methods=["POST"])
    def term_delete(term_id):
        # 용어 삭제 (POST로만 처리)
        conn = db.get_db()
        conn.execute("DELETE FROM terms WHERE id = ?", (term_id,))
        conn.commit()
        flash("삭제했습니다")
        return redirect(url_for("term_list"))

    return app

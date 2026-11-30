import os

from flask import Flask, abort, flash, redirect, render_template, request, url_for

import db

# 용어 분류 (선택 상자와 목록 묶음 순서)
CATEGORIES = ["기본 개념", "공격 기법", "암호", "해사 보안"]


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
        return render_template("index.html", count=count)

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

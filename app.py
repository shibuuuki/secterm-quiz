import os

from flask import Flask, render_template

import db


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

    return app

import os
from flask import Flask
from flask_login import LoginManager
from config import Config
from models import db, User, Word, UserWord, ReviewLog, DailyRecord
from auth import auth_bp


def create_app():
    app = Flask(__name__)
    app.config.from_object(Config)

    db.init_app(app)

    login_manager = LoginManager()
    login_manager.login_view = 'auth.login'
    login_manager.init_app(app)

    @login_manager.user_loader
    def load_user(user_id):
        return User.query.get(int(user_id))

    app.register_blueprint(auth_bp)

    # 注册蓝图
    from modules.main import main_bp
    app.register_blueprint(main_bp)

    from modules.review import review_bp
    app.register_blueprint(review_bp, url_prefix='/review')

    from modules.words import words_bp
    app.register_blueprint(words_bp, url_prefix='/words')

    from modules.practice import practice_bp
    app.register_blueprint(practice_bp, url_prefix='/practice')

    from modules.wrong_words import wrong_bp
    app.register_blueprint(wrong_bp, url_prefix='/wrong-words')

    from modules.stats import stats_bp
    app.register_blueprint(stats_bp, url_prefix='/stats')

    from modules.admin import admin_bp
    app.register_blueprint(admin_bp, url_prefix='/admin')

    with app.app_context():
        db.create_all()
        from sqlalchemy import text
        try:
            db.session.execute(text('PRAGMA journal_mode=WAL'))
            db.session.execute(text('PRAGMA synchronous=NORMAL'))
            db.session.execute(text('PRAGMA foreign_keys=ON'))
            db.session.commit()
        except Exception:
            db.session.rollback()
        _seed_admin(app)

    return app


def _seed_admin(app):
    """初始化管理员账户"""
    admin = User.query.filter_by(username='admin').first()
    if not admin:
        admin = User(
            username='admin',
            display_name='管理员',
            grade='九年级',
            daily_target=20
        )
        admin.set_password('admin123')
        db.session.add(admin)
        db.session.commit()


if __name__ == '__main__':
    app = create_app()
    app.run(debug=True, host='0.0.0.0', port=5052)
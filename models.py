from flask_sqlalchemy import SQLAlchemy
from flask_login import UserMixin
import bcrypt
from datetime import datetime, date

db = SQLAlchemy()


# ── User ──
class User(UserMixin, db.Model):
    __tablename__ = 'users'
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(64), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(256), nullable=False)
    display_name = db.Column(db.String(128), nullable=False)
    grade = db.Column(db.String(32), nullable=False, default='九年级')
    daily_target = db.Column(db.Integer, default=20)
    is_active = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    def set_password(self, password):
        self.password_hash = bcrypt.hashpw(
            password.encode('utf-8'), bcrypt.gensalt()
        ).decode('utf-8')

    def check_password(self, password):
        return bcrypt.checkpw(
            password.encode('utf-8'), self.password_hash.encode('utf-8')
        )

    def has_role(self, *roles):
        return self.role if hasattr(self, 'role') else 'student' in roles


# ── Word ──
class Word(db.Model):
    __tablename__ = 'words'
    id = db.Column(db.Integer, primary_key=True)
    word = db.Column(db.String(128), nullable=False, index=True)
    pronunciation = db.Column(db.String(256))
    meaning = db.Column(db.String(512), nullable=False)
    part_of_speech = db.Column(db.String(32))
    example = db.Column(db.Text)
    example_meaning = db.Column(db.String(512))
    frequency = db.Column(db.String(32), default='中频', index=True)
    grade = db.Column(db.String(32), nullable=False, index=True)
    word_type = db.Column(db.String(32), index=True)
    source = db.Column(db.String(64), default='manual')
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


# ── UserWord (SRS state) ──
class UserWord(db.Model):
    __tablename__ = 'user_words'
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False, index=True)
    word_id = db.Column(db.Integer, db.ForeignKey('words.id'), nullable=False)
    state = db.Column(db.String(16), default='new', index=True)
    ease_factor = db.Column(db.Float, default=2.5)
    interval = db.Column(db.Integer, default=0)
    repetitions = db.Column(db.Integer, default=0)
    next_review = db.Column(db.Date, default=date.today)
    last_review = db.Column(db.DateTime)
    total_reviews = db.Column(db.Integer, default=0)
    total_errors = db.Column(db.Integer, default=0)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    user = db.relationship('User', backref='word_states', lazy=True)
    word = db.relationship('Word', backref='user_states', lazy=True)

    __table_args__ = (
        db.UniqueConstraint('user_id', 'word_id', name='uq_user_word'),
    )


# ── ReviewLog ──
class ReviewLog(db.Model):
    __tablename__ = 'review_logs'
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False, index=True)
    word_id = db.Column(db.Integer, db.ForeignKey('words.id'), nullable=False)
    quality = db.Column(db.Integer, nullable=False)
    response_time_ms = db.Column(db.Integer)
    review_type = db.Column(db.String(16), default='flashcard')
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    user = db.relationship('User', backref='review_logs', lazy=True)
    word = db.relationship('Word', backref='review_logs', lazy=True)


# ── DailyRecord ──
class DailyRecord(db.Model):
    __tablename__ = 'daily_records'
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False, index=True)
    date = db.Column(db.Date, nullable=False, default=date.today)
    new_words_learned = db.Column(db.Integer, default=0)
    words_reviewed = db.Column(db.Integer, default=0)
    total_time_seconds = db.Column(db.Integer, default=0)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    user = db.relationship('User', backref='daily_records', lazy=True)

    __table_args__ = (
        db.UniqueConstraint('user_id', 'date', name='uq_user_date'),
    )
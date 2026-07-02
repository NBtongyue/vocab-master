from flask import Blueprint, render_template, jsonify, request
from flask_login import login_required, current_user
from models import db, User, Word, UserWord, ReviewLog, DailyRecord
from auth import get_allowed_modules
from datetime import datetime, date, timedelta
from sqlalchemy import func

main_bp = Blueprint('main', __name__)


@main_bp.route('/')
@login_required
def dashboard():
    today = date.today()
    modules = get_allowed_modules(current_user)

    # 今日待复习
    due_count = UserWord.query.filter_by(user_id=current_user.id).filter(
        UserWord.next_review <= today
    ).filter(UserWord.state.in_(['new', 'learning', 'review'])).count()

    # 已掌握词数
    mastered_count = UserWord.query.filter_by(user_id=current_user.id, state='mastered').count()

    # 学习中词数
    learning_count = UserWord.query.filter_by(user_id=current_user.id).filter(
        UserWord.state.in_(['learning', 'review'])
    ).count()

    # 新词数（还未开始学的）
    new_count = UserWord.query.filter_by(user_id=current_user.id, state='new').count()
    total_words = Word.query.count()

    # 今天已学
    today_record = DailyRecord.query.filter_by(user_id=current_user.id, date=today).first()
    today_new = today_record.new_words_learned if today_record else 0
    today_reviewed = today_record.words_reviewed if today_record else 0

    # 连续打卡
    streak = _calculate_streak(current_user.id)

    # 本周统计
    week_start = today - timedelta(days=today.weekday())
    week_records = DailyRecord.query.filter(
        DailyRecord.user_id == current_user.id,
        DailyRecord.date >= week_start
    ).all()
    week_total = sum(r.words_reviewed + r.new_words_learned for r in week_records)

    return render_template('dashboard.html',
                          due_count=due_count,
                          mastered_count=mastered_count,
                          learning_count=learning_count,
                          new_count=new_count,
                          total_words=total_words,
                          today_new=today_new,
                          today_reviewed=today_reviewed,
                          streak=streak,
                          week_total=week_total,
                          daily_target=current_user.daily_target,
                          modules=modules)


@main_bp.route('/api/streak')
@login_required
def api_streak():
    return jsonify({'streak': _calculate_streak(current_user.id)})


@main_bp.route('/api/settings', methods=['POST'])
@login_required
def api_settings():
    data = request.get_json()
    if 'daily_target' in data:
        current_user.daily_target = max(5, min(100, int(data['daily_target'])))
        db.session.commit()
    return jsonify({'ok': True})


def _calculate_streak(user_id):
    """计算连续打卡天数"""
    today = date.today()
    streak = 0
    records = DailyRecord.query.filter_by(user_id=user_id).order_by(
        DailyRecord.date.desc()
    ).all()
    record_dates = {r.date for r in records}

    check_date = today
    # 如果今天还没打卡，从昨天开始算
    if check_date not in record_dates:
        check_date = check_date - timedelta(days=1)

    while check_date in record_dates:
        streak += 1
        check_date = check_date - timedelta(days=1)

    return streak
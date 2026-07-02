from flask import Blueprint, render_template, jsonify
from flask_login import login_required, current_user
from models import db, User, Word, UserWord, ReviewLog, DailyRecord
from auth import get_allowed_modules
from datetime import datetime, date, timedelta
from sqlalchemy import func

stats_bp = Blueprint('stats', __name__)


@stats_bp.route('/')
@login_required
def stats_page():
    modules = get_allowed_modules(current_user)
    return render_template('stats/index.html', modules=modules)


@stats_bp.route('/api/overview')
@login_required
def stats_overview():
    """获取统计概览"""
    total_words = Word.query.count()
    mastered = UserWord.query.filter_by(user_id=current_user.id, state='mastered').count()
    learning = UserWord.query.filter_by(user_id=current_user.id).filter(
        UserWord.state.in_(['learning', 'review'])
    ).count()
    new_count = UserWord.query.filter_by(user_id=current_user.id, state='new').count()
    untouched = total_words - mastered - learning - new_count

    total_reviews = UserWord.query.filter_by(user_id=current_user.id).with_entities(
        func.sum(UserWord.total_reviews)
    ).scalar() or 0

    total_errors = UserWord.query.filter_by(user_id=current_user.id).with_entities(
        func.sum(UserWord.total_errors)
    ).scalar() or 0

    accuracy = round((1 - total_errors / max(total_reviews, 1)) * 100, 1)

    return jsonify({
        'total_words': total_words,
        'mastered': mastered,
        'learning': learning,
        'new_count': new_count,
        'untouched': untouched,
        'total_reviews': total_reviews,
        'total_errors': total_errors,
        'accuracy': accuracy,
    })


@stats_bp.route('/api/trend')
@login_required
def stats_trend():
    """获取学习趋势数据"""
    days = 30
    today = date.today()
    start_date = today - timedelta(days=days - 1)

    records = DailyRecord.query.filter(
        DailyRecord.user_id == current_user.id,
        DailyRecord.date >= start_date
    ).order_by(DailyRecord.date.asc()).all()

    record_map = {r.date: r for r in records}

    trend = []
    for i in range(days):
        d = start_date + timedelta(days=i)
        r = record_map.get(d)
        trend.append({
            'date': d.strftime('%m-%d'),
            'reviewed': r.words_reviewed if r else 0,
            'new_learned': r.new_words_learned if r else 0,
            'total': (r.words_reviewed + r.new_words_learned) if r else 0,
            'time_minutes': round((r.total_time_seconds or 0) / 60, 1) if r else 0,
        })

    return jsonify(trend)
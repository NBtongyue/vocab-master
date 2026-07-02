from flask import Blueprint, render_template, request, jsonify
from flask_login import login_required, current_user
from models import db, Word, UserWord, ReviewLog
from auth import get_allowed_modules
from datetime import datetime, date, timedelta

wrong_bp = Blueprint('wrong_words', __name__)


@wrong_bp.route('/')
@login_required
def wrong_words_page():
    modules = get_allowed_modules(current_user)
    return render_template('wrong_words/list.html', modules=modules)


@wrong_bp.route('/api/list')
@login_required
def wrong_words_data():
    """获取错词列表"""
    # 查询所有答错过的词
    error_logs = db.session.query(
        ReviewLog.word_id,
        db.func.count(ReviewLog.id).label('error_count'),
        db.func.max(ReviewLog.created_at).label('last_error')
    ).filter(
        ReviewLog.user_id == current_user.id,
        ReviewLog.quality < 3
    ).group_by(ReviewLog.word_id).order_by(
        db.func.count(ReviewLog.id).desc()
    ).all()

    result = []
    for word_id, error_count, last_error in error_logs:
        word = Word.query.get(word_id)
        if not word:
            continue
        uw = UserWord.query.filter_by(user_id=current_user.id, word_id=word_id).first()
        result.append({
            'word_id': word.id,
            'word': word.word,
            'meaning': word.meaning,
            'pronunciation': word.pronunciation or '',
            'part_of_speech': word.part_of_speech or '',
            'grade': word.grade,
            'frequency': word.frequency,
            'error_count': error_count,
            'last_error': last_error.strftime('%Y-%m-%d %H:%M') if last_error else '',
            'state': uw.state if uw else 'new',
        })

    return jsonify(result)


@wrong_bp.route('/api/remove/<int:word_id>', methods=['POST'])
@login_required
def remove_wrong(word_id):
    """标记错词为已掌握（从错词本移除）"""
    uw = UserWord.query.filter_by(user_id=current_user.id, word_id=word_id).first()
    if uw:
        uw.state = 'mastered'
        uw.total_errors = 0
        db.session.commit()
    return jsonify({'ok': True})
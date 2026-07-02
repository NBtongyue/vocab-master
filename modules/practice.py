from flask import Blueprint, render_template, request, jsonify
from flask_login import login_required, current_user
from models import db, Word, UserWord, ReviewLog, DailyRecord
from auth import get_allowed_modules
from utils import calculate_srs, get_state_from_srs
from datetime import datetime, date, timedelta
import random

practice_bp = Blueprint('practice', __name__)


@practice_bp.route('/spelling')
@login_required
def spelling_page():
    modules = get_allowed_modules(current_user)
    grade = request.args.get('grade', '').strip()
    return render_template('practice/spelling.html', grade=grade, modules=modules)


@practice_bp.route('/spelling/data')
@login_required
def spelling_data():
    """获取拼写练习数据"""
    grade = request.args.get('grade', '').strip()
    query = Word.query
    if grade:
        query = query.filter_by(grade=grade)

    # 优先选用户未掌握的 + 错误的词
    error_word_ids = [row[0] for row in db.session.query(ReviewLog.word_id).filter(
        ReviewLog.user_id == current_user.id, ReviewLog.quality < 3
    ).distinct().limit(10).all()]

    if error_word_ids:
        words = Word.query.filter(Word.id.in_(error_word_ids)).order_by(db.func.random()).limit(10).all()
    else:
        words = query.order_by(db.func.random()).limit(10).all()

    return jsonify([{
        'id': w.id,
        'word': w.word,
        'meaning': w.meaning,
        'pronunciation': w.pronunciation or '',
    } for w in words])


@practice_bp.route('/choice')
@login_required
def choice_page():
    modules = get_allowed_modules(current_user)
    grade = request.args.get('grade', '').strip()
    return render_template('practice/choice.html', grade=grade, modules=modules)


@practice_bp.route('/choice/data')
@login_required
def choice_data():
    """获取选择题练习数据"""
    grade = request.args.get('grade', '').strip()
    query = Word.query
    if grade:
        query = query.filter_by(grade=grade)

    words = query.order_by(db.func.random()).limit(10).all()
    all_meanings = [w.meaning for w in Word.query.all()]

    questions = []
    for w in words:
        wrong_options = random.sample(
            [m for m in all_meanings if m != w.meaning],
            min(3, len(all_meanings) - 1)
        )
        options = [w.meaning] + wrong_options
        random.shuffle(options)
        questions.append({
            'id': w.id,
            'word': w.word,
            'pronunciation': w.pronunciation or '',
            'options': options,
            'answer': w.meaning,
        })
    return jsonify(questions)


@practice_bp.route('/api/record', methods=['POST'])
@login_required
def record_practice():
    """记录练习结果"""
    data = request.get_json()
    practice_type = data.get('type', 'spelling')
    total = data.get('total', 0)
    correct = data.get('correct', 0)
    wrong_items = data.get('wrong_items', [])

    # 记录错词
    for item in wrong_items:
        word_id = item.get('word_id')
        if word_id:
            # 记录ReviewLog
            log = ReviewLog(
                user_id=current_user.id,
                word_id=word_id,
                quality=0,  # 答错
                review_type=practice_type,
                response_time_ms=item.get('response_time_ms', 0),
            )
            db.session.add(log)

            # 更新UserWord状态
            uw = UserWord.query.filter_by(user_id=current_user.id, word_id=word_id).first()
            if uw:
                uw.total_errors = (uw.total_errors or 0) + 1
                uw.total_reviews = (uw.total_reviews or 0) + 1
                # 重置SRS状态
                result = calculate_srs(0, uw.ease_factor, uw.interval, uw.repetitions)
                uw.ease_factor = result['ease_factor']
                uw.interval = 1
                uw.repetitions = 0
                uw.state = 'learning'
                uw.next_review = date.today()
                uw.last_review = datetime.utcnow()

    # 记录正确词
    correct_items = data.get('correct_items', [])
    for item in correct_items:
        word_id = item.get('word_id')
        if word_id:
            log = ReviewLog(
                user_id=current_user.id,
                word_id=word_id,
                quality=4,
                review_type=practice_type,
            )
            db.session.add(log)

            uw = UserWord.query.filter_by(user_id=current_user.id, word_id=word_id).first()
            if uw:
                uw.total_reviews = (uw.total_reviews or 0) + 1

    # 更新每日记录
    today = date.today()
    record = DailyRecord.query.filter_by(user_id=current_user.id, date=today).first()
    if not record:
        record = DailyRecord(user_id=current_user.id, date=today,
                            new_words_learned=0, words_reviewed=0)
        db.session.add(record)
    record.words_reviewed = (record.words_reviewed or 0) + total

    db.session.commit()

    score = round(correct / total * 100) if total > 0 else 0
    return jsonify({'ok': True, 'score': score})
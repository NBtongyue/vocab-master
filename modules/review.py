from flask import Blueprint, render_template, jsonify, request
from flask_login import login_required, current_user
from models import db, Word, UserWord, ReviewLog, DailyRecord
from auth import get_allowed_modules
from utils import calculate_srs, get_state_from_srs
from datetime import datetime, date, timedelta
import random

review_bp = Blueprint('review', __name__)


@review_bp.route('/')
@login_required
def review_page():
    modules = get_allowed_modules(current_user)
    return render_template('review.html', modules=modules,
                          daily_target=current_user.daily_target)


@review_bp.route('/api/queue')
@login_required
def review_queue():
    """获取复习队列：到期词 + 新词（达到每日目标）"""
    today = date.today()

    # 1. 到期复习词
    due_words = db.session.query(UserWord, Word).join(
        Word, UserWord.word_id == Word.id
    ).filter(
        UserWord.user_id == current_user.id,
        UserWord.next_review <= today,
        UserWord.state.in_(['learning', 'review'])
    ).order_by(UserWord.next_review.asc()).limit(50).all()

    queue = []
    for uw, w in due_words:
        queue.append({
            'user_word_id': uw.id,
            'word_id': w.id,
            'word': w.word,
            'pronunciation': w.pronunciation or '',
            'meaning': w.meaning,
            'part_of_speech': w.part_of_speech or '',
            'example': w.example or '',
            'example_meaning': w.example_meaning or '',
            'type': 'review',
            'repetitions': uw.repetitions,
            'interval': uw.interval,
        })

    # 2. 新词（如果复习词不够，补充新词至每日目标）
    today_record = DailyRecord.query.filter_by(
        user_id=current_user.id, date=today
    ).first()
    new_learned_today = today_record.new_words_learned if today_record and today_record.new_words_learned else 0
    new_slots = max(0, current_user.daily_target - new_learned_today - len(queue))

    if new_slots > 0:
        # 获取还没学过的词
        learned_word_ids = db.session.query(UserWord.word_id).filter(
            UserWord.user_id == current_user.id
        ).subquery()

        new_words = Word.query.filter(
            ~Word.id.in_(learned_word_ids)
        ).order_by(db.func.random()).limit(min(new_slots, 30)).all()

        for w in new_words:
            # 创建UserWord记录
            uw = UserWord(
                user_id=current_user.id,
                word_id=w.id,
                state='new',
                next_review=today
            )
            db.session.add(uw)
            queue.append({
                'user_word_id': None,
                'word_id': w.id,
                'word': w.word,
                'pronunciation': w.pronunciation or '',
                'meaning': w.meaning,
                'part_of_speech': w.part_of_speech or '',
                'example': w.example or '',
                'example_meaning': w.example_meaning or '',
                'type': 'new',
                'repetitions': 0,
                'interval': 0,
            })

        if new_words:
            db.session.commit()

    return jsonify({'queue': queue, 'total': len(queue)})


@review_bp.route('/api/rate', methods=['POST'])
@login_required
def rate_word():
    """评分单词"""
    data = request.get_json()
    word_id = data.get('word_id')
    quality = data.get('quality', 3)
    response_time_ms = data.get('response_time_ms', 0)
    review_type = data.get('review_type', 'flashcard')

    # 获取或创建UserWord
    uw = UserWord.query.filter_by(
        user_id=current_user.id, word_id=word_id
    ).first()

    if not uw:
        uw = UserWord(
            user_id=current_user.id,
            word_id=word_id,
            state='new'
        )
        db.session.add(uw)

    # 应用SM-2算法
    result = calculate_srs(
        quality,
        uw.ease_factor,
        uw.interval,
        uw.repetitions
    )

    uw.ease_factor = result['ease_factor']
    uw.interval = result['interval']
    uw.repetitions = result['repetitions']
    uw.state = get_state_from_srs(result['repetitions'], result['interval'])
    uw.next_review = date.today() + timedelta(days=result['interval'])
    uw.last_review = datetime.utcnow()
    uw.total_reviews = (uw.total_reviews or 0) + 1
    if quality < 3:
        uw.total_errors = (uw.total_errors or 0) + 1

    # 记录日志
    log = ReviewLog(
        user_id=current_user.id,
        word_id=word_id,
        quality=quality,
        response_time_ms=response_time_ms,
        review_type=review_type
    )
    db.session.add(log)

    # 更新每日记录
    today = date.today()
    record = DailyRecord.query.filter_by(user_id=current_user.id, date=today).first()
    if not record:
        record = DailyRecord(user_id=current_user.id, date=today,
                            new_words_learned=0, words_reviewed=0)
        db.session.add(record)

    if uw.state == 'new':
        record.new_words_learned = (record.new_words_learned or 0) + 1
    else:
        record.words_reviewed = (record.words_reviewed or 0) + 1

    db.session.commit()

    return jsonify({
        'ok': True,
        'next_interval': result['interval'],
        'state': uw.state,
        'ease_factor': uw.ease_factor,
    })


@review_bp.route('/api/session-complete', methods=['POST'])
@login_required
def session_complete():
    """完成复习会话"""
    data = request.get_json()
    total_time = data.get('total_time_seconds', 0)

    today = date.today()
    record = DailyRecord.query.filter_by(user_id=current_user.id, date=today).first()
    if record:
        record.total_time_seconds = (record.total_time_seconds or 0) + total_time
        db.session.commit()

    return jsonify({'ok': True})
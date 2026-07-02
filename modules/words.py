from flask import Blueprint, render_template, request, jsonify
from flask_login import login_required, current_user
from models import db, Word, UserWord
from auth import get_allowed_modules

words_bp = Blueprint('words', __name__)


@words_bp.route('/')
@login_required
def word_list():
    modules = get_allowed_modules(current_user)
    grade = request.args.get('grade', '').strip()
    frequency = request.args.get('frequency', '').strip()
    word_type = request.args.get('word_type', '').strip()
    search = request.args.get('search', '').strip()
    page = request.args.get('page', 1, type=int)

    query = Word.query
    if grade:
        query = query.filter_by(grade=grade)
    if frequency:
        query = query.filter_by(frequency=frequency)
    if word_type:
        query = query.filter_by(word_type=word_type)
    if search:
        query = query.filter(
            Word.word.contains(search) | Word.meaning.contains(search)
        )

    words = query.order_by(Word.grade, Word.frequency, Word.id).paginate(page=page, per_page=30)

    # 获取用户掌握状态
    user_states = {}
    if current_user.is_authenticated:
        records = UserWord.query.filter_by(user_id=current_user.id).all()
        user_states = {r.word_id: r.state for r in records}

    # 获取筛选选项
    grades = [row[0] for row in db.session.query(Word.grade).distinct().order_by(Word.grade).all()]
    frequencies = [row[0] for row in db.session.query(Word.frequency).distinct().all()]
    word_types = [row[0] for row in db.session.query(Word.word_type).filter(Word.word_type.isnot(None)).distinct().all()]

    return render_template('words/list.html', words=words, grade=grade,
                          frequency=frequency, word_type=word_type, search=search,
                          grades=grades, frequencies=frequencies, word_types=word_types,
                          user_states=user_states, modules=modules)


@words_bp.route('/api/<int:word_id>')
@login_required
def word_detail(word_id):
    """获取单词详情"""
    word = Word.query.get_or_404(word_id)
    uw = UserWord.query.filter_by(user_id=current_user.id, word_id=word_id).first()

    return jsonify({
        'id': word.id,
        'word': word.word,
        'pronunciation': word.pronunciation or '',
        'meaning': word.meaning,
        'part_of_speech': word.part_of_speech or '',
        'example': word.example or '',
        'example_meaning': word.example_meaning or '',
        'frequency': word.frequency,
        'grade': word.grade,
        'word_type': word.word_type or '',
        'state': uw.state if uw else 'new',
        'ease_factor': uw.ease_factor if uw else 2.5,
        'interval': uw.interval if uw else 0,
        'repetitions': uw.repetitions if uw else 0,
        'total_reviews': uw.total_reviews if uw else 0,
        'total_errors': uw.total_errors if uw else 0,
    })
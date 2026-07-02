from flask import Blueprint, render_template, request, jsonify, redirect, url_for, flash
from flask_login import login_required, current_user
from models import db, User, Word, UserWord
from auth import get_allowed_modules
from datetime import datetime
import csv
import io

admin_bp = Blueprint('admin', __name__)


def admin_required(f):
    """管理员权限装饰器"""
    from functools import wraps
    @wraps(f)
    def decorated(*args, **kwargs):
        if not current_user.is_authenticated or current_user.username != 'admin':
            flash('需要管理员权限', 'danger')
            return redirect(url_for('main.dashboard'))
        return f(*args, **kwargs)
    return decorated


@admin_bp.route('/')
@login_required
@admin_required
def admin_page():
    modules = get_allowed_modules(current_user)
    return render_template('admin/index.html', modules=modules)


# ── 用户管理 ──
@admin_bp.route('/api/users')
@login_required
@admin_required
def api_users():
    users = User.query.order_by(User.created_at.desc()).all()
    return jsonify([{
        'id': u.id,
        'username': u.username,
        'display_name': u.display_name,
        'grade': u.grade,
        'daily_target': u.daily_target,
        'is_active': u.is_active,
        'created_at': u.created_at.strftime('%Y-%m-%d %H:%M') if u.created_at else '',
    } for u in users])


@admin_bp.route('/api/users/<int:user_id>', methods=['PUT'])
@login_required
@admin_required
def api_update_user(user_id):
    user = User.query.get_or_404(user_id)
    data = request.get_json()
    if 'is_active' in data:
        user.is_active = data['is_active']
    if 'daily_target' in data:
        user.daily_target = data['daily_target']
    if 'grade' in data:
        user.grade = data['grade']
    db.session.commit()
    return jsonify({'ok': True})


@admin_bp.route('/api/users/<int:user_id>/reset-password', methods=['POST'])
@login_required
@admin_required
def api_reset_password(user_id):
    user = User.query.get_or_404(user_id)
    user.set_password('123456')
    db.session.commit()
    return jsonify({'ok': True, 'message': '密码已重置为 123456'})


# ── 词库管理 ──
@admin_bp.route('/api/words')
@login_required
@admin_required
def api_words():
    page = request.args.get('page', 1, type=int)
    search = request.args.get('search', '').strip()
    query = Word.query
    if search:
        query = query.filter(Word.word.contains(search) | Word.meaning.contains(search))
    words = query.order_by(Word.grade, Word.id).paginate(page=page, per_page=50)
    return jsonify({
        'words': [{
            'id': w.id,
            'word': w.word,
            'pronunciation': w.pronunciation or '',
            'meaning': w.meaning,
            'part_of_speech': w.part_of_speech or '',
            'frequency': w.frequency,
            'grade': w.grade,
            'word_type': w.word_type or '',
        } for w in words.items],
        'total': words.total,
        'pages': words.pages,
        'page': words.page,
    })


@admin_bp.route('/api/words', methods=['POST'])
@login_required
@admin_required
def api_create_word():
    data = request.get_json()
    word = Word(
        word=data['word'].strip(),
        pronunciation=data.get('pronunciation', '').strip(),
        meaning=data['meaning'].strip(),
        part_of_speech=data.get('part_of_speech', '').strip(),
        example=data.get('example', '').strip(),
        example_meaning=data.get('example_meaning', '').strip(),
        frequency=data.get('frequency', '中频'),
        grade=data.get('grade', '中考核心'),
        word_type=data.get('word_type', ''),
    )
    db.session.add(word)
    db.session.commit()
    return jsonify({'ok': True, 'id': word.id})


@admin_bp.route('/api/words/<int:word_id>', methods=['PUT'])
@login_required
@admin_required
def api_update_word(word_id):
    word = Word.query.get_or_404(word_id)
    data = request.get_json()
    for field in ['word', 'pronunciation', 'meaning', 'part_of_speech',
                  'example', 'example_meaning', 'frequency', 'grade', 'word_type']:
        if field in data:
            setattr(word, field, data[field].strip() if isinstance(data[field], str) else data[field])
    db.session.commit()
    return jsonify({'ok': True})


@admin_bp.route('/api/words/<int:word_id>', methods=['DELETE'])
@login_required
@admin_required
def api_delete_word(word_id):
    word = Word.query.get_or_404(word_id)
    # 删除关联的UserWord和ReviewLog
    UserWord.query.filter_by(word_id=word_id).delete()
    from models import ReviewLog
    ReviewLog.query.filter_by(word_id=word_id).delete()
    db.session.delete(word)
    db.session.commit()
    return jsonify({'ok': True})


@admin_bp.route('/api/words/import', methods=['POST'])
@login_required
@admin_required
def api_import_words():
    """CSV批量导入单词"""
    if 'file' not in request.files:
        return jsonify({'error': '请选择文件'}), 400

    file = request.files['file']
    if file.filename == '':
        return jsonify({'error': '请选择文件'}), 400

    try:
        stream = io.StringIO(file.stream.read().decode('utf-8'))
        reader = csv.DictReader(stream)
        count = 0
        errors = []

        for row_num, row in enumerate(reader, start=2):
            try:
                word_val = row.get('word', '').strip()
                meaning_val = row.get('meaning', '').strip()
                if not word_val or not meaning_val:
                    errors.append(f'第{row_num}行: 单词或释义为空')
                    continue

                # 检查重复
                existing = Word.query.filter_by(word=word_val).first()
                if existing:
                    errors.append(f'第{row_num}行: {word_val} 已存在')
                    continue

                word = Word(
                    word=word_val,
                    pronunciation=row.get('pronunciation', '').strip(),
                    meaning=meaning_val,
                    part_of_speech=row.get('part_of_speech', '').strip(),
                    example=row.get('example', '').strip(),
                    example_meaning=row.get('example_meaning', '').strip(),
                    frequency=row.get('frequency', '中频').strip() or '中频',
                    grade=row.get('grade', '中考核心').strip() or '中考核心',
                    word_type=row.get('word_type', '').strip(),
                )
                db.session.add(word)
                count += 1
            except Exception as e:
                errors.append(f'第{row_num}行: {str(e)}')

        db.session.commit()
        return jsonify({
            'ok': True,
            'imported': count,
            'errors': errors[:20],
            'message': f'成功导入 {count} 个单词'
        })
    except Exception as e:
        return jsonify({'error': f'文件解析失败: {str(e)}'}), 400


@admin_bp.route('/api/stats')
@login_required
@admin_required
def api_stats():
    """系统概览"""
    total_users = User.query.filter(User.username != 'admin').count()
    total_words = Word.query.count()
    total_reviews = db.session.query(db.func.sum(UserWord.total_reviews)).scalar() or 0
    active_today = 0  # 可扩展
    return jsonify({
        'total_users': total_users,
        'total_words': total_words,
        'total_reviews': total_reviews,
        'active_today': active_today,
    })
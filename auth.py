from flask import Blueprint, render_template, request, redirect, url_for, flash
from flask_login import login_user, logout_user, login_required, current_user
from functools import wraps
from models import db, User

auth_bp = Blueprint('auth', __name__)


def role_required(*roles):
    """角色权限装饰器"""
    def decorator(f):
        @wraps(f)
        def decorated_function(*args, **kwargs):
            if not current_user.is_authenticated:
                return redirect(url_for('auth.login'))
            if current_user.username == 'admin':
                return f(*args, **kwargs)
            if roles and current_user.username not in roles:
                flash('您没有权限访问该页面', 'danger')
                return redirect(url_for('main.dashboard'))
            return f(*args, **kwargs)
        return decorated_function
    return decorator


def get_allowed_modules(user):
    """获取用户可访问的模块列表"""
    if user.username == 'admin':
        return ['dashboard', 'review', 'words', 'practice', 'wrong-words', 'stats', 'admin']
    return ['dashboard', 'review', 'words', 'practice', 'wrong-words', 'stats']


@auth_bp.route('/login', methods=['GET', 'POST'])
def login():
    if current_user.is_authenticated:
        return redirect(url_for('main.dashboard'))

    if request.method == 'POST':
        username = request.form.get('username', '').strip()
        password = request.form.get('password', '').strip()

        user = User.query.filter_by(username=username, is_active=True).first()
        if user and user.check_password(password):
            login_user(user)
            next_page = request.args.get('next')
            flash(f'欢迎回来，{user.display_name}！', 'success')
            return redirect(next_page or url_for('main.dashboard'))
        flash('用户名或密码错误', 'danger')

    return render_template('login.html')


@auth_bp.route('/register', methods=['GET', 'POST'])
def register():
    if current_user.is_authenticated:
        return redirect(url_for('main.dashboard'))

    if request.method == 'POST':
        username = request.form.get('username', '').strip()
        password = request.form.get('password', '').strip()
        display_name = request.form.get('display_name', '').strip()
        grade = request.form.get('grade', '九年级')

        if not username or not password or not display_name:
            flash('请填写所有必填字段', 'danger')
            return render_template('register.html')

        if User.query.filter_by(username=username).first():
            flash('用户名已存在', 'danger')
            return render_template('register.html')

        if len(password) < 4:
            flash('密码至少4位', 'danger')
            return render_template('register.html')

        user = User(
            username=username,
            display_name=display_name,
            grade=grade,
            daily_target=20
        )
        user.set_password(password)
        db.session.add(user)
        db.session.commit()

        login_user(user)
        flash(f'注册成功！欢迎加入，{display_name}！', 'success')
        return redirect(url_for('main.dashboard'))

    return render_template('register.html')


@auth_bp.route('/logout')
@login_required
def logout():
    logout_user()
    flash('已退出登录', 'info')
    return redirect(url_for('auth.login'))
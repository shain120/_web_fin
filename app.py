import os
from flask import Flask, render_template, redirect, url_for, request, flash
from flask_login import LoginManager, login_user, logout_user, login_required, current_user
from models import db, User, Post

app = Flask(__name__)
app.config['SECRET_KEY'] = os.environ.get('SECRET_KEY', 'default-dev-key-987654321')

# Configure database: Use PostgreSQL on Render, SQLite locally
database_url = os.environ.get('DATABASE_URL')
if database_url:
    # SQLAlchemy requires postgresql:// instead of postgres://
    if database_url.startswith('postgres://'):
        database_url = database_url.replace('postgres://', 'postgresql://', 1)
    app.config['SQLALCHEMY_DATABASE_URI'] = database_url
else:
    app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///blog.db'

app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

# Initialize DB
db.init_app(app)

# Initialize Login Manager
login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = 'login'
login_manager.login_message = '請先登入以存取此頁面。'
login_manager.login_message_category = 'warning'

@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

# Ensure database tables exist and create default user
with app.app_context():
    db.create_all()
    # Create default user 'user' with password '1234' if it doesn't exist
    default_user = User.query.filter_by(username='user').first()
    if not default_user:
        default_user = User(username='user')
        default_user.set_password('1234')
        db.session.add(default_user)
        db.session.commit()

# --- ROUTES ---

@app.route('/')
@login_required
def index():
    # Fetch all posts, ordered by creation time descending
    posts = Post.query.order_by(Post.created_at.desc()).all()
    # Fetch all users to display a list of registered accounts
    users = User.query.all()
    return render_template('dashboard.html', posts=posts, users=users)

@app.route('/login', methods=['GET', 'POST'])
def login():
    if current_user.is_authenticated:
        return redirect(url_for('index'))
    
    # Check if there are any users in the DB
    user_count = User.query.count()
    is_empty_db = (user_count == 0)

    if request.method == 'POST':
        username = request.form.get('username', '').strip()
        password = request.form.get('password', '')

        if not username or not password:
            flash('請輸入帳號和密碼。', 'danger')
            return redirect(url_for('login'))

        user = User.query.filter_by(username=username).first()
        if user and user.check_password(password):
            login_user(user)
            flash(f'歡迎回來，{username}！', 'success')
            return redirect(url_for('index'))
        else:
            flash('帳號或密碼錯誤。', 'danger')
            
    return render_template('login.html', is_empty_db=is_empty_db)

@app.route('/register', methods=['GET', 'POST'])
def register():
    # Check user count: If database is not empty, require login to register a new user
    user_count = User.query.count()
    is_empty_db = (user_count == 0)
    
    if not is_empty_db and not current_user.is_authenticated:
        flash('請先登入以建立新帳號。', 'warning')
        return redirect(url_for('login'))

    if request.method == 'POST':
        username = request.form.get('username', '').strip()
        password = request.form.get('password', '')
        confirm_password = request.form.get('confirm_password', '')

        if not username or not password:
            flash('請填寫所有欄位。', 'danger')
            return render_template('register.html')

        if password != confirm_password:
            flash('兩次輸入的密碼不一致。', 'danger')
            return render_template('register.html')

        # Check if username exists
        existing_user = User.query.filter_by(username=username).first()
        if existing_user:
            flash('此帳號名稱已被註冊。', 'danger')
            return render_template('register.html')

        # Create new user
        new_user = User(username=username)
        new_user.set_password(password)
        db.session.add(new_user)
        db.session.commit()

        flash('帳號註冊成功！', 'success')
        # If the user registered the first account, log them in and go to index
        if is_empty_db:
            login_user(new_user)
            return redirect(url_for('index'))
        else:
            # If a logged-in user created this account, redirect back to index/dashboard
            return redirect(url_for('index'))

    return render_template('register.html')

@app.route('/post/new', methods=['POST'])
@login_required
def create_post():
    title = request.form.get('title', '').strip()
    content = request.form.get('content', '').strip()

    if not title or not content:
        flash('文章標題和內容不能為空。', 'danger')
        return redirect(url_for('index'))

    new_post = Post(title=title, content=content, author=current_user)
    db.session.add(new_post)
    db.session.commit()
    flash('文章發佈成功！', 'success')
    return redirect(url_for('index'))

@app.route('/post/delete/<int:post_id>', methods=['POST'])
@login_required
def delete_post(post_id):
    post = Post.query.get_or_404(post_id)
    # Allow deletion if the user is the author
    if post.author != current_user:
        flash('您沒有權限刪除此文章。', 'danger')
        return redirect(url_for('index'))
        
    db.session.delete(post)
    db.session.commit()
    flash('文章已成功刪除。', 'success')
    return redirect(url_for('index'))

@app.route('/logout')
@login_required
def logout():
    logout_user()
    flash('您已成功登出。', 'success')
    return redirect(url_for('login'))

if __name__ == '__main__':
    # Get port from env (Render uses PORT env variable)
    port = int(os.environ.get('PORT', 5000))
    app.run(host='0.0.0.0', port=port, debug=True)

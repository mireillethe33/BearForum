import os
import sqlite3
from datetime import datetime
from functools import wraps
from pathlib import Path

import click
from flask import Flask, abort, flash, g, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash

BASE_DIR = Path(__file__).resolve().parent
DB_PATH = Path(os.environ.get('DATABASE_PATH', BASE_DIR / 'instance' / 'forum.db'))
app = Flask(__name__)
app.config['SECRET_KEY'] = os.environ.get('SECRET_KEY', 'change-this-secret-before-deploying')
app.config['MAX_CONTENT_LENGTH'] = 2 * 1024 * 1024

RANKS = [
    ('Модератор', '#e8c547'),
    ('Ст. Модератор', '#e8c547'),
    ('Администратор', '#6557ff'),
    ('Ст. Администратор', '#6557ff'),
    ('Заместитель главного следящего', '#2377ff'),
    ('Главный следящий', '#40bc36'),
    ('Зам Куратора Организации', '#17d6ed'),
    ('Зам Куратора Администрации', '#17d6ed'),
    ('Куратор Организации', '#35b82f'),
    ('Куратор администрации', '#35b82f'),
    ('Заместитель главного администратора', '#32bd42'),
    ('Главный администратор', '#32bd42'),
    ('Специальный администратор', '#ef2727'),
    ('Заместитель руководителя', '#ef5a5a'),
    ('Руководитель проекта', '#ef2727'),
    ('Заместитель основателя', '#f0cf22'),
    ('Основатель', '#f0cf22'),
]
PREFIXES = ['На рассмотрении', 'Одобрено', 'Отказано', 'Закрыто']

FORUM_TREE = [
    ('Администрация сервера Москва [01]', 'Основной раздел администрации сервера.', [
        ('Информация', 'Общая информация и иерархия.', [
            ('Иерархия всех должностей', 'Должности и ранги администрации.'),
            ('Список администрации', 'Действующий состав администрации.', [
                ('Старшая администрация', 'Раздел старшей администрации.'),
                ('Младшая администрация', 'Раздел младшей администрации.'),
                ('Технические специалисты', 'Раздел технических специалистов.'),
                ('Медиа стримеры администрация', 'Раздел медиа и стримеров администрации.'),
            ]),
        ]),
        ('Новости и Информация', 'Новости и важные объявления.', [
            ('Предложения по улучшению проекта', 'Идеи и предложения игроков.'),
            ('Приемная Руководства', 'Обращения к руководству проекта.', [
                ('Возврат Имущества', 'Заявления на возврат игрового имущества.'),
                ('Обжалование наказания', 'Обжалование выданных наказаний.'),
                ('Жалобы на главную администрацию проекта', 'Жалобы на главную администрацию.'),
                ('Обращение к Руководству проекта', 'Обращения к руководству проекта.'),
                ('Жалобы на ГА/ЗГА', 'Жалобы на главного администратора и его заместителя.'),
            ]),
        ]),
        ('Технический раздел', 'Техническая помощь и сообщения об ошибках.', [
            ('Информационный раздел', 'Полезная техническая информация.'),
            ('Проблемы с донатом', 'Вопросы по платежам и донату.'),
            ('Игровой мод - проблемы/ошибки кэша', 'Сообщения о проблемах игрового мода.'),
            ('Ошибки форума/сайта', 'Ошибки и неисправности форума.'),
            ('Жалобы на технических специалистов', 'Обращения по работе технической команды.'),
            ('Восстановление доступа к игровому аккаунту', 'Вопросы восстановления доступа.'),
        ]),
        ('Официальный Telegram-канал', 'Ссылка на официальный канал проекта.', []),
        ('Правила проекта', 'Правила проекта и отдельных направлений.', [
            ('Общие правила проекта', 'Общие правила.'),
            ('Правила и обязанности администрации', 'Регламент работы администрации.'),
            ('Правила для государственных организаций', 'Правила государственных организаций.'),
            ('Правила для криминальных организаций', 'Правила криминальных организаций.'),
        ]),
        ('Заявления на пост Агента поддержки', 'Заявления кандидатов на пост агента поддержки.', []),
        ('Заявление на пост Лидера организации', 'Заявления кандидатов на пост лидера.', []),
        ('Заявления на пост Администратора', 'Заявления кандидатов на пост администратора.', []),
        ('Заявления на восстановление администрации', 'Заявления на восстановление в составе администрации.', []),
        ('Игровые Сервера', 'Разделы игровых серверов проекта.', [
        ('Сервер MOSCOW [01]', 'Разделы игрового сервера Москва [01].', [
            ('Раздел жалоб', 'Жалобы и обращения по игровым ситуациям.', [
                ('Регламент подачи жалоб на администрацию сервера', 'Порядок подачи жалоб.'),
                ('Жалобы на администрацию', 'Жалобы на администрацию сервера.'),
                ('Жалобы на лидеров', 'Жалобы на лидеров организаций.'),
                ('Жалобы на nonRP разводы', 'Жалобы на nonRP-разводы.'),
                ('Жалобы на игроков, не состоящих в организациях', 'Жалобы на игроков без организации.'),
                ('Жалобы на игроков, состоящих в организациях', 'Жалобы на участников организаций.'),
            ]),
            ('Государственные организации', 'Разделы государственных организаций.', [
                ('Правительство', 'Государственная организация.'), ('ФСБ', 'Государственная организация.'),
                ('ГИБДД', 'Государственная организация.'), ('УМВД', 'Государственная организация.'),
                ('Больница', 'Государственная организация.'), ('Армия', 'Государственная организация.'),
                ('СМИ', 'Государственная организация.'),
            ]),
            ('Криминальные Организации', 'Разделы криминальных организаций.', [
                ('Батыревская ОПГ', 'Криминальная организация.'), ('Арзамасская ОПГ', 'Криминальная организация.'),
                ('Лыткаринская ОПГ', 'Криминальная организация.'),
            ]),
            ('Лидерский раздел', 'Разделы для лидеров организаций.', [
                ('Общий раздел организаций', 'Общий раздел организаций.'),
                ('Раздел государственных организаций', 'Государственные организации.'),
                ('Раздел криминальных организаций', 'Криминальные организации.'),
                ('Отчетность лидеров фракций', 'Отчёты лидеров.'),
            ]),
            ('Информационный раздел сервера', 'Информация игрового сервера.', []),
        ]),
        ('Сервер ????? [02] В разработке будет скоро...', 'Раздел будущего сервера.', []),
        ]),
        ('Развлечения', 'Общение и развлечения.', [('Курилка', 'Свободное общение.', [])]),
    ])
]


def get_db():
    if 'db' not in g:
        DB_PATH.parent.mkdir(parents=True, exist_ok=True)
        g.db = sqlite3.connect(DB_PATH)
        g.db.row_factory = sqlite3.Row
        g.db.execute('PRAGMA foreign_keys = ON')
    return g.db


@app.teardown_appcontext
def close_db(_error=None):
    db = g.pop('db', None)
    if db is not None:
        db.close()


def init_db():
    db = get_db()
    db.executescript('''
    CREATE TABLE IF NOT EXISTS users (
      id INTEGER PRIMARY KEY AUTOINCREMENT, username TEXT UNIQUE NOT NULL,
      password_hash TEXT NOT NULL, rank_name TEXT NOT NULL DEFAULT 'Пользователь',
      rank_level INTEGER NOT NULL DEFAULT 0, created_at TEXT NOT NULL
    );
    CREATE TABLE IF NOT EXISTS forums (
      id INTEGER PRIMARY KEY AUTOINCREMENT, parent_id INTEGER REFERENCES forums(id) ON DELETE CASCADE,
      name TEXT NOT NULL, description TEXT NOT NULL DEFAULT '', position INTEGER NOT NULL DEFAULT 0
    );
    CREATE TABLE IF NOT EXISTS topics (
      id INTEGER PRIMARY KEY AUTOINCREMENT, forum_id INTEGER NOT NULL REFERENCES forums(id) ON DELETE CASCADE,
      user_id INTEGER REFERENCES users(id) ON DELETE SET NULL, title TEXT NOT NULL, body TEXT NOT NULL,
      prefix TEXT NOT NULL DEFAULT 'На рассмотрении', created_at TEXT NOT NULL, updated_at TEXT NOT NULL
    );
    CREATE TABLE IF NOT EXISTS posts (
      id INTEGER PRIMARY KEY AUTOINCREMENT, topic_id INTEGER NOT NULL REFERENCES topics(id) ON DELETE CASCADE,
      user_id INTEGER REFERENCES users(id) ON DELETE SET NULL, body TEXT NOT NULL, created_at TEXT NOT NULL
    );
    CREATE TABLE IF NOT EXISTS rank_logs (
      id INTEGER PRIMARY KEY AUTOINCREMENT, actor_id INTEGER REFERENCES users(id) ON DELETE SET NULL,
      target_id INTEGER REFERENCES users(id) ON DELETE SET NULL, old_rank TEXT NOT NULL,
      new_rank TEXT NOT NULL, note TEXT NOT NULL DEFAULT '', created_at TEXT NOT NULL
    );
    ''')
    if db.execute('SELECT COUNT(*) FROM forums').fetchone()[0] == 0:
        def add_tree(nodes, parent=None):
            for pos, item in enumerate(nodes):
                if len(item) == 2:
                    name, desc = item
                    children = []
                else:
                    name, desc, children = item
                cur = db.execute('INSERT INTO forums(parent_id,name,description,position) VALUES(?,?,?,?)',
                                 (parent, name, desc, pos))
                add_tree(children, cur.lastrowid)
        add_tree(FORUM_TREE)
    # Seed the hierarchy reference topic, using only ranks visible in the supplied screenshots.
    hierarchy = db.execute("SELECT id FROM forums WHERE name='Информация' LIMIT 1").fetchone()
    if hierarchy and db.execute("SELECT COUNT(*) FROM topics WHERE title='Иерархия всех должностей'").fetchone()[0] == 0:
        body = 'Иерархия должностей BEAR RUSSIA по предоставленным изображениям:\n\n' + '\n'.join(
            f'{i}. {name}' for i, (name, _color) in enumerate(RANKS, 1)
        ) + '\n\nНазвания двух пустых карточек на скриншотах не читаются и здесь не добавлены.'
        now = datetime.utcnow().isoformat(timespec='seconds') + 'Z'
        db.execute('INSERT INTO topics(forum_id,user_id,title,body,prefix,created_at,updated_at) VALUES(?,NULL,?,?,?, ?,?)',
                   (hierarchy['id'], 'Иерархия всех должностей', body, 'Одобрено', now, now))
    db.commit()


@app.before_request
def prepare_request():
    init_db()
    if '_csrf' not in session:
        import secrets
        session['_csrf'] = secrets.token_hex(24)
    g.user = None
    uid = session.get('user_id')
    if uid:
        g.user = get_db().execute('SELECT * FROM users WHERE id=?', (uid,)).fetchone()
    if request.method == 'POST' and request.form.get('csrf_token') != session.get('_csrf'):
        abort(400, 'Недействительный CSRF-токен. Обновите страницу и повторите действие.')


@app.context_processor
def inject_globals():
    return {'current_user': getattr(g, 'user', None), 'csrf_token': session.get('_csrf'), 'prefixes': PREFIXES, 'get_children': get_children, 'rank_color': rank_color}


def login_required(fn):
    @wraps(fn)
    def wrapped(*args, **kwargs):
        if not g.user:
            flash('Сначала войдите в аккаунт.', 'warning')
            return redirect(url_for('login', next=request.path))
        return fn(*args, **kwargs)
    return wrapped


def staff_required(fn):
    @wraps(fn)
    @login_required
    def wrapped(*args, **kwargs):
        if g.user['rank_level'] < 1:
            abort(403)
        return fn(*args, **kwargs)
    return wrapped


def forum_row(forum_id):
    return get_db().execute('SELECT * FROM forums WHERE id=?', (forum_id,)).fetchone()


def get_children(parent_id):
    return get_db().execute('''SELECT f.*, (SELECT COUNT(*) FROM topics t WHERE t.forum_id=f.id) AS topic_count
      FROM forums f WHERE f.parent_id=? ORDER BY f.position,f.id''', (parent_id,)).fetchall()


def rank_color(level):
    return RANKS[level-1][1] if level and 1 <= level <= len(RANKS) else '#f07820'


def format_user(row):
    return dict(row) if row else None


@app.route('/')
def index():
    db = get_db()
    forums = db.execute('''SELECT f.*, (SELECT COUNT(*) FROM topics t WHERE t.forum_id=f.id) AS topic_count,
      (SELECT COUNT(*) FROM forums c WHERE c.parent_id=f.id) AS child_count,
      (SELECT MAX(updated_at) FROM topics t WHERE t.forum_id=f.id) AS latest
      FROM forums f WHERE f.parent_id IS NULL ORDER BY f.position, f.id''').fetchall()
    return render_template('index.html', forums=forums)


@app.route('/forum/<int:forum_id>')
def category(forum_id):
    db = get_db(); forum = forum_row(forum_id)
    if not forum: abort(404)
    children = db.execute('''SELECT f.*, (SELECT COUNT(*) FROM topics t WHERE t.forum_id=f.id) AS topic_count
      FROM forums f WHERE f.parent_id=? ORDER BY f.position,f.id''', (forum_id,)).fetchall()
    topics = db.execute('''SELECT t.*,u.username,u.rank_name,u.rank_level,
      (SELECT COUNT(*) FROM posts p WHERE p.topic_id=t.id) AS reply_count
      FROM topics t LEFT JOIN users u ON u.id=t.user_id WHERE t.forum_id=?
      ORDER BY t.updated_at DESC,t.id DESC''', (forum_id,)).fetchall()
    parent = forum_row(forum['parent_id']) if forum['parent_id'] else None
    return render_template('category.html', forum=forum, parent=parent, children=children, topics=topics)


@app.route('/forum/<int:forum_id>/new', methods=['GET','POST'])
@login_required
def new_topic(forum_id):
    forum = forum_row(forum_id)
    if not forum: abort(404)
    if request.method == 'POST':
        title = request.form.get('title','').strip(); body = request.form.get('body','').strip()
        if not title or not body:
            flash('Заполните заголовок и текст темы.', 'warning')
        elif len(title) > 140 or len(body) > 12000:
            flash('Слишком длинный заголовок или текст.', 'warning')
        else:
            now = datetime.utcnow().isoformat(timespec='seconds') + 'Z'
            cur = get_db().execute("INSERT INTO topics(forum_id,user_id,title,body,prefix,created_at,updated_at) VALUES(?,?,?,?,?,?,?)",
                (forum_id, g.user['id'], title, body, 'На рассмотрении', now, now))
            get_db().commit(); flash('Тема создана.', 'success')
            return redirect(url_for('topic', topic_id=cur.lastrowid))
    return render_template('new_topic.html', forum=forum)


@app.route('/topic/<int:topic_id>', methods=['GET','POST'])
def topic(topic_id):
    db = get_db()
    topic_row = db.execute('''SELECT t.*,f.name AS forum_name,f.id AS forum_id,u.username,u.rank_name,u.rank_level
      FROM topics t JOIN forums f ON f.id=t.forum_id LEFT JOIN users u ON u.id=t.user_id WHERE t.id=?''', (topic_id,)).fetchone()
    if not topic_row: abort(404)
    if request.method == 'POST':
        if not g.user:
            return redirect(url_for('login'))
        body = request.form.get('body','').strip()
        if not body:
            flash('Напишите текст ответа.', 'warning')
        elif len(body) > 12000:
            flash('Ответ слишком длинный.', 'warning')
        else:
            now = datetime.utcnow().isoformat(timespec='seconds') + 'Z'
            db.execute('INSERT INTO posts(topic_id,user_id,body,created_at) VALUES(?,?,?,?)', (topic_id,g.user['id'],body,now))
            db.execute('UPDATE topics SET updated_at=? WHERE id=?', (now,topic_id)); db.commit()
            return redirect(url_for('topic', topic_id=topic_id) + '#replies')
    replies = db.execute('''SELECT p.*,u.username,u.rank_name,u.rank_level FROM posts p
      LEFT JOIN users u ON u.id=p.user_id WHERE p.topic_id=? ORDER BY p.id''', (topic_id,)).fetchall()
    return render_template('topic.html', topic=topic_row, replies=replies)


@app.post('/topic/<int:topic_id>/prefix')
@staff_required
def set_prefix(topic_id):
    prefix = request.form.get('prefix','')
    if prefix not in PREFIXES: abort(400)
    db = get_db(); exists = db.execute('SELECT id FROM topics WHERE id=?', (topic_id,)).fetchone()
    if not exists: abort(404)
    db.execute('UPDATE topics SET prefix=?,updated_at=? WHERE id=?', (prefix,datetime.utcnow().isoformat(timespec='seconds')+'Z',topic_id))
    db.commit(); flash('Префикс темы обновлён.', 'success')
    return redirect(url_for('topic', topic_id=topic_id))


@app.route('/register', methods=['GET','POST'])
def register():
    if g.user: return redirect(url_for('index'))
    if request.method == 'POST':
        username = request.form.get('username','').strip(); password = request.form.get('password','')
        if len(username) < 3 or len(username) > 24 or not username.replace('_','').isalnum():
            flash('Ник должен содержать 3-24 символа: буквы, цифры или подчёркивание.', 'warning')
        elif len(password) < 8:
            flash('Пароль должен содержать минимум 8 символов.', 'warning')
        else:
            try:
                cur = get_db().execute('INSERT INTO users(username,password_hash,created_at) VALUES(?,?,?)',
                    (username,generate_password_hash(password),datetime.utcnow().isoformat(timespec='seconds')+'Z'))
                get_db().commit(); session['user_id'] = cur.lastrowid
                flash('Аккаунт создан. Добро пожаловать на форум.', 'success')
                return redirect(url_for('index'))
            except sqlite3.IntegrityError:
                flash('Такой ник уже занят.', 'warning')
    return render_template('auth.html', mode='register')


@app.route('/login', methods=['GET','POST'])
def login():
    if g.user: return redirect(url_for('index'))
    if request.method == 'POST':
        user = get_db().execute('SELECT * FROM users WHERE username=?', (request.form.get('username','').strip(),)).fetchone()
        if user and check_password_hash(user['password_hash'], request.form.get('password','')):
            session.clear(); session['user_id'] = user['id']
            return redirect(request.args.get('next') or url_for('index'))
        flash('Неверный ник или пароль.', 'danger')
    return render_template('auth.html', mode='login')


@app.post('/logout')
@login_required
def logout():
    session.clear(); flash('Вы вышли из аккаунта.', 'success'); return redirect(url_for('index'))


@app.route('/members/<username>')
def profile(username):
    user = get_db().execute('SELECT id,username,rank_name,rank_level,created_at FROM users WHERE username=?', (username,)).fetchone()
    if not user: abort(404)
    topics = get_db().execute('SELECT id,title,prefix,created_at FROM topics WHERE user_id=? ORDER BY id DESC LIMIT 10', (user['id'],)).fetchall()
    return render_template('profile.html', user=user, topics=topics)


@app.route('/staff')
def staff():
    users = get_db().execute('SELECT id,username,rank_name,rank_level,created_at FROM users WHERE rank_level>0 ORDER BY rank_level DESC,username').fetchall()
    return render_template('staff.html', users=users)


@app.route('/staff/<int:user_id>/rank', methods=['GET','POST'])
@staff_required
def manage_rank(user_id):
    if g.user['rank_level'] < 9:
        abort(403)
    db = get_db(); target = db.execute('SELECT * FROM users WHERE id=?', (user_id,)).fetchone()
    if not target: abort(404)
    if target['id'] == g.user['id']:
        abort(403)
    if target['rank_level'] >= g.user['rank_level']:
        abort(403)
    if request.method == 'POST':
        try: new_level = int(request.form.get('rank_level','0'))
        except ValueError: abort(400)
        note = request.form.get('note','').strip()[:300]
        if new_level < 0 or new_level >= g.user['rank_level'] or new_level > len(RANKS):
            flash('Нельзя выдать равный или более высокий ранг.', 'danger')
        else:
            new_name = RANKS[new_level-1][0] if new_level else 'Пользователь'
            db.execute('INSERT INTO rank_logs(actor_id,target_id,old_rank,new_rank,note,created_at) VALUES(?,?,?,?,?,?)',
                (g.user['id'],target['id'],target['rank_name'],new_name,note,datetime.utcnow().isoformat(timespec='seconds')+'Z'))
            db.execute('UPDATE users SET rank_name=?,rank_level=? WHERE id=?', (new_name,new_level,target['id']))
            db.commit(); flash(f'Должность пользователя {target["username"]} обновлена.', 'success')
            return redirect(url_for('profile', username=target['username']))
    history = db.execute('''SELECT l.*,a.username AS actor_name FROM rank_logs l LEFT JOIN users a ON a.id=l.actor_id
      WHERE l.target_id=? ORDER BY l.id DESC LIMIT 20''', (user_id,)).fetchall()
    eligible = [(i+1, name, color) for i,(name,color

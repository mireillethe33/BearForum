import os
import sqlite3
import secrets
from pathlib import Path
from datetime import datetime, timezone
from functools import wraps

from flask import (
    Flask, abort, flash, g, redirect, render_template,
    request, session, url_for
)
from werkzeug.security import check_password_hash, generate_password_hash


# ============================================================
# CONFIG
# ============================================================

BASE_DIR = Path(__file__).resolve().parent
DB_PATH = Path(os.environ.get(
    "DATABASE_PATH",
    str(BASE_DIR / "instance" / "forum.db")
))

app = Flask(__name__)
app.config["SECRET_KEY"] = os.environ.get(
    "SECRET_KEY", "change-this-secret-before-deploying"
)
app.config["MAX_CONTENT_LENGTH"] = 2 * 1024 * 1024

RANKS = [
    ("Модератор", "#e8c547"),
    ("Ст. Модератор", "#e8c547"),
    ("Администратор", "#6557ff"),
    ("Ст. Администратор", "#6557ff"),
    ("Заместитель главного следящего", "#2377ff"),
    ("Главный следящий", "#40bc36"),
    ("Зам Куратора Организации", "#17d6ed"),
    ("Зам Куратора Администрации", "#17d6ed"),
    ("Куратор Организации", "#35b82f"),
    ("Куратор администрации", "#35b82f"),
    ("Заместитель главного администратора", "#32bd42"),
    ("Главный администратор", "#32bd42"),
    ("Специальный администратор", "#ef2727"),
    ("Заместитель руководителя", "#ef5a5a"),
    ("Руководитель проекта", "#ef2727"),
    ("Заместитель основателя", "#f0cf22"),
    ("Основатель", "#f0cf22"),
]

PREFIXES = ["На рассмотрении", "Одобрено", "Отказано", "Закрыто"]

# Each forum item: (name, description, children)
FORUM_TREE = [
    ("Администрация сервера Москва [01]", "Основной раздел администрации сервера.", [
        ("Информация", "Общая информация и иерархия.", [
            ("Иерархия всех должностей", "Должности администрации.", []),
            ("Список администрации", "Действующий состав.", [
                ("Старшая администрация", "Старшая администрация.", []),
                ("Младшая администрация", "Младшая администрация.", []),
                ("Технические специалисты", "Техническая команда.", []),
                ("Медиа стримеры администрация", "Медиа и стримеры.", []),
            ]),
        ]),
        ("Новости и Информация", "Новости проекта.", [
            ("Предложения по улучшению проекта", "Предложения игроков.", []),
            ("Приемная Руководства", "Обращения к руководству.", [
                ("Возврат Имущества", "Заявления на возврат имущества.", []),
                ("Обжалование наказания", "Обжалование наказаний.", []),
                ("Жалобы на главную администрацию проекта", "Жалобы.", []),
                ("Обращение к Руководству проекта", "Обращения.", []),
                ("Жалобы на ГА/ЗГА", "Жалобы на ГА и ЗГА.", []),
            ]),
        ]),
        ("Технический раздел", "Техническая помощь.", [
            ("Информационный раздел", "Полезная информация.", []),
            ("Проблемы с донатом", "Вопросы доната.", []),
            ("Игровой мод - проблемы/ошибки кэша", "Ошибки игрового мода.", []),
            ("Ошибки форума/сайта", "Ошибки сайта.", []),
            ("Жалобы на технических специалистов", "Жалобы.", []),
            ("Восстановление доступа к игровому аккаунту", "Восстановление доступа.", []),
        ]),
        ("Официальный Telegram-канал", "Официальный канал.", []),
        ("Правила проекта", "Правила проекта.", [
            ("Общие правила проекта", "Общие правила.", []),
            ("Правила и обязанности администрации", "Правила администрации.", []),
            ("Правила для государственных организаций", "Правила госорганизаций.", []),
            ("Правила для криминальных организаций", "Правила криминальных организаций.", []),
        ]),
        ("Заявления на пост Агента поддержки", "Заявления кандидатов.", []),
        ("Заявление на пост Лидера организации", "Заявления кандидатов.", []),
        ("Заявления на пост Администратора", "Заявления кандидатов.", []),
        ("Заявления на восстановление администрации", "Заявления на восстановление.", []),
        ("Игровые Сервера", "Игровые серверы.", [
            ("Сервер MOSCOW [01]", "Сервер Москва.", [
                ("Раздел жалоб", "Жалобы игроков.", [
                    ("Регламент подачи жалоб на администрацию сервера", "Регламент жалоб.", []),
                    ("Жалобы на администрацию", "Жалобы на администрацию.", []),
                    ("Жалобы на лидеров", "Жалобы на лидеров.", []),
                    ("Жалобы на nonRP разводы", "Жалобы на nonRP-разводы.", []),
                    ("Жалобы на игроков, не состоящих в организациях", "Жалобы на игроков.", []),
                    ("Жалобы на игроков, состоящих в организациях", "Жалобы на участников организаций.", []),
                ]),
                ("Государственные организации", "Государственные организации.", [
                    ("Правительство", "Государственная организация.", []),
                    ("ФСБ", "Государственная организация.", []),
                    ("ГИБДД", "Государственная организация.", []),
                    ("УМВД", "Государственная организация.", []),
                    ("Больница", "Государственная организация.", []),
                    ("Армия", "Государственная организация.", []),
                    ("СМИ", "Государственная организация.", []),
                ]),
                ("Криминальные Организации", "Криминальные организации.", [
                    ("Батыревская ОПГ", "Криминальная организация.", []),
                    ("Арзамасская ОПГ", "Криминальная организация.", []),
                    ("Лыткаринская ОПГ", "Криминальная организация.", []),
                ]),
                ("Лидерский раздел", "Раздел лидеров.", [
                    ("Общий раздел организаций", "Общий раздел.", []),
                    ("Раздел государственных организаций", "Государственные организации.", []),
                    ("Раздел криминальных организаций", "Криминальные организации.", []),
                    ("Отчетность лидеров фракций", "Отчёты лидеров.", []),
                ]),
                ("Информационный раздел сервера", "Информация сервера.", []),
            ]),
            ("Сервер ????? [02] В разработке будет скоро...", "Будущий сервер.", []),
        ]),
        ("Развлечения", "Общение.", [
            ("Курилка", "Свободное общение.", []),
        ]),
    ]),
]


# ============================================================
# DATABASE
# ============================================================

def utc_now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def get_db():
    if "db" not in g:
        DB_PATH.parent.mkdir(parents=True, exist_ok=True)
        g.db = sqlite3.connect(str(DB_PATH))
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys = ON")
    return g.db


@app.teardown_appcontext
def close_db(error=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_db():
    db = get_db()
    db.executescript("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL,
            rank_name TEXT NOT NULL DEFAULT 'Пользователь',
            rank_level INTEGER NOT NULL DEFAULT 0,
            created_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS forums (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            parent_id INTEGER REFERENCES forums(id) ON DELETE CASCADE,
            name TEXT NOT NULL,
            description TEXT NOT NULL DEFAULT '',
            position INTEGER NOT NULL DEFAULT 0
        );

        CREATE TABLE IF NOT EXISTS topics (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            forum_id INTEGER NOT NULL REFERENCES forums(id) ON DELETE CASCADE,
            user_id INTEGER REFERENCES users(id) ON DELETE SET NULL,
            title TEXT NOT NULL,
            body TEXT NOT NULL,
            prefix TEXT NOT NULL DEFAULT 'На рассмотрении',
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS posts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            topic_id INTEGER NOT NULL REFERENCES topics(id) ON DELETE CASCADE,
            user_id INTEGER REFERENCES users(id) ON DELETE SET NULL,
            body TEXT NOT NULL,
            created_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS rank_logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            actor_id INTEGER REFERENCES users(id) ON DELETE SET NULL,
            target_id INTEGER REFERENCES users(id) ON DELETE SET NULL,
            old_rank TEXT NOT NULL,
            new_rank TEXT NOT NULL,
            note TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL
        );
    """)

    if db.execute("SELECT COUNT(*) FROM forums").fetchone()[0] == 0:
        def insert_tree(items, parent_id=None):
            for position, (name, description, children) in enumerate(items):
                cur = db.execute(
                    """INSERT INTO forums(parent_id, name, description, position)
                       VALUES (?, ?, ?, ?)""",
                    (parent_id, name, description, position)
                )
                insert_tree(children, cur.lastrowid)
        insert_tree(FORUM_TREE)

    info = db.execute(
        "SELECT id FROM forums WHERE name='Информация' LIMIT 1"
    ).fetchone()
    if info:
        existing = db.execute(
            "SELECT id FROM topics WHERE title='Иерархия всех должностей' LIMIT 1"
        ).fetchone()
        if not existing:
            body = "Иерархия должностей BEAR RUSSIA:\n\n"
            body += "\n".join(
                f"{number}. {name}"
                for number, (name, color) in enumerate(RANKS, 1)
            )
            now = utc_now()
            db.execute(
                """INSERT INTO topics
                   (forum_id, user_id, title, body, prefix, created_at, updated_at)
                   VALUES (?, NULL, ?, ?, ?, ?, ?)""",
                (info["id"], "Иерархия всех должностей", body, "Одобрено", now, now)
            )
    db.commit()


# ============================================================
# REQUEST / SECURITY
# ============================================================

@app.before_request
def prepare_request():
    init_db()

    if "_csrf" not in session:
        session["_csrf"] = secrets.token_hex(32)

    g.user = None
    user_id = session.get("user_id")
    if user_id:
        g.user = get_db().execute(
            "SELECT * FROM users WHERE id=?", (user_id,)
        ).fetchone()
        if g.user is None:
            session.pop("user_id", None)

    if request.method == "POST":
        submitted = request.form.get("csrf_token", "")
        if not secrets.compare_digest(submitted, session.get("_csrf", "")):
            abort(400, description="Недействительный CSRF-токен.")


def get_children(parent_id):
    return get_db().execute("""
        SELECT f.*,
          (SELECT COUNT(*) FROM topics t WHERE t.forum_id=f.id) AS topic_count
        FROM forums f
        WHERE f.parent_id IS ?
        ORDER BY f.position, f.id
    """, (parent_id,)).fetchall()


def rank_color(level):
    if isinstance(level, int) and 1 <= level <= len(RANKS):
        return RANKS[level - 1][1]
    return "#f07820"


@app.context_processor
def inject_globals():
    return {
        "current_user": g.get("user"),
        "csrf_token": session.get("_csrf"),
        "rank_color": rank_color,
        "get_children": get_children,
        "ranks": RANKS,
        "prefixes": PREFIXES,
    }


def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if not g.user:
            flash("Сначала войдите в аккаунт.")
            return redirect(url_for("login"))
        return view(*args, **kwargs)
    return wrapped


def staff_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if not g.user or g.user["rank_level"] < 1:
            abort(403)
        return view(*args, **kwargs)
    return wrapped


# ============================================================
# MAIN / FORUMS
# ============================================================

@app.route("/")
def index():
    forums = get_children(None)
    latest_topics = get_db().execute("""
        SELECT t.id, t.title, t.prefix, t.updated_at, f.name AS forum_name,
               u.username
        FROM topics t
        JOIN forums f ON f.id=t.forum_id
        LEFT JOIN users u ON u.id=t.user_id
        ORDER BY t.updated_at DESC
        LIMIT 10
    """).fetchall()
    return render_template("index.html", forums=forums, latest_topics=latest_topics)


@app.route("/forum/<int:forum_id>")
def forum(forum_id):
    db = get_db()
    current = db.execute(
        "SELECT * FROM forums WHERE id=?", (forum_id,)
    ).fetchone()
    if current is None:
        abort(404)

    children = get_children(forum_id)
    topics = db.execute("""
        SELECT t.*, u.username, u.rank_name, u.rank_level,
               (SELECT COUNT(*) FROM posts p WHERE p.topic_id=t.id) AS replies
        FROM topics t
        LEFT JOIN users u ON u.id=t.user_id
        WHERE t.forum_id=?
        ORDER BY t.updated_at DESC
    """, (forum_id,)).fetchall()

    return render_template(
        "forum.html", current=current, children=children, topics=topics
    )


@app.route("/forum/<int:forum_id>/new", methods=["GET", "POST"])
@login_required
def new_topic(forum_id):
    db = get_db()
    current = db.execute(
        "SELECT * FROM forums WHERE id=?", (forum_id,)
    ).fetchone()
    if current is None:
        abort(404)

    if request.method == "POST":
        title = request.form.get("title", "").strip()
        body = request.form.get("body", "").strip()
        if not title or not body:
            flash("Заполните заголовок и текст темы.")
        elif len(title) > 150:
            flash("Заголовок слишком длинный.")
        else:
            now = utc_now()
            cur = db.execute("""
                INSERT INTO topics
                (forum_id, user_id, title, body, prefix, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            """, (forum_id, g.user["id"], title, body,
                  "На рассмотрении", now, now))
            db.commit()
            return redirect(url_for("topic", topic_id=cur.lastrowid))

    return render_template("new_topic.html", current=current)


@app.route("/topic/<int:topic_id>", methods=["GET", "POST"])
def topic(topic_id):
    db = get_db()
    current = db.execute("""
        SELECT t.*, u.username, u.rank_name, u.rank_level,
               f.name AS forum_name, f.id AS forum_id
        FROM topics t
        LEFT JOIN users u ON u.id=t.user_id
        JOIN forums f ON f.id=t.forum_id
        WHERE t.id=?
    """, (topic_id,)).fetchone()
    if current is None:
        abort(404)

    if request.method == "POST":
        if not g.user:
            flash("Войдите, чтобы ответить.")
            return redirect(url_for("login"))
        body = request.form.get("body", "").strip()
        if not body:
            flash("Введите текст ответа.")
        elif len(body) > 10000:
            flash("Сообщение слишком длинное.")
        else:
            now = utc_now()
            db.execute(
                "INSERT INTO posts(topic_id, user_id, body, created_at) VALUES (?, ?, ?, ?)",
                (topic_id, g.user["id"], body, now)
            )
            db.execute(
                "UPDATE topics SET updated_at=? WHERE id=?", (now, topic_id)
            )
            db.commit()
        return redirect(url_for("topic", topic_id=topic_id))

    posts = db.execute("""
        SELECT p.*, u.username, u.rank_name, u.rank_level
        FROM posts p
        LEFT JOIN users u ON u.id=p.user_id
        WHERE p.topic_id=?
        ORDER BY p.id
    """, (topic_id,)).fetchall()

    return render_template("topic.html", topic=current, posts=posts)


@app.route("/topic/<int:topic_id>/prefix", methods=["POST"])
@staff_required
def change_prefix(topic_id):
    prefix = request.form.get("prefix", "")
    if prefix not in PREFIXES:
        abort(400)
    db = get_db()
    exists = db.execute(
        "SELECT id FROM topics WHERE id=?", (topic_id,)
    ).fetchone()
    if not exists:
        abort(404)
    db.execute(
        "UPDATE topics SET prefix=?, updated_at=? WHERE id=?",
        (prefix, utc_now(), topic_id)
    )
    db.commit()
    flash("Префикс темы обновлён.")
    return redirect(url_for("topic", topic_id=topic_id))


# ============================================================
# ACCOUNTS
# ============================================================

@app.route("/register", methods=["GET", "POST"])
def register():
    if g.user:
        return redirect(url_for("index"))

    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        if len(username) < 3 or len(username) > 24:
            flash("Ник должен содержать от 3 до 24 символов.")
        elif not username.replace("_", "").isalnum():
            flash("В нике разрешены только буквы, цифры и нижнее подчёркивание.")
        elif len(password) < 8:
            flash("Пароль должен содержать минимум 8 символов.")
        else:
            db = get_db()
            try:
                cur = db.execute("""
                    INSERT INTO users(username, password_hash, created_at)
                    VALUES (?, ?, ?)
                """, (username, generate_password_hash(password), utc_now()))
                db.commit()
                session.clear()
                session["user_id"] = cur.lastrowid
                session["_csrf"] = secrets.token_hex(32)
                flash("Аккаунт успешно создан.")
                return redirect(url_for("index"))
            except sqlite3.IntegrityError:
                flash("Такой ник уже занят.")

    return render_template("register.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    if g.user:
        return redirect(url_for("index"))

    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        user = get_db().execute(
            "SELECT * FROM users WHERE username=?", (username,)
        ).fetchone()

        if user is None or not check_password_hash(user["password_hash"], password):
            flash("Неверный ник или пароль.")
        else:
            session.clear()
            session["user_id"] = user["id"]
            session["_csrf"] = secrets.token_hex(32)
            return redirect(url_for("index"))

    return render_template("login.html")


@app.route("/logout", methods=["POST"])
@login_required
def logout():
    session.clear()
    return redirect(url_for("index"))


@app.route("/members/<username>")
def member(username):
    user = get_db().execute(
        "SELECT id, username, rank_name, rank_level, created_at FROM users WHERE username=?",
        (username,)
    ).fetchone()
    if user is None:
        abort(404)

    topic_count = get_db().execute(
        "SELECT COUNT(*) FROM topics WHERE user_id=?", (user["id"],)
    ).fetchone()[0]
    post_count = get_db().execute(
        "SELECT COUNT(*) FROM posts WHERE user_id=?", (user["id"],)
    ).fetchone()[0]

    return render_template(
        "member.html", member=user,
        topic_count=topic_count, post_count=post_count
    )


# ============================================================
# STAFF / RANK MANAGEMENT
# ============================================================

@app.route("/staff")
@staff_required
def staff():
    users = get_db().execute("""
        SELECT id, username, rank_name, rank_level, created_at
        FROM users
        ORDER BY rank_level DESC, username COLLATE NOCASE
    """).fetchall()
    return render_template("staff.html", users=users)


@app.route("/staff/<int:user_id>/rank", methods=["GET", "POST"])
@login_required
def manage_rank(user_id):
    db = get_db()
    target = db.execute(
        "SELECT * FROM users WHERE id=?", (user_id,)
    ).fetchone()
    if target is None:
        abort(404)

    # Управлять должностями могут пользователи с уровнем 9 и выше.
    if g.user["rank_level"] < 9:
        abort(403)
    if target["id"] == g.user["id"]:
        abort(403)
    if target["rank_level"] >= g.user["rank_level"]:
        abort(403)

    if request.method == "POST":
        try:
            new_level = int(request.form.get("rank_level", "-1"))
        except ValueError:
            abort(400)

        note = request.form.get("note", "").strip()[:500]
        if new_level < 0 or new_level > len(RANKS):
            abort(400)
        if new_level >= g.user["rank_level"]:
            abort(403)

        old_rank = target["rank_name"]
        new_rank = RANKS[new_level - 1][0] if new_level > 0 else "Пользователь"

        db.execute(
            "UPDATE users SET rank_level=?, rank_name=? WHERE id=?",
            (new_level, new_rank, user_id)
        )
        db.execute("""
            INSERT INTO rank_logs
            (actor_id, target_id, old_rank, new_rank, note, created_at)
            VALUES (?, ?, ?, ?, ?, ?)
        """, (g.user["id"], user_id, old_rank, new_rank, note, utc_now()))
        db.commit()
        flash("Должность пользователя обновлена.")
        return redirect(url_for("manage_rank", user_id=user_id))

    history = db.execute("""
        SELECT l.*, a.username AS actor_name
        FROM rank_logs l
        LEFT JOIN users a ON a.id=l.actor_id
        WHERE l.target_id=?
        ORDER BY l.id DESC
        LIMIT 20
    """, (user_id,)).fetchall()

    eligible = [
        (level, name, color)
        for level, (name, color) in enumerate(RANKS, start=1)
        if level < g.user["rank_level"]
    ]
    eligible.insert(0, (0, "Пользователь", "#999999"))

    return render_template(
        "manage_rank.html",
        target=target,
        history=history,
        eligible=eligible
    )


# ============================================================
# ERROR PAGES / START
# ============================================================

@app.errorhandler(400)
def bad_request(error):
    return render_template(
        "error.html", code=400, message="Некорректный запрос."
    ), 400


@app.errorhandler(403)
def forbidden(error):
    return render_template(
        "error.html", code=403, message="У вас недостаточно прав."
    ), 403


@app.errorhandler(404)
def not_found(error):
    return render_template(
        "error.html", code=404, message="Страница не найдена."
    ), 404


@app.errorhandler(413)
def too_large(error):
    return render_template(
        "error.html", code=413, message="Файл или сообщение слишком большие."
    ), 413


if __name__ == "__main__":
    app.run(
        host="0.0.0.0",
        port=int(os.environ.get("PORT", "5000")),
        debug=False
    )

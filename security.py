"""Этап 1: права разделов, защита входа, журнал, IP-исключения."""
import hashlib
import ipaddress
from datetime import datetime, timedelta
from urllib.parse import urlsplit

from flask import abort, flash, g, redirect, render_template, request, url_for

ADMIN_LEVEL = 13  # «Специальный администратор» и выше
LEVELS = [(0, 'Все'), (1, 'Модераторы и выше'), (3, 'Администраторы и выше'),
          (9, 'Кураторы и выше'), (13, 'Спец. администратор и выше')]


def stamp(delta=timedelta()):
    return (datetime.utcnow() + delta).isoformat(timespec='seconds') + 'Z'


def migrate(db):
    cols = [r[1] for r in db.execute('PRAGMA table_info(forums)')]
    for col in ('min_view', 'min_post'):
        if col not in cols:
            db.execute(f'ALTER TABLE forums ADD COLUMN {col} INTEGER NOT NULL DEFAULT 0')
    db.executescript('''
    CREATE TABLE IF NOT EXISTS security_log (id INTEGER PRIMARY KEY, kind TEXT NOT NULL,
      username TEXT, ip TEXT, details TEXT NOT NULL DEFAULT '', created_at TEXT NOT NULL);
    CREATE INDEX IF NOT EXISTS log_fail ON security_log(kind, ip, created_at);
    CREATE TABLE IF NOT EXISTS ip_exceptions (ip TEXT PRIMARY KEY, note TEXT, created_at TEXT);
    ''')


def log(db, kind, ip, username=None, details=''):
    db.execute('INSERT INTO security_log(kind,username,ip,details,created_at) VALUES(?,?,?,?,?)',
               (kind, (username or '')[:24], ip, details[:200], stamp()))
    db.commit()


def too_many_logins(db, ip, username):
    """5 ошибок на пару ник+IP или 20 с одного IP за 15 минут."""
    since = stamp(-timedelta(minutes=15))
    sql = "SELECT COUNT(*) FROM security_log WHERE kind='login_fail' AND ip=? AND created_at>?"
    return (db.execute(sql, (ip, since)).fetchone()[0] >= 20 or
            db.execute(sql + ' AND username=?', (ip, since, username[:24])).fetchone()[0] >= 5)



def too_many_registrations(db, ip):
    """Не более пяти попыток регистрации с одного IP за 15 минут."""
    since = stamp(-timedelta(minutes=15))
    row = db.execute("SELECT COUNT(*) FROM security_log WHERE kind='register_attempt' AND ip=? AND created_at>?",
                     (ip, since)).fetchone()
    return row[0] >= 5

def safe_next(target):
    """Разрешаем только пути внутри своего сайта."""
    if not target or not target.startswith('/') or target.startswith('//') or '\\' in target:
        return None
    if any(ord(c) < 32 for c in target):
        return None
    parts = urlsplit(target)
    return None if parts.scheme or parts.netloc else target


def access(db, forum_id):
    """Права наследуются: действует самое строгое по цепочке разделов."""
    row = db.execute('''WITH RECURSIVE up(parent_id,v,p) AS (
        SELECT parent_id,min_view,min_post FROM forums WHERE id=?
        UNION ALL SELECT f.parent_id,f.min_view,f.min_post FROM forums f JOIN up ON f.id=up.parent_id)
        SELECT MAX(v), MAX(p) FROM up''', (forum_id,)).fetchone()
    return row[0] or 0, row[1] or 0


def level():
    return g.user['rank_level'] if g.user else 0


def can_view(db, forum_id):
    return level() >= access(db, forum_id)[0]


def can_post(db, forum_id):
    view, post = access(db, forum_id)
    return bool(g.user) and level() >= max(view, post)


def register_routes(app, get_db, hash_ip):
    def require_admin():
        if level() < ADMIN_LEVEL:
            log(get_db(), 'denied', hash_ip(), g.user and g.user['username'], request.path)
            abort(403)

    @app.route('/admin/security', methods=['GET', 'POST'])
    def admin_security():
        require_admin()
        db = get_db()
        if request.method == 'POST':
            ip = request.form.get('ip', '').strip()
            if request.form.get('remove'):
                db.execute('DELETE FROM ip_exceptions WHERE ip=?', (request.form['remove'],))
                log(db, 'ip_exception_removed', hash_ip(), g.user['username'])
            elif ip:
                try:
                    ip = str(ipaddress.ip_address(ip))
                except ValueError:
                    flash('Укажите корректный IPv4 или IPv6 адрес.', 'warning')
                    return redirect(url_for('admin_security'))
                db.execute('INSERT OR REPLACE INTO ip_exceptions VALUES(?,?,?)',
                           (hash_ip(ip), request.form.get('note', '')[:100], stamp()))
                log(db, 'ip_exception_added', hash_ip(), g.user['username'], 'Добавлено IP-исключение')
            return redirect(url_for('admin_security'))
        return render_template('security.html',
                               logs=db.execute('SELECT * FROM security_log ORDER BY id DESC LIMIT 100').fetchall(),
                               exceptions=db.execute('SELECT * FROM ip_exceptions').fetchall())

    @app.route('/forum/<int:forum_id>/access', methods=['GET', 'POST'])
    def forum_access(forum_id):
        require_admin()
        db = get_db()
        forum = db.execute('SELECT * FROM forums WHERE id=?', (forum_id,)).fetchone()
        if not forum:
            abort(404)
        if request.method == 'POST':
            view = request.form.get('min_view', type=int)
            post = request.form.get('min_post', type=int)
            allowed = [n for n, _ in LEVELS if n <= level()]
            if view not in allowed or post not in allowed or forum['min_view'] > level():
                abort(403)
            db.execute('UPDATE forums SET min_view=?,min_post=? WHERE id=?', (view, post, forum_id))
            log(db, 'access_changed', hash_ip(), g.user['username'], f'раздел {forum_id}: {view}/{post}')
            flash('Права раздела сохранены.', 'success')
            return redirect(url_for('category', forum_id=forum_id))
        return render_template('access.html', forum=forum, levels=[x for x in LEVELS if x[0] <= level()])

    @app.errorhandler(403)
    @app.errorhandler(404)
    def http_error(error):
        return render_template('error.html', code=error.code), error.code

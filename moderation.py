"""Этап 2: модерация тем и сообщений, мягкое удаление, история."""
import sqlite3

from flask import abort, flash, g, redirect, render_template, request, url_for

import security as sec


def migrate(db, path):
    if not db.execute("SELECT 1 FROM sqlite_master WHERE name='mod_log'").fetchone():
        copy = sqlite3.connect(f'{path}.before-stage2.bak')  # копия до изменения схемы
        db.backup(copy)
        copy.close()
    for table, names in (('topics', ('pinned', 'closed', 'deleted', 'edited_by', 'edited_at')),
                         ('posts', ('deleted', 'edited_by', 'edited_at'))):
        have = [r[1] for r in db.execute(f'PRAGMA table_info({table})')]
        for n in names:
            if n not in have:
                kind = 'TEXT' if n.startswith('edited') else 'INTEGER NOT NULL DEFAULT 0'
                db.execute(f'ALTER TABLE {table} ADD COLUMN {n} {kind}')
    db.executescript('''
    CREATE TABLE IF NOT EXISTS mod_log (id INTEGER PRIMARY KEY, actor_id INTEGER, action TEXT NOT NULL,
      topic_id INTEGER NOT NULL, post_id INTEGER, reason TEXT NOT NULL, old_title TEXT, old_body TEXT,
      created_at TEXT NOT NULL, old_prefix TEXT, new_prefix TEXT,
      old_forum_id INTEGER, new_forum_id INTEGER, new_title TEXT, new_body TEXT);
    CREATE INDEX IF NOT EXISTS mod_log_topic ON mod_log(topic_id);
    CREATE INDEX IF NOT EXISTS topics_forum ON topics(forum_id, deleted, pinned, updated_at);
    CREATE INDEX IF NOT EXISTS posts_topic ON posts(topic_id, deleted);
    ''')
    log_cols = {r[1] for r in db.execute('PRAGMA table_info(mod_log)')}
    for name, kind in (('old_prefix','TEXT'),('new_prefix','TEXT'),
                       ('old_forum_id','INTEGER'),('new_forum_id','INTEGER'),
                       ('new_title','TEXT'),('new_body','TEXT')):
        if name not in log_cols:
            db.execute(f'ALTER TABLE mod_log ADD COLUMN {name} {kind}')
    db.commit()


def is_mod():
    return sec.level() >= 1


def reason():
    text = request.form.get('reason', '').strip()[:300]
    if not text:
        abort(400)
    return text


def record(db, action, topic_id, why, post_id=None, title=None, body=None, *,
           new_title=None, new_body=None, old_prefix=None, new_prefix=None,
           old_forum_id=None, new_forum_id=None):
    db.execute('''INSERT INTO mod_log(actor_id,action,topic_id,post_id,reason,old_title,old_body,
               created_at,new_title,new_body,old_prefix,new_prefix,old_forum_id,new_forum_id)
               VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)''',
               (g.user['id'], action, topic_id, post_id, why, title, body, sec.stamp(),
                new_title, new_body, old_prefix, new_prefix, old_forum_id, new_forum_id))


def register_routes(app, get_db):
    def load(topic_id):
        db = get_db()
        t = db.execute('SELECT * FROM topics WHERE id=?', (topic_id,)).fetchone()
        if not t:
            abort(404)
        if not is_mod() or not sec.can_view(db, t['forum_id']):
            abort(403)
        return db, t

    def outranks(db, author_id):
        row = db.execute('SELECT rank_level FROM users WHERE id=?', (author_id,)).fetchone()
        if row and author_id != g.user['id'] and row[0] > sec.level():
            abort(403)  # нельзя менять публикации старшего по должности

    @app.post('/topic/<int:topic_id>/mod')
    def mod_topic(topic_id):
        db, t = load(topic_id)
        outranks(db, t['user_id'])
        action, why = request.form.get('action'), reason()
        flags = {'pin': ('pinned', 1), 'unpin': ('pinned', 0), 'close': ('closed', 1),
                 'open': ('closed', 0), 'delete': ('deleted', 1), 'restore': ('deleted', 0)}
        if action in flags:
            column, value = flags[action]
            db.execute(f'UPDATE topics SET {column}=? WHERE id=?', (value, topic_id))
        elif action == 'move':
            dest = request.form.get('forum_id', type=int)
            if not db.execute('SELECT 1 FROM forums WHERE id=?', (dest,)).fetchone() or not sec.can_post(db, dest):
                abort(403)
            db.execute('UPDATE topics SET forum_id=? WHERE id=?', (dest, topic_id))
            record(db, action, topic_id, why, old_forum_id=t['forum_id'], new_forum_id=dest)
            db.commit()
            flash('Тема перемещена.', 'success')
            return redirect(url_for('topic', topic_id=topic_id))
        else:
            abort(400)
        record(db, action, topic_id, why)
        db.commit()
        flash('Действие выполнено.', 'success')
        return redirect(url_for('topic', topic_id=topic_id))

    @app.route('/topic/<int:topic_id>/edit', methods=['GET', 'POST'])
    @app.route('/topic/<int:topic_id>/post/<int:post_id>/edit', methods=['GET', 'POST'])
    def edit_content(topic_id, post_id=None):
        db, t = load(topic_id)
        item = t
        if post_id:
            item = db.execute('SELECT * FROM posts WHERE id=? AND topic_id=?', (post_id, topic_id)).fetchone()
            if not item:
                abort(404)
        outranks(db, item['user_id'])
        if request.method == 'POST':
            body = request.form.get('body', '').strip()
            title = None if post_id else request.form.get('title', '').strip()
            why = reason()
            if not body or len(body) > 12000 or (not post_id and not 0 < len(title) <= 140):
                flash('Проверьте длину заголовка и текста.', 'warning')
            else:
                record(db, 'edit', topic_id, why, post_id,
                       None if post_id else item['title'], item['body'],
                       new_title=None if post_id else title, new_body=body)
                if post_id:
                    db.execute('UPDATE posts SET body=?,edited_by=?,edited_at=? WHERE id=?',
                               (body, g.user['username'], sec.stamp(), post_id))
                else:
                    db.execute('UPDATE topics SET title=?,body=?,edited_by=?,edited_at=? WHERE id=?',
                               (title, body, g.user['username'], sec.stamp(), topic_id))
                db.commit()
                return redirect(url_for('topic', topic_id=topic_id))
        return render_template('edit.html', item=item, is_post=bool(post_id))

    @app.post('/topic/<int:topic_id>/post/<int:post_id>/mod')
    def mod_post(topic_id, post_id):
        db, _ = load(topic_id)
        post = db.execute('SELECT * FROM posts WHERE id=? AND topic_id=?', (post_id, topic_id)).fetchone()
        action = request.form.get('action')
        if not post:
            abort(404)
        if action not in ('delete', 'restore'):
            abort(400)
        outranks(db, post['user_id'])
        record(db, action, topic_id, reason(), post_id)
        db.execute('UPDATE posts SET deleted=? WHERE id=?', (int(action == 'delete'), post_id))
        db.commit()
        return redirect(url_for('topic', topic_id=topic_id) + '#replies')

    @app.route('/topic/<int:topic_id>/history')
    def history(topic_id):
        db, _ = load(topic_id)
        rows = db.execute('SELECT l.*,u.username FROM mod_log l LEFT JOIN users u ON u.id=l.actor_id '
                          'WHERE topic_id=? ORDER BY l.id DESC', (topic_id,)).fetchall()
        return render_template('history.html', rows=rows, topic_id=topic_id)

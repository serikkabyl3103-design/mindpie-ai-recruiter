# -*- coding: utf-8 -*-
"""
MindPie AI Recruiter — веб-панель для Render.
Python 3.10+. Зависимость: Flask.
Переменные окружения:
  SECRET_KEY      — длинный случайный ключ Flask
  ADMIN_PASSWORD  — пароль администратора (обязателен для входа)
  DATABASE_PATH   — путь к SQLite; на Render укажите путь на Persistent Disk,
                    например /var/data/ai_recruiter.db
Запуск: gunicorn app:app
"""
import os
import re
import sqlite3
from datetime import datetime
from functools import wraps
from pathlib import Path

from flask import Flask, request, redirect, url_for, session, flash, render_template_string, abort

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "change-this-secret-before-deploy")
DB_PATH = Path(os.environ.get("DATABASE_PATH", str(Path(__file__).resolve().parent / "ai_recruiter.db")))
DB_PATH.parent.mkdir(parents=True, exist_ok=True)

STATUSES = [
    "Новая заявка", "Связались", "Регистрация начата",
    "Регистрация завершена", "Приглашён", "Активирован",
    "Отказался", "Не отвечает"
]
DEFAULT_CITIES = [
    ("Астана", 45000), ("Алматы", 50000), ("Шымкент", 45000),
    ("Атырау", 30000), ("Кокшетау", 20000), ("Семей", 25000),
    ("Тараз", 25000), ("Усть-Каменогорск", 25000), ("Актау", 25000),
    ("Актобе", 25000), ("Павлодар", 20000), ("Караганда", 15000),
    ("Костанай", 12000), ("Уральск", 25000)
]

def now():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")

def db():
    con = sqlite3.connect(DB_PATH, timeout=20)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys=ON")
    return con

def init_db():
    with db() as con:
        con.executescript("""
        CREATE TABLE IF NOT EXISTS cities (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL UNIQUE,
            reward_kzt INTEGER NOT NULL DEFAULT 0,
            active INTEGER NOT NULL DEFAULT 1
        );
        CREATE TABLE IF NOT EXISTS recruiters (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            full_name TEXT NOT NULL,
            phone TEXT DEFAULT '',
            telegram TEXT DEFAULT '',
            created_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS candidates (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            full_name TEXT NOT NULL,
            phone TEXT NOT NULL,
            city_id INTEGER,
            recruiter_id INTEGER,
            source TEXT DEFAULT '',
            status TEXT NOT NULL DEFAULT 'Новая заявка',
            note TEXT DEFAULT '',
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL,
            FOREIGN KEY(city_id) REFERENCES cities(id),
            FOREIGN KEY(recruiter_id) REFERENCES recruiters(id)
        );
        CREATE TABLE IF NOT EXISTS couriers (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            full_name TEXT NOT NULL,
            phone TEXT NOT NULL,
            city_id INTEGER,
            status TEXT NOT NULL DEFAULT 'Новый',
            joined_at TEXT NOT NULL,
            note TEXT DEFAULT '',
            FOREIGN KEY(city_id) REFERENCES cities(id)
        );
        CREATE TABLE IF NOT EXISTS knowledge (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            category TEXT NOT NULL,
            question TEXT NOT NULL,
            answer TEXT NOT NULL,
            language TEXT NOT NULL DEFAULT 'ru',
            active INTEGER NOT NULL DEFAULT 1,
            updated_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS support_tickets (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            person_type TEXT NOT NULL,
            person_id INTEGER,
            name TEXT NOT NULL,
            phone TEXT DEFAULT '',
            topic TEXT NOT NULL,
            message TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'Открыто',
            created_at TEXT NOT NULL,
            admin_reply TEXT DEFAULT ''
        );
        CREATE TABLE IF NOT EXISTS rewards (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            recruiter_id INTEGER NOT NULL,
            candidate_id INTEGER,
            amount_kzt INTEGER NOT NULL,
            status TEXT NOT NULL DEFAULT 'Предварительно',
            created_at TEXT NOT NULL,
            paid_at TEXT DEFAULT '',
            note TEXT DEFAULT '',
            FOREIGN KEY(recruiter_id) REFERENCES recruiters(id),
            FOREIGN KEY(candidate_id) REFERENCES candidates(id)
        );
        CREATE TABLE IF NOT EXISTS activity_log (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            actor TEXT NOT NULL,
            action TEXT NOT NULL,
            details TEXT NOT NULL,
            created_at TEXT NOT NULL
        );
        """)
        if con.execute("SELECT COUNT(*) FROM cities").fetchone()[0] == 0:
            con.executemany(
                "INSERT INTO cities(name,reward_kzt,active) VALUES(?,?,1)",
                DEFAULT_CITIES
            )

def log(action, details):
    with db() as con:
        con.execute(
            "INSERT INTO activity_log(actor,action,details,created_at) VALUES(?,?,?,?)",
            ("Администратор", action, details, now())
        )

def login_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if not session.get("admin"):
            return redirect(url_for("login", next=request.path))
        return fn(*args, **kwargs)
    return wrapper

BASE = """
<!doctype html><html lang="ru"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{{ title }} — MindPie AI Recruiter</title>
<style>
*{box-sizing:border-box}body{margin:0;background:#f3f5f8;color:#172033;font:15px Arial,sans-serif}
header{background:#172b4d;color:white;padding:18px 4%;display:flex;justify-content:space-between;align-items:center}
header a{color:white;text-decoration:none;margin-left:16px}.wrap{max-width:1180px;margin:26px auto;padding:0 16px}
nav{display:flex;gap:8px;flex-wrap:wrap;margin-bottom:20px}nav a,.btn{background:#244a78;color:white;padding:10px 14px;border-radius:8px;text-decoration:none;border:0;cursor:pointer;display:inline-block}
.card{background:white;border-radius:12px;padding:18px;margin-bottom:16px;box-shadow:0 2px 10px #1720330c}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(160px,1fr));gap:12px}
.metric{font-size:27px;font-weight:bold;margin-top:8px}table{width:100%;border-collapse:collapse;background:white}
th,td{text-align:left;padding:11px;border-bottom:1px solid #e7ebf0;vertical-align:top}th{background:#f7f9fb}
input,select,textarea{width:100%;padding:10px;border:1px solid #ccd4df;border-radius:7px;margin:5px 0 12px;font:inherit}
label{font-weight:bold}textarea{min-height:90px}.muted{color:#68758a}.flash{padding:10px;background:#fff2cc;border-radius:8px;margin-bottom:12px}
.inline{display:flex;gap:8px;align-items:center}.inline select{margin:0;min-width:170px}.inline button{white-space:nowrap}
h1{margin-top:0;font-size:25px}.small{font-size:13px}
@media(max-width:650px){header{align-items:flex-start;gap:10px;flex-direction:column}header a{margin:0 12px 0 0}table{font-size:13px}th,td{padding:8px}}
</style></head><body>
<header><strong>MindPie AI Recruiter</strong><div>
{% if session.get('admin') %}<a href="{{ url_for('dashboard') }}">Панель</a><a href="{{ url_for('logout') }}">Выйти</a>{% endif %}
</div></header><main class="wrap">
{% for message in get_flashed_messages() %}<div class="flash">{{ message }}</div>{% endfor %}
{% if session.get('admin') %}<nav>
<a href="{{ url_for('dashboard') }}">Главное</a><a href="{{ url_for('candidates') }}">Кандидаты</a>
<a href="{{ url_for('recruiters') }}">Рекрутеры</a><a href="{{ url_for('cities') }}">Города и ставки</a>
<a href="{{ url_for('tickets') }}">Обращения</a><a href="{{ url_for('history') }}">История</a>
</nav>{% endif %}
{{ body|safe }}
</main></body></html>
"""

def page(title, body, **context):
    return render_template_string(BASE, title=title,
        body=render_template_string(body, **context))

@app.route("/")
def index():
    return redirect(url_for("dashboard") if session.get("admin") else url_for("login"))

@app.route("/health")
def health():
    return {"status": "ok", "service": "MindPie AI Recruiter"}

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        expected = os.environ.get("ADMIN_PASSWORD", "")
        if not expected:
            flash("На сервере не задана переменная ADMIN_PASSWORD. Вход закрыт.")
        elif request.form.get("password", "") == expected:
            session.clear()
            session["admin"] = True
            return redirect(request.args.get("next") or url_for("dashboard"))
        else:
            flash("Неверный пароль.")
    body = """<div class="card" style="max-width:420px;margin:50px auto"><h1>Вход администратора</h1>
    <form method="post"><label>Пароль</label><input type="password" name="password" required autofocus>
    <button class="btn" type="submit">Войти</button></form>
    <p class="muted small">Доступ защищён паролем из переменной ADMIN_PASSWORD.</p></div>"""
    return page("Вход", body)

@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))

@app.route("/dashboard")
@login_required
def dashboard():
    with db() as con:
        counts = {
            "Кандидаты": con.execute("SELECT COUNT(*) FROM candidates").fetchone()[0],
            "Активированы": con.execute("SELECT COUNT(*) FROM candidates WHERE status='Активирован'").fetchone()[0],
            "Рекрутеры": con.execute("SELECT COUNT(*) FROM recruiters").fetchone()[0],
            "Открытые обращения": con.execute("SELECT COUNT(*) FROM support_tickets WHERE status='Открыто'").fetchone()[0],
        }
        latest = con.execute("""SELECT c.id,c.full_name,c.phone,c.status,c.created_at,
            COALESCE(ci.name,'—') city FROM candidates c LEFT JOIN cities ci ON ci.id=c.city_id
            ORDER BY c.id DESC LIMIT 8""").fetchall()
    body = """<h1>Главное</h1><div class="grid">{% for k,v in counts.items() %}
    <div class="card"><div class="muted">{{ k }}</div><div class="metric">{{ v }}</div></div>{% endfor %}</div>
    <div class="card"><h2>Последние кандидаты</h2>{% if latest %}<table><tr><th>ID</th><th>ФИО</th><th>Телефон</th><th>Город</th><th>Статус</th></tr>
    {% for x in latest %}<tr><td>#{{x.id}}</td><td>{{x.full_name}}</td><td>{{x.phone}}</td><td>{{x.city}}</td><td>{{x.status}}</td></tr>{% endfor %}</table>
    {% else %}<p class="muted">Заявок пока нет.</p>{% endif %}</div>"""
    return page("Главное", body, counts=counts, latest=latest)

@app.route("/candidates", methods=["GET", "POST"])
@login_required
def candidates():
    if request.method == "POST":
        name = request.form.get("full_name", "").strip()
        phone = request.form.get("phone", "").strip()
        city_id = request.form.get("city_id") or None
        source = request.form.get("source", "").strip()
        recruiter_id = request.form.get("recruiter_id") or None
        if not name or not phone:
            flash("Укажите ФИО и телефон.")
        else:
            with db() as con:
                con.execute("""INSERT INTO candidates
                (full_name,phone,city_id,recruiter_id,source,status,created_at,updated_at)
                VALUES(?,?,?,?,?,'Новая заявка',?,?)""",
                (name, phone, city_id, recruiter_id, source, now(), now()))
            log("Добавлен кандидат", f"{name}; {phone}")
            flash("Кандидат добавлен.")
            return redirect(url_for("candidates"))
    with db() as con:
        rows = con.execute("""SELECT c.*,COALESCE(ci.name,'—') city,
        COALESCE(r.full_name,'—') recruiter FROM candidates c
        LEFT JOIN cities ci ON ci.id=c.city_id LEFT JOIN recruiters r ON r.id=c.recruiter_id
        ORDER BY c.id DESC LIMIT 300""").fetchall()
        city_rows = con.execute("SELECT id,name FROM cities WHERE active=1 ORDER BY name").fetchall()
        recruiter_rows = con.execute("SELECT id,full_name FROM recruiters ORDER BY full_name").fetchall()
    body = """<h1>Кандидаты</h1><div class="card"><h2>Добавить кандидата</h2>
    <form method="post"><div class="grid"><div><label>ФИО</label><input name="full_name" required></div>
    <div><label>Телефон</label><input name="phone" placeholder="+7..." required></div>
    <div><label>Город</label><select name="city_id"><option value="">Не указан</option>{% for c in city_rows %}<option value="{{c.id}}">{{c.name}}</option>{% endfor %}</select></div>
    <div><label>Рекрутер</label><select name="recruiter_id"><option value="">Не назначен</option>{% for r in recruiter_rows %}<option value="{{r.id}}">{{r.full_name}}</option>{% endfor %}</select></div></div>
    <label>Источник заявки</label><input name="source" placeholder="Instagram / WhatsApp"><button class="btn">Сохранить кандидата</button></form></div>
    <div class="card"><h2>Список кандидатов</h2>{% if rows %}<table><tr><th>ID</th><th>ФИО / телефон</th><th>Город</th><th>Рекрутер</th><th>Статус</th><th>Изменить</th></tr>
    {% for c in rows %}<tr><td>#{{c.id}}</td><td>{{c.full_name}}<br>{{c.phone}}<br><span class="muted small">{{c.created_at}}</span></td><td>{{c.city}}</td><td>{{c.recruiter}}</td><td>{{c.status}}</td><td>
    <form class="inline" method="post" action="{{url_for('candidate_status',cid=c.id)}}"><select name="status">{% for s in statuses %}<option {% if s==c.status %}selected{% endif %}>{{s}}</option>{% endfor %}</select><button class="btn">OK</button></form></td></tr>{% endfor %}</table>
    {% else %}<p class="muted">Кандидатов пока нет.</p>{% endif %}</div>"""
    return page("Кандидаты", body, rows=rows, city_rows=city_rows, recruiter_rows=recruiter_rows, statuses=STATUSES)

@app.route("/candidates/<int:cid>/status", methods=["POST"])
@login_required
def candidate_status(cid):
    status = request.form.get("status", "")
    if status not in STATUSES:
        abort(400)
    with db() as con:
        cur = con.execute("UPDATE candidates SET status=?,updated_at=? WHERE id=?", (status, now(), cid))
        if cur.rowcount == 0:
            abort(404)
    log("Изменён статус кандидата", f"Кандидат #{cid}: {status}")
    flash("Статус кандидата обновлён.")
    return redirect(url_for("candidates"))

@app.route("/recruiters", methods=["GET", "POST"])
@login_required
def recruiters():
    if request.method == "POST":
        name = request.form.get("full_name", "").strip()
        if name:
            with db() as con:
                con.execute("INSERT INTO recruiters(full_name,phone,telegram,created_at) VALUES(?,?,?,?)",
                    (name, request.form.get("phone","").strip(), request.form.get("telegram","").strip(), now()))
            log("Добавлен рекрутер", name)
            flash("Рекрутер добавлен.")
            return redirect(url_for("recruiters"))
        flash("Укажите ФИО рекрутера.")
    with db() as con:
        rows = con.execute("""SELECT r.*,COUNT(c.id) candidate_count FROM recruiters r
        LEFT JOIN candidates c ON c.recruiter_id=r.id GROUP BY r.id ORDER BY r.id DESC""").fetchall()
    body = """<h1>Рекрутеры</h1><div class="card"><h2>Добавить рекрутера</h2><form method="post">
    <label>ФИО</label><input name="full_name" required><label>Телефон</label><input name="phone">
    <label>Telegram</label><input name="telegram"><button class="btn">Добавить</button></form></div>
    <div class="card"><table><tr><th>ФИО</th><th>Телефон</th><th>Telegram</th><th>Кандидаты</th></tr>
    {% for r in rows %}<tr><td>{{r.full_name}}</td><td>{{r.phone}}</td><td>{{r.telegram}}</td><td>{{r.candidate_count}}</td></tr>{% endfor %}</table></div>"""
    return page("Рекрутеры", body, rows=rows)

@app.route("/cities", methods=["GET", "POST"])
@login_required
def cities():
    if request.method == "POST":
        action = request.form.get("action")
        with db() as con:
            if action == "add":
                name = request.form.get("name","").strip()
                amount = request.form.get("amount","")
                if not name or not amount.isdigit():
                    flash("Проверьте название города и сумму.")
                else:
                    try:
                        con.execute("INSERT INTO cities(name,reward_kzt,active) VALUES(?,?,1)", (name,int(amount)))
                        log("Добавлен город", f"{name}: {amount} KZT")
                        flash("Город добавлен.")
                    except sqlite3.IntegrityError:
                        flash("Такой город уже существует.")
            elif action == "rate":
                cid = request.form.get("city_id","")
                amount = request.form.get("amount","")
                if cid.isdigit() and amount.isdigit():
                    con.execute("UPDATE cities SET reward_kzt=? WHERE id=?", (int(amount),int(cid)))
                    log("Изменена ставка города", f"ID {cid}: {amount} KZT")
                    flash("Ставка обновлена.")
        return redirect(url_for("cities"))
    with db() as con:
        rows = con.execute("SELECT * FROM cities WHERE active=1 ORDER BY name").fetchall()
    body = """<h1>Города и ставки</h1><div class="card"><h2>Добавить город</h2><form method="post">
    <input type="hidden" name="action" value="add"><label>Город</label><input name="name" required>
    <label>Ставка, ₸</label><input type="number" min="0" name="amount" required><button class="btn">Добавить</button></form></div>
    <div class="card"><table><tr><th>Город</th><th>Текущая ставка</th><th>Новая ставка</th></tr>
    {% for c in rows %}<tr><td>{{c.name}}</td><td>{{"{:,}".format(c.reward_kzt).replace(","," ")}} ₸</td><td>
    <form class="inline" method="post"><input type="hidden" name="action" value="rate"><input type="hidden" name="city_id" value="{{c.id}}">
    <input type="number" min="0" name="amount" value="{{c.reward_kzt}}" required><button class="btn">Сохранить</button></form></td></tr>{% endfor %}</table></div>"""
    return page("Города и ставки", body, rows=rows)

@app.route("/tickets")
@login_required
def tickets():
    with db() as con:
        rows = con.execute("SELECT * FROM support_tickets ORDER BY id DESC LIMIT 200").fetchall()
    body = """<h1>Обращения</h1><div class="card">{% if rows %}<table><tr><th>№ / дата</th><th>Автор</th><th>Тема и сообщение</th><th>Статус</th><th>Ответ</th></tr>
    {% for t in rows %}<tr><td>#{{t.id}}<br>{{t.created_at}}</td><td>{{t.name}}<br>{{t.phone}}</td><td>{{t.topic}}<br>{{t.message}}</td><td>{{t.status}}</td><td>{{t.admin_reply or 'Нет ответа'}}</td></tr>{% endfor %}</table>
    {% else %}<p class="muted">Обращений пока нет.</p>{% endif %}</div>"""
    return page("Обращения", body, rows=rows)

@app.route("/history")
@login_required
def history():
    with db() as con:
        rows = con.execute("SELECT * FROM activity_log ORDER BY id DESC LIMIT 100").fetchall()
    body = """<h1>История действий</h1><div class="card"><table><tr><th>Дата</th><th>Кто</th><th>Действие</th><th>Подробности</th></tr>
    {% for r in rows %}<tr><td>{{r.created_at}}</td><td>{{r.actor}}</td><td>{{r.action}}</td><td>{{r.details}}</td></tr>{% endfor %}</table></div>"""
    return page("История", body, rows=rows)

init_db()

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", "10000")), debug=False)

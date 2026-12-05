# -*- coding: utf-8 -*-
"""
AI-Platform: ИИ-рекрутер и помощник курьера
Первая локальная версия. Один файл: main.py
Требуется Python 3.10+.
Используются только стандартные библиотеки Python.
"""

import sqlite3
from pathlib import Path
from datetime import datetime
from contextlib import contextmanager

APP_DIR = Path(__file__).resolve().parent
DB_PATH = APP_DIR / "ai_recruiter.db"

DEFAULT_CITIES = [
    ("Астана", 45000), ("Алматы", 50000), ("Шымкент", 45000),
    ("Атырау", 30000), ("Кокшетау", 20000), ("Семей", 25000),
    ("Тараз", 25000), ("Усть-Каменогорск", 25000), ("Актау", 25000),
    ("Актобе", 25000), ("Павлодар", 20000), ("Караганда", 15000),
    ("Костанай", 12000), ("Уральск", 25000)
]

CANDIDATE_STATUSES = [
    "Новая заявка", "Связались", "Регистрация начата",
    "Регистрация завершена", "Приглашён", "Активирован",
    "Отказался", "Не отвечает"
]

COURIER_STATUSES = ["Новый", "На подключении", "Активен", "Пауза", "Завершил работу"]

FAQ_STARTER = [
    ("Слоты", "Как начать слот?",
     "Откройте приложение Яндекс Про, перейдите в раздел расписания или доступных слотов, выберите подходящий слот и следуйте подсказкам приложения. Названия разделов могут отличаться в зависимости от версии приложения."),
    ("Заказы", "Почему не приходят заказы?",
     "Проверьте, что слот начат, интернет работает, геолокация включена, а приложение Яндекс Про не ограничено настройками телефона. Если проблема сохраняется, обратитесь в официальную поддержку Яндекс Про."),
    ("Поддержка", "Как обратиться в техническую поддержку?",
     "Откройте Яндекс Про и найдите раздел поддержки или помощи. Выберите тему обращения, подробно опишите ситуацию и приложите скриншот, если это необходимо."),
    ("Слот", "Как завершить слот?",
     "Следуйте инструкции в приложении Яндекс Про. Если приложение не позволяет завершить слот или требуется досрочная остановка, обратитесь в официальную поддержку."),
    ("Курьерский центр", "Где найти курьерский центр?",
     "Уточните свой город у администратора или проверьте актуальный адрес в разделе «Курьерские центры». Адреса должны быть подтверждены перед публикацией.")
]


@contextmanager
def db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def now():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def init_db():
    with db() as con:
        con.executescript("""
        PRAGMA foreign_keys = ON;

        CREATE TABLE IF NOT EXISTS cities (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL UNIQUE,
            reward_kzt INTEGER NOT NULL DEFAULT 0,
            active INTEGER NOT NULL DEFAULT 1
        );

        CREATE TABLE IF NOT EXISTS recruiters (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            full_name TEXT NOT NULL,
            phone TEXT,
            telegram TEXT,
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
        count = con.execute("SELECT COUNT(*) FROM cities").fetchone()[0]
        if count == 0:
            con.executemany(
                "INSERT INTO cities(name, reward_kzt, active) VALUES (?, ?, 1)",
                DEFAULT_CITIES
            )
        faq_count = con.execute("SELECT COUNT(*) FROM knowledge").fetchone()[0]
        if faq_count == 0:
            con.executemany(
                """INSERT INTO knowledge(category, question, answer, language, active, updated_at)
                   VALUES (?, ?, ?, 'ru', 1, ?)""",
                [(c, q, a, now()) for c, q, a in FAQ_STARTER]
            )


def log(action, details, actor="Администратор"):
    with db() as con:
        con.execute(
            "INSERT INTO activity_log(actor, action, details, created_at) VALUES (?, ?, ?, ?)",
            (actor, action, details, now())
        )


def ask(prompt, required=True):
    while True:
        value = input(prompt).strip()
        if value or not required:
            return value
        print("Это поле обязательно.")


def ask_int(prompt, minimum=0):
    while True:
        value = input(prompt).strip()
        try:
            number = int(value)
            if number >= minimum:
                return number
        except ValueError:
            pass
        print(f"Введите целое число не меньше {minimum}.")


def pause():
    input("\nНажмите Enter, чтобы продолжить...")


def show_cities():
    with db() as con:
        rows = con.execute(
            "SELECT id, name, reward_kzt FROM cities WHERE active=1 ORDER BY name"
        ).fetchall()
    if not rows:
        print("Города пока не добавлены.")
        return []
    print("\nГОРОДА И СТАВКИ (KZT)")
    for r in rows:
        print(f"{r['id']}. {r['name']} — {r['reward_kzt']:,} ₸".replace(",", " "))
    return rows


def choose_city():
    rows = show_cities()
    if not rows:
        return None
    valid = {r["id"] for r in rows}
    while True:
        raw = input("ID города (Enter — пропустить): ").strip()
        if not raw:
            return None
        if raw.isdigit() and int(raw) in valid:
            return int(raw)
        print("Выберите ID из списка.")


def add_recruiter():
    print("\nНОВЫЙ РЕКРУТЕР")
    name = ask("ФИО: ")
    phone = ask("Телефон: ", required=False)
    telegram = ask("Telegram: ", required=False)
    with db() as con:
        cur = con.execute(
            "INSERT INTO recruiters(full_name, phone, telegram, created_at) VALUES (?, ?, ?, ?)",
            (name, phone, telegram, now())
        )
        rid = cur.lastrowid
    log("Добавлен рекрутер", f"ID {rid}: {name}")
    print(f"Рекрутер добавлен. ID: {rid}")


def list_recruiters():
    with db() as con:
        rows = con.execute("""
            SELECT r.id, r.full_name, r.phone,
                   COUNT(c.id) AS candidate_count
            FROM recruiters r
            LEFT JOIN candidates c ON c.recruiter_id = r.id
            GROUP BY r.id ORDER BY r.id DESC
        """).fetchall()
    print("\nРЕКРУТЕРЫ")
    if not rows:
        print("Рекрутеров пока нет.")
    for r in rows:
        print(f"#{r['id']} {r['full_name']} | {r['phone'] or 'телефон не указан'} | кандидатов: {r['candidate_count']}")


def add_candidate():
    print("\nНОВЫЙ КАНДИДАТ")
    name = ask("ФИО: ")
    phone = ask("Телефон: ")
    city_id = choose_city()
    list_recruiters()
    raw = input("ID рекрутера (Enter — без привязки): ").strip()
    recruiter_id = int(raw) if raw.isdigit() else None
    source = ask("Источник заявки (например, Instagram/WhatsApp): ", required=False)

    with db() as con:
        duplicate = con.execute(
            "SELECT id, full_name FROM candidates WHERE phone=? ORDER BY id DESC LIMIT 1",
            (phone,)
        ).fetchone()
        if duplicate:
            print(f"Внимание: такой телефон уже есть у кандидата #{duplicate['id']} ({duplicate['full_name']}).")
            if input("Всё равно добавить отдельную запись? (д/н): ").strip().lower() not in ("д", "да", "y", "yes"):
                return
        cur = con.execute("""
            INSERT INTO candidates(full_name, phone, city_id, recruiter_id, source, status, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, 'Новая заявка', ?, ?)
        """, (name, phone, city_id, recruiter_id, source, now(), now()))
        cid = cur.lastrowid
    log("Добавлен кандидат", f"ID {cid}: {name}, телефон {phone}")
    print(f"Кандидат сохранён. ID: {cid}")


def list_candidates():
    with db() as con:
        rows = con.execute("""
            SELECT c.id, c.full_name, c.phone, COALESCE(ci.name, 'Не указан') city,
                   COALESCE(r.full_name, 'Не назначен') recruiter, c.status, c.created_at
            FROM candidates c
            LEFT JOIN cities ci ON ci.id=c.city_id
            LEFT JOIN recruiters r ON r.id=c.recruiter_id
            ORDER BY c.id DESC LIMIT 100
        """).fetchall()
    print("\nКАНДИДАТЫ (последние 100)")
    if not rows:
        print("Кандидатов пока нет.")
    for r in rows:
        print(f"#{r['id']} | {r['full_name']} | {r['phone']} | {r['city']} | {r['status']} | рекрутер: {r['recruiter']}")


def update_candidate_status():
    list_candidates()
    cid = ask_int("\nID кандидата: ", 1)
    print("Статусы:")
    for i, status in enumerate(CANDIDATE_STATUSES, 1):
        print(f"{i}. {status}")
    choice = ask_int("Номер нового статуса: ", 1)
    if not 1 <= choice <= len(CANDIDATE_STATUSES):
        print("Такого статуса нет.")
        return
    status = CANDIDATE_STATUSES[choice - 1]
    with db() as con:
        cur = con.execute(
            "UPDATE candidates SET status=?, updated_at=? WHERE id=?",
            (status, now(), cid)
        )
        if cur.rowcount == 0:
            print("Кандидат не найден.")
            return
    log("Изменён статус кандидата", f"Кандидат #{cid}: {status}")
    print("Статус обновлён.")


def add_courier():
    print("\nДОБАВИТЬ КУРЬЕРА")
    name = ask("ФИО: ")
    phone = ask("Телефон: ")
    city_id = choose_city()
    print("Статусы:", ", ".join(COURIER_STATUSES))
    status = input("Статус (Enter — Новый): ").strip() or "Новый"
    if status not in COURIER_STATUSES:
        print("Неизвестный статус. Установлен статус «Новый».")
        status = "Новый"
    note = ask("Примечание: ", required=False)
    with db() as con:
        cur = con.execute("""
            INSERT INTO couriers(full_name, phone, city_id, status, joined_at, note)
            VALUES (?, ?, ?, ?, ?, ?)
        """, (name, phone, city_id, status, now(), note))
        courier_id = cur.lastrowid
    log("Добавлен курьер", f"ID {courier_id}: {name}")
    print(f"Курьер сохранён. ID: {courier_id}")


def list_couriers():
    with db() as con:
        rows = con.execute("""
            SELECT c.id, c.full_name, c.phone, COALESCE(ci.name, 'Не указан') city,
                   c.status, c.joined_at
            FROM couriers c LEFT JOIN cities ci ON ci.id=c.city_id
            ORDER BY c.id DESC LIMIT 100
        """).fetchall()
    print("\nКУРЬЕРЫ (последние 100)")
    if not rows:
        print("Курьеров пока нет.")
    for r in rows:
        print(f"#{r['id']} | {r['full_name']} | {r['phone']} | {r['city']} | {r['status']}")


def add_city():
    name = ask("Название города: ")
    reward = ask_int("Ставка/вознаграждение в KZT: ")
    try:
        with db() as con:
            con.execute(
                "INSERT INTO cities(name, reward_kzt, active) VALUES (?, ?, 1)",
                (name, reward)
            )
        log("Добавлен город", f"{name}, ставка {reward} KZT")
        print("Город добавлен.")
    except sqlite3.IntegrityError:
        print("Такой город уже существует.")


def change_city_rate():
    rows = show_cities()
    if not rows:
        return
    city_id = ask_int("ID города: ", 1)
    reward = ask_int("Новая ставка в KZT: ")
    with db() as con:
        cur = con.execute("UPDATE cities SET reward_kzt=? WHERE id=? AND active=1", (reward, city_id))
        if cur.rowcount == 0:
            print("Город не найден.")
            return
    log("Изменена ставка города", f"ID {city_id}: {reward} KZT")
    print("Ставка обновлена.")


def add_knowledge():
    print("\nДОБАВИТЬ ИНСТРУКЦИЮ В БАЗУ ЗНАНИЙ")
    category = ask("Категория: ")
    question = ask("Вопрос: ")
    answer = ask("Ответ: ")
    language = input("Язык (ru/kk, Enter — ru): ").strip().lower() or "ru"
    if language not in ("ru", "kk"):
        language = "ru"
    with db() as con:
        cur = con.execute("""
            INSERT INTO knowledge(category, question, answer, language, active, updated_at)
            VALUES (?, ?, ?, ?, 1, ?)
        """, (category, question, answer, language, now()))
        kid = cur.lastrowid
    log("Добавлена статья базы знаний", f"ID {kid}: {question}")
    print("Инструкция сохранена.")


def list_knowledge():
    with db() as con:
        rows = con.execute(
            "SELECT id, category, question, language FROM knowledge WHERE active=1 ORDER BY id"
        ).fetchall()
    print("\nБАЗА ЗНАНИЙ")
    if not rows:
        print("Инструкций пока нет.")
    for r in rows:
        print(f"#{r['id']} [{r['language']}] {r['category']}: {r['question']}")


def courier_helper():
    print("\nИИ-ПОМОЩНИК КУРЬЕРА — ЛОКАЛЬНАЯ БАЗА ЗНАНИЙ")
    print("Введите вопрос. Для выхода оставьте поле пустым.")
    while True:
        query = input("\nВаш вопрос: ").strip()
        if not query:
            return
        words = [w.lower() for w in query.replace("?", " ").replace(",", " ").split() if len(w) > 2]
        with db() as con:
            articles = con.execute(
                "SELECT category, question, answer FROM knowledge WHERE active=1"
            ).fetchall()
        scored = []
        for a in articles:
            haystack = (a["category"] + " " + a["question"] + " " + a["answer"]).lower()
            score = sum(1 for w in words if w in haystack)
            if score:
                scored.append((score, a))
        scored.sort(key=lambda item: item[0], reverse=True)
        if scored:
            print("\nНайденная инструкция:")
            print(scored[0][1]["answer"])
            print("\nЕсли инструкция не подходит, обратитесь в официальную поддержку Яндекс Про.")
        else:
            print("В локальной базе пока нет точного ответа.")
            print("Добавьте проверенную инструкцию через меню «База знаний» или обратитесь в официальную поддержку.")
        print("\nПримечание: это поиск по сохранённым инструкциям, пока не подключена полноценная языковая ИИ-модель.")


def create_ticket():
    print("\nНОВОЕ ОБРАЩЕНИЕ В ПОДДЕРЖКУ")
    person_type = input("Кто обращается? (курьер/рекрутер/другое): ").strip() or "другое"
    name = ask("Имя: ")
    phone = ask("Телефон: ", required=False)
    topic = ask("Тема обращения: ")
    message = ask("Опишите проблему: ")
    with db() as con:
        cur = con.execute("""
            INSERT INTO support_tickets(person_type, name, phone, topic, message, status, created_at)
            VALUES (?, ?, ?, ?, ?, 'Открыто', ?)
        """, (person_type, name, phone, topic, message, now()))
        tid = cur.lastrowid
    log("Создано обращение", f"Тикет #{tid}: {name}, {topic}")
    print(f"Обращение создано. Номер: #{tid}")


def manage_tickets():
    with db() as con:
        rows = con.execute("SELECT * FROM support_tickets ORDER BY id DESC LIMIT 100").fetchall()
    print("\nОБРАЩЕНИЯ")
    if not rows:
        print("Обращений пока нет.")
        return
    for r in rows:
        print(f"#{r['id']} | {r['person_type']} | {r['name']} | {r['topic']} | {r['status']}")
    tid = input("\nID обращения для ответа (Enter — назад): ").strip()
    if not tid:
        return
    if not tid.isdigit():
        print("Неверный ID.")
        return
    reply = ask("Ответ: ")
    with db() as con:
        cur = con.execute(
            "UPDATE support_tickets SET admin_reply=?, status='Отвечено' WHERE id=?",
            (reply, int(tid))
        )
        if cur.rowcount == 0:
            print("Обращение не найдено.")
            return
    log("Дан ответ на обращение", f"Тикет #{tid}")
    print("Ответ сохранён.")


def create_reward():
    print("\nДОБАВИТЬ НАЧИСЛЕНИЕ РЕКРУТЕРУ")
    list_recruiters()
    rid = ask_int("ID рекрутера: ", 1)
    amount = ask_int("Сумма в KZT: ", 0)
    candidate_raw = input("ID кандидата (Enter — без привязки): ").strip()
    candidate_id = int(candidate_raw) if candidate_raw.isdigit() else None
    note = ask("Комментарий: ", required=False)
    with db() as con:
        exists = con.execute("SELECT id FROM recruiters WHERE id=?", (rid,)).fetchone()
        if not exists:
            print("Рекрутер не найден.")
            return
        cur = con.execute("""
            INSERT INTO rewards(recruiter_id, candidate_id, amount_kzt, status, created_at, note)
            VALUES (?, ?, ?, 'Предварительно', ?, ?)
        """, (rid, candidate_id, amount, now(), note))
        reward_id = cur.lastrowid
    log("Создано начисление", f"Начисление #{reward_id}, рекрутер #{rid}, {amount} KZT")
    print(f"Начисление создано. ID: {reward_id}. Оно предварительное и не означает, что выплата произведена.")


def list_rewards():
    with db() as con:
        rows = con.execute("""
            SELECT p.id, r.full_name, p.amount_kzt, p.status, p.created_at, p.paid_at
            FROM rewards p JOIN recruiters r ON r.id=p.recruiter_id
            ORDER BY p.id DESC
        """).fetchall()
    print("\nНАЧИСЛЕНИЯ И ВЫПЛАТЫ (KZT)")
    if not rows:
        print("Записей пока нет.")
    for r in rows:
        print(f"#{r['id']} | {r['full_name']} | {r['amount_kzt']:,} ₸ | {r['status']} | {r['created_at']}".replace(",", " "))


def mark_reward_paid():
    list_rewards()
    rid = ask_int("ID начисления для отметки оплаты: ", 1)
    with db() as con:
        cur = con.execute(
            "UPDATE rewards SET status='Выплачено', paid_at=? WHERE id=?",
            (now(), rid)
        )
        if cur.rowcount == 0:
            print("Начисление не найдено.")
            return
    log("Отмечена выплата", f"Начисление #{rid}")
    print("Отмечено как выплаченное. Убедитесь, что перевод действительно выполнен.")


def statistics():
    with db() as con:
        candidates = con.execute("SELECT COUNT(*) FROM candidates").fetchone()[0]
        couriers = con.execute("SELECT COUNT(*) FROM couriers").fetchone()[0]
        recruiters = con.execute("SELECT COUNT(*) FROM recruiters").fetchone()[0]
        active = con.execute("SELECT COUNT(*) FROM candidates WHERE status='Активирован'").fetchone()[0]
        tickets = con.execute("SELECT COUNT(*) FROM support_tickets WHERE status='Открыто'").fetchone()[0]
        rewards = con.execute("SELECT COALESCE(SUM(amount_kzt),0) FROM rewards WHERE status='Выплачено'").fetchone()[0]
        by_city = con.execute("""
            SELECT COALESCE(ci.name,'Не указан') city, COUNT(c.id) total
            FROM candidates c LEFT JOIN cities ci ON ci.id=c.city_id
            GROUP BY city ORDER BY total DESC
        """).fetchall()
    print("\nОБЩАЯ СТАТИСТИКА")
    print(f"Кандидатов: {candidates}")
    print(f"Активированных кандидатов: {active}")
    print(f"Курьеров в базе: {couriers}")
    print(f"Рекрутеров: {recruiters}")
    print(f"Открытых обращений: {tickets}")
    print(f"Отмечено выплаченным: {rewards:,} ₸".replace(",", " "))
    print("\nКандидаты по городам:")
    for r in by_city:
        print(f"  {r['city']}: {r['total']}")


def activity_history():
    with db() as con:
        rows = con.execute("SELECT * FROM activity_log ORDER BY id DESC LIMIT 30").fetchall()
    print("\nИСТОРИЯ ДЕЙСТВИЙ")
    if not rows:
        print("История пока пустая.")
    for r in rows:
        print(f"{r['created_at']} | {r['actor']} | {r['action']} | {r['details']}")


def menu():
    while True:
        print("""
====================================================
       AI-PLATFORM — ИИ-РЕКРУТЕР И КУРЬЕРЫ
====================================================
 1. Добавить кандидата
 2. Показать кандидатов
 3. Изменить статус кандидата
 4. Добавить рекрутера
 5. Показать рекрутеров
 6. Добавить курьера
 7. Показать курьеров
 8. Города и ставки
 9. Добавить город
10. Изменить ставку города
11. База знаний: показать инструкции
12. База знаний: добавить инструкцию
13. Помощник курьера (поиск по базе знаний)
14. Создать обращение в поддержку
15. Обращения: просмотр и ответ
16. Добавить начисление рекрутеру
17. Показать начисления и выплаты
18. Отметить начисление как выплаченное
19. Статистика
20. История действий
 0. Выход
====================================================
""")
        choice = input("Выберите действие: ").strip()
        actions = {
            "1": add_candidate, "2": list_candidates, "3": update_candidate_status,
            "4": add_recruiter, "5": list_recruiters, "6": add_courier,
            "7": list_couriers, "8": show_cities, "9": add_city,
            "10": change_city_rate, "11": list_knowledge, "12": add_knowledge,
            "13": courier_helper, "14": create_ticket, "15": manage_tickets,
            "16": create_reward, "17": list_rewards, "18": mark_reward_paid,
            "19": statistics, "20": activity_history
        }
        if choice == "0":
            print("Данные сохранены в базе. До встречи!")
            break
        action = actions.get(choice)
        if action:
            try:
                action()
            except sqlite3.Error as exc:
                print(f"Ошибка базы данных: {exc}")
            except (KeyboardInterrupt, EOFError):
                print("\nДействие отменено.")
            except Exception as exc:
                print(f"Неожиданная ошибка: {exc}")
            pause()
        else:
            print("Такого пункта нет. Выберите номер из меню.")


def main():
    print("Запуск AI-Platform...")
    init_db()
    print(f"База данных: {DB_PATH}")
    print("Первый запуск создаёт файл ai_recruiter.db рядом с main.py.")
    print("Это локальная версия: она пока не подключена к Яндекс Go, Telegram или WhatsApp.")
    menu()


if __name__ == "__main__":
    main()

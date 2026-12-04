from __future__ import annotations

import hashlib
import html
import json
import os
import secrets
import sqlite3
import urllib.parse
from datetime import datetime
from http import cookies
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
DB_PATH = BASE_DIR / "data.sqlite3"
HOST = "127.0.0.1"
PORT = int(os.environ.get("PORT", "8000"))
SESSIONS = {}


def db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def hash_password(password: str, salt: str | None = None):
    salt = salt or secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(), 120000).hex()
    return f"{salt}${digest}"


def verify_password(password: str, stored: str):
    try:
        salt, digest = stored.split("$", 1)
        return secrets.compare_digest(hash_password(password, salt), stored)
    except Exception:
        return False


def now():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def init_db():
    conn = db()
    conn.executescript(
        """
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL,
            role TEXT NOT NULL CHECK(role IN ('admin','company','student')),
            full_name TEXT NOT NULL,
            email TEXT DEFAULT '',
            phone TEXT DEFAULT '',
            institute TEXT DEFAULT '',
            program TEXT DEFAULT '',
            course TEXT DEFAULT '',
            group_name TEXT DEFAULT '',
            skills TEXT DEFAULT '',
            bio TEXT DEFAULT '',
            github TEXT DEFAULT '',
            created_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS companies (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            owner_user_id INTEGER UNIQUE NOT NULL,
            name TEXT NOT NULL,
            short_name TEXT DEFAULT '',
            description TEXT DEFAULT '',
            industry TEXT DEFAULT 'ИТ',
            website TEXT DEFAULT '',
            contacts TEXT DEFAULT '',
            approved INTEGER NOT NULL DEFAULT 1,
            FOREIGN KEY(owner_user_id) REFERENCES users(id) ON DELETE CASCADE
        );
        CREATE TABLE IF NOT EXISTS cases (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            company_id INTEGER NOT NULL,
            title TEXT NOT NULL,
            short_description TEXT NOT NULL,
            description TEXT NOT NULL,
            direction TEXT NOT NULL,
            technologies TEXT DEFAULT '',
            difficulty TEXT DEFAULT 'Средний',
            participation_format TEXT DEFAULT 'Командный',
            work_format TEXT DEFAULT 'Дистанционный',
            team_size INTEGER DEFAULT 4,
            deadline TEXT DEFAULT '',
            reward_type TEXT DEFAULT 'Образовательный',
            reward_amount INTEGER DEFAULT 0,
            prize_fund INTEGER DEFAULT 0,
            reward_details TEXT DEFAULT '',
            requirements TEXT DEFAULT '',
            evaluation TEXT DEFAULT '',
            rights_mode TEXT DEFAULT 'Результаты остаются у авторов',
            nda_required INTEGER DEFAULT 0,
            status TEXT DEFAULT 'На модерации',
            created_at TEXT NOT NULL,
            FOREIGN KEY(company_id) REFERENCES companies(id) ON DELETE CASCADE
        );
        CREATE TABLE IF NOT EXISTS applications (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            case_id INTEGER NOT NULL,
            student_id INTEGER NOT NULL,
            message TEXT DEFAULT '',
            portfolio_url TEXT DEFAULT '',
            status TEXT DEFAULT 'Подана',
            project_status TEXT DEFAULT 'Заявка',
            result_url TEXT DEFAULT '',
            result_description TEXT DEFAULT '',
            score INTEGER,
            review TEXT DEFAULT '',
            place TEXT DEFAULT '',
            payment_status TEXT DEFAULT 'Не предусмотрена',
            created_at TEXT NOT NULL,
            UNIQUE(case_id, student_id),
            FOREIGN KEY(case_id) REFERENCES cases(id) ON DELETE CASCADE,
            FOREIGN KEY(student_id) REFERENCES users(id) ON DELETE CASCADE
        );
        CREATE TABLE IF NOT EXISTS student_projects (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            student_id INTEGER NOT NULL,
            title TEXT NOT NULL,
            short_description TEXT NOT NULL,
            description TEXT NOT NULL,
            direction TEXT NOT NULL,
            technologies TEXT DEFAULT '',
            repo_url TEXT DEFAULT '',
            demo_url TEXT DEFAULT '',
            presentation_url TEXT DEFAULT '',
            needs TEXT DEFAULT '',
            status TEXT DEFAULT 'Опубликован',
            created_at TEXT NOT NULL,
            FOREIGN KEY(student_id) REFERENCES users(id) ON DELETE CASCADE
        );
        CREATE TABLE IF NOT EXISTS favorites (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            student_id INTEGER NOT NULL,
            case_id INTEGER NOT NULL,
            UNIQUE(student_id, case_id),
            FOREIGN KEY(student_id) REFERENCES users(id) ON DELETE CASCADE,
            FOREIGN KEY(case_id) REFERENCES cases(id) ON DELETE CASCADE
        );
        CREATE TABLE IF NOT EXISTS notifications (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            text TEXT NOT NULL,
            is_read INTEGER DEFAULT 0,
            created_at TEXT NOT NULL,
            FOREIGN KEY(user_id) REFERENCES users(id) ON DELETE CASCADE
        );
        """
    )
    if conn.execute("SELECT COUNT(*) FROM users").fetchone()[0] == 0:
        users = [
            ("admin", hash_password("Admin12345!"), "admin", "Администратор УУНиТ", "admin@uust.ru", "", "", "", "", "", "", "", "", now()),
            ("company", hash_password("Company123!"), "company", "Представитель компании", "company@example.ru", "", "", "", "", "", "", "", "", now()),
            ("student01", hash_password("Student123!"), "student", "Иванов Иван Иванович", "student01@uust.ru", "", "ИИМРТ", "09.03.04 Программная инженерия", "2", "ТОП-202Б", "Python, FastAPI, SQL, Docker", "Интересуюсь backend-разработкой и ML.", "https://github.com/example", now()),
            ("student02", hash_password("Student123!"), "student", "Петрова Анна Сергеевна", "student02@uust.ru", "", "ИИМРТ", "09.03.03 Прикладная информатика", "3", "ПИ-301Б", "JavaScript, React, TypeScript, Figma", "Frontend-разработка и UX/UI.", "https://github.com/example2", now()),
        ]
        conn.executemany("INSERT INTO users(username,password,role,full_name,email,phone,institute,program,course,group_name,skills,bio,github,created_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)", users)
        company_user = conn.execute("SELECT id FROM users WHERE username='company'").fetchone()[0]
        conn.execute("INSERT INTO companies(owner_user_id,name,short_name,description,industry,website,contacts,approved) VALUES (?,?,?,?,?,?,?,1)", (company_user,"ООО «Цифровые решения»","Цифровые решения","ИТ-компания, разрабатывающая корпоративные цифровые продукты и аналитические сервисы.","ИТ / разработка ПО","https://example.ru","projects@example.ru"))
        cid = conn.execute("SELECT id FROM companies WHERE owner_user_id=?", (company_user,)).fetchone()[0]
        cases = [
            (cid,"Сервис интеллектуального поиска по базе знаний","Разработать веб-сервис семантического поиска по внутренним документам.","Необходимо реализовать прототип системы поиска по документам с использованием эмбеддингов, API и удобного интерфейса. Требуется продемонстрировать архитектуру, поиск, ранжирование и базовую аналитику.","Искусственный интеллект","Python, FastAPI, PostgreSQL, embeddings","Высокий","Командный","Дистанционный",4,"2026-12-15","Конкурсный",0,100000,"Призовой фонд 100 000 ₽: 50/30/20 тыс. ₽.","Python, REST API, базы данных, Git","Качество поиска, архитектура, код, документация, презентация","Простая неисключительная лицензия компании",0,"Опубликован",now()),
            (cid,"Мобильный кабинет студента","Создать MVP мобильного приложения для отслеживания учебных задач.","Нужно создать кроссплатформенное приложение с авторизацией, календарём задач, уведомлениями и демонстрационными данными.","Мобильная разработка","Flutter, Dart, REST API","Средний","Командный","Смешанный",3,"2026-11-30","С вознаграждением",50000,0,"50 000 ₽ за принятый MVP.","Flutter или React Native, Git","Работоспособность, UX, качество кода, соблюдение требований","Результаты остаются у авторов",0,"Опубликован",now()),
            (cid,"Дашборд кибербезопасности","Собрать интерактивный дашборд событий ИБ на тестовых данных.","Образовательный кейс: спроектировать интерфейс дашборда, обработать набор событий и реализовать основные визуализации и фильтры.","Информационная безопасность","Python, SQL, JavaScript, BI","Средний","Индивидуальный","Дистанционный",1,"2026-12-01","Образовательный",0,0,"Сертификат и отзыв компании. Лучшие участники получат приглашение на стажировку.","SQL, основы ИБ, визуализация данных","Полнота, наглядность, корректность метрик","Результаты остаются у авторов",0,"Опубликован",now()),
        ]
        conn.executemany("""INSERT INTO cases(company_id,title,short_description,description,direction,technologies,difficulty,participation_format,work_format,team_size,deadline,reward_type,reward_amount,prize_fund,reward_details,requirements,evaluation,rights_mode,nda_required,status,created_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""", cases)
        s1 = conn.execute("SELECT id FROM users WHERE username='student01'").fetchone()[0]
        s2 = conn.execute("SELECT id FROM users WHERE username='student02'").fetchone()[0]
        conn.execute("INSERT INTO student_projects(student_id,title,short_description,description,direction,technologies,repo_url,demo_url,presentation_url,needs,status,created_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?)", (s1,"CampusBot","Telegram-бот для навигации по сервисам университета.","Бот отвечает на типовые вопросы студентов, содержит справочник подразделений и быстрые ссылки.","Backend / чат-боты","Python, Telegram Bot API, SQLite","https://github.com/example/campusbot","","","Ищу наставника; открыт к стажировке","Опубликован",now()))
        conn.execute("INSERT INTO student_projects(student_id,title,short_description,description,direction,technologies,repo_url,demo_url,presentation_url,needs,status,created_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?)", (s2,"StudyFlow","Прототип интерфейса планировщика учебных задач.","Веб-приложение с Kanban-доской, календарём и приоритизацией задач.","Frontend / UX","React, TypeScript, Figma","https://github.com/example2/studyflow","https://example.com","","Ищу компанию / партнёра","Опубликован",now()))
    conn.commit()
    conn.close()


def esc(v):
    return html.escape(str(v or ""))


def money(v):
    try:
        return f"{int(v):,}".replace(",", " ") + " ₽"
    except Exception:
        return "—"


def parse_form(handler):
    length = int(handler.headers.get("Content-Length", 0))
    raw = handler.rfile.read(length).decode("utf-8", errors="replace")
    parsed = urllib.parse.parse_qs(raw)
    return {k: v[-1] if v else "" for k, v in parsed.items()}


def nav(user):
    links = ['<a href="/">Витрина кейсов</a>', '<a href="/projects">Проекты студентов</a>']
    if user:
        if user["role"] == "student": links += ['<a href="/dashboard">Мой кабинет</a>', '<a href="/my-projects">Мои проекты</a>']
        elif user["role"] == "company": links += ['<a href="/dashboard">Кабинет компании</a>', '<a href="/case/new">Новый кейс</a>']
        else: links += ['<a href="/dashboard">Администрирование</a>']
        links += ['<a href="/notifications">Уведомления</a>', '<a href="/logout">Выйти</a>']
    else:
        links += ['<a href="/login">Войти</a>']
    return '<nav class="nav">' + ''.join(links) + '</nav>'


def page(title, body, user=None):
    role_badge = ""
    if user:
        role_names = {"admin":"Администратор", "company":"Компания", "student":"Студент"}
        role_badge = f'<div class="userbox"><b>{esc(user["full_name"])}</b><span>{role_names.get(user["role"], user["role"])}</span></div>'
    return f"""<!doctype html><html lang='ru'><head><meta charset='utf-8'><meta name='viewport' content='width=device-width,initial-scale=1'>
<title>{esc(title)} — Витрина ИТ-проектов</title><link rel='stylesheet' href='/static/style.css'></head>
<body><header><div class='brand'><div class='logo'>ИТ</div><div><strong>Витрина ИТ-проектов</strong><small>Уфимский университет науки и технологий</small></div></div>{role_badge}</header>{nav(user)}<main>{body}</main><footer>АИС «Витрина ИТ-проектов» · УУНиТ · 2026</footer></body></html>"""


class Handler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        print("[%s] %s" % (self.log_date_time_string(), fmt % args))

    def current_user(self):
        raw = self.headers.get("Cookie", "")
        c = cookies.SimpleCookie(); c.load(raw)
        sid = c.get("sid")
        if not sid or sid.value not in SESSIONS:
            return None
        uid = SESSIONS[sid.value]
        conn = db(); row = conn.execute("SELECT * FROM users WHERE id=?", (uid,)).fetchone(); conn.close(); return row

    def send_html(self, content, status=200, headers=None):
        data = content.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        if headers:
            for k,v in headers.items(): self.send_header(k,v)
        self.end_headers(); self.wfile.write(data)

    def redirect(self, url, cookie=None):
        self.send_response(303); self.send_header("Location", url)
        if cookie: self.send_header("Set-Cookie", cookie)
        self.end_headers()

    def require(self, roles=None):
        user = self.current_user()
        if not user:
            self.redirect("/login"); return None
        if roles and user["role"] not in roles:
            self.send_html(page("Нет доступа", "<div class='panel'><h1>Нет доступа</h1><p>Для этого действия недостаточно прав.</p></div>", user), 403); return None
        return user

    def do_GET(self):
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path
        qs = urllib.parse.parse_qs(parsed.query)
        user = self.current_user()
        if path.startswith("/static/"):
            fp = BASE_DIR / path.lstrip("/")
            if fp.exists():
                data=fp.read_bytes(); self.send_response(200); self.send_header("Content-Type","text/css; charset=utf-8"); self.send_header("Content-Length",str(len(data))); self.end_headers(); self.wfile.write(data)
            else: self.send_error(404)
            return
        if path == "/": return self.home(user, qs)
        if path == "/login": return self.login_page(user)
        if path == "/logout":
            raw=self.headers.get("Cookie",""); c=cookies.SimpleCookie(); c.load(raw); sid=c.get("sid")
            if sid: SESSIONS.pop(sid.value,None)
            return self.redirect("/", "sid=; Path=/; Max-Age=0")
        if path == "/projects": return self.projects(user, qs)
        if path == "/dashboard": return self.dashboard(user)
        if path == "/notifications": return self.notifications(user)
        if path == "/my-projects": return self.my_projects(user)
        if path == "/case/new": return self.case_form(user)
        if path.startswith("/case/"):
            try: cid=int(path.split("/")[2]); return self.case_detail(user,cid)
            except: pass
        if path.startswith("/project/"):
            try: pid=int(path.split("/")[2]); return self.project_detail(user,pid)
            except: pass
        self.send_error(404)

    def do_POST(self):
        path = urllib.parse.urlparse(self.path).path
        if path == "/login": return self.login_submit()
        if path == "/profile": return self.profile_save()
        if path == "/case/new": return self.case_create()
        if path.startswith("/case/") and path.endswith("/apply"):
            try: return self.case_apply(int(path.split("/")[2]))
            except: pass
        if path.startswith("/case/") and path.endswith("/favorite"):
            try: return self.favorite_toggle(int(path.split("/")[2]))
            except: pass
        if path.startswith("/application/") and path.endswith("/update"):
            try: return self.application_update(int(path.split("/")[2]))
            except: pass
        if path == "/project/new": return self.project_create()
        if path.startswith("/admin/case/"):
            try: return self.admin_case_status(int(path.split("/")[3]))
            except: pass
        self.send_error(404)

    def home(self, user, qs):
        q = (qs.get("q") or [""])[0].strip()
        direction=(qs.get("direction") or [""])[0]
        reward=(qs.get("reward") or [""])[0]
        conn=db()
        sql="""SELECT c.*, co.name company_name FROM cases c JOIN companies co ON co.id=c.company_id WHERE c.status='Опубликован'"""
        args=[]
        if q: sql += " AND (c.title LIKE ? OR c.short_description LIKE ? OR c.technologies LIKE ?)"; args += [f"%{q}%"]*3
        if direction: sql += " AND c.direction=?"; args.append(direction)
        if reward: sql += " AND c.reward_type=?"; args.append(reward)
        sql += " ORDER BY c.created_at DESC"
        rows=conn.execute(sql,args).fetchall()
        dirs=[r[0] for r in conn.execute("SELECT DISTINCT direction FROM cases WHERE status='Опубликован' ORDER BY direction").fetchall()]
        conn.close()
        cards="".join(self.case_card(r) for r in rows) or "<div class='empty'>Подходящих кейсов не найдено.</div>"
        opts="<option value=''>Все направления</option>"+"".join(f"<option {'selected' if d==direction else ''}>{esc(d)}</option>" for d in dirs)
        rewards=["Образовательный","Конкурсный","С вознаграждением","Иное вознаграждение"]
        ropts="<option value=''>Любой тип</option>"+"".join(f"<option {'selected' if r==reward else ''}>{r}</option>" for r in rewards)
        body=f"""<section class='hero'><div><h1>Реальные ИТ-кейсы от компаний</h1><p>Выбирайте проекты, собирайте команды, получайте опыт, отзывы, призы и предложения о стажировке.</p></div><div class='hero-stat'><b>{len(rows)}</b><span>доступных кейсов</span></div></section>
        <form class='filters' method='get'><input name='q' value='{esc(q)}' placeholder='Поиск по названию или технологиям'><select name='direction'>{opts}</select><select name='reward'>{ropts}</select><button>Найти</button></form>
        <section class='grid'>{cards}</section>"""
        self.send_html(page("Витрина кейсов",body,user))

    def case_card(self,r):
        reward = r["reward_type"]
        if r["prize_fund"]: reward += " · " + money(r["prize_fund"])
        elif r["reward_amount"]: reward += " · " + money(r["reward_amount"])
        return f"""<article class='card'><div class='tags'><span>{esc(r['direction'])}</span><span>{esc(r['difficulty'])}</span></div><h3><a href='/case/{r['id']}'>{esc(r['title'])}</a></h3><div class='company'>{esc(r['company_name'])}</div><p>{esc(r['short_description'])}</p><div class='tech'>{esc(r['technologies'])}</div><div class='card-bottom'><b>{esc(reward)}</b><span>до {esc(r['deadline'] or 'без срока')}</span></div></article>"""

    def login_page(self,user):
        if user: return self.redirect("/dashboard")
        body="""<div class='auth panel'><h1>Вход</h1><form method='post' action='/login'><label>Логин<input name='username' required></label><label>Пароль<input type='password' name='password' required></label><button>Войти</button></form><div class='demo'><b>Демо-аккаунты</b><p>admin / Admin12345!</p><p>company / Company123!</p><p>student01 / Student123!</p></div></div>"""
        self.send_html(page("Вход",body,None))

    def login_submit(self):
        form=parse_form(self); conn=db(); u=conn.execute("SELECT * FROM users WHERE username=?",(form.get("username",""),)).fetchone(); conn.close()
        if not u or not verify_password(form.get("password",""),u["password"]):
            return self.send_html(page("Ошибка входа","<div class='panel'><h1>Неверный логин или пароль</h1><a class='button' href='/login'>Повторить</a></div>"),401)
        sid=secrets.token_urlsafe(24); SESSIONS[sid]=u["id"]; self.redirect("/dashboard",f"sid={sid}; Path=/; HttpOnly; SameSite=Lax")

    def case_detail(self,user,cid):
        conn=db(); r=conn.execute("SELECT c.*,co.name company_name,co.description company_description,co.website FROM cases c JOIN companies co ON co.id=c.company_id WHERE c.id=?",(cid,)).fetchone()
        if not r: conn.close(); return self.send_error(404)
        applied=False; fav=False
        if user and user["role"]=="student":
            applied=bool(conn.execute("SELECT 1 FROM applications WHERE case_id=? AND student_id=?",(cid,user["id"])).fetchone())
            fav=bool(conn.execute("SELECT 1 FROM favorites WHERE case_id=? AND student_id=?",(cid,user["id"])).fetchone())
        conn.close()
        reward = r["reward_details"] or r["reward_type"]
        actions=""
        if user and user["role"]=="student":
            actions += f"<form method='post' action='/case/{cid}/favorite' class='inline'><button class='secondary'>{'Убрать из избранного' if fav else 'В избранное'}</button></form>"
            if applied: actions += "<span class='success'>Заявка уже подана</span>"
            else: actions += f"""<form method='post' action='/case/{cid}/apply' class='applybox'><textarea name='message' placeholder='Коротко расскажите, почему хотите выполнить проект'></textarea><input name='portfolio_url' placeholder='Ссылка на портфолио / GitHub'><button>Подать заявку</button></form>"""
        elif not user: actions="<a class='button' href='/login'>Войти и подать заявку</a>"
        body=f"""<a class='back' href='/'>← К витрине</a><div class='detail panel'><div class='tags'><span>{esc(r['direction'])}</span><span>{esc(r['difficulty'])}</span><span>{esc(r['participation_format'])}</span><span>{esc(r['work_format'])}</span></div><h1>{esc(r['title'])}</h1><div class='company big'>{esc(r['company_name'])}</div><p class='lead'>{esc(r['short_description'])}</p>
        <div class='facts'><div><b>Срок</b><span>{esc(r['deadline'] or 'не указан')}</span></div><div><b>Команда</b><span>до {r['team_size']} чел.</span></div><div><b>Вознаграждение</b><span>{esc(reward)}</span></div><div><b>Статус</b><span>{esc(r['status'])}</span></div></div>
        <h2>Описание задачи</h2><p>{esc(r['description'])}</p><h2>Технологии</h2><p>{esc(r['technologies'])}</p><h2>Требования</h2><p>{esc(r['requirements'])}</p><h2>Критерии оценки</h2><p>{esc(r['evaluation'])}</p><h2>Права на результат</h2><p>{esc(r['rights_mode'])}</p>{'<p class="warning">Проект требует соглашения о конфиденциальности (NDA).</p>' if r['nda_required'] else ''}<h2>Компания</h2><p>{esc(r['company_description'])}</p>{actions}</div>"""
        self.send_html(page(r["title"],body,user))

    def case_apply(self,cid):
        user=self.require(["student"])
        if not user: return
        form=parse_form(self); conn=db()
        try:
            conn.execute("INSERT INTO applications(case_id,student_id,message,portfolio_url,status,project_status,created_at) VALUES (?,?,?,?,?,?,?)",(cid,user["id"],form.get("message",""),form.get("portfolio_url",""),"Подана","Заявка",now()))
            owner=conn.execute("SELECT co.owner_user_id FROM cases c JOIN companies co ON co.id=c.company_id WHERE c.id=?",(cid,)).fetchone()
            if owner: conn.execute("INSERT INTO notifications(user_id,text,created_at) VALUES (?,?,?)",(owner[0],f"Новая заявка от {user['full_name']} на кейс #{cid}",now()))
            conn.commit()
        except sqlite3.IntegrityError: pass
        conn.close(); self.redirect(f"/case/{cid}")

    def favorite_toggle(self,cid):
        user=self.require(["student"])
        if not user: return
        conn=db(); row=conn.execute("SELECT id FROM favorites WHERE student_id=? AND case_id=?",(user["id"],cid)).fetchone()
        if row: conn.execute("DELETE FROM favorites WHERE id=?",(row[0],))
        else: conn.execute("INSERT INTO favorites(student_id,case_id) VALUES (?,?)",(user["id"],cid))
        conn.commit(); conn.close(); self.redirect(f"/case/{cid}")

    def projects(self,user,qs):
        q=(qs.get("q") or [""])[0].strip(); conn=db()
        sql="SELECT p.*,u.full_name,u.skills,u.institute,u.program FROM student_projects p JOIN users u ON u.id=p.student_id WHERE p.status='Опубликован'"; args=[]
        if q: sql += " AND (p.title LIKE ? OR p.technologies LIKE ? OR p.direction LIKE ? OR u.full_name LIKE ?)"; args += [f"%{q}%"]*4
        sql += " ORDER BY p.created_at DESC"; rows=conn.execute(sql,args).fetchall(); conn.close()
        cards="".join(f"""<article class='card'><div class='tags'><span>{esc(r['direction'])}</span></div><h3><a href='/project/{r['id']}'>{esc(r['title'])}</a></h3><div class='company'>{esc(r['full_name'])}</div><p>{esc(r['short_description'])}</p><div class='tech'>{esc(r['technologies'])}</div><div class='card-bottom'><b>{esc(r['needs'] or 'Открытый проект')}</b></div></article>""" for r in rows) or "<div class='empty'>Проекты не найдены.</div>"
        body=f"""<section class='hero'><div><h1>Проекты студентов</h1><p>Готовые разработки, pet-проекты, хакатоны и исследовательские работы. Компании могут находить команды и приглашать студентов к сотрудничеству.</p></div></section><form class='filters' method='get'><input name='q' value='{esc(q)}' placeholder='Поиск по проектам, технологиям или автору'><button>Найти</button></form><section class='grid'>{cards}</section>"""
        self.send_html(page("Проекты студентов",body,user))

    def project_detail(self,user,pid):
        conn=db(); r=conn.execute("SELECT p.*,u.full_name,u.skills,u.institute,u.program,u.github FROM student_projects p JOIN users u ON u.id=p.student_id WHERE p.id=?",(pid,)).fetchone(); conn.close()
        if not r: return self.send_error(404)
        links="".join(f"<a class='button secondary' target='_blank' href='{esc(url)}'>{label}</a>" for label,url in [("Репозиторий",r['repo_url']),("Демо",r['demo_url']),("Презентация",r['presentation_url'])] if url)
        body=f"""<a class='back' href='/projects'>← К проектам</a><div class='detail panel'><div class='tags'><span>{esc(r['direction'])}</span></div><h1>{esc(r['title'])}</h1><div class='company big'>{esc(r['full_name'])} · {esc(r['institute'])}</div><p class='lead'>{esc(r['short_description'])}</p><h2>Описание</h2><p>{esc(r['description'])}</p><h2>Технологии</h2><p>{esc(r['technologies'])}</p><h2>Автор открыт к предложениям</h2><p>{esc(r['needs'] or 'не указано')}</p><div class='actions'>{links}</div></div>"""
        self.send_html(page(r["title"],body,user))

    def dashboard(self,user):
        user=self.require()
        if not user: return
        if user["role"]=="student": return self.student_dashboard(user)
        if user["role"]=="company": return self.company_dashboard(user)
        return self.admin_dashboard(user)

    def student_dashboard(self,user):
        conn=db(); apps=conn.execute("SELECT a.*,c.title,c.direction,c.reward_type FROM applications a JOIN cases c ON c.id=a.case_id WHERE a.student_id=? ORDER BY a.created_at DESC",(user["id"],)).fetchall()
        favs=conn.execute("SELECT c.*,co.name company_name FROM favorites f JOIN cases c ON c.id=f.case_id JOIN companies co ON co.id=c.company_id WHERE f.student_id=?",(user["id"],)).fetchall(); conn.close()
        rows="".join(f"<tr><td><a href='/case/{a['case_id']}'>{esc(a['title'])}</a></td><td>{esc(a['status'])}</td><td>{esc(a['project_status'])}</td><td>{esc(a['score'] if a['score'] is not None else '—')}</td><td>{esc(a['place'] or '—')}</td></tr>" for a in apps) or "<tr><td colspan='5'>Заявок пока нет</td></tr>"
        favcards="".join(self.case_card(r) for r in favs) or "<div class='empty'>В избранном пока нет кейсов.</div>"
        body=f"""<section class='hero small'><div><h1>Личный кабинет студента</h1><p>{esc(user['full_name'])} · {esc(user['group_name'])}</p></div></section><div class='two'><div class='panel'><h2>Профиль</h2><form method='post' action='/profile'><label>ФИО<input name='full_name' value='{esc(user['full_name'])}'></label><label>Институт<input name='institute' value='{esc(user['institute'])}'></label><label>Направление<input name='program' value='{esc(user['program'])}'></label><label>Курс<input name='course' value='{esc(user['course'])}'></label><label>Группа<input name='group_name' value='{esc(user['group_name'])}'></label><label>Компетенции<input name='skills' value='{esc(user['skills'])}'></label><label>GitHub<input name='github' value='{esc(user['github'])}'></label><label>О себе<textarea name='bio'>{esc(user['bio'])}</textarea></label><button>Сохранить</button></form></div><div class='panel'><h2>Мои заявки</h2><div class='tablewrap'><table><tr><th>Кейс</th><th>Решение</th><th>Этап</th><th>Оценка</th><th>Место</th></tr>{rows}</table></div><p><a class='button' href='/my-projects'>Мои собственные проекты</a></p></div></div><h2>Избранные кейсы</h2><section class='grid'>{favcards}</section>"""
        self.send_html(page("Личный кабинет",body,user))

    def profile_save(self):
        user=self.require(["student"])
        if not user: return
        f=parse_form(self); conn=db(); conn.execute("UPDATE users SET full_name=?,institute=?,program=?,course=?,group_name=?,skills=?,github=?,bio=? WHERE id=?",(f.get('full_name',''),f.get('institute',''),f.get('program',''),f.get('course',''),f.get('group_name',''),f.get('skills',''),f.get('github',''),f.get('bio',''),user['id'])); conn.commit(); conn.close(); self.redirect('/dashboard')

    def my_projects(self,user):
        user=self.require(["student"])
        if not user: return
        conn=db(); rows=conn.execute("SELECT * FROM student_projects WHERE student_id=? ORDER BY created_at DESC",(user["id"],)).fetchall(); conn.close()
        cards="".join(f"<article class='card'><h3><a href='/project/{r['id']}'>{esc(r['title'])}</a></h3><p>{esc(r['short_description'])}</p><div class='tech'>{esc(r['technologies'])}</div></article>" for r in rows) or "<div class='empty'>Вы ещё не публиковали проекты.</div>"
        form="""<div class='panel'><h2>Опубликовать проект</h2><form method='post' action='/project/new'><label>Название<input name='title' required></label><label>Краткое описание<input name='short_description' required></label><label>Полное описание<textarea name='description' required></textarea></label><div class='twofields'><label>Направление<input name='direction' required></label><label>Технологии<input name='technologies'></label></div><label>Репозиторий<input name='repo_url'></label><label>Демо<input name='demo_url'></label><label>Презентация<input name='presentation_url'></label><label>Что вы ищете<input name='needs' placeholder='Например: наставника, компанию, стажировку'></label><button>Опубликовать</button></form></div>"""
        self.send_html(page("Мои проекты",f"<h1>Мои проекты</h1><section class='grid'>{cards}</section>{form}",user))

    def project_create(self):
        user=self.require(["student"])
        if not user: return
        f=parse_form(self); conn=db(); conn.execute("INSERT INTO student_projects(student_id,title,short_description,description,direction,technologies,repo_url,demo_url,presentation_url,needs,status,created_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",(user['id'],f.get('title',''),f.get('short_description',''),f.get('description',''),f.get('direction',''),f.get('technologies',''),f.get('repo_url',''),f.get('demo_url',''),f.get('presentation_url',''),f.get('needs',''),'Опубликован',now())); conn.commit(); conn.close(); self.redirect('/my-projects')

    def company_dashboard(self,user):
        conn=db(); co=conn.execute("SELECT * FROM companies WHERE owner_user_id=?",(user['id'],)).fetchone()
        cases=conn.execute("SELECT * FROM cases WHERE company_id=? ORDER BY created_at DESC",(co['id'],)).fetchall() if co else []
        apps=conn.execute("""SELECT a.*,c.title,u.full_name,u.skills,u.group_name FROM applications a JOIN cases c ON c.id=a.case_id JOIN users u ON u.id=a.student_id WHERE c.company_id=? ORDER BY a.created_at DESC""",(co['id'],)).fetchall() if co else []
        conn.close()
        case_rows="".join(f"<tr><td><a href='/case/{c['id']}'>{esc(c['title'])}</a></td><td>{esc(c['status'])}</td><td>{esc(c['reward_type'])}</td><td>{esc(c['deadline'])}</td></tr>" for c in cases) or "<tr><td colspan='4'>Кейсов пока нет</td></tr>"
        app_rows=""
        for a in apps:
            app_rows += f"""<tr><td>{esc(a['title'])}</td><td><b>{esc(a['full_name'])}</b><br><small>{esc(a['group_name'])} · {esc(a['skills'])}</small></td><td>{esc(a['message'])}</td><td><form class='compact' method='post' action='/application/{a['id']}/update'><select name='status'>{''.join(f'<option {"selected" if s==a["status"] else ""}>{s}</option>' for s in ['Подана','Принята','Отклонена','Собеседование'])}</select><select name='project_status'>{''.join(f'<option {"selected" if s==a["project_status"] else ""}>{s}</option>' for s in ['Заявка','Отбор','Принята','Выполняется','Представлен результат','На проверке','Требуется доработка','Выполнен','Завершён'])}</select><input name='score' type='number' min='0' max='100' value='{esc(a['score'] if a['score'] is not None else '')}' placeholder='Оценка'><input name='place' value='{esc(a['place'])}' placeholder='Место/номинация'><textarea name='review' placeholder='Отзыв'>{esc(a['review'])}</textarea><select name='payment_status'>{''.join(f'<option {"selected" if s==a["payment_status"] else ""}>{s}</option>' for s in ['Не предусмотрена','Ожидается','Подтверждена','Произведена'])}</select><button>Сохранить</button></form></td></tr>"""
        if not app_rows: app_rows="<tr><td colspan='4'>Заявок пока нет</td></tr>"
        body=f"""<section class='hero small'><div><h1>Кабинет компании</h1><p>{esc(co['name'] if co else user['full_name'])}</p></div><a class='button' href='/case/new'>+ Разместить кейс</a></section><div class='panel'><h2>Мои кейсы</h2><div class='tablewrap'><table><tr><th>Кейс</th><th>Статус</th><th>Тип</th><th>Срок</th></tr>{case_rows}</table></div></div><div class='panel'><h2>Заявки студентов</h2><div class='tablewrap'><table><tr><th>Кейс</th><th>Студент</th><th>Сообщение</th><th>Управление</th></tr>{app_rows}</table></div></div>"""
        self.send_html(page("Кабинет компании",body,user))

    def case_form(self,user):
        user=self.require(["company"])
        if not user: return
        body="""<a class='back' href='/dashboard'>← Назад</a><div class='panel'><h1>Новый ИТ-кейс</h1><form method='post' action='/case/new'><label>Название<input name='title' required></label><label>Краткое описание<input name='short_description' required></label><label>Полное техническое задание<textarea name='description' required></textarea></label><div class='twofields'><label>Направление<input name='direction' placeholder='Например: Computer Vision' required></label><label>Технологии<input name='technologies' placeholder='Python, PyTorch, Docker'></label></div><div class='twofields'><label>Сложность<select name='difficulty'><option>Начальный</option><option selected>Средний</option><option>Высокий</option></select></label><label>Участие<select name='participation_format'><option>Индивидуальный</option><option selected>Командный</option></select></label></div><div class='twofields'><label>Формат<select name='work_format'><option>Дистанционный</option><option>Очный</option><option>Смешанный</option></select></label><label>Макс. участников<input name='team_size' type='number' value='4'></label></div><label>Срок<input name='deadline' type='date'></label><div class='twofields'><label>Тип вознаграждения<select name='reward_type'><option>Образовательный</option><option>Конкурсный</option><option>С вознаграждением</option><option>Иное вознаграждение</option></select></label><label>Размер вознаграждения, ₽<input name='reward_amount' type='number' value='0'></label></div><label>Призовой фонд, ₽<input name='prize_fund' type='number' value='0'></label><label>Условия поощрения<textarea name='reward_details'></textarea></label><label>Требования к участникам<textarea name='requirements'></textarea></label><label>Критерии оценки<textarea name='evaluation'></textarea></label><label>Права на результат<select name='rights_mode'><option>Результаты остаются у авторов</option><option>Простая неисключительная лицензия компании</option><option>Передача исключительного права по отдельному договору</option><option>Open-source</option></select></label><label class='check'><input type='checkbox' name='nda_required' value='1'> Требуется NDA</label><button>Отправить на модерацию</button></form></div>"""
        self.send_html(page("Новый кейс",body,user))

    def case_create(self):
        user=self.require(["company"])
        if not user: return
        f=parse_form(self); conn=db(); co=conn.execute("SELECT id FROM companies WHERE owner_user_id=?",(user['id'],)).fetchone()
        if not co: conn.close(); return self.send_html(page("Ошибка","<div class='panel'><h1>Компания не зарегистрирована</h1></div>",user),400)
        vals=(co['id'],f.get('title',''),f.get('short_description',''),f.get('description',''),f.get('direction',''),f.get('technologies',''),f.get('difficulty','Средний'),f.get('participation_format','Командный'),f.get('work_format','Дистанционный'),int(f.get('team_size') or 1),f.get('deadline',''),f.get('reward_type','Образовательный'),int(f.get('reward_amount') or 0),int(f.get('prize_fund') or 0),f.get('reward_details',''),f.get('requirements',''),f.get('evaluation',''),f.get('rights_mode','Результаты остаются у авторов'),1 if f.get('nda_required') else 0,'На модерации',now())
        conn.execute("""INSERT INTO cases(company_id,title,short_description,description,direction,technologies,difficulty,participation_format,work_format,team_size,deadline,reward_type,reward_amount,prize_fund,reward_details,requirements,evaluation,rights_mode,nda_required,status,created_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",vals)
        admins=conn.execute("SELECT id FROM users WHERE role='admin'").fetchall()
        for a in admins: conn.execute("INSERT INTO notifications(user_id,text,created_at) VALUES (?,?,?)",(a['id'],f"Новый кейс «{f.get('title','')}» ожидает модерации",now()))
        conn.commit(); conn.close(); self.redirect('/dashboard')

    def application_update(self,aid):
        user=self.require(["company"])
        if not user: return
        f=parse_form(self); conn=db()
        own=conn.execute("""SELECT a.student_id,a.case_id,c.title FROM applications a JOIN cases c ON c.id=a.case_id JOIN companies co ON co.id=c.company_id WHERE a.id=? AND co.owner_user_id=?""",(aid,user['id'])).fetchone()
        if not own: conn.close(); return self.send_error(403)
        score=f.get('score','').strip(); score=int(score) if score else None
        conn.execute("UPDATE applications SET status=?,project_status=?,score=?,place=?,review=?,payment_status=? WHERE id=?",(f.get('status','Подана'),f.get('project_status','Заявка'),score,f.get('place',''),f.get('review',''),f.get('payment_status','Не предусмотрена'),aid))
        conn.execute("INSERT INTO notifications(user_id,text,created_at) VALUES (?,?,?)",(own['student_id'],f"Обновлён статус по кейсу «{own['title']}»: {f.get('project_status','')}",now()))
        conn.commit(); conn.close(); self.redirect('/dashboard')

    def admin_dashboard(self,user):
        conn=db(); stats={}
        stats['users']=conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]; stats['companies']=conn.execute("SELECT COUNT(*) FROM companies").fetchone()[0]; stats['cases']=conn.execute("SELECT COUNT(*) FROM cases").fetchone()[0]; stats['apps']=conn.execute("SELECT COUNT(*) FROM applications").fetchone()[0]; stats['projects']=conn.execute("SELECT COUNT(*) FROM student_projects").fetchone()[0]; stats['prize']=conn.execute("SELECT COALESCE(SUM(prize_fund+reward_amount),0) FROM cases").fetchone()[0]
        pending=conn.execute("SELECT c.*,co.name company_name FROM cases c JOIN companies co ON co.id=c.company_id WHERE c.status='На модерации' ORDER BY c.created_at DESC").fetchall()
        dirs=conn.execute("SELECT direction,COUNT(*) n FROM cases GROUP BY direction ORDER BY n DESC").fetchall(); conn.close()
        p_rows="".join(f"<tr><td>{esc(r['title'])}</td><td>{esc(r['company_name'])}</td><td>{esc(r['direction'])}</td><td><form class='inline' method='post' action='/admin/case/{r['id']}'><button name='status' value='Опубликован'>Опубликовать</button><button class='danger' name='status' value='Отклонён'>Отклонить</button></form></td></tr>" for r in pending) or "<tr><td colspan='4'>Нет кейсов на модерации</td></tr>"
        chart="".join(f"<div class='barrow'><span>{esc(r['direction'])}</span><div class='bar' style='width:{min(100,r['n']*18)}%'></div><b>{r['n']}</b></div>" for r in dirs)
        body=f"""<section class='hero small'><div><h1>Администрирование</h1><p>Сводная аналитика и модерация контента.</p></div></section><section class='stats'><div><b>{stats['users']}</b><span>пользователей</span></div><div><b>{stats['companies']}</b><span>компаний</span></div><div><b>{stats['cases']}</b><span>кейсов</span></div><div><b>{stats['apps']}</b><span>заявок</span></div><div><b>{stats['projects']}</b><span>студенческих проектов</span></div><div><b>{money(stats['prize'])}</b><span>заявлено наград</span></div></section><div class='two'><div class='panel'><h2>Кейсы на модерации</h2><div class='tablewrap'><table><tr><th>Кейс</th><th>Компания</th><th>Направление</th><th>Действие</th></tr>{p_rows}</table></div></div><div class='panel'><h2>Кейсы по направлениям</h2>{chart}</div></div>"""
        self.send_html(page("Администрирование",body,user))

    def admin_case_status(self,cid):
        user=self.require(["admin"])
        if not user: return
        f=parse_form(self); status=f.get('status','На модерации'); conn=db(); owner=conn.execute("SELECT co.owner_user_id,c.title FROM cases c JOIN companies co ON co.id=c.company_id WHERE c.id=?",(cid,)).fetchone(); conn.execute("UPDATE cases SET status=? WHERE id=?",(status,cid))
        if owner: conn.execute("INSERT INTO notifications(user_id,text,created_at) VALUES (?,?,?)",(owner['owner_user_id'],f"Кейс «{owner['title']}»: статус изменён на «{status}»",now()))
        conn.commit(); conn.close(); self.redirect('/dashboard')

    def notifications(self,user):
        user=self.require()
        if not user: return
        conn=db(); rows=conn.execute("SELECT * FROM notifications WHERE user_id=? ORDER BY created_at DESC",(user['id'],)).fetchall(); conn.execute("UPDATE notifications SET is_read=1 WHERE user_id=?",(user['id'],)); conn.commit(); conn.close()
        items="".join(f"<div class='notice'><span>{esc(r['created_at'])}</span><p>{esc(r['text'])}</p></div>" for r in rows) or "<div class='empty'>Уведомлений пока нет.</div>"
        self.send_html(page("Уведомления",f"<h1>Уведомления</h1><div class='panel'>{items}</div>",user))


if __name__ == "__main__":
    init_db()
    print(f"Витрина ИТ-проектов запущена: http://{HOST}:{PORT}")
    print("Для остановки нажмите Ctrl+C")
    ThreadingHTTPServer((HOST, PORT), Handler).serve_forever()

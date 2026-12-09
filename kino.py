import os, re, uuid, json, sqlite3, secrets
from datetime import timedelta
from functools import wraps
from urllib.parse import quote
from flask import (Flask, request, session, redirect, g, render_template,
                   jsonify, send_from_directory, abort, flash)
from jinja2 import DictLoader
from werkzeug.security import generate_password_hash, check_password_hash

BASE = os.path.dirname(os.path.abspath(__file__))
DB = os.path.join(BASE, 'cpm_market.db')
UP = os.path.join(BASE, 'uploads')
os.makedirs(UP, exist_ok=True)
ALLOWED = {'.jpg', '.jpeg', '.png', '.webp', '.gif'}
CONTACT_PHONE = '985250477'
KINDS = ('car', 'acc', 'coins')

app = Flask(__name__)
app.secret_key = os.environ.get('SECRET_KEY', 'cpm-market-change-this-secret-2026')
app.permanent_session_lifetime = timedelta(days=365)
app.config['MAX_CONTENT_LENGTH'] = 60 * 1024 * 1024

# ------------------------------------------------------------ DATABASE
SCHEMA = """
CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL, email TEXT UNIQUE NOT NULL, phone TEXT NOT NULL, password TEXT NOT NULL, recovery TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS items(id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER NOT NULL, kind TEXT, title TEXT, descr TEXT, price INTEGER, phone TEXT, whatsapp TEXT, photos TEXT, views INTEGER DEFAULT 0);
CREATE TABLE IF NOT EXISTS likes(user_id INTEGER, item_id INTEGER, PRIMARY KEY(user_id, item_id));
CREATE TABLE IF NOT EXISTS messages(id INTEGER PRIMARY KEY AUTOINCREMENT, sender INTEGER, receiver INTEGER, text TEXT, seen INTEGER DEFAULT 0);
CREATE TABLE IF NOT EXISTS notifs(id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER, text TEXT, link TEXT, seen INTEGER DEFAULT 0);
"""
with sqlite3.connect(DB) as _c:
    _c.executescript(SCHEMA)


def db():
    if 'db' not in g:
        g.db = sqlite3.connect(DB)
        g.db.row_factory = sqlite3.Row
    return g.db


@app.teardown_appcontext
def close_db(e):
    d = g.pop('db', None)
    if d:
        d.close()


def q(sql, args=(), one=False):
    rows = db().execute(sql, args).fetchall()
    if one:
        return rows[0] if rows else None
    return rows


def ex(sql, args=()):
    c = db().execute(sql, args)
    db().commit()
    return c.lastrowid


def notify(uid, text, link=''):
    ex('INSERT INTO notifs(user_id,text,link) VALUES(?,?,?)', (uid, text, link))


ITEM_SQL = """SELECT i.*, u.name AS uname,
 (SELECT COUNT(*) FROM likes l WHERE l.item_id=i.id) AS lc,
 (SELECT COUNT(*) FROM likes l WHERE l.item_id=i.id AND l.user_id=?) AS liked
 FROM items i JOIN users u ON u.id=i.user_id"""

# ------------------------------------------------------------ LANGUAGES
T = {
 'tg': {
  'slogan': 'Бозори боэътимоди Car Parking Multiplayer',
  'hero_t': 'Бозори Car Parking Multiplayer', 'hero_s': 'Мошин, аккаунт ва пули бозиро харед ё фурӯшед',
  'buy': 'Харид кардан', 'hot': 'Маҳсулоти маъмул', 'all': 'Ҳама',
  'register': 'Бақайдгирӣ', 'login': 'Ворид шудан', 'logout': 'Аз ҳисоб баромадан', 'forgot': 'Рамзро фаромӯш кардед?',
  'name': 'Ном', 'email': 'Почтаи электронӣ', 'phone': 'Рақами телефон', 'whatsapp': 'Рақами WhatsApp',
  'password': 'Рамз (камаш 8 аломат)', 'password2': 'Рамзро такрор кунед', 'pw': 'Рамз',
  'have_acc': 'Ҳисоб доред?', 'no_acc': 'Ҳисоб надоред?',
  'home': 'Асосӣ', 'fav': 'Писандидаҳо', 'chat': 'Чат', 'profile': 'Профил', 'search': 'Ҷустуҷӯ', 'notifs': 'Огоҳиҳо',
  'search_ph': 'Ҷустуҷӯ (масалан: BMW)', 'no_notifs': 'Огоҳӣ нест',
  'k_car': 'Мошинҳо', 'k_acc': 'Аккаунт', 'k_coins': 'Пули бозӣ',
  'empty': 'Ҳоло ҳеҷ чиз нест', 'info': 'Маълумот', 'order': 'Заказ', 'somoni': 'сомонӣ',
  'avail': 'Дар дастрас', 'seller': 'Фурӯшанда', 'game': 'Бозӣ', 'ptype': 'Навъи маҳсулот',
  'descr_t': 'Тавсифи маҳсулот', 'product': 'Маҳсулот',
  'views': 'Тамошо', 'likes': 'Лайкҳо', 'items_cnt': 'Эълонҳо', 'my_items': 'Эълонҳои ман',
  'contacts': 'Тамос', 'call': 'Занг задан', 'open_chat': 'Дар чат навиштан',
  'settings': 'Танзимот', 'contact_us': 'Бо мо тамос гиред', 'language': 'Забон', 'back': 'Бозгашт',
  'sell_what': 'Чӣ фурӯхтан мехоҳед?', 'sk_car': 'Мошини ман', 'sk_acc': 'Аккаунти ман', 'sk_coins': 'Тангаҳои ман (пул)',
  's_photos': 'Аксҳоро интихоб кунед (аз 1 то 8)', 's_title': 'Модели мошинро нависед',
  's_price': 'Нархро нависед (сомонӣ)', 's_descr': 'Тавсиф нависед', 's_contacts': 'Рақамҳои тамос (ҳатмӣ)',
  'cont': 'Идома додан', 'publish': 'Эълон ҷойгир кардан', 'add_photos': '+ Акс илова кардан',
  'e_name': 'Номро нависед (аз 2 ҳарф)', 'e_email': 'Почтаи электрониро дуруст нависед',
  'e_used': 'Ин почта аллакай бақайд шудааст', 'e_pw': 'Рамз камаш 8 аломат бошад',
  'e_pw2': 'Рамзҳо мувофиқ нестанд', 'e_login': 'Почта ё рамз нодуруст аст',
  'e_photos': 'Аз 1 то 8 акс лозим аст', 'e_title': 'Моделро нависед', 'e_price': 'Нархро нависед',
  'e_phone': 'Рақами телефонро дуруст нависед', 'e_wa': 'Рақами WhatsApp-ро дуруст нависед',
  'e_rec': 'Маълумот нодуруст аст',
  'welcome': 'Хуш омадед!', 'published': 'Эълон нашр шуд!', 'deleted': 'Эълон нест шуд',
  'liked': 'Ба писандидаҳо илова шуд', 'unliked': 'Аз писандидаҳо дур шуд',
  'login_first': 'Аввал ворид шавед', 'own_item': 'Ин эълони шумост', 'confirm': 'Дар ҳақиқат нест кунам?',
  'delete': 'Нест кардан', 'newmsg': 'Паёми нав 💬', 'newnotif': 'Огоҳии нав 🔔', 'pw_ok': 'Рамз иваз шуд. Ворид шавед',
  'rec_title': 'Рамзи барқарорсозӣ', 'rec_text': 'Ин рамзро ҳатман нависед ё сурат гиред! Агар телефон ё сайт гум шавад, бо ҳамин рамз ба ҳисоби худ медароед. Он дигар нишон дода намешавад.',
  'rec_hint': 'Баъд аз бақайдгирӣ рамзи барқарорсозӣ медиҳем. Онро нигоҳ доред.',
  'rec_go': 'Нависам, идома', 'rec_code': 'Рамзи барқарорсозӣ', 'new_pw': 'Рамзи нав (камаш 8 аломат)',
  'forgot_t': 'Барқарор кардани ҳисоб', 'reset': 'Рамзро иваз кардан',
  'no_chats': 'Ҳоло гуфтугӯ надоред', 'type_msg': 'Паём нависед...', 'chats_cnt': 'Шумораи чатҳо',
  'n_welcome': 'Ба CPM Market хуш омадед! 🎉', 'n_like': '{u} эълони «{t}»-ро писандид ❤️',
  'n_order': '{u} барои «{t}» заказ дод 🛒',
  'wa_car': 'Салом! Ман мошини шуморо дар CPM Market дидам: «{t}» ({p} сомонӣ). Ин мошинро мехарам.',
  'wa_acc': 'Салом! Ман аккаунти шуморо дар CPM Market дидам: «{t}» ({p} сомонӣ). Ин аккаунтро мехарам.',
  'wa_coins': 'Салом! Ман эълони шуморо дар CPM Market дидам: «{t}» ({p} сомонӣ). Ин тангаҳоро мехарам.',
 },
 'ru': {
  'slogan': 'Надёжный рынок Car Parking Multiplayer',
  'hero_t': 'Рынок Car Parking Multiplayer', 'hero_s': 'Покупайте и продавайте машины, аккаунты и игровые деньги',
  'buy': 'Купить', 'hot': 'Популярные товары', 'all': 'Все',
  'register': 'Регистрация', 'login': 'Войти', 'logout': 'Выйти из аккаунта', 'forgot': 'Забыли пароль?',
  'name': 'Имя', 'email': 'Электронная почта', 'phone': 'Номер телефона', 'whatsapp': 'Номер WhatsApp',
  'password': 'Пароль (минимум 8 символов)', 'password2': 'Повторите пароль', 'pw': 'Пароль',
  'have_acc': 'Уже есть аккаунт?', 'no_acc': 'Нет аккаунта?',
  'home': 'Главная', 'fav': 'Избранное', 'chat': 'Чат', 'profile': 'Профиль', 'search': 'Поиск', 'notifs': 'Уведомления',
  'search_ph': 'Поиск (например: BMW)', 'no_notifs': 'Уведомлений нет',
  'k_car': 'Машины', 'k_acc': 'Аккаунты', 'k_coins': 'Игровые деньги',
  'empty': 'Пока ничего нет', 'info': 'Подробнее', 'order': 'Заказ', 'somoni': 'сомони',
  'avail': 'В наличии', 'seller': 'Продавец', 'game': 'Игра', 'ptype': 'Тип товара',
  'descr_t': 'Описание товара', 'product': 'Товар',
  'views': 'Просмотры', 'likes': 'Лайки', 'items_cnt': 'Объявления', 'my_items': 'Мои объявления',
  'contacts': 'Контакты', 'call': 'Позвонить', 'open_chat': 'Написать в чат',
  'settings': 'Настройки', 'contact_us': 'Связаться с нами', 'language': 'Язык', 'back': 'Назад',
  'sell_what': 'Что вы хотите продать?', 'sk_car': 'Мой автомобиль', 'sk_acc': 'Мой аккаунт', 'sk_coins': 'Мои монеты (деньги)',
  's_photos': 'Выберите фото (от 1 до 8)', 's_title': 'Напишите модель автомобиля',
  's_price': 'Укажите цену (сомони)', 's_descr': 'Напишите описание', 's_contacts': 'Контактные номера (обязательно)',
  'cont': 'Продолжить', 'publish': 'Разместить объявление', 'add_photos': '+ Добавить фото',
  'e_name': 'Введите имя (от 2 букв)', 'e_email': 'Введите правильную почту',
  'e_used': 'Эта почта уже зарегистрирована', 'e_pw': 'Пароль минимум 8 символов',
  'e_pw2': 'Пароли не совпадают', 'e_login': 'Неверная почта или пароль',
  'e_photos': 'Нужно от 1 до 8 фото', 'e_title': 'Напишите модель', 'e_price': 'Укажите цену',
  'e_phone': 'Введите правильный номер телефона', 'e_wa': 'Введите правильный номер WhatsApp',
  'e_rec': 'Данные неверны',
  'welcome': 'Добро пожаловать!', 'published': 'Объявление опубликовано!', 'deleted': 'Объявление удалено',
  'liked': 'Добавлено в избранное', 'unliked': 'Удалено из избранного',
  'login_first': 'Сначала войдите', 'own_item': 'Это ваше объявление', 'confirm': 'Точно удалить?',
  'delete': 'Удалить', 'newmsg': 'Новое сообщение 💬', 'newnotif': 'Новое уведомление 🔔', 'pw_ok': 'Пароль изменён. Войдите',
  'rec_title': 'Код восстановления', 'rec_text': 'Обязательно запишите или сфотографируйте этот код! Если телефон или сайт потеряется, по нему вы вернёте свой аккаунт. Повторно он не показывается.',
  'rec_hint': 'После регистрации выдадим код восстановления. Сохраните его.',
  'rec_go': 'Записал, продолжить', 'rec_code': 'Код восстановления', 'new_pw': 'Новый пароль (минимум 8 символов)',
  'forgot_t': 'Восстановление аккаунта', 'reset': 'Сменить пароль',
  'no_chats': 'Пока нет переписок', 'type_msg': 'Напишите сообщение...', 'chats_cnt': 'Всего чатов',
  'n_welcome': 'Добро пожаловать в CPM Market! 🎉', 'n_like': '{u} оценил(а) «{t}» ❤️',
  'n_order': '{u} сделал(а) заказ: «{t}» 🛒',
  'wa_car': 'Здравствуйте! Я увидел вашу машину в CPM Market: «{t}» ({p} сомони). Хочу купить эту машину.',
  'wa_acc': 'Здравствуйте! Я увидел ваш аккаунт в CPM Market: «{t}» ({p} сомони). Хочу купить этот аккаунт.',
  'wa_coins': 'Здравствуйте! Я увидел ваше объявление в CPM Market: «{t}» ({p} сомони). Хочу купить эти монеты.',
 },
}


def lang():
    return session.get('lang', 'tg')


def t(k, **kw):
    s = T[lang()].get(k, T['ru'].get(k, k))
    return s.format(**kw) if kw else s


MSG_KEYS = ['liked', 'unliked', 'e_photos', 'e_title', 'e_price', 'e_phone', 'e_wa', 'newmsg', 'newnotif', 'confirm']
EMAIL_RE = re.compile(r'^[^@\s]+@[^@\s]+\.[^@\s]+$')


def norm_phone(s):
    d = re.sub(r'\D', '', s or '')
    if len(d) == 9:
        d = '992' + d
    return d if 9 <= len(d) <= 15 else ''


@app.before_request
def load_user():
    g.user = None
    if session.get('uid'):
        g.user = q('SELECT id, name, email, phone FROM users WHERE id=?', (session['uid'],), True)
        if not g.user:
            session.pop('uid', None)


@app.context_processor
def ctx():
    mu = nu = 0
    if g.get('user'):
        mu = q('SELECT COUNT(*) c FROM messages WHERE receiver=? AND seen=0', (g.user['id'],), True)['c']
        nu = q('SELECT COUNT(*) c FROM notifs WHERE user_id=? AND seen=0', (g.user['id'],), True)['c']
    return dict(t=t, lang=lang(), user=g.get('user'), munread=mu, nunread=nu, css=CSS, js=JS,
                msgjson=json.dumps({k: t(k) for k in MSG_KEYS}, ensure_ascii=False),
                kn=lambda k: t('k_' + k), ki=lambda k: {'car': '🚗', 'acc': '👤', 'coins': '💰'}.get(k, '🚗'),
                back=False, landing=False, nonav=False, active='', phone=CONTACT_PHONE,
                mine=False, form={})


def login_required(f):
    @wraps(f)
    def w(*a, **k):
        if not g.user:
            flash(t('login_first'), 'err')
            return redirect('/login')
        return f(*a, **k)
    return w


R = render_template

# ------------------------------------------------------------ ROUTES
@app.route('/')
def landing():
    if g.user:
        return redirect('/home')
    return R('landing.html', landing=True)


@app.route('/lang/<l>')
def set_lang(l):
    if l in T:
        session['lang'] = l
    return redirect(request.referrer or '/')


@app.route('/uploads/<path:f>')
def uploads(f):
    return send_from_directory(UP, f)


@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        f = request.form
        name = f.get('name', '').strip()[:40]
        email = f.get('email', '').strip().lower()[:100]
        ph = norm_phone(f.get('phone', ''))
        p, p2 = f.get('password', ''), f.get('password2', '')
        err = None
        if len(name) < 2:
            err = 'e_name'
        elif not EMAIL_RE.match(email):
            err = 'e_email'
        elif not ph:
            err = 'e_phone'
        elif len(p) < 8:
            err = 'e_pw'
        elif p != p2:
            err = 'e_pw2'
        elif q('SELECT 1 FROM users WHERE email=?', (email,), True):
            err = 'e_used'
        if err:
            flash(t(err), 'err')
            return R('register.html', back=True, form=f)
        code = secrets.token_hex(4).upper()
        uid = ex('INSERT INTO users(name,email,phone,password,recovery) VALUES(?,?,?,?,?)',
                 (name, email, ph, generate_password_hash(p), generate_password_hash(code)))
        session.permanent = True
        session['uid'] = uid
        notify(uid, t('n_welcome'), '/home')
        g.user = q('SELECT id, name, email, phone FROM users WHERE id=?', (uid,), True)
        return R('recovery.html', code=code)
    return R('register.html', back=True)


@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        email = request.form.get('email', '').strip().lower()
        row = q('SELECT * FROM users WHERE email=?', (email,), True)
        if row and check_password_hash(row['password'], request.form.get('password', '')):
            session.permanent = True
            session['uid'] = row['id']
            flash(t('welcome'), 'ok')
            return redirect('/home')
        flash(t('e_login'), 'err')
        return R('login.html', back=True, form=request.form)
    return R('login.html', back=True)


@app.route('/forgot', methods=['GET', 'POST'])
def forgot():
    if request.method == 'POST':
        f = request.form
        row = q('SELECT * FROM users WHERE email=?', (f.get('email', '').strip().lower(),), True)
        code = f.get('code', '').strip().upper()
        np_ = f.get('password', '')
        if len(np_) < 8:
            flash(t('e_pw'), 'err')
        elif (row and norm_phone(f.get('phone', '')) == row['phone']
              and check_password_hash(row['recovery'], code)):
            ex('UPDATE users SET password=? WHERE id=?', (generate_password_hash(np_), row['id']))
            flash(t('pw_ok'), 'ok')
            return redirect('/login')
        else:
            flash(t('e_rec'), 'err')
        return R('forgot.html', back=True, form=f)
    return R('forgot.html', back=True)


@app.route('/logout')
def logout():
    session.pop('uid', None)
    return redirect('/')


def list_items(where='', args=(), s=''):
    rows = q(ITEM_SQL + where + ' ORDER BY i.id DESC', (g.user['id'],) + tuple(args))
    if s:
        low = s.lower()
        rows = [i for i in rows if low in (i['title'] + ' ' + (i['descr'] or '')).lower()]
    return rows


@app.route('/home')
@login_required
def home():
    k = request.args.get('k', '')
    if k in KINDS:
        items = list_items(' WHERE i.kind=?', (k,))
    else:
        k = ''
        items = list_items()
    return R('home.html', items=items, k=k, active='home')


@app.route('/search')
@login_required
def search():
    s = request.args.get('q', '').strip()
    items = list_items(s=s) if s else []
    return R('search.html', items=items, s=s, back=True)


@app.route('/add', methods=['GET', 'POST'])
@login_required
def add():
    if request.method == 'POST':
        f = request.form
        kind = f.get('kind', 'car')
        if kind not in KINDS:
            kind = 'car'
        files = [x for x in request.files.getlist('photos')
                 if x and x.filename and os.path.splitext(x.filename)[1].lower() in ALLOWED]
        title = f.get('title', '').strip()[:80]
        descr = f.get('descr', '').strip()[:2000]
        ps = re.sub(r'\D', '', f.get('price', ''))[:9]
        price = int(ps) if ps else 0
        ph, wa = norm_phone(f.get('phone', '')), norm_phone(f.get('whatsapp', ''))
        err = None
        if not 1 <= len(files) <= 8:
            err = 'e_photos'
        elif not title:
            err = 'e_title'
        elif price <= 0:
            err = 'e_price'
        elif not ph:
            err = 'e_phone'
        elif not wa:
            err = 'e_wa'
        if err:
            flash(t(err), 'err')
            return redirect('/add')
        names = []
        for x in files:
            n = uuid.uuid4().hex + os.path.splitext(x.filename)[1].lower()
            x.save(os.path.join(UP, n))
            names.append(n)
        iid = ex('INSERT INTO items(user_id,kind,title,descr,price,phone,whatsapp,photos) VALUES(?,?,?,?,?,?,?,?)',
                 (g.user['id'], kind, title, descr, price, ph, wa, ','.join(names)))
        flash(t('published'), 'ok')
        return redirect('/item/%d' % iid)
    return R('add.html', back=True, nonav=True)


@app.route('/item/<int:iid>')
@login_required
def item(iid):
    i = q(ITEM_SQL + ' WHERE i.id=?', (g.user['id'], iid), True)
    if not i:
        abort(404)
    if i['user_id'] != g.user['id']:
        ex('UPDATE items SET views=views+1 WHERE id=?', (iid,))
    return R('item.html', i=i, photos=i['photos'].split(','), back=True, nonav=True)


@app.route('/like/<int:iid>', methods=['POST'])
@login_required
def like(iid):
    me = g.user['id']
    it = q('SELECT user_id, title FROM items WHERE id=?', (iid,), True)
    if not it:
        abort(404)
    if q('SELECT 1 FROM likes WHERE user_id=? AND item_id=?', (me, iid), True):
        ex('DELETE FROM likes WHERE user_id=? AND item_id=?', (me, iid))
        liked = False
    else:
        ex('INSERT INTO likes(user_id,item_id) VALUES(?,?)', (me, iid))
        liked = True
        if it['user_id'] != me:
            notify(it['user_id'], T[lang()]['n_like'].format(u=g.user['name'], t=it['title']), '/item/%d' % iid)
    c = q('SELECT COUNT(*) c FROM likes WHERE item_id=?', (iid,), True)['c']
    return jsonify(liked=liked, count=c)


@app.route('/favorites')
@login_required
def favorites():
    items = [i for i in list_items() if i['liked']]
    return R('favorites.html', items=items, active='fav')


@app.route('/profile')
@login_required
def profile():
    me = g.user['id']
    items = list_items(' WHERE i.user_id=?', (me,))
    views = q('SELECT COALESCE(SUM(views),0) v FROM items WHERE user_id=?', (me,), True)['v']
    likes = q('SELECT COUNT(*) c FROM likes WHERE item_id IN (SELECT id FROM items WHERE user_id=?)', (me,), True)['c']
    return R('profile.html', items=items, views=views, likes=likes, mine=True, active='profile')


@app.route('/delete/<int:iid>', methods=['POST'])
@login_required
def delete(iid):
    i = q('SELECT * FROM items WHERE id=? AND user_id=?', (iid, g.user['id']), True)
    if i:
        for n in i['photos'].split(','):
            try:
                os.remove(os.path.join(UP, n))
            except OSError:
                pass
        ex('DELETE FROM likes WHERE item_id=?', (iid,))
        ex('DELETE FROM items WHERE id=?', (iid,))
        flash(t('deleted'), 'ok')
    return redirect('/profile')


@app.route('/order/<int:iid>')
@login_required
def order(iid):
    i = q('SELECT * FROM items WHERE id=?', (iid,), True)
    if not i:
        abort(404)
    if i['user_id'] == g.user['id']:
        flash(t('own_item'), 'err')
        return redirect('/item/%d' % iid)
    notify(i['user_id'], T[lang()]['n_order'].format(u=g.user['name'], t=i['title']), '/item/%d' % iid)
    text = t('wa_' + i['kind'], t=i['title'], p=i['price']) + '\n' + request.host_url.rstrip('/') + '/item/%d' % iid
    return redirect('https://wa.me/%s?text=%s' % (i['whatsapp'], quote(text)))


@app.route('/notifications')
@login_required
def notifications():
    rows = q('SELECT * FROM notifs WHERE user_id=? ORDER BY id DESC LIMIT 60', (g.user['id'],))
    ex('UPDATE notifs SET seen=1 WHERE user_id=?', (g.user['id'],))
    return R('notifs.html', rows=rows, back=True)


CHATS_SQL = """SELECT u.id, u.name, m.text,
 (SELECT COUNT(*) FROM messages x WHERE x.sender=u.id AND x.receiver=? AND x.seen=0) AS unread
 FROM users u JOIN messages m ON m.id=(SELECT MAX(id) FROM messages
   WHERE (sender=u.id AND receiver=?) OR (sender=? AND receiver=u.id))
 WHERE u.id!=? ORDER BY m.id DESC"""


@app.route('/chat')
@login_required
def chats():
    rows = q(CHATS_SQL, (g.user['id'],) * 4)
    return R('chats.html', rows=rows, active='chat')


@app.route('/chat/<int:uid>')
@login_required
def chat(uid):
    me = g.user['id']
    other = q('SELECT id, name FROM users WHERE id=?', (uid,), True)
    if not other or uid == me:
        abort(404)
    ex('UPDATE messages SET seen=1 WHERE sender=? AND receiver=?', (uid, me))
    msgs = q('SELECT * FROM messages WHERE (sender=? AND receiver=?) OR (sender=? AND receiver=?) ORDER BY id',
             (me, uid, uid, me))
    last = max([m['id'] for m in msgs if m['sender'] != me] or [0])
    return R('chat.html', other=other, msgs=msgs, last=last, back=True, nonav=True)


@app.route('/chat/<int:uid>/send', methods=['POST'])
@login_required
def chat_send(uid):
    text = ((request.get_json(silent=True) or {}).get('text') or '').strip()[:1000]
    if not text or uid == g.user['id'] or not q('SELECT 1 FROM users WHERE id=?', (uid,), True):
        return jsonify(err=1), 400
    mid = ex('INSERT INTO messages(sender,receiver,text) VALUES(?,?,?)', (g.user['id'], uid, text))
    return jsonify(id=mid, text=text)


@app.route('/chat/<int:uid>/poll')
@login_required
def chat_poll(uid):
    after = request.args.get('after', '0')
    after = int(after) if after.isdigit() else 0
    rows = q('SELECT id, text FROM messages WHERE sender=? AND receiver=? AND id>? ORDER BY id',
             (uid, g.user['id'], after))
    ex('UPDATE messages SET seen=1 WHERE sender=? AND receiver=?', (uid, g.user['id']))
    return jsonify([dict(id=r['id'], text=r['text']) for r in rows])


@app.route('/api/unread')
def api_unread():
    if not g.user:
        return jsonify(m=0, n=0)
    m = q('SELECT COUNT(*) c FROM messages WHERE receiver=? AND seen=0', (g.user['id'],), True)['c']
    n = q('SELECT COUNT(*) c FROM notifs WHERE user_id=? AND seen=0', (g.user['id'],), True)['c']
    return jsonify(m=m, n=n)


# ------------------------------------------------------------ CSS
CSS = r"""
:root{--bg:#f4f4f6;--card:#fff;--text:#111;--muted:#6b6b73;--red:#d90f1c;--border:#e6e6eb;--sh:0 4px 18px rgba(0,0,0,.07)}
[data-theme=dark]{--bg:#000;--card:#141416;--text:#fff;--muted:#9a9aa3;--border:#26262b;--sh:0 4px 18px rgba(0,0,0,.6)}
*{box-sizing:border-box;margin:0;padding:0;-webkit-tap-highlight-color:transparent}
html,body{background:var(--bg);color:var(--text)}
body{font-family:system-ui,-apple-system,Segoe UI,Roboto,sans-serif;min-height:100vh;padding-bottom:96px;transition:background .3s,color .3s;overflow-x:hidden}
a{color:inherit;text-decoration:none}
.hidden{display:none!important}
.stars{position:fixed;inset:0;z-index:0;display:none;pointer-events:none;background:radial-gradient(ellipse at 50% 120%,#1b0a12,#05060d 60%)}
[data-theme=dark] .stars{display:block}
.star{position:absolute;border-radius:50%;background:#fff;animation:tw 3s infinite}
@keyframes tw{50%{opacity:.15}}
.top{position:sticky;top:0;z-index:30;display:flex;align-items:center;gap:8px;padding:10px 12px;background:var(--card);border-bottom:1px solid var(--border)}
.logo{display:flex;align-items:center;gap:6px;font-size:20px;font-weight:900;letter-spacing:-.5px;font-style:italic}
.logo b{color:var(--red)}.logo em{font-style:italic;color:var(--text)}
.sp{flex:1}
.ib{position:relative;width:40px;height:40px;border-radius:12px;border:0;background:transparent;color:var(--text);font-size:21px;display:grid;place-items:center;cursor:pointer}
.ib:active{background:var(--bg)}
.sun{display:none}[data-theme=dark] .sun{display:inline}[data-theme=dark] .moon{display:none}
.badge{position:absolute;top:2px;right:0;background:var(--red);color:#fff;border-radius:10px;font-size:10px;font-weight:700;padding:1px 5px;font-style:normal}
.badge:empty{display:none}
.wrap{position:relative;z-index:1;max-width:1000px;margin:0 auto;padding:14px}
h1,h2,h3{margin:6px 0 10px}
.banner{position:relative;overflow:hidden;border-radius:22px;padding:24px 20px;color:#fff;background:linear-gradient(120deg,#0b0b0e 0%,#2b0709 62%,#d90f1c 130%);margin-bottom:14px;min-height:170px}
.banner h2{font-size:24px;line-height:1.15;max-width:75%}
.banner p{opacity:.85;margin:8px 0 14px;font-size:14px;max-width:75%}
.banner .car{position:absolute;right:-6px;bottom:-4px;font-size:92px;opacity:.9}
.chips{display:flex;gap:8px;overflow-x:auto;padding:2px 0 8px;margin-bottom:6px}
.chip{flex:0 0 auto;padding:10px 16px;border-radius:14px;background:var(--card);border:1px solid var(--border);font-size:14px;font-weight:600}
.chip.on{background:var(--red);border-color:var(--red);color:#fff}
.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(160px,1fr));gap:12px}
.card{position:relative;background:var(--card);border:1px solid var(--border);border-radius:18px;overflow:hidden;box-shadow:var(--sh)}
.ph{display:block;position:relative}
.ph img{width:100%;aspect-ratio:4/3;object-fit:cover;display:block}
.tag{position:absolute;top:8px;left:8px;background:var(--red);color:#fff;font-size:11px;font-weight:700;padding:3px 8px;border-radius:8px}
.heart{position:absolute;top:8px;right:8px;width:34px;height:34px;border-radius:50%;border:0;background:rgba(255,255,255,.92);color:#aaa;font-size:17px;cursor:pointer}
.heart.on{color:var(--red)}
.heart.st{position:static;width:auto;padding:8px 14px;border-radius:20px;border:1px solid var(--border);background:var(--card);color:var(--muted)}
.heart.st.on{color:var(--red)}
.cb{padding:10px}
.ct{font-weight:800;font-size:15px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.pr{color:var(--red);font-weight:900;font-size:17px;margin:4px 0 8px}
.btns{display:flex;gap:6px}
.b1,.b2,.b3{flex:1;text-align:center;padding:9px 4px;border-radius:11px;font-weight:700;font-size:13px;border:1px solid var(--border);background:var(--card);cursor:pointer;font-family:inherit;color:var(--text)}
.b2{background:var(--red);border-color:var(--red);color:#fff}
.btn{display:block;width:100%;background:var(--red);color:#fff;padding:14px 18px;border-radius:14px;border:0;font-weight:800;font-size:16px;cursor:pointer;text-align:center;font-family:inherit}
.btn.ghost{background:transparent;border:1.5px solid var(--red);color:var(--text)}
.btn.sm{padding:10px;font-size:14px;margin-top:6px}
.in{width:100%;padding:13px 14px;border-radius:12px;border:1px solid var(--border);background:var(--card);color:var(--text);font-size:16px;margin:6px 0;font-family:inherit}
.in:focus,.fld:focus-within{outline:2px solid var(--red);outline-offset:0}
.fld{display:flex;align-items:center;gap:10px;background:var(--card);border:1px solid var(--border);border-radius:14px;padding:0 12px;margin:9px 0}
.fld i{font-style:normal;font-size:18px}
.fld input{flex:1;border:0;background:transparent;color:var(--text);padding:14px 0;font-size:16px;outline:0;min-width:0;font-family:inherit}
.auth{position:relative;z-index:1;background:var(--card);border:1px solid var(--border);border-radius:22px;padding:22px 18px;box-shadow:var(--sh);max-width:440px;margin:14px auto}
.auth h2{font-size:24px;margin-bottom:6px}
.auth .btn{margin-top:14px}
.hint{color:var(--muted);font-size:13px;margin-top:8px}
.link{color:var(--red);font-weight:700}
.hero{position:relative;z-index:1;text-align:center;min-height:78vh;display:flex;flex-direction:column;justify-content:center;align-items:center;gap:10px;max-width:380px;margin:0 auto}
.hero .big{font-size:64px}
.hero h1{font-size:44px;font-style:italic;font-weight:900;letter-spacing:-1px}
.hero h1 b{color:var(--red)}
.hero p{color:var(--muted);margin-bottom:12px}
.hero .btn{margin:4px 0}
.muted{color:var(--muted)}
.empty{text-align:center;color:var(--muted);padding:40px 0;grid-column:1/-1}
.nav{position:fixed;bottom:0;left:0;right:0;z-index:40;display:grid;grid-template-columns:repeat(5,1fr);background:var(--card);border-top:1px solid var(--border);padding:6px 2px calc(6px + env(safe-area-inset-bottom))}
.nav a{display:flex;flex-direction:column;align-items:center;font-size:11px;color:var(--muted);position:relative;gap:2px;padding-top:2px}
.nav a i{font-style:normal;font-size:22px}
.nav a.on{color:var(--red);font-weight:800}
.nav a.plus i{width:58px;height:58px;margin-top:-30px;border-radius:50%;background:var(--red);color:#fff;display:grid;place-items:center;font-size:30px;box-shadow:0 6px 16px rgba(217,15,28,.5);border:4px solid var(--card)}
.nav .badge{top:-2px;right:calc(50% - 22px)}
.drawer{position:fixed;top:0;right:0;bottom:0;width:80%;max-width:320px;background:var(--card);z-index:60;transform:translateX(105%);transition:.3s;padding:18px;overflow:auto;border-left:1px solid var(--border)}
.drawer.open{transform:none}
.drawer h3{margin:20px 0 8px;color:var(--red)}
.drawer .btn{margin:6px 0}
.shade{position:fixed;inset:0;background:rgba(0,0,0,.55);z-index:50;opacity:0;pointer-events:none;transition:.3s}
.shade.open{opacity:1;pointer-events:auto}
#toasts{position:fixed;top:70px;left:50%;transform:translateX(-50%);z-index:100;display:flex;flex-direction:column;gap:8px;width:90%;max-width:380px}
.toast{background:var(--card);color:var(--text);border:1px solid var(--border);border-left:5px solid #1fa34a;padding:12px 14px;border-radius:12px;box-shadow:var(--sh);animation:inn .3s}
.toast.err{border-left-color:var(--red)}
.toast.out{opacity:0;transition:.4s}
@keyframes inn{from{transform:translateY(-12px);opacity:0}}
.step{display:none}.step.on{display:block}
.prog{height:6px;border-radius:6px;background:var(--border);overflow:hidden;margin-bottom:14px}
.prog div{height:100%;background:var(--red);width:0;transition:.3s}
.opt{display:flex;align-items:center;gap:10px;padding:15px;border:1.5px solid var(--border);border-radius:14px;margin:9px 0;background:var(--card);cursor:pointer;font-weight:700}
.opt input{accent-color:#d90f1c;width:18px;height:18px}
.prev{display:flex;flex-wrap:wrap;gap:8px;margin:10px 0}
.pv{position:relative}
.pv img{width:74px;height:74px;object-fit:cover;border-radius:12px;display:block}
.pv span{position:absolute;top:-6px;right:-6px;width:22px;height:22px;border-radius:50%;background:var(--red);color:#fff;font-size:13px;display:grid;place-items:center}
.row2{display:flex;gap:8px;margin-top:14px}.row2 .btn{margin-top:0}
.big-img{width:100%;border-radius:18px;max-height:420px;object-fit:cover;display:block}
.thumbs{display:flex;gap:8px;overflow:auto;margin:10px 0}
.thumbs img{width:68px;height:68px;object-fit:cover;border-radius:12px;cursor:pointer;border:2px solid var(--border);flex:0 0 auto}
.thumbs img.on{border-color:var(--red)}
.titlerow{display:flex;justify-content:space-between;align-items:flex-start;gap:10px}
.badge-ok{display:inline-block;background:#e3f6e9;color:#168a3a;font-size:12px;font-weight:700;padding:5px 10px;border-radius:10px}
.box{background:var(--card);border:1px solid var(--border);border-radius:16px;padding:6px 14px;margin:12px 0}
.kv{display:flex;justify-content:space-between;gap:10px;padding:11px 0;border-bottom:1px solid var(--border);font-size:14px}
.kv:last-child{border:0}.kv span{color:var(--muted)}.kv b{text-align:right}
.bar{position:fixed;left:0;right:0;bottom:0;z-index:45;display:flex;gap:10px;padding:10px 12px calc(10px + env(safe-area-inset-bottom));background:var(--card);border-top:1px solid var(--border)}
.bar .b1,.bar .b2{padding:14px 6px;font-size:15px;border-radius:14px}
.cts{display:flex;flex-direction:column;gap:8px;margin:10px 0}
.stats{display:grid;grid-template-columns:repeat(3,1fr);gap:10px;margin-bottom:16px}
.stat{background:var(--card);border:1px solid var(--border);border-radius:16px;padding:14px 6px;text-align:center}
.stat b{display:block;font-size:24px;color:var(--red)}
.stat span{color:var(--muted);font-size:12px}
.av{width:46px;height:46px;border-radius:50%;background:var(--red);display:grid;place-items:center;font-weight:800;color:#fff;flex:0 0 auto}
.msgs{display:flex;flex-direction:column;gap:6px;min-height:55vh;padding:6px 0 80px}
.m{max-width:78%;padding:9px 12px;border-radius:14px;word-wrap:break-word}
.m.me{align-self:flex-end;background:var(--red);color:#fff}
.m.him{align-self:flex-start;background:var(--card);border:1px solid var(--border)}
.send{position:fixed;left:0;right:0;bottom:0;padding:10px 10px calc(10px + env(safe-area-inset-bottom));display:flex;gap:8px;background:var(--card);border-top:1px solid var(--border);z-index:45}
.send .in{margin:0;flex:1}
.send .btn{width:56px;padding:0;font-size:20px}
.row{display:flex;align-items:center;gap:12px;padding:12px;background:var(--card);border:1px solid var(--border);border-radius:14px;margin:8px 0}
.row .tx{flex:1;min-width:0}.row .tx div{white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.codebox{font-size:34px;font-weight:900;letter-spacing:6px;text-align:center;color:var(--red);background:var(--bg);border:2px dashed var(--red);border-radius:16px;padding:18px 6px;margin:16px 0;user-select:all}
"""

# ------------------------------------------------------------ JS
JS = r"""
function toast(m,c){var d=document.createElement('div');d.className='toast '+(c||'');d.textContent=m;document.getElementById('toasts').appendChild(d);setTimeout(function(){d.classList.add('out');setTimeout(function(){d.remove()},400)},3200)}
(function(){
 var h=document.documentElement;
 document.getElementById('themeBtn').onclick=function(){var x=h.dataset.theme==='dark'?'light':'dark';h.dataset.theme=x;try{localStorage.setItem('theme',x)}catch(e){}};
 var d=document.getElementById('drawer'),s=document.getElementById('shade');
 function tg(){d.classList.toggle('open');s.classList.toggle('open')}
 document.getElementById('menuBtn').onclick=tg;s.onclick=tg;
 var st=document.getElementById('stars');
 if(st){for(var i=0;i<120;i++){var e=document.createElement('div');e.className='star';e.style.left=Math.random()*100+'%';e.style.top=Math.random()*100+'%';e.style.animationDelay=Math.random()*3+'s';var z=Math.random()*2+1;e.style.width=e.style.height=z+'px';st.appendChild(e)}}
})();
function like(id,btn){fetch('/like/'+id,{method:'POST'}).then(function(r){return r.json()}).then(function(d){btn.classList.toggle('on',d.liked);var b=btn.querySelector('b');if(b)b.textContent=d.count;toast(d.liked?MSG.liked:MSG.unliked)})}
var lastM=null,lastN=null;
function setB(id,n){var b=document.getElementById(id);if(b){b.textContent=n||'';}}
function pollU(){fetch('/api/unread').then(function(r){return r.json()}).then(function(d){
 setB('ubadge',d.m);setB('nbadge',d.n);
 if(lastM!==null&&d.m>lastM)toast(MSG.newmsg);
 if(lastN!==null&&d.n>lastN)toast(MSG.newnotif);
 lastM=d.m;lastN=d.n}).catch(function(){})}
if(window.LOGGED){pollU();setInterval(pollU,10000)}
"""

# ------------------------------------------------------------ TEMPLATES
TPL = {}

TPL['base.html'] = r"""<!doctype html>
<html lang="{{ lang }}"><head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<title>CPM Market</title>
<script>
var th = null; try { th = localStorage.getItem('theme'); } catch(e) {}
document.documentElement.dataset.theme = th || '{{ 'dark' if landing else 'light' }}';
var MSG = {{ msgjson|safe }};
window.LOGGED = {{ 'true' if user else 'false' }};
</script>
<style>{{ css|safe }}</style>
</head><body>
{% if landing %}<div class="stars" id="stars"></div>{% endif %}
<header class="top">
  {% if back %}<a class="ib" href="javascript:history.back()" aria-label="back">←</a>{% endif %}
  <a class="logo" href="{{ '/home' if user else '/' }}"><span>🚗</span><b>CPM</b><em>MARKET</em></a>
  <div class="sp"></div>
  {% if user and not landing %}
  <a class="ib" href="/search" aria-label="search">🔍</a>
  <a class="ib" href="/notifications" aria-label="notifications">🔔<i class="badge" id="nbadge">{{ nunread if nunread else '' }}</i></a>
  {% endif %}
  <button class="ib" id="themeBtn" aria-label="theme"><span class="moon">🌙</span><span class="sun">☀️</span></button>
  <button class="ib" id="menuBtn" aria-label="menu">☰</button>
</header>
<div class="shade" id="shade"></div>
<aside class="drawer" id="drawer">
  <h2>⚙️ {{ t('settings') }}</h2>
  <h3>📞 {{ t('contact_us') }}</h3>
  <div class="muted">{{ phone }}</div>
  <a class="btn ghost sm" href="https://wa.me/992{{ phone }}" target="_blank">WhatsApp</a>
  <a class="btn ghost sm" href="https://t.me/+992{{ phone }}" target="_blank">Telegram</a>
  <a class="btn ghost sm" href="tel:+992{{ phone }}">📞 {{ t('call') }}</a>
  <h3>🌐 {{ t('language') }}</h3>
  <a class="btn ghost sm" href="/lang/tg">Тоҷикӣ</a>
  <a class="btn ghost sm" href="/lang/ru">Русский</a>
  {% if user %}<h3>👤 {{ user.name }}</h3><a class="btn sm" href="/logout">{{ t('logout') }}</a>{% endif %}
</aside>
<main class="wrap">{% block body %}{% endblock %}</main>
{% if user and not landing and not nonav %}
<nav class="nav">
  <a href="/home" class="{{ 'on' if active=='home' }}"><i>🏠</i><span>{{ t('home') }}</span></a>
  <a href="/favorites" class="{{ 'on' if active=='fav' }}"><i>❤️</i><span>{{ t('fav') }}</span></a>
  <a href="/add" class="plus"><i>＋</i></a>
  <a href="/chat" class="{{ 'on' if active=='chat' }}"><i>💬</i><span>{{ t('chat') }}</span><em class="badge" id="ubadge">{{ munread if munread else '' }}</em></a>
  <a href="/profile" class="{{ 'on' if active=='profile' }}"><i>👤</i><span>{{ t('profile') }}</span></a>
</nav>
{% endif %}
<div id="toasts"></div>
<script>{{ js|safe }}</script>
<script>
{% for c, m in get_flashed_messages(with_categories=true) %}toast({{ m|tojson }}, {{ c|tojson }});
{% endfor %}
</script>
{% block scripts %}{% endblock %}
</body></html>
"""

TPL['landing.html'] = r"""{% extends 'base.html' %}{% block body %}
<section class="hero">
  <div class="big">🚗</div>
  <h1><b>CPM</b> MARKET</h1>
  <p>{{ t('slogan') }}</p>
  <a class="btn" href="/register">{{ t('register') }}</a>
  <a class="btn ghost" href="/login">{{ t('login') }}</a>
  <p style="margin-top:14px"><a class="link" href="/lang/tg">Тоҷикӣ</a> · <a class="link" href="/lang/ru">Русский</a></p>
</section>
{% endblock %}
"""

TPL['register.html'] = r"""{% extends 'base.html' %}{% block body %}
<form class="auth" method="post">
  <h2>{{ t('register') }}</h2>
  <label class="fld"><i>👤</i><input name="name" placeholder="{{ t('name') }}" value="{{ form.get('name','') }}" required maxlength="40" autocomplete="name"></label>
  <label class="fld"><i>✉️</i><input name="email" type="email" placeholder="{{ t('email') }}" value="{{ form.get('email','') }}" required autocomplete="email"></label>
  <label class="fld"><i>📞</i><input name="phone" type="tel" placeholder="{{ t('phone') }}" value="{{ form.get('phone','') }}" required autocomplete="tel"></label>
  <label class="fld"><i>🔒</i><input name="password" type="password" placeholder="{{ t('password') }}" required minlength="8" autocomplete="new-password"></label>
  <label class="fld"><i>🔒</i><input name="password2" type="password" placeholder="{{ t('password2') }}" required minlength="8" autocomplete="new-password"></label>
  <p class="hint">🛡 {{ t('rec_hint') }}</p>
  <button class="btn">{{ t('register') }}</button>
  <p class="muted" style="margin-top:14px;text-align:center">{{ t('have_acc') }} <a class="link" href="/login">{{ t('login') }}</a></p>
</form>
{% endblock %}
"""

TPL['login.html'] = r"""{% extends 'base.html' %}{% block body %}
<form class="auth" method="post">
  <h2>{{ t('login') }}</h2>
  <label class="fld"><i>✉️</i><input name="email" type="email" placeholder="{{ t('email') }}" value="{{ form.get('email','') }}" required autocomplete="email"></label>
  <label class="fld"><i>🔒</i><input name="password" type="password" placeholder="{{ t('pw') }}" required autocomplete="current-password"></label>
  <p style="margin-top:10px;text-align:right"><a class="link" href="/forgot">{{ t('forgot') }}</a></p>
  <button class="btn">{{ t('login') }}</button>
  <p class="muted" style="margin-top:14px;text-align:center">{{ t('no_acc') }} <a class="link" href="/register">{{ t('register') }}</a></p>
</form>
{% endblock %}
"""

TPL['forgot.html'] = r"""{% extends 'base.html' %}{% block body %}
<form class="auth" method="post">
  <h2>{{ t('forgot_t') }}</h2>
  <label class="fld"><i>✉️</i><input name="email" type="email" placeholder="{{ t('email') }}" value="{{ form.get('email','') }}" required></label>
  <label class="fld"><i>📞</i><input name="phone" type="tel" placeholder="{{ t('phone') }}" value="{{ form.get('phone','') }}" required></label>
  <label class="fld"><i>🛡</i><input name="code" placeholder="{{ t('rec_code') }}" value="{{ form.get('code','') }}" required autocapitalize="characters"></label>
  <label class="fld"><i>🔒</i><input name="password" type="password" placeholder="{{ t('new_pw') }}" required minlength="8"></label>
  <button class="btn">{{ t('reset') }}</button>
</form>
{% endblock %}
"""

TPL['recovery.html'] = r"""{% extends 'base.html' %}{% block body %}
<div class="auth" style="text-align:center">
  <div style="font-size:48px">🛡</div>
  <h2>{{ t('rec_title') }}</h2>
  <div class="codebox">{{ code }}</div>
  <p class="hint">{{ t('rec_text') }}</p>
  <a class="btn" href="/home">{{ t('rec_go') }}</a>
</div>
{% endblock %}
"""

TPL['cards.html'] = r"""<div class="grid">
{% for i in items %}
<div class="card">
  <a href="/item/{{ i.id }}" class="ph"><img loading="lazy" src="/uploads/{{ i.photos.split(',')[0] }}" alt=""><span class="tag">{{ kn(i.kind) }}</span></a>
  <button class="heart {{ 'on' if i.liked }}" onclick="like({{ i.id }},this)">♥</button>
  <div class="cb">
    <div class="ct">{{ i.title }}</div>
    <div class="pr">{{ i.price }} {{ t('somoni') }}</div>
    {% if mine %}
    <form method="post" action="/delete/{{ i.id }}" onsubmit="return confirm(MSG.confirm)"><button class="b1" style="width:100%">🗑 {{ t('delete') }}</button></form>
    {% else %}
    <div class="btns"><a class="b1" href="/item/{{ i.id }}">ⓘ {{ t('info') }}</a><a class="b2" href="/order/{{ i.id }}" target="_blank">🛒 {{ t('order') }}</a></div>
    {% endif %}
  </div>
</div>
{% else %}<p class="empty">{{ t('empty') }}</p>{% endfor %}
</div>
"""

TPL['home.html'] = r"""{% extends 'base.html' %}{% block body %}
<section class="banner">
  <h2>{{ t('hero_t') }}</h2>
  <p>{{ t('hero_s') }}</p>
  <a class="b2" href="#list" style="display:inline-block;padding:11px 18px">🛒 {{ t('buy') }} →</a>
  <span class="car">🏎️</span>
</section>
<div class="chips">
  <a class="chip {{ 'on' if not k }}" href="/home">{{ t('all') }}</a>
  <a class="chip {{ 'on' if k=='car' }}" href="/home?k=car">🚗 {{ t('k_car') }}</a>
  <a class="chip {{ 'on' if k=='coins' }}" href="/home?k=coins">💰 {{ t('k_coins') }}</a>
  <a class="chip {{ 'on' if k=='acc' }}" href="/home?k=acc">👤 {{ t('k_acc') }}</a>
</div>
<h2 id="list">🔥 {{ t('hot') }}</h2>
{% include 'cards.html' %}
{% endblock %}
"""

TPL['search.html'] = r"""{% extends 'base.html' %}{% block body %}
<form method="get" action="/search" class="fld" style="margin-top:0">
  <i>🔍</i><input name="q" value="{{ s }}" placeholder="{{ t('search_ph') }}" autofocus>
</form>
{% include 'cards.html' %}
{% endblock %}
"""

TPL['favorites.html'] = r"""{% extends 'base.html' %}{% block body %}
<h2>❤️ {{ t('fav') }}</h2>
{% include 'cards.html' %}
{% endblock %}
"""

TPL['notifs.html'] = r"""{% extends 'base.html' %}{% block body %}
<h2>🔔 {{ t('notifs') }}</h2>
{% for r in rows %}
<a class="row" href="{{ r.link or '/home' }}"><div class="tx"><b style="white-space:normal">{{ r.text }}</b></div></a>
{% else %}<p class="empty">{{ t('no_notifs') }}</p>{% endfor %}
{% endblock %}
"""

TPL['profile.html'] = r"""{% extends 'base.html' %}{% block body %}
<div class="row" style="padding:16px">
  <div class="av" style="width:64px;height:64px;font-size:26px">{{ user.name[:1]|upper }}</div>
  <div class="tx"><h2 style="margin:0">{{ user.name }}</h2><div class="muted">{{ user.email }}</div><div class="muted">+{{ user.phone }}</div></div>
</div>
<div class="stats">
  <div class="stat"><b>{{ items|length }}</b><span>{{ t('items_cnt') }}</span></div>
  <div class="stat"><b>{{ views }}</b><span>{{ t('views') }}</span></div>
  <div class="stat"><b>{{ likes }}</b><span>{{ t('likes') }}</span></div>
</div>
<h2>{{ t('my_items') }}</h2>
{% include 'cards.html' %}
{% endblock %}
"""

TPL['item.html'] = r"""{% extends 'base.html' %}{% block body %}
<img class="big-img" id="big" src="/uploads/{{ photos[0] }}" alt="">
{% if photos|length > 1 %}
<div class="thumbs">{% for p in photos %}<img class="{{ 'on' if loop.first }}" src="/uploads/{{ p }}" onclick="document.getElementById('big').src=this.src;document.querySelectorAll('.thumbs img').forEach(function(x){x.classList.remove('on')});this.classList.add('on')" alt="">{% endfor %}</div>
{% endif %}
<div class="titlerow" style="margin-top:12px">
  <h2 style="margin:0">{{ i.title }}</h2>
  <button class="heart st {{ 'on' if i.liked }}" onclick="like({{ i.id }},this)">♥ <b>{{ i.lc }}</b></button>
</div>
<div style="display:flex;justify-content:space-between;align-items:center;margin:10px 0">
  <div class="pr" style="font-size:26px;margin:0">{{ i.price }} {{ t('somoni') }}</div>
  <span class="badge-ok">✔ {{ t('avail') }}</span>
</div>
<div class="box">
  <div class="kv"><span>🎮 {{ t('game') }}</span><b>Car Parking Multiplayer</b></div>
  <div class="kv"><span>📦 {{ t('ptype') }}</span><b>{{ ki(i.kind) }} {{ kn(i.kind) }}</b></div>
  <div class="kv"><span>👤 {{ t('seller') }}</span><b>{{ i.uname }}</b></div>
  <div class="kv"><span>👁 {{ t('views') }}</span><b>{{ i.views }}</b></div>
</div>
{% if i.descr %}
<div class="box"><h3 style="margin-top:10px">ⓘ {{ t('descr_t') }}</h3><p style="white-space:pre-wrap;margin-bottom:12px">{{ i.descr }}</p></div>
{% endif %}
<div id="contacts" class="box hidden">
  <h3 style="margin-top:10px">{{ t('contacts') }}</h3>
  <div class="cts">
    <a class="btn ghost sm" href="tel:+{{ i.phone }}">📞 +{{ i.phone }}</a>
    <a class="btn ghost sm" href="https://wa.me/{{ i.whatsapp }}" target="_blank">💬 WhatsApp +{{ i.whatsapp }}</a>
    {% if i.user_id != user.id %}<a class="btn ghost sm" href="/chat/{{ i.user_id }}">✉️ {{ t('open_chat') }}</a>{% endif %}
  </div>
</div>
<div class="bar">
  {% if i.user_id == user.id %}
  <form method="post" action="/delete/{{ i.id }}" style="flex:1" onsubmit="return confirm(MSG.confirm)"><button class="b1" style="width:100%;padding:14px">🗑 {{ t('delete') }}</button></form>
  {% else %}
  <button class="b1" onclick="var c=document.getElementById('contacts');c.classList.toggle('hidden');c.scrollIntoView({behavior:'smooth'})">ⓘ {{ t('info') }}</button>
  <a class="b2" href="/order/{{ i.id }}" target="_blank">🛒 {{ t('order') }}</a>
  {% endif %}
</div>
{% endblock %}
"""

TPL['add.html'] = r"""{% extends 'base.html' %}{% block body %}
<form id="wiz" class="auth" style="max-width:520px" method="post" action="/add" enctype="multipart/form-data">
  <div class="prog"><div id="pg"></div></div>
  <div class="step on" data-s="0">
    <h2>{{ t('sell_what') }}</h2>
    <label class="opt"><input type="radio" name="kind" value="car" checked>🚗 {{ t('sk_car') }}</label>
    <label class="opt"><input type="radio" name="kind" value="acc">👤 {{ t('sk_acc') }}</label>
    <label class="opt"><input type="radio" name="kind" value="coins">💰 {{ t('sk_coins') }}</label>
    <div class="row2"><button type="button" class="btn" onclick="go(1)">{{ t('cont') }}</button></div>
  </div>
  <div class="step" data-s="1">
    <h2>{{ t('s_photos') }}</h2>
    <input type="file" id="ph" name="photos" accept="image/*" multiple class="hidden">
    <button type="button" class="btn ghost" onclick="document.getElementById('ph').click()">{{ t('add_photos') }}</button>
    <div class="prev" id="prev"></div>
    <div class="row2"><button type="button" class="btn ghost" onclick="go(0)">{{ t('back') }}</button><button type="button" class="btn" onclick="go(2)">{{ t('cont') }}</button></div>
  </div>
  <div class="step" data-s="2">
    <h2>{{ t('s_title') }}</h2>
    <input class="in" id="title" name="title" maxlength="80" placeholder="BMW M5 F90">
    <div class="row2"><button type="button" class="btn ghost" onclick="go(1)">{{ t('back') }}</button><button type="button" class="btn" onclick="go(3)">{{ t('cont') }}</button></div>
  </div>
  <div class="step" data-s="3">
    <h2>{{ t('s_price') }}</h2>
    <input class="in" id="price" name="price" inputmode="numeric" maxlength="9" placeholder="150">
    <div class="row2"><button type="button" class="btn ghost" onclick="go(2)">{{ t('back') }}</button><button type="button" class="btn" onclick="go(4)">{{ t('cont') }}</button></div>
  </div>
  <div class="step" data-s="4">
    <h2>{{ t('s_descr') }}</h2>
    <textarea class="in" name="descr" rows="6" maxlength="2000"></textarea>
    <div class="row2"><button type="button" class="btn ghost" onclick="go(3)">{{ t('back') }}</button><button type="button" class="btn" onclick="go(5)">{{ t('cont') }}</button></div>
  </div>
  <div class="step" data-s="5">
    <h2>{{ t('s_contacts') }}</h2>
    <label class="fld"><i>📞</i><input id="phone" name="phone" type="tel" placeholder="{{ t('phone') }}" value="{{ user.phone }}"></label>
    <label class="fld"><i>💬</i><input id="wa" name="whatsapp" type="tel" placeholder="{{ t('whatsapp') }}" value="{{ user.phone }}"></label>
    <div class="row2"><button type="button" class="btn ghost" onclick="go(4)">{{ t('back') }}</button><button class="btn">{{ t('publish') }}</button></div>
  </div>
</form>
{% endblock %}
{% block scripts %}
<script>
var cur=0, files=[], inp=document.getElementById('ph');
function digits(s){return (s||'').replace(/\D/g,'')}
function show(n){cur=n;document.querySelectorAll('.step').forEach(function(s){s.classList.toggle('on',+s.dataset.s===n)});document.getElementById('pg').style.width=((n+1)/6*100)+'%';window.scrollTo(0,0)}
function go(n){
  if(n>cur){
    if(cur===1&&(files.length<1||files.length>8)){toast(MSG.e_photos,'err');return}
    if(cur===2&&!document.getElementById('title').value.trim()){toast(MSG.e_title,'err');return}
    if(cur===3&&+digits(document.getElementById('price').value)<=0){toast(MSG.e_price,'err');return}
  }
  show(n);
}
function sync(){
  var dt=new DataTransfer();files.forEach(function(f){dt.items.add(f)});inp.files=dt.files;
  var p=document.getElementById('prev');p.innerHTML='';
  files.forEach(function(f,idx){
    var w=document.createElement('div');w.className='pv';
    var im=document.createElement('img');im.src=URL.createObjectURL(f);
    var x=document.createElement('span');x.textContent='×';
    x.onclick=function(){files.splice(idx,1);sync()};
    w.appendChild(im);w.appendChild(x);p.appendChild(w);
  });
}
inp.addEventListener('change',function(){
  Array.prototype.slice.call(inp.files).forEach(function(f){if(files.length<8)files.push(f);else toast(MSG.e_photos,'err')});
  sync();
});
var wiz=document.getElementById('wiz');
wiz.addEventListener('keydown',function(e){if(e.key==='Enter'&&e.target.tagName==='INPUT')e.preventDefault()});
wiz.addEventListener('submit',function(e){
  if(digits(document.getElementById('phone').value).length<9){e.preventDefault();toast(MSG.e_phone,'err');return}
  if(digits(document.getElementById('wa').value).length<9){e.preventDefault();toast(MSG.e_wa,'err');return}
});
show(0);
</script>
{% endblock %}
"""

TPL['chats.html'] = r"""{% extends 'base.html' %}{% block body %}
<h2>💬 {{ t('chat') }} · {{ t('chats_cnt') }}: {{ rows|length }}</h2>
{% for r in rows %}
<a class="row" href="/chat/{{ r.id }}">
  <div class="av">{{ r.name[:1]|upper }}</div>
  <div class="tx"><b>{{ r.name }}</b><div class="muted">{{ r.text }}</div></div>
  {% if r.unread %}<span style="background:var(--red);color:#fff;border-radius:10px;padding:2px 8px;font-size:12px">{{ r.unread }}</span>{% endif %}
</a>
{% else %}<p class="empty">{{ t('no_chats') }}</p>{% endfor %}
{% endblock %}
"""

TPL['chat.html'] = r"""{% extends 'base.html' %}{% block body %}
<div class="row"><div class="av">{{ other.name[:1]|upper }}</div><b>{{ other.name }}</b></div>
<div class="msgs" id="box">
{% for m in msgs %}<div class="m {{ 'me' if m.sender==user.id else 'him' }}">{{ m.text }}</div>{% endfor %}
</div>
<form class="send" id="sf">
  <input class="in" id="txt" autocomplete="off" placeholder="{{ t('type_msg') }}">
  <button class="btn">➤</button>
</form>
{% endblock %}
{% block scripts %}
<script>
var UID = {{ other.id }}, lastOther = {{ last }};
var box = document.getElementById('box');
function add(text, me){var d=document.createElement('div');d.className='m '+(me?'me':'him');d.textContent=text;box.appendChild(d);window.scrollTo(0,document.body.scrollHeight)}
window.scrollTo(0, document.body.scrollHeight);
document.getElementById('sf').addEventListener('submit', function(e){
  e.preventDefault();
  var inp=document.getElementById('txt'), v=inp.value.trim();
  if(!v) return;
  inp.value='';
  fetch('/chat/'+UID+'/send',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({text:v})})
    .then(function(r){return r.json()}).then(function(d){if(d.id)add(d.text,true)});
});
setInterval(function(){
  fetch('/chat/'+UID+'/poll?after='+lastOther).then(function(r){return r.json()}).then(function(list){
    list.forEach(function(m){add(m.text,false);lastOther=Math.max(lastOther,m.id)});
  }).catch(function(){});
}, 3000);
</script>
{% endblock %}
"""

app.jinja_loader = DictLoader(TPL)

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=True)

import os
import sqlite3
import uuid
from functools import wraps
from flask import (
    Flask, request, redirect, url_for, session,
    send_from_directory, render_template_string, abort, flash
)
from werkzeug.utils import secure_filename

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "change-this-secret-key")

ADMIN_PASSWORD = os.environ.get("ADMIN_PASSWORD", "4191032021")
DATA_DIR = os.environ.get("DATA_DIR", os.path.dirname(os.path.abspath(__file__)))
UPLOAD_DIR = os.path.join(DATA_DIR, "uploads")
DB = os.path.join(DATA_DIR, "store.db")

os.makedirs(UPLOAD_DIR, exist_ok=True)
os.makedirs(DATA_DIR, exist_ok=True)

app.config["MAX_CONTENT_LENGTH"] = 200 * 1024 * 1024

ALLOWED = {
    "apk", "aab", "exe", "msi", "zip", "rar",
    "7z", "pdf", "dmg", "deb", "msix"
}
IMAGE_EXT = {"png", "jpg", "jpeg", "webp"}

def db():
    con = sqlite3.connect(DB)
    con.row_factory = sqlite3.Row
    return con

def init_db():
    with db() as con:
        con.execute("""
        CREATE TABLE IF NOT EXISTS apps (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            developer TEXT,
            description TEXT,
            platform TEXT NOT NULL,
            category TEXT,
            version TEXT,
            size TEXT,
            icon TEXT,
            file TEXT NOT NULL,
            downloads INTEGER DEFAULT 0,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )""")
        con.execute("""
        CREATE TABLE IF NOT EXISTS screenshots (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            app_id INTEGER,
            image TEXT
        )""")
        con.execute("""
        CREATE TABLE IF NOT EXISTS reviews (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            app_id INTEGER,
            username TEXT,
            rating INTEGER,
            comment TEXT,
            approved INTEGER DEFAULT 1,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )""")

init_db()

def admin_only(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if not session.get("admin"):
            return redirect(url_for("login"))
        return fn(*args, **kwargs)
    return wrapper

def save_upload(file, allowed):
    if not file or not file.filename:
        return None
    original = file.filename.replace("\\", "/").split("/")[-1]
    ext = original.rsplit(".", 1)[-1].lower() if "." in original else ""
    if ext not in allowed:
        return None
    name = uuid.uuid4().hex + "." + ext
    file.save(os.path.join(UPLOAD_DIR, name))
    return name

BASE = """
<!DOCTYPE html>
<html lang="fa" dir="rtl">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{{ title }} | نرم‌افزارستان</title>
<style>
*{box-sizing:border-box}
body{margin:0;background:#f5f6fa;color:#202433;font-family:Tahoma,Arial}
a{text-decoration:none;color:inherit}
.top{background:#17243a;color:white;padding:17px 5%;display:flex;
align-items:center;justify-content:space-between;gap:15px;flex-wrap:wrap}
.logo{font-size:22px;font-weight:bold;color:#73b5ff}
.search{display:flex;flex:1;max-width:500px}
.search input{flex:1;border:0;padding:13px;border-radius:0 10px 10px 0;min-width:0}
.search button{border:0;background:#347fe7;color:white;padding:0 18px;
border-radius:10px 0 0 10px;cursor:pointer}
.nav{background:white;padding:13px 5%;display:flex;gap:25px;
overflow:auto;border-bottom:1px solid #e8eaf0}
.nav a{white-space:nowrap;color:#555}
.wrap{max-width:1100px;margin:25px auto;padding:0 16px}
.hero{background:linear-gradient(120deg,#16375c,#287ad4);
color:white;padding:25px;border-radius:17px;margin-bottom:25px}
.hero h2{margin-top:0}
.section-title{margin:25px 0 15px;font-size:19px}
.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(220px,1fr));gap:15px}
.card{background:white;border:1px solid #e8eaf0;border-radius:14px;padding:16px;
box-shadow:0 3px 12px #1b2b4208}
.app-head{display:flex;align-items:center;gap:12px}
.icon{width:65px;height:65px;object-fit:cover;border-radius:15px;background:#edf1f8}
.app-name{font-weight:bold;font-size:16px}
.muted{color:#81899a;font-size:12px;line-height:1.9}
.btn{display:inline-block;border:0;border-radius:9px;padding:11px 17px;
background:#2679dc;color:white;cursor:pointer;font-family:inherit}
.green{background:#119968}
.red{background:#d94a56}
.gray{background:#59677b}
.full{width:100%;text-align:center}
input,textarea,select{font-family:inherit;width:100%;padding:12px;
border:1px solid #dce1ea;border-radius:9px;margin:7px 0 15px;background:white}
textarea{min-height:110px}
label{font-size:13px;font-weight:bold}
.detail{display:grid;grid-template-columns:1fr 2fr;gap:22px}
.gallery{display:flex;gap:12px;overflow-x:auto;padding:12px 0}
.gallery img{height:260px;max-width:85%;object-fit:contain;border-radius:12px;background:#e9edf4}
.review{padding:14px 0;border-bottom:1px solid #eceef2}
.stars{color:#e6a500;font-size:19px}
footer{text-align:center;padding:30px;color:#8b92a1;font-size:12px}
@media(max-width:650px){.detail{grid-template-columns:1fr}.top{align-items:stretch}
.search{max-width:none}.grid{grid-template-columns:repeat(2,minmax(0,1fr))}
.card{padding:11px}.icon{width:50px;height:50px}}
</style>
</head>
<body>
<header class="top">
<a class="logo" href="/">نرم‌افزارستان</a>
<form class="search" action="/" method="get">
<input name="q" placeholder="جست‌وجوی برنامه و بازی..." value="{{ q or '' }}">
<button>جست‌وجو</button>
</form>
</header>
<nav class="nav">
<a href="/">خانه</a>
<a href="/?platform=android">اندروید</a>
<a href="/?platform=computer">کامپیوتر</a>
<a href="/?category=بازی">بازی‌ها</a>
<a href="/?category=ابزار">ابزارها</a>
{% if admin %}<a href="/admin">مدیریت</a>{% endif %}
</nav>
<main class="wrap">
{% with messages=get_flashed_messages() %}
{% for m in messages %}<div class="card">{{m}}</div>{% endfor %}
{% endwith %}
{{ content|safe }}
</main>
<footer>نرم‌افزارستان | مرکز دانلود برنامه و بازی</footer>
</body></html>
"""

def page(title, content, **kwargs):
    return render_template_string(
        BASE, title=title, content=content,
        admin=bool(session.get("admin")),
        q=request.args.get("q", ""), **kwargs
    )

def app_card(a):
    icon = url_for("uploaded", name=a["icon"]) if a["icon"] else ""
    return f"""
    <a class="card" href="/app/{a['id']}">
      <div class="app-head">
        <img class="icon" src="{icon}" onerror="this.style.visibility='hidden'">
        <div><div class="app-name">{a['name']}</div>
        <div class="muted">{a['developer'] or 'سازنده نامشخص'}</div>
        <div class="muted">⬇ {a['downloads']} دانلود</div></div>
      </div>
      <p class="muted">{a['category'] or ''} · {a['platform']}</p>
    </a>"""

@app.route("/")
def home():
    q = request.args.get("q", "").strip()
    platform = request.args.get("platform", "")
    category = request.args.get("category", "")

    sql = "SELECT * FROM apps WHERE 1=1"
    args = []
    if q:
        sql += " AND (name LIKE ? OR developer LIKE ? OR description LIKE ?)"
        args += [f"%{q}%"] * 3
    if platform in ("android", "computer"):
        sql += " AND platform=?"
        args.append(platform)
    if category:
        sql += " AND category=?"
        args.append(category)
    sql += " ORDER BY id DESC"

    with db() as con:
        apps = con.execute(sql, args).fetchall()

    cards = "".join(app_card(a) for a in apps)
    if not cards:
        cards = '<div class="card">برنامه‌ای پیدا نشد.</div>'

    content = """
    <section class="hero">
      <h2>دنیای برنامه‌ها و بازی‌ها</h2>
      <p>برنامه‌های اندروید و کامپیوتر را پیدا و دانلود کن.</p>
    </section>
    <h3 class="section-title">برنامه‌ها و بازی‌ها</h3>
    <div class="grid">""" + cards + "</div>"

    return page("خانه", content)

@app.route("/app/<int:app_id>")
def detail(app_id):
    with db() as con:
        a = con.execute("SELECT * FROM apps WHERE id=?", (app_id,)).fetchone()
        if not a:
            abort(404)
        shots = con.execute(
            "SELECT * FROM screenshots WHERE app_id=?", (app_id,)
        ).fetchall()
        reviews = con.execute("""
            SELECT * FROM reviews
            WHERE app_id=? AND approved=1 ORDER BY id DESC
        """, (app_id,)).fetchall()
        avg = con.execute("""
            SELECT AVG(rating),COUNT(*) FROM reviews
            WHERE app_id=? AND approved=1
        """, (app_id,)).fetchone()

    icon = url_for("uploaded", name=a["icon"]) if a["icon"] else ""
    images = "".join(
        f'<img src="{url_for("uploaded",name=s["image"])}">'
        for s in shots
    )
    comments = "".join(
        f'<div class="review"><b>{r["username"]}</b> '
        f'<span class="stars">{"★"*r["rating"]}</span>'
        f'<p>{r["comment"]}</p></div>'
        for r in reviews
    ) or "<p class='muted'>هنوز نظری ثبت نشده است.</p>"

    content = f"""
    <div class="detail">
      <div class="card">
        <img src="{icon}" class="icon" style="width:110px;height:110px">
        <h2>{a['name']}</h2>
        <p class="muted">سازنده: {a['developer'] or 'نامشخص'}</p>
        <p class="muted">نسخه: {a['version'] or 'نامشخص'}</p>
        <p class="muted">حجم: {a['size'] or 'نامشخص'}</p>
        <p class="muted">دانلودها: {a['downloads']}</p>
        <p class="stars">★ {round(avg[0] or 0,1)} / 5 ({avg[1]} نظر)</p>
        <a class="btn green full" href="/download/{a['id']}">دانلود برنامه</a>
      </div>
      <div class="card">
        <h3>درباره برنامه</h3>
        <p>{a['description'] or 'توضیحی ثبت نشده است.'}</p>
        <p class="muted">دسته‌بندی: {a['category'] or 'عمومی'}</p>
        <p class="muted">پلتفرم: {a['platform']}</p>
      </div>
    </div>
    <h3>تصاویر برنامه</h3>
    <div class="gallery">{images or 'تصویری ثبت نشده است.'}</div>
    <div class="card">
      <h3>ثبت نظر و امتیاز</h3>
      <form action="/review/{a['id']}" method="post">
        <label>نام نمایشی</label>
        <input name="username" maxlength="50" required>
        <label>امتیاز</label>
        <select name="rating">
          <option value="5">★★★★★ عالی</option>
          <option value="4">★★★★ خوب</option>
          <option value="3">★★★ متوسط</option>
          <option value="2">★★ ضعیف</option>
          <option value="1">★ خیلی ضعیف</option>
        </select>
        <label>نظر شما</label>
        <textarea name="comment" maxlength="1500" required></textarea>
        <button class="btn">ثبت نظر</button>
      </form>
    </div>
    <div class="card"><h3>نظرات کاربران</h3>{comments}</div>
    """
    return page(a["name"], content)

@app.route("/review/<int:app_id>", methods=["POST"])
def review(app_id):
    username = request.form.get("username", "").strip()[:50]
    comment = request.form.get("comment", "").strip()[:1500]
    try:
        rating = int(request.form.get("rating", 5))
    except ValueError:
        rating = 5
    rating = max(1, min(5, rating))

    if not username or not comment:
        flash("نام و متن نظر الزامی است.")
        return redirect(url_for("detail", app_id=app_id))

    with db() as con:
        exists = con.execute(
            "SELECT id FROM apps WHERE id=?", (app_id,)
        ).fetchone()
        if not exists:
            abort(404)
        con.execute("""
            INSERT INTO reviews(app_id,username,rating,comment)
            VALUES(?,?,?,?)
        """, (app_id, username, rating, comment))

    flash("نظر شما ثبت شد.")
    return redirect(url_for("detail", app_id=app_id))

@app.route("/download/<int:app_id>")
def download(app_id):
    with db() as con:
        a = con.execute("SELECT * FROM apps WHERE id=?", (app_id,)).fetchone()
        if not a:
            abort(404)
        con.execute("UPDATE apps SET downloads=downloads+1 WHERE id=?", (app_id,))
    return send_from_directory(
        UPLOAD_DIR, a["file"], as_attachment=True
    )

@app.route("/uploads/<name>")
def uploaded(name):
    if name != os.path.basename(name):
        abort(404)
    return send_from_directory(UPLOAD_DIR, name)

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        if request.form.get("password") == ADMIN_PASSWORD:
            session.clear()
            session["admin"] = True
            return redirect(url_for("admin"))
        flash("رمز عبور اشتباه است.")

    content = """
    <div class="card" style="max-width:450px;margin:auto">
    <h2>ورود مدیر</h2>
    <form method="post">
      <label>رمز عبور</label>
      <input type="password" name="password" required>
      <button class="btn full">ورود به مدیریت</button>
    </form></div>"""
    return page("ورود مدیر", content)

@app.route("/admin")
@admin_only
def admin():
    with db() as con:
        apps = con.execute("SELECT * FROM apps ORDER BY id DESC").fetchall()
        pending = con.execute(
            "SELECT * FROM reviews WHERE approved=0 ORDER BY id DESC"
        ).fetchall()

    cards = "".join(
        f"""<div class="card"><b>{a['name']}</b>
        <p class="muted">{a['downloads']} دانلود</p>
        <a class="btn" href="/admin/edit/{a['id']}">ویرایش</a>
        <form method="post" action="/admin/delete/{a['id']}" style="display:inline"
        onsubmit="return confirm('حذف شود؟')">
        <button class="btn red">حذف</button></form></div>"""
        for a in apps
    )

    waiting = "".join(
        f"""<div class="card"><b>{r['username']}</b> — {r['rating']} ستاره
        <p>{r['comment']}</p>
        <form method="post" action="/admin/approve/{r['id']}">
        <button class="btn green">تأیید نظر</button></form></div>"""
        for r in pending
    )

    content = """
    <div class="card">
    <h2>مدیریت فروشگاه</h2>
    <a class="btn" href="/admin/add">افزودن برنامه جدید</a>
    <a class="btn gray" href="/logout">خروج</a>
    </div>
    <h3>برنامه‌ها</h3>""" + (cards or "<p>برنامه‌ای وجود ندارد.</p>") + """
    <h3>نظرات در انتظار تأیید</h3>""" + (waiting or "<p>نظری در انتظار نیست.</p>")

    return page("مدیریت", content)

@app.route("/admin/add", methods=["GET", "POST"])
@admin_only
def add_app():
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        platform = request.form.get("platform", "")
        file = save_upload(request.files.get("file"), ALLOWED)
        icon = save_upload(request.files.get("icon"), IMAGE_EXT)

        if not name or platform not in ("android", "computer") or not file:
            flash("نام، پلتفرم معتبر و فایل نصب الزامی هستند.")
            return redirect(url_for("add_app"))

        with db() as con:
            cur = con.execute("""
            INSERT INTO apps(name,developer,description,platform,category,
            version,size,icon,file)
            VALUES(?,?,?,?,?,?,?,?,?)
            """, (
                name[:150],
                request.form.get("developer", "")[:150],
                request.form.get("description", "")[:5000],
                platform,
                request.form.get("category", "")[:80],
                request.form.get("version", "")[:50],
                request.form.get("size", "")[:50],
                icon, file
            ))
            app_id = cur.lastrowid

            for shot in request.files.getlist("screenshots"):
                saved = save_upload(shot, IMAGE_EXT)
                if saved:
                    con.execute(
                        "INSERT INTO screenshots(app_id,image) VALUES(?,?)",
                        (app_id, saved)
                    )

        flash("برنامه منتشر شد.")
        return redirect(url_for("admin"))

    content = """
    <div class="card">
    <h2>افزودن برنامه</h2>
    <form method="post" enctype="multipart/form-data">
    <label>نام برنامه</label><input name="name" required>
    <label>سازنده</label><input name="developer">
    <label>توضیحات کامل</label><textarea name="description"></textarea>
    <label>پلتفرم</label>
    <select name="platform"><option value="android">اندروید</option>
    <option value="computer">کامپیوتر</option></select>
    <label>دسته‌بندی</label><input name="category" placeholder="بازی، ابزار، آموزشی...">
    <label>نسخه</label><input name="version">
    <label>حجم</label><input name="size" placeholder="مثلاً 45 MB">
    <label>آیکون برنامه</label><input type="file" name="icon" accept="image/*">
    <label>فایل نصب (APK / EXE / ZIP و ...)</label>
    <input type="file" name="file" required>
    <label>تصاویر و اسکرین‌شات‌ها (چند تصویر)</label>
    <input type="file" name="screenshots" accept="image/*" multiple>
    <button class="btn green">انتشار برنامه</button>
    </form></div>"""
    return page("افزودن برنامه", content)

@app.route("/admin/edit/<int:app_id>", methods=["GET", "POST"])
@admin_only
def edit_app(app_id):
    with db() as con:
        a = con.execute("SELECT * FROM apps WHERE id=?", (app_id,)).fetchone()
        if not a:
            abort(404)

        if request.method == "POST":
            con.execute("""
            UPDATE apps SET name=?,developer=?,description=?,category=?,
            version=?,size=? WHERE id=?
            """, (
                request.form.get("name", "").strip()[:150],
                request.form.get("developer", "")[:150],
                request.form.get("description", "")[:5000],
                request.form.get("category", "")[:80],
                request.form.get("version", "")[:50],
                request.form.get("size", "")[:50],
                app_id
            ))
            return redirect(url_for("admin"))

    content = f"""
    <div class="card"><h2>ویرایش برنامه</h2>
    <form method="post">
    <label>نام</label><input name="name" value="{a['name']}" required>
    <label>سازنده</label><input name="developer" value="{a['developer'] or ''}">
    <label>توضیحات</label><textarea name="description">{a['description'] or ''}</textarea>
    <label>دسته‌بندی</label><input name="category" value="{a['category'] or ''}">
    <label>نسخه</label><input name="version" value="{a['version'] or ''}">
    <label>حجم</label><input name="size" value="{a['size'] or ''}">
    <button class="btn">ذخیره تغییرات</button>
    </form></div>"""
    return page("ویرایش", content)

@app.route("/admin/delete/<int:app_id>", methods=["POST"])
@admin_only
def delete_app(app_id):
    with db() as con:
        a = con.execute("SELECT * FROM apps WHERE id=?", (app_id,)).fetchone()
        if a:
            names = [a["file"], a["icon"]]
            shots = con.execute(
                "SELECT image FROM screenshots WHERE app_id=?", (app_id,)
            ).fetchall()
            names.extend(s["image"] for s in shots)
            for name in names:
                if name:
                    path = os.path.join(UPLOAD_DIR, name)
                    if os.path.isfile(path):
                        os.remove(path)
            con.execute("DELETE FROM screenshots WHERE app_id=?", (app_id,))
            con.execute("DELETE FROM reviews WHERE app_id=?", (app_id,))
            con.execute("DELETE FROM apps WHERE id=?", (app_id,))
    return redirect(url_for("admin"))

@app.route("/admin/approve/<int:review_id>", methods=["POST"])
@admin_only
def approve(review_id):
    with db() as con:
        con.execute("UPDATE reviews SET approved=1 WHERE id=?", (review_id,))
    return redirect(url_for("admin"))

@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("home"))

@app.errorhandler(413)
def too_large(error):
    return "حجم فایل از محدودیت ۲۰۰ مگابایت بیشتر است.", 413

if __name__ == "__main__":
    app.run(host="127.0.0.1", port=int(os.environ.get("PORT", 5000)))

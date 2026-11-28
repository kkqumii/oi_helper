import os
import uuid
from flask import send_from_directory
from PIL import Image, ImageEnhance
from rembg import remove
from werkzeug.utils import secure_filename
import hashlib
from flask import Flask, render_template, request, redirect, url_for, abort, flash
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address
from config import Config
from models import db, Ad, CATEGORIES
from forms import AdForm
from datetime import datetime, timedelta
from models import db, Ad, Question, Answer, CATEGORIES
from forms import AdForm, QuestionForm, AnswerForm

app = Flask(__name__)
app.config.from_object(Config)
db.init_app(app)

# загрузка картинок
app.config['UPLOAD_FOLDER'] = os.path.join(app.root_path, 'static', 'uploads')
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024 # Максимум 16 МБ
os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True) # Создаем папку, если ее нет

limiter = Limiter(
    key_func=get_remote_address,
    app=app,
    default_limits=["200 per day", "50 per hour"],
    storage_uri="memory://",
)

def hash_ip(ip: str) -> str:
    # хэш без персональных данных
    return hashlib.sha256((ip + app.config["SECRET_KEY"]).encode()).hexdigest()[:32]


def cleanup_old_ads():
    """Удаляет объявления старше 7 дней"""
    cutoff_date = datetime.utcnow() - timedelta(days=7)

    # Ищем все объявления, которые старше 7 дней
    old_ads = Ad.query.filter(Ad.created_at < cutoff_date).all()

    if old_ads:
        for ad in old_ads:
            db.session.delete(ad)
        db.session.commit()
        print(f"[Очистка] Удалено старых объявлений: {len(old_ads)}")


@app.route("/")
def index():
    # Вызываем очистку при каждом заходе на главную
    cleanup_old_ads()

    # Считаем объявления по категориям для главной
    counts = {c: Ad.query.filter_by(category=c).count() for c in CATEGORIES}
    latest = Ad.query.order_by(Ad.created_at.desc()).limit(6).all()
    return render_template("index.html", counts=counts, latest=latest, categories=CATEGORIES)


@app.route("/ads")
def ad_list():
    category = request.args.get("category")
    q = request.args.get("q", "").strip()
    query = Ad.query

    if category in CATEGORIES:
        query = query.filter_by(category=category)

    if q:
        like = f"%{q}%"
        query = query.filter(
            db.or_(
                Ad.title.ilike(like),
                Ad.description.ilike(like),
            )
        )

    ads = query.order_by(Ad.created_at.desc()).limit(100).all()
    return render_template("ad_list.html", ads=ads, categories=CATEGORIES,
                           current_category=category, q=q)

@app.route("/ads/<int:ad_id>")
def ad_detail(ad_id):
    ad = Ad.query.get_or_404(ad_id)
    return render_template("ad_detail.html", ad=ad, categories=CATEGORIES)

@app.route("/ads/new", methods=["GET", "POST"])
@limiter.limit("3 per hour")  # не более 3х в час хули
def ad_create():
    form = AdForm()
    if form.validate_on_submit():
        ip = request.headers.get("X-Forwarded-For", request.remote_addr or "")
        ip_h = hash_ip(ip.split(",")[0].strip())

        # проверка на дубликат
        from datetime import datetime, timedelta
        recent = Ad.query.filter(
            Ad.ip_hash == ip_h,
            Ad.title == form.title.data,
            Ad.created_at > datetime.utcnow() - timedelta(hours=1),
        ).first()
        if recent:
            flash("Похоже, такое объявление уже недавно публиковалось.", "warning")
            return redirect(url_for("ad_detail", ad_id=recent.id))

        ad = Ad(
            category=form.category.data,
            title=form.title.data.strip(),
            description=form.description.data.strip(),
            contact=form.contact.data.strip(),
            ip_hash=ip_h,
        )
        db.session.add(ad)
        db.session.commit()
        flash("Объявление опубликовано!", "success")
        return redirect(url_for("ad_detail", ad_id=ad.id))

    return render_template("ad_create.html", form=form, categories=CATEGORIES)

@app.errorhandler(429)
def ratelimit_handler(e):
    return render_template("429.html"), 429  # ошибочность

@app.context_processor
def inject_globals():
    return {"CATEGORIES": CATEGORIES}


@app.route("/design-tools", methods=["GET", "POST"])
def design_tools():
    if request.method == "POST":
        if 'image' not in request.files:
            flash('Файл не найден', 'warning')
            return redirect(request.url)

        file = request.files['image']
        if file.filename == '':
            flash('Вы не выбрали файл', 'warning')
            return redirect(request.url)

        if file:
            filename = secure_filename(file.filename)
            unique_filename = f"{uuid.uuid4().hex}_{filename}"
            filepath = os.path.join(app.config['UPLOAD_FOLDER'], unique_filename)
            file.save(filepath)

            action = request.form.get('action')
            result_filename = f"result_{unique_filename}"
            result_path = os.path.join(app.config['UPLOAD_FOLDER'], result_filename)

            try:
                # 1. ОПТИМИЗАЦИЯ: Уменьшаем картинку, если она слишком большая
                # Это ускорит работу в разы и сэкономит память
                img = Image.open(filepath)
                if img.width > 1200 or img.height > 1200:
                    img.thumbnail((1200, 1200), Image.LANCZOS)
                    img.save(filepath)  # Перезаписываем оригинал уменьшенной версией

                # 2. ОБРАБОТКА
                if action == 'remove_bg':
                    from rembg import remove
                    with open(filepath, 'rb') as i:
                        input_data = i.read()
                    # Убираем фон
                    output_data = remove(input_data)
                    with open(result_path, 'wb') as o:
                        o.write(output_data)

                elif action == 'enhance':
                    # Простое улучшение качества (для тяжелых картинок работает быстрее)
                    img = Image.open(filepath)
                    img = img.resize((img.width * 2, img.height * 2), Image.LANCZOS)
                    # (Для реального улучшения нужен Real-ESRGAN, но для MVP хватит)
                    img.save(result_path)

                return render_template("design_tools.html", result_image=result_filename)

            except Exception as e:
                # Если нейросеть не скачалась или упала — покажем ошибку
                flash(f'Ошибка обработки: {str(e)}', 'warning')
                print(f"!!! ОШИБКА: {str(e)} !!!")
                return redirect(request.url)

    return render_template("design_tools.html")


# --- ФОРУМ ---

@app.route("/forum")
def forum():
    q = request.args.get("q", "").strip()
    query = Question.query

    if q:
        like = f"%{q}%"
        query = query.filter(db.or_(
            Question.title.ilike(like),
            Question.body.ilike(like)
        ))

    questions = query.order_by(Question.created_at.desc()).limit(50).all()
    return render_template("forum.html", questions=questions, q=q)


@app.route("/forum/ask", methods=["GET", "POST"])
def forum_ask():
    form = QuestionForm()
    if form.validate_on_submit():
        question = Question(
            title=form.title.data.strip(),
            body=form.body.data.strip(),
            author=form.author.data.strip() or "Аноним"
        )
        db.session.add(question)
        db.session.commit()
        flash("Вопрос опубликован!", "success")
        return redirect(url_for("forum_question", question_id=question.id))
    return render_template("forum_ask.html", form=form)


@app.route("/forum/question/<int:question_id>", methods=["GET", "POST"])
def forum_question(question_id):
    question = Question.query.get_or_404(question_id)
    form = AnswerForm()

    if form.validate_on_submit():
        answer = Answer(
            question_id=question.id,
            body=form.body.data.strip(),
            author=form.author.data.strip() or "Аноним"
        )
        db.session.add(answer)
        db.session.commit()
        flash("Ответ добавлен!", "success")
        return redirect(url_for("forum_question", question_id=question.id))

    return render_template("forum_question.html", question=question, form=form)

if __name__ == "__main__":
    with app.app_context():
        db.create_all()
    app.run(debug=True)
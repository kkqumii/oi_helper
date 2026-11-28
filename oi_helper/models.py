from datetime import datetime
from flask_sqlalchemy import SQLAlchemy

db = SQLAlchemy()

 # классификация объявлений
CATEGORIES = {
    "music": "НАБОР В ГРУППУ",
    "staff": "НАБОР В ПРОД ТИМ",
    "designer": "ПОИСК КЛИЕНТОВ",
    "client": "ПОИСК ДИЗАЙНЕРА/СВОДЧИКА/ДРУГОЕ",
}

class Ad(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    category = db.Column(db.String(20), nullable=False, index=True)
    title = db.Column(db.String(120), nullable=False)
    description = db.Column(db.Text, nullable=False)
    contact = db.Column(db.String(200), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, index=True)
    ip_hash = db.Column(db.String(64), index=True)

class Question(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(200), nullable=False)
    body = db.Column(db.Text, nullable=False)
    author = db.Column(db.String(50), default="Аноним") # Имя или "Аноним"
    created_at = db.Column(db.DateTime, default=datetime.utcnow, index=True)
    # Связь с ответами (удалятся вместе с вопросом)
    answers = db.relationship('Answer', backref='question', cascade="all, delete-orphan", lazy=True)

class Answer(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    question_id = db.Column(db.Integer, db.ForeignKey('question.id'), nullable=False)
    body = db.Column(db.Text, nullable=False)
    author = db.Column(db.String(50), default="Аноним")
    created_at = db.Column(db.DateTime, default=datetime.utcnow, index=True)
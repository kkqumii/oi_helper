from flask_wtf import FlaskForm
from wtforms import StringField, TextAreaField, SelectField, BooleanField, SubmitField
from wtforms.validators import DataRequired, Length, Optional

class AdForm(FlaskForm):
    category = SelectField("Категория", choices=list({
        "music": "НАБОР В ГРУППУ",
    "staff": "НАБОР В ПРОД ТИМ",
    "designer": "ПОИСК КЛИЕНТОВ",
    "client": "ПОИСК ДИЗАЙНЕРА/СВОДЧИКА/ДРУГОЕ"
    }.items()), validators=[DataRequired()])
    title = StringField("Заголовок", validators=[DataRequired(), Length(5, 120)])
    description = TextAreaField("Описание", validators=[DataRequired(), Length(20, 3000)])
    contact = StringField("Контакт (Telegram user)", validators=[DataRequired(), Length(3, 200)])
    submit = SubmitField("Опубликовать")

class QuestionForm(FlaskForm):
    title = StringField("Заголовок вопроса", validators=[DataRequired(), Length(5, 200)])
    body = TextAreaField("Суть вопроса", validators=[DataRequired(), Length(10, 5000)])
    author = StringField("Ваше имя (необязательно)", validators=[Optional(), Length(0, 50)])
    submit = SubmitField("Задать вопрос")

class AnswerForm(FlaskForm):
    body = TextAreaField("Ваш ответ", validators=[DataRequired(), Length(5, 5000)])
    author = StringField("Ваше имя (необязательно)", validators=[Optional(), Length(0, 50)])
    submit = SubmitField("Ответить")
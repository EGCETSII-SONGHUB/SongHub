from flask_wtf import FlaskForm
from wtforms import SubmitField


class TwofactorForm(FlaskForm):
    submit = SubmitField("Save twofactor")

from flask_wtf import FlaskForm
from wtforms import StringField
from wtforms.validators import DataRequired, Regexp


def _strip_spaces(value):
    return value.replace(" ", "") if value else value


class TwoFactorCodeForm(FlaskForm):
    code = StringField(
        "Authentication code",
        filters=[_strip_spaces],
        validators=[DataRequired(), Regexp(r"^\d{6}$", message="Enter the 6-digit code from your app.")],
    )

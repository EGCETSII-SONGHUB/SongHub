from app import db


class Twofactor(db.Model):
    id = db.Column(db.Integer, primary_key=True)

    def __repr__(self):
        return f"Twofactor<{self.id}>"

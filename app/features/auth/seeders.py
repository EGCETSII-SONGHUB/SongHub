from splent_framework.seeders.BaseSeeder import BaseSeeder

from app import db
from app.features.auth.models import Role, User
from app.features.profile.models import UserProfile

DEFAULT_USERS = (
    ("user1@example.com", "1234", Role.USER, "John", "Doe", "Some University", ""),
    ("user2@example.com", "1234", Role.USER, "Jane", "Doe", "Some University", ""),
    ("admin@example.com", "1234", Role.ADMIN, "Ada", "Admin", "Some University", ""),
    ("curator@example.com", "1234", Role.CURATOR, "Carl", "Curator", "Some University", ""),
    ("songhub@example.com", "1234", Role.USER, "Music", "Curator", "SongHub", "0000-0000-0000-0099"),
)


def ensure_default_users() -> None:
    """Idempotently ensure default demo accounts exist and are email-verified."""
    try:
        changed = False
        for email, password, role, name, surname, affiliation, orcid in DEFAULT_USERS:
            user = User.query.filter_by(email=email).first()
            if user is None:
                user = User(email=email, password=password, role=role, email_verified=True)
                db.session.add(user)
                db.session.flush()
                changed = True
            elif not user.email_verified:
                user.email_verified = True
                changed = True

            if user.profile is None:
                db.session.add(
                    UserProfile(
                        user_id=user.id,
                        orcid=orcid,
                        affiliation=affiliation,
                        name=name,
                        surname=surname,
                    )
                )
                changed = True

        if changed:
            db.session.commit()
    except Exception:
        db.session.rollback()
        raise


class AuthSeeder(BaseSeeder):

    priority = 1  # Higher priority

    def run(self):

        # Seeding users
        users = [
            User(email="user1@example.com", password="1234", email_verified=True),
            User(email="user2@example.com", password="1234", email_verified=True),
            User(email="admin@example.com", password="1234", role=Role.ADMIN, email_verified=True),
            User(email="curator@example.com", password="1234", role=Role.CURATOR, email_verified=True),
        ]

        # Inserted users with their assigned IDs are returned by `self.seed`.
        seeded_users = self.seed(users)

        # Create profiles for each user inserted.
        user_profiles = []
        names = [("John", "Doe"), ("Jane", "Doe"), ("Ada", "Admin"), ("Carl", "Curator")]

        for user, name in zip(seeded_users, names):
            profile_data = {
                "user_id": user.id,
                "orcid": "",
                "affiliation": "Some University",
                "name": name[0],
                "surname": name[1],
            }
            user_profile = UserProfile(**profile_data)
            user_profiles.append(user_profile)

        # Seeding user profiles
        self.seed(user_profiles)

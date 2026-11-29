from splent_framework.repositories.BaseRepository import BaseRepository

from app.features.twofactor.models import Twofactor


class TwofactorRepository(BaseRepository):
    def __init__(self):
        super().__init__(Twofactor)

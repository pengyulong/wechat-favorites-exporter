from dataclasses import dataclass


@dataclass(frozen=True)
class FavoriteRecord:
    favorite_time: str
    title: str
    url: str

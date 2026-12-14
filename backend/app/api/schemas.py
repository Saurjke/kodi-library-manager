from typing import Literal

from pydantic import BaseModel, ConfigDict


class StoredRecord(BaseModel):
    # SQLite migrations add fields consumed by older and newer clients.
    model_config = ConfigDict(extra="allow")

    id: int


class MediaSummary(StoredRecord):
    title: str | None = None
    year: int | str | None = None
    poster: str | None = None
    rating: float | str | None = None
    resolution: str | None = None
    genres: str | None = None


class EnglishTitle(BaseModel):
    title: str | None
    russian_title: str | None
    primary_is_english: bool
    source: Literal["kodi", "wikidata"] | None


class TitleRefresh(BaseModel):
    state: Literal["idle", "running", "completed", "error"]
    checked: int
    total: int


class MovieDetail(MediaSummary):
    original_title: str | None = None
    english_title: EnglishTitle | None = None
    plot: str | None = None
    fanart: str | None = None
    file_path: str | None = None


class Season(StoredRecord):
    number: int | None
    name: str | None
    poster: str | None


class Episode(StoredRecord):
    season_number: int | None
    number: int | None
    title: str | None
    file_path: str | None
    thumb: str | None
    premiered: str | None = None
    runtime_seconds: int | None = None


class ShowDetail(MediaSummary):
    season_resolutions: dict[int, str] | None = None
    original_title: str | None = None
    english_title: EnglishTitle | None = None
    plot: str | None = None
    fanart: str | None = None
    seasons: list[Season]
    episodes: list[Episode]


class Collection(StoredRecord):
    title: str | None
    overview: str | None
    poster: str | None
    fanart: str | None
    movie_count: int
    expected_count: int | None


class CollectionDetail(Collection):
    movies: list[MediaSummary]
    previous_id: int | None = None
    next_id: int | None = None


class Items[T](BaseModel):
    items: list[T]


class CatalogPage[T](Items[T]):
    total: int
    page: int
    per_page: int
    pages: int
    duplicates_scanning: bool = False


class MediaPage(CatalogPage[MediaSummary]):
    years: list[int | str]
    genres: list[str]


class Dubbing(StoredRecord):
    media_type: Literal["movie", "episode"]
    media_id: int
    name: str
    dubbing_type: str | None = None
    source: Literal["manual", "file"] = "manual"


class SeasonDubbing(StoredRecord):
    show_id: int
    season_number: int
    name: str
    position: int
    dubbing_type: str | None
    source: Literal["manual", "file"] = "manual"


class EpisodeDubbing(BaseModel):
    episode_id: int
    season_number: int | None
    episode_number: int | None
    episode_title: str | None
    id: int | None
    name: str | None

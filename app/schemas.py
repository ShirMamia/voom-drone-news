from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class ArticleOut(BaseModel):
    id: int
    title: str
    description: str | None = None
    url: str
    source_name: str | None = None
    author: str | None = None
    published_at: datetime
    image_url: str | None = None
    content: str | None = None
    fetched_at: datetime

    model_config = ConfigDict(from_attributes=True)


class NewsListOut(BaseModel):
    articles: list[ArticleOut]
    total: int = Field(ge=0)


class RefreshResult(BaseModel):
    fetched: int = Field(ge=0)
    saved: int = Field(ge=0)
    skipped_duplicates: int = Field(ge=0)
    skipped_invalid: int = Field(ge=0)


class HealthOut(BaseModel):
    status: Literal["ok"]


class AuthorInfoOut(BaseModel):
    article_id: int
    author: str | None
    available: bool
    source: str | None = None
    title: str | None = None
    summary: str | None = None
    url: str | None = None

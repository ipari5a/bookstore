# Pydantic schemas = shape of request and response bodies.
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field


class BookCreate(BaseModel):
    # extra="allow": any extra field (pages, file_size_mb, format, ...) is kept.
    model_config = ConfigDict(extra="allow")

    title: str = Field(min_length=1)
    author: str = Field(min_length=1)
    price: float = Field(ge=0)
    stock: int = Field(ge=0)


class BookUpdate(BaseModel):
    # All fields optional: only the sent fields are changed.
    model_config = ConfigDict(extra="allow")

    title: Optional[str] = Field(default=None, min_length=1)
    author: Optional[str] = Field(default=None, min_length=1)
    price: Optional[float] = Field(default=None, ge=0)
    stock: Optional[int] = Field(default=None, ge=0)


class BookOut(BaseModel):
    model_config = ConfigDict(extra="allow")

    id: str
    title: str
    author: str
    price: float
    stock: int


class DecreaseStock(BaseModel):
    quantity: int = Field(gt=0)

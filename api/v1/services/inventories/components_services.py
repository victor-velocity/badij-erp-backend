from pydantic import BaseModel, Field
from typing import Optional


class ComponentCreateSchema(BaseModel):
    name: str
    description: Optional[str] = None
    stock_quantity: int = Field(default=0)
    sku: str
    component_image: Optional[str] = None

    class Config:
        extra = "forbid"

class ComponentUpdateSchema(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    stock_quantity: Optional[int] = Field(default=0)
    sku: Optional[str] = None
    component_image: Optional[str] = None

    class Config:
        extra = "forbid"
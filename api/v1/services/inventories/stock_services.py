from pydantice import BaseModel, Field
from typing import Optional, Literal
from flask import g

class BoxCreateSchema(BaseModel):
    contents_type: str
    contents_id: Literal['product', 'component']
    barcode: str
    quantity_in_box: int = Field(default=1)
    status: Literal['in_stock', 'sold', 'damaged', 'quarantined'] = Field(default='in_stock')
    location: Optional[str] = None
    shelf_code: Optional[str] = None

    class Config:
        extra = "forbid"

class BoxUpdateSchema(BaseModel):
    contents_type: Optional[str] = None
    contents_id: Optional[Literal['product', 'component']] = None
    barcode: Optional[str] = None
    quantity_in_box: Optional[int] = None
    status: Optional[Literal['in_stock', 'sold', 'damaged', 'quarantined']] = None
    location: Optional[str] = None
    shelf_code: Optional[str] = None

    class Config:
        extra = "forbid"


def add_new_stock(data: dict):
    """
    Add new stock to the inventory.
    """
    box_schema = BoxCreateSchema(**data)
    box_data = box_schema.model_dump()

    table = data.type + 's'  # 'products' or 'components'

    # Check if the item exists
    item_check = g.supabase_user_client.from_(table).select('id, stock_quantity').eq('id', box_data['contents_id']).execute()

    if not (item_check.data and len(item_check.data) > 0):
        raise ValueError(f"{data['type'].capitalize()} with ID {box_data['contents_id']} does not exist.")
    
    # Insert the new box
    g.supabase_user_client.from_('boxes').insert(box_data).execute()

    existing_item = item_check.data[0]
    new_quantity = existing_item['stock_quantity'] + box_data['quantity_in_box']
    g.supabase_user_client.from_(table).update({'stock_quantity': new_quantity}).eq('id', existing_item['id']).execute()

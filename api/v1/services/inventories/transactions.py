from pydantic import BaseModel, Field
from typing import Optional, Literal
from flask import g
import secrets
import string

class BoxCreateSchema(BaseModel):
    contents_id: str
    contents_type: Literal['product', 'component']
    batch_id: str
    quantity_in_box: int = Field(default=1)
    status: Literal['in_stock', 'sold', 'damaged', 'quarantined'] = Field(default='in_stock')
    location_id: Optional[str] = None
    shelf_code: Optional[str] = None

class BoxUpdateSchema(BaseModel):
    contents_id: Optional[str] = None
    contents_type: Optional[Literal['product', 'component']] = None
    quantity_in_box: Optional[int] = None
    status: Optional[Literal['in_stock', 'sold', 'damaged', 'quarantined']] = None
    location_id: Optional[str] = None
    shelf_code: Optional[str] = None
    batch_id: Optional[str] = None

    class Config:
        extra = "forbid"

class TransactionCreateSchema(BaseModel):
    type: Literal['inbound', 'outbound']
    # order_id: Optional[str] = None
    batch_id: Optional[str] = None
    notes: Optional[str] = None
    created_by: str

    class Config:
        extra = "forbid"


def generate_barcode(sku, batch_number) -> str:
    """
    Generate a unique barcode for the box.
    """
    random_string = ''.join(secrets.choice(string.ascii_uppercase + string.digits) for _ in range(6))
    return f"QR-{sku}-{batch_number}-{random_string}"


def add_new_stock(data: dict):
    """
    Add new stock to the inventory.
    """
    """Algorithm

    1. Validate input
    2. Check the type of stock
    
    """
    table = 'products' if data['contents_type'] == 'product' else 'components'
    sku = g.supabase_user_client.from_(table).select('sku').eq(data['contents_type'] + '_id', data['contents_id']).execute().data[0]['sku']
    batch_number = g.supabase_user_client.from_('import_batches').select('batch_number').eq('batch_id', data['batch_id']).execute().data[0]['batch_number']

    # validate_stock = BoxCreateSchema(
    #     content_type=data['contents_type'], 
    #     content_id=data['contents_id'], 
    #     quantity_in_box=data['quantity_in_box'], 
    #     status=data['status'],
    #     batch_id=data['batch_id'],
    #     location_id=data['location_id'],
    #     shelf_code=data['shelf_code']
    # )

    validate_stock = BoxCreateSchema(**data)

    stock_data = validate_stock.model_dump()
    all_stocks = [stock_data.copy() for _ in range(data['boxes_count'])]
    for stock in all_stocks:
         stock['barcode'] = generate_barcode(sku, batch_number)
    
    response = g.supabase_user_client.from_('boxes').insert(all_stocks).execute()
    if response.data and len(response.data) == data['boxes_count']:
        # g.supabase_user_client.rpc(update_prod) #add function to update product stock
        g.supabase_user_client.rpc('update_stock', {
            'p_contents_type': data['contents_type'], 
            'p_contents_id': data['contents_id'], 
            'p_quantity_change': data['boxes_count'] * data['quantity_in_box']
        }).execute()

        created_by = g.supabase_user_client.from_('employees').select('id').eq('user_id', g.current_user).execute().data[0]['id']

        transaction_data = {
            "type": "inbound",
            "batch_id": data['batch_id'],
            "notes": f'Added {data["boxes_count"]} new boxes of {data["contents_type"]} {sku}',
            "created_by": created_by
        }

        validated_transaction = TransactionCreateSchema(**transaction_data)
        transaction = validated_transaction.model_dump()
        create_transaction = g.supabase_user_client.from_('inventory_transactions').insert(transaction).execute()
        if not create_transaction.data:
            raise Exception("Failed to create inventory transaction")

        return create_transaction.data
    
    raise Exception("Failed to add new stock")


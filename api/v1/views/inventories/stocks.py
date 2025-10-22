from flask import g, current_app, jsonify, request
from api.v1.views import app_views
from api.v1.auth import login_required, role_required
from pydantic import ValidationError
from api.v1.services.inventories.transactions import (
    add_new_stock,
    get_all_stocks,
    get_stock_by_id,
    get_stock_by_location,
    sell_stock
)
import traceback



@app_views.route('/stocks', methods=['GET'], strict_slashes=False)
@role_required(['super_admin', 'manager', 'user'])
@login_required
def fetch_stocks():
    """
    Retrieve all stock entries with product and component breakdown.
    """
    try:
        user = g.supabase_user_client.from_('employees').select('department:department_id(name)').eq('user_id', g.current_user).execute()
        department = user.data[0]['department']['name']
        if department in ['warehouse', 'sales'] or g.user_role == 'super_admin':
            try:
                print
                stocks = get_all_stocks()
                return jsonify({
                    "status": "success",
                    "data": stocks
                }), 200
            except Exception as e:
                current_app.logger.error(f"Error fetching stocks: {str(e)}")
                traceback.print_exc()
                return jsonify({
                    "status": "error",
                    "message": str(e)
                }), 500
        return jsonify({
            "status": "error",
            "message": "You do not have permission to perform this action"
        }), 403
        
    except Exception as e:
        traceback.print_exc()
        return jsonify({
            "status": "error",
            "message": str(e)
        }), 500

@app_views.route('/stocks/<string:product_id>', methods=['GET'], strict_slashes=False)
@role_required(['super_admin', 'manager', 'user'])
@login_required
def fetch_stock_by_id(product_id):
    """
    Retrieve stock details for a specific product by its ID.
    """
    try:
        user = g.supabase_user_client.from_('employees').select('department:department_id(name)').eq('user_id', g.current_user).execute()
        department = user.data[0]['department']['name']
        if department in ['warehouse', 'sales'] or g.user_role == 'super_admin':
            try:
                stock = get_stock_by_id(product_id)
                if stock:
                    return jsonify({
                        "status": "success",
                        "data": stock
                    }), 200
                else:
                    return jsonify({
                        "status": "error",
                        "message": "Product not found"
                    }), 404
            except Exception as e:
                current_app.logger.error(f"Error fetching stock by ID: {str(e)}")
                traceback.print_exc()
                return jsonify({
                    "status": "error",
                    "message": str(e)
                }), 500
        return jsonify({
            "status": "error",
            "message": "You do not have permission to perform this action"
        }), 403
        
    except Exception as e:
        traceback.print_exc()
        return jsonify({
            "status": "error",
            "message": str(e)
        }), 500


@app_views.route('/stocks/locations/<string:location_id>', methods=['GET'], strict_slashes=False)
@role_required(['super_admin', 'manager', 'user'])
@login_required
def fetch_stock_by_location(location_id):
    """
    Retrieve stock details for a specific location by its ID.
    """
    try:
        user = g.supabase_user_client.from_('employees').select('department:department_id(name)').eq('user_id', g.current_user).execute()
        department = user.data[0]['department']['name']
        if department in ['warehouse', 'sales'] or g.user_role == 'super_admin':
            try:
                stock = get_stock_by_location(location_id)
                if stock:
                    return jsonify({
                        "status": "success",
                        "data": stock
                    }), 200
                else:
                    return jsonify({
                        "status": "error",
                        "message": "Location not found"
                    }), 404
            except Exception as e:
                current_app.logger.error(f"Error fetching stock by location: {str(e)}")
                traceback.print_exc()
                return jsonify({
                    "status": "error",
                    "message": str(e)
                }), 500
        return jsonify({
            "status": "error",
            "message": "You do not have permission to perform this action"
        }), 403
        
    except Exception as e:
        traceback.print_exc()
        return jsonify({
            "status": "error",
            "message": str(e)
        }), 500



@app_views.route('/stocks', methods=['POST'], strict_slashes=False)
@role_required(['super_admin', 'manager'])
@login_required
def create_stock_entry():
    """
    Add new stock entry to the inventory.
    Expected JSON payload:
    {
        "contents_type": "product" or "component",
        "content_id": uuid,
        "quantity_in_box": integer,
        "status": "in_stock" or "out_of_stock" or "sold" or "reserved",
        "location": uuid,
        "shelf": "optional shelf info",
        "batch_id": "uuid",
        "boxes_count": integer,
    }
    """
    try:
        user = g.supabase_user_client.from_('employees').select('department:department_id(name)').eq('user_id', g.current_user).execute()
        department = user.data[0]['department']['name']
        if department == 'warehouse' or g.user_role == 'super_admin':
            data = request.get_json()
            print("Received data:", data)  # Debugging line
            try:
                transaction = add_new_stock(data)
                print("Created stock entry:", transaction)  # Debugging line
                #add the barcodes to database
                for barcode in transaction.get("barcodes", []):
                    try:
                        g.service_supabase_client.from_('barcodes').insert({"barcode": barcode, "transaction_id": transaction['response'][0]['id']}).execute()
                    except Exception as e:
                        current_app.logger.error(f"Error inserting barcode {barcode}: {str(e)}")
                        traceback.print_exc()
                
                return jsonify({
                    "status": "success",
                    "data": transaction['response'],
                    "barcodes": transaction.get("barcodes", [])
                }), 201
            except ValidationError as ve:
                current_app.logger.error(f"Validation error: {ve.json()}")
                return jsonify({
                    "status": "error",
                    "message": ve.errors()
                }), 400
            except Exception as e:
                current_app.logger.error(f"Error adding stock entry: {str(e)}")
                traceback.print_exc()
                return jsonify({
                    "status": "error",
                    "message": str(e)
                }), 500
        return jsonify({
            "status": "error",
            "message": "You do not have permission to perform this action"
        }), 403
    except Exception as e:
        traceback.print_exc()
        return jsonify({
            "status": "error",
            "message": str(e)
        }), 500


# sell stocks
@app_views.route('/stocks/sell', methods=['POST'], strict_slashes=False)
@role_required(['super_admin', 'manager'])
@login_required
def sell_stock_in_batch():
    """
    Sell stock items in batch.
    Expected JSON payload:
    [
    
        {
            "box_id": "uuid",
            "requested_quantity": integer
            "order_id": "uuid"
        }
    ]
    """
    try:
        user = g.supabase_user_client.from_('employees').select('department:department_id(name)').eq('user_id', g.current_user).execute()
        department = user.data[0]['department']['name']
        if department == 'warehouse' or g.user_role == 'super_admin':
            data = request.get_json()
            print("Received data for selling stock:", data)  # Debugging line
            try:
                sold_stocks = sell_stock(data)
                return jsonify({
                    "status": "success",
                    "data": sold_stocks
                }), 200
            except ValueError as ve:
                current_app.logger.error(f"Value error: {str(ve)}")
                return jsonify({
                    "status": "error",
                    "message": str(ve)
                }), 400
            except Exception as e:
                current_app.logger.error(f"Error selling stock: {str(e)}")
                traceback.print_exc()
                return jsonify({
                    "status": "error",
                    "message": str(e)
                }), 500
        return jsonify({
            "status": "error",
            "message": "You do not have permission to perform this action"
        }), 403
    except Exception as e:
        traceback.print_exc()
        return jsonify({
            "status": "error",
            "message": str(e)
        }), 500
    

#get all transactions history
@app_views.route('/inventory/transactions', methods=['GET'], strict_slashes=False)
@role_required(['super_admin', 'manager', 'user'])
@login_required
def fetch_inventory_transactions():
    """
    Retrieve all inventory transactions.
    """
    try:
        user = g.supabase_user_client.from_('employees').select('department:department_id(name)').eq('user_id', g.current_user).execute()
        department = user.data[0]['department']['name']
        if department in ['warehouse', 'sales'] or g.user_role == 'super_admin':
            try:
                transactions = []
                if g.user_role == 'user':
                    transactions = g.service_supabase_client.from_('inventory_transactions').select('*').eq('created_by', user.data[0]['id']).order('transaction_date', desc=True).execute()
                else:
                    transactions = g.service_supabase_client.from_('inventory_transactions').select('*').order('transaction_date', desc=True).execute()
                return jsonify({
                    "status": "success",
                    "data": transactions.data
                }), 200
            except Exception as e:
                current_app.logger.error(f"Error fetching inventory transactions: {str(e)}")
                traceback.print_exc()
                return jsonify({
                    "status": "error",
                    "message": str(e)
                }), 500
        return jsonify({
            "status": "error",
            "message": "You do not have permission to perform this action"
        }), 403
        
    except Exception as e:
        traceback.print_exc()
        return jsonify({
            "status": "error",
            "message": str(e)
        }), 500


#fetch box by barcode
@app_views.route('/stocks/barcode/<string:barcode>', methods=['GET'], strict_slashes=False)
@role_required(['super_admin', 'manager', 'user'])
@login_required
def fetch_stock_by_barcode(barcode):
    """
    Retrieve stock details for a specific box by its barcode.
    """
    try:
        user = g.supabase_user_client.from_('employees').select('department:department_id(name)').eq('user_id', g.current_user).execute()
        department = user.data[0]['department']['name']
        if department in ['warehouse'] or g.user_role == 'super_admin':
            try:
                stock_response = g.service_supabase_client.from_('barcodes').select('*').eq('barcode', barcode).execute()
                if stock_response.data:
                    return jsonify({
                        "status": "success",
                        "data": stock_response.data[0]
                    }), 200
                else:
                    return jsonify({
                        "status": "error",
                        "message": "Barcode not found"
                    }), 404
            except Exception as e:
                current_app.logger.error(f"Error fetching stock by barcode: {str(e)}")
                traceback.print_exc()
                return jsonify({
                    "status": "error",
                    "message": str(e)
                }), 500
        return jsonify({
            "status": "error",
            "message": "You do not have permission to perform this action"
        }), 403
        
    except Exception as e:
        traceback.print_exc()
        return jsonify({
            "status": "error",
            "message": str(e)
        }), 500
    

#Fetch all barcodes for a transaction
@app_views.route('/inventory/transactions/<string:transaction_id>/barcodes', methods=['GET'], strict_slashes=False)
@role_required(['super_admin', 'manager', 'user'])
@login_required
def fetch_barcodes_by_transaction(transaction_id):
    """
    Retrieve all barcodes associated with a specific inventory transaction.
    """
    try:
        user = g.supabase_user_client.from_('employees').select('department:department_id(name)').eq('user_id', g.current_user).execute()
        department = user.data[0]['department']['name']
        if department in ['warehouse', 'sales'] or g.user_role == 'super_admin':
            try:
                barcodes_response = g.service_supabase_client.from_('barcodes').select('*').eq('transaction_id', transaction_id).execute()
                if barcodes_response.data:
                    return jsonify({
                        "status": "success",
                        "data": barcodes_response.data
                    }), 200
                else:
                    return jsonify({
                        "status": "error",
                        "message": "No barcodes found for this transaction"
                    }), 404
            except Exception as e:
                current_app.logger.error(f"Error fetching barcodes by transaction: {str(e)}")
                traceback.print_exc()
                return jsonify({
                    "status": "error",
                    "message": str(e)
                }), 500
        return jsonify({
            "status": "error",
            "message": "You do not have permission to perform this action"
        }), 403
        
    except Exception as e:
        traceback.print_exc()
        return jsonify({
            "status": "error",
            "message": str(e)
        }), 500 

    
#fetch all transactions history
@app_views.route('/inventory/transactions/', methods=['GET'], strict_slashes=False)
@role_required(['super_admin', 'manager", "user'])
@login_required
def fetch_inventory_transactions():
    """
    Retrieve all inventory transactions.
    """
    try:
        user = g.supabase_user_client.from_('employees').select('department:department_id(name)').eq('user_id', g.current_user).execute()
        department = user.data[0]['department']['name']
        if department in ['warehouse'] or g.user_role == 'super_admin':
            try:
                transactions = []
                if g.user_role == 'user':
                    transactions = g.service_supabase_client.from_('inventory_transactions').select('*').eq('created_by', user.data[0]['id']).order('transaction_date', desc=True).execute()
                else:
                    transactions = g.service_supabase_client.from_('inventory_transactions').select('*').order('transaction_date', desc=True).execute()
                return jsonify({
                    "status": "success",
                    "data": transactions.data
                }), 200
            except Exception as e:
                current_app.logger.error(f"Error fetching inventory transactions: {str(e)}")
                traceback.print_exc()
                return jsonify({
                    "status": "error",
                    "message": str(e)
                }), 500
        return jsonify({
            "status": "error",
            "message": "You do not have permission to perform this action"
        }), 403
        
    except Exception as e:
        traceback.print_exc()
        return jsonify({
            "status": "error",
            "message": str(e)
        }), 500
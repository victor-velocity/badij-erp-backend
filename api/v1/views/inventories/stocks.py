from flask import g, current_app, jsonify, request
from api.v1.views import app_views
from api.v1.auth import login_required, role_required
from pydantic import ValidationError
from api.v1.services.inventories.transactions import (
    add_new_stock
)
import traceback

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
                stock_entry = add_new_stock(data)
                return jsonify({
                    "status": "success",
                    "data": stock_entry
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
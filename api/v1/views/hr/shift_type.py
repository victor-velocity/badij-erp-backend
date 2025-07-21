from flask import request, jsonify, g
from api.v1.views import app_views
from api.v1.auth import login_required, role_required
from uuid import UUID
from pydantic import ValidationError
from api.v1.services.shift_services import ShiftTypeCreateSchema, ShiftTypeUpdateSchema

# --- helper function for UUID validation ---
def is_valid_uuid(uuid_string):
    try:
        UUID(uuid_string)
        return True
    except ValueError:
        return False

@app_views.route('/shift_types', methods=['GET'])
@login_required
@role_required(['super_admin', 'hr_manager', 'manager', 'user'])
async def get_shift_types():
    try:
        response = g.supabase_user_client.from_('shift_types').select('*').execute()
        if response.data:
            return jsonify(response.data), 200
        return jsonify({"message": "No shift types found"}), 404
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app_views.route('/shift_types/<uuid:shift_type_id>', methods=['GET'])
@login_required
@role_required(['super_admin', 'hr_manager', 'manager', 'user'])
async def get_shift_type(shift_type_id):
    if not is_valid_uuid(str(shift_type_id)):
        return jsonify({"error": "Invalid shift type ID format"}), 400
    try:
        response = g.supabase_user_client.from_('shift_types').select('*').eq('id', str(shift_type_id)).execute()
        if response.data:
            return jsonify(response.data[0]), 200
        return jsonify({"error": "Shift type not found"}), 404
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app_views.route('/shift_types', methods=['POST'])
@login_required
@role_required(['super_admin', 'hr_manager'])
async def create_shift_type():
    data = request.get_json()
    if not data:
        return jsonify({"error": "No data provided, request body must be JSON"}), 400
    try:
        shift_type_data = ShiftTypeCreateSchema(**data)
        response = g.service_supabase_client.from_('shift_types').insert(shift_type_data.model_dump()).execute()
        return jsonify(response.data[0]), 201
    except ValidationError as e:
        return jsonify({"error": "Validation failed", "details": e.errors()}), 400
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app_views.route('/shift_types/<uuid:shift_type_id>', methods=['PUT'])
@login_required
@role_required(['super_admin', 'hr_manager'])
async def update_shift_type(shift_type_id):
    if not is_valid_uuid(str(shift_type_id)):
        return jsonify({"error": "Invalid shift type ID format"}), 400
    try:
        update_data = ShiftTypeUpdateSchema(**request.get_json())
        update_payload = update_data.model_dump(exclude_unset=True)
        response = g.service_supabase_client.from_('shift_types').update(update_payload).eq('id', str(shift_type_id)).execute()
        if response.data:
            return jsonify(response.data[0]), 200
        return jsonify({"error": "Shift type not found"}), 404
    except ValidationError as e:
        return jsonify({"error": "Validation failed", "details": e.errors()}), 400
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app_views.route('/shift_types/<uuid:shift_type_id>', methods=['DELETE'])
@login_required
@role_required(['super_admin', 'hr_manager'])
async def delete_shift_type(shift_type_id):
    if not is_valid_uuid(str(shift_type_id)):
        return jsonify({"error": "Invalid shift type ID format"}), 400
    try:
        response = g.service_supabase_client.from_('shift_types').delete().eq('id', str(shift_type_id)).execute()
        if response.data:
            return jsonify({"message": f"Shift type {shift_type_id} deleted successfully"}), 200
        return jsonify({"error": "Shift type not found"}), 404
    except Exception as e:
        return jsonify({"error": str(e)}), 500
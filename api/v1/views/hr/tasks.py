from flask import request, jsonify, g
from api.v1.views import app_views
from api.v1.auth import login_required, role_required
from uuid import UUID
from pydantic import ValidationError
from flask_cors import cross_origin
from api.v1.services.task_services import TaskCreateSchema, TaskUpdateSchema

# --- helper function for UUID validation ---
def is_valid_uuid(uuid_string):
    try:
        UUID(uuid_string)
        return True
    except ValueError:
        return False


# Task Endpoints
@app_views.route('/tasks', methods=['GET', 'OPTIONS'])
@login_required
@role_required(['super_admin', 'hr_manager', 'manager', 'user'])
@cross_origin(supports_credentials=True)
def get_tasks():
    if request.method == 'OPTIONS':
        return '', 200
    try:
        response = g.supabase_user_client.from_('tasks').select(
            '*, assigned_to:assigned_to(first_name, last_name, email), created_by:created_by(first_name, last_name, email)'
        ).neq('status', 'Cancelled').execute()
        if response.data:
            return jsonify(response.data), 200
        return jsonify({"message": "No tasks found"}), 404
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app_views.route('/tasks/<uuid:task_id>', methods=['GET'])
@login_required
@role_required(['super_admin', 'hr_manager', 'manager', 'user'])
def get_task(task_id):
    if not is_valid_uuid(str(task_id)):
        return jsonify({"error": "Invalid task ID format"}), 400
    try:
        response = g.supabase_user_client.from_('tasks').select(
            '*, assigned_to:assigned_to(first_name, last_name, email), created_by:created_by(first_name, last_name, email)'
        ).neq('status', 'Cancelled').execute()

        if response.data:
            return jsonify(response.data[0]), 200
        return jsonify({"error": "Task not found"}), 404
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app_views.route('/tasks', methods=['POST'])
@login_required
@role_required(['super_admin', 'hr_manager', 'manager', 'user'])
def create_task():
    data = request.get_json()
    if not data:
        return jsonify({"error": "No data provided, request body must be JSON"}), 400
    try:
        task_data = TaskCreateSchema(**data)
        if not is_valid_uuid(task_data.assigned_to):
            return jsonify({"error": "Invalid assigned_to ID format"}), 400

        # Validate employee exists
        employee_check = g.supabase_user_client.from_('employees').select('id').eq('id', task_data.assigned_to).is_('deleted_at', 'null').execute()
        if not employee_check.data:
            return jsonify({"error": "Assigned employee not found"}), 404

        # Check for leave conflicts
        leave_check = g.supabase_user_client.from_('leave_requests').select('id').eq('employee_id', task_data.assigned_to).eq('status', 'approved').gte('end_date', task_data.start_date.isoformat()).lte('start_date', task_data.end_date.isoformat()).execute()
        if leave_check.data:
            return jsonify({"error": "Task conflicts with approved leave"}), 400

        # Check for shift assignment conflicts
        shift_check = g.supabase_user_client.from_('shift_assignments').select('id').eq('employee_id', task_data.assigned_to).neq('status', 'Cancelled').gte('date', task_data.start_date.isoformat()).lte('date', task_data.end_date.isoformat()).execute()
        if shift_check.data:
            return jsonify({"error": "Task conflicts with shift assignment"}), 400

        # Get creator's employee ID
        creator_response = g.supabase_user_client.from_('employees').select('id').eq('user_id', g.current_user).is_('deleted_at', 'null').execute()
        if not creator_response.data:
            return jsonify({"error": "Creator employee record not found"}), 403

        task_payload = {
            "title": task_data.title,
            "description": task_data.description,
            "start_date": task_data.start_date.isoformat(),
            "end_date": task_data.end_date.isoformat(),
            "due_date": task_data.due_date.isoformat(),
            "attachment_urls": task_data.attachment_urls or [],
            "assigned_to": task_data.assigned_to,
            "created_by": creator_response.data[0]['id'],
            "status": task_data.status
        }
        response = g.service_supabase_client.from_('tasks').insert(task_payload).execute()
        return jsonify(response.data[0]), 201
    except ValidationError as e:
        return jsonify({"error": "Validation failed", "details": e.errors()}), 400
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app_views.route('/tasks/<uuid:task_id>', methods=['PUT'])
@login_required
@role_required(['super_admin', 'hr_manager', 'manager', 'user'])
def update_task(task_id):
    if not is_valid_uuid(str(task_id)):
        return jsonify({"error": "Invalid task ID format"}), 400
    try:
        update_data = TaskUpdateSchema(**request.get_json())
        update_payload = update_data.model_dump(exclude_unset=True)
        if 'assigned_to' in update_payload and not is_valid_uuid(update_payload['assigned_to']):
            return jsonify({"error": "Invalid assigned_to ID format"}), 400

        if any(key in update_payload for key in ['assigned_to', 'start_date', 'end_date']):
            existing_task = g.supabase_user_client.from_('tasks').select('assigned_to, start_date, end_date').eq('id', str(task_id)).neq('status', 'Cancelled').execute()
            if not existing_task.data:
                return jsonify({"error": "Task not found or cancelled"}), 404
            assigned_to = update_payload.get('assigned_to', existing_task.data[0]['assigned_to'])
            start_date = update_payload.get('start_date', existing_task.data[0]['start_date'])
            end_date = update_payload.get('end_date', existing_task.data[0]['end_date'])

            # Validate employee exists
            if 'assigned_to' in update_payload:
                employee_check = g.supabase_user_client.from_('employees').select('id').eq('id', assigned_to).is_('deleted_at', 'null').execute()
                if not employee_check.data:
                    return jsonify({"error": "Assigned employee not found"}), 404

            # Check for leave conflicts
            leave_check = g.supabase_user_client.from_('leave_requests').select('id').eq('employee_id', assigned_to).eq('status', 'approved').gte('end_date', start_date).lte('start_date', end_date).execute()
            if leave_check.data:
                return jsonify({"error": "Updated task conflicts with approved leave"}), 400

            # Check for shift assignment conflicts
            shift_check = g.supabase_user_client.from_('shift_assignments').select('id').eq('employee_id', assigned_to).neq('status', 'Cancelled').gte('date', start_date).lte('date', end_date).execute()
            if shift_check.data:
                return jsonify({"error": "Updated task conflicts with shift assignment"}), 400

        response = g.service_supabase_client.from_('tasks').update(update_payload).eq('id', str(task_id)).neq('status', 'Cancelled').execute()
        if response.data:
            return jsonify(response.data[0]), 200
        return jsonify({"error": "Task not found or cancelled"}), 404
    except ValidationError as e:
        return jsonify({"error": "Validation failed", "details": e.errors()}), 400
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app_views.route('/tasks/<uuid:task_id>', methods=['DELETE'])
@login_required
@role_required(['super_admin', 'hr_manager', 'manager', 'user'])
def delete_task(task_id):
    if not is_valid_uuid(str(task_id)):
        return jsonify({"error": "Invalid task ID format"}), 400
    try:
        response = g.service_supabase_client.from_('tasks').update({"status": "Cancelled"}).eq('id', str(task_id)).execute()
        if response.data:
            return jsonify({"message": f"Task {task_id} cancelled successfully"}), 200
        return jsonify({"error": "Task not found"}), 404
    except Exception as e:
        return jsonify({"error": str(e)}), 500
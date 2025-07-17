from typing import Optional, Dict, Any
from uuid import UUID
from supabase import Client
from flask import g, current_app
from api.v1.services.employee_services import (EmployeeCreateSchema, PaymentCreateSchema)

ALLOWED_ROLES = ['super_admin', 'hr_manager', 'manager', 'employee', 'user']
 

def create_auth_user_and_employee(
    data: dict,
) -> Dict[str, Any]:
    """
    Creates a Supabase Auth user and a linked employee record.
    Handles rollback if employee record creation fails.
    """
    new_user_id = None
    try:
        # 1. Create user in Supabase Auth
        auth_response = g.service_supabase_client.auth.admin.create_user(
          {  
            "email": data['email'],
            "password":data['password'],
            "email_confirm":True,
            "app_metadata": {
                "role": data['initial_role']
            }
        })

        if not auth_response.user:
            raise Exception(f"Failed to create Supabase Auth user: {auth_response.error}")
        print(f"Supabase Auth user created: {auth_response.user.email}")

        new_user_id = auth_response.user.id
        print(f"Supabase Auth user created with ID: {new_user_id} and role: {data['initial_role']}")

        
        # 2. Prepare employee data, linking to the new Supabase Auth user
        validated_employee_data = EmployeeCreateSchema(**data)
        employee_data = validated_employee_data.model_dump(exclude={'email', 'password', 'initial_role'})
        print(f"Employee data prepared for insertion: {employee_data}")
        employee_data['user_id'] = new_user_id
        employee_data['email'] = data['email']


        # 3. Insert employee record into public.employees table
        employee_insert_response = g.supabase_user_client.from_('employees').insert(employee_data).execute()
       
        if not employee_insert_response.data:
            raise Exception(f"Failed to create employee record: {employee_insert_response.error}")
        
        payment_data = PaymentCreateSchema(
            employee_id=str(employee_insert_response.data[0]['id']),
            salary=float(data.get('salary', 0)),
            compensation=float(data.get('compensation', 0)),
            incentive=float(data.get('incentive', 0)),
            bonus=float(data.get('bonus', 0)),
            bank_account_number=data.get('bank_account_number'),
            bank_name=data.get('bank_name'),
            account_name=data.get('account_name')
        )

        # 4. Insert payment record into public.payments table
        payment_response = g.service_supabase_client.from_('payments').insert(payment_data.model_dump()).execute()

        return {
            "message": "Employee and Supabase Auth user created successfully.",
            "employee": employee_insert_response.data[0],
            "payment": payment_response.data[0],
            "auth_user_id": new_user_id,
            "assigned_role": data['initial_role']
        }

    except Exception as e:
        # If employee record creation fails, attempt to delete the Auth user
        if new_user_id:
            print(new_user_id)
            try:
                g.service_supabase_client.auth.admin.delete_user(new_user_id)
                print(f"Auth user {new_user_id} deleted due to employee record creation failure.", e)
            except Exception as delete_error:
                print(f"Failed to delete Auth user {new_user_id} during rollback: {delete_error}")
        raise e # Re-raise the original exception


def update_auth_user_role(
    user_id: UUID,
    new_role: str,
    service_supabase_client: Client
) -> bool:
    """
    Updates the system role of a Supabase Auth user.
    """
    print(f"Updating user {user_id} role to {new_role} in Supabase Auth.")
    try:
        auth_update_response = g.service_supabase_client.auth.admin.update_user_by_id(
            str(user_id), 
            {
                "app_metadata": {"role": new_role}
            }
        )
        if not auth_update_response.user:
            print(f"Warning: Failed to update auth user role for {user_id}. Error: {auth_update_response.error}")
            return False
        print(f"Auth user {user_id} role updated to {new_role}.")
        return True
    except Exception as e:
        print(f"Error updating auth user role for {user_id}: {e}")
        return False
    

from typing import Optional, Dict, Any
from uuid import UUID
from pydantic import BaseModel, EmailStr, Field, ValidationError, validator, field_validator
from supabase import Client
from flask import g, current_app
from api.v1.auth import init_supabase_clients, service_supabase_client
ALLOWED_ROLES = ['super_admin', 'hr_manager', 'manager', 'employee', 'user']

class EmployeeCreateSchema(BaseModel):
    """Schema for creating a new employee and auth user."""
    email: EmailStr = Field(..., description="Email for the new user/employee.")
    password: str = Field(..., min_length=8, description="Password for the new user/employee.")
    initial_role: Optional[str] = Field(..., description="Initial role for the new user/employee.")

    first_name: str = Field(..., min_length=1)
    last_name: str = Field(..., min_length=1)
    hire_date: str = Field(..., description="Hire date in YYYY-MM-DD format.") # Use str for date, convert later if needed
    position: str = Field(..., description="Position ID for the employee.")
    department_id: str = Field(..., description="Department ID for the employee.")

    phone_number: Optional[str] = None
    address: Optional[str] = None
    city: Optional[str] = None
    state: Optional[str] = None
    zip_code: Optional[str] = None
    country: Optional[str] = None
    date_of_birth: Optional[str] = None # Use str for date, convert later if needed
    salary: Optional[float] = Field(None, ge=0)
    employment_status: Optional[str] = 'active'
    supervisor_id: Optional[UUID] = None

    @field_validator('initial_role')
    def validate_initial_role(cls, v):
        if v not in ALLOWED_ROLES:
            raise ValueError(f"Invalid role: {v}. Allowed roles are: {', '.join(ALLOWED_ROLES)}")
        return v
    

class EmployeeUpdateSchema(BaseModel):
    """Schema for updating an existing employee and optionally their role."""
    # Fields that can be updated by HR/Super Admin
    email: Optional[EmailStr] = None
    first_name: Optional[str] = Field(None, min_length=1)
    last_name: Optional[str] = Field(None, min_length=1)
    phone_number: Optional[str] = None
    address: Optional[str] = None
    city: Optional[str] = None
    state: Optional[str] = None
    zip_code: Optional[str] = None
    country: Optional[str] = None
    date_of_birth: Optional[str] = None
    hire_date: Optional[str] = None
    position: Optional[str] = None
    department_id: Optional[UUID] = None
    salary: Optional[float] = Field(None, ge=0)
    employment_status: Optional[str] = None
    supervisor_id: Optional[UUID] = None

    # Role update field (only for HR/Super Admin)
    role: Optional[str] = Field(None, description="New system role for the user.")

    @field_validator('role')
    def validate_role(cls, v):
        if v is not None and v not in ALLOWED_ROLES:
            raise ValueError(f"Invalid role: '{v}'. Must be one of {', '.join(ALLOWED_ROLES)}")
        return v

def create_auth_user_and_employee(
    data: EmployeeCreateSchema,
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
            "email":data.email,
            "password":data.password,
            "email_confirm":True,
            "app_metadata": {
                "role": data.initial_role
            }
        }
        )

        if not auth_response.user:
            raise Exception(f"Failed to create Supabase Auth user: {auth_response.error}")
        print(f"Supabase Auth user created: {auth_response.user.email}")
        new_user_id = auth_response.user.id
        print(f"Supabase Auth user created with ID: {new_user_id} and role: {data.initial_role}")


        # 2. Prepare employee data, linking to the new Supabase Auth user
        employee_data = data.model_dump(exclude={'email', 'password', 'initial_role'})
        employee_data['user_id'] = new_user_id
        employee_data['email'] = data.email


        # 3. Insert employee record into public.employees table
        employee_insert_response = g.supabase_user_client.from_('employees').insert(employee_data).execute()

        if not employee_insert_response.data:
            raise Exception(f"Failed to create employee record: {employee_insert_response.error}")

        return {
            "message": "Employee and Supabase Auth user created successfully.",
            "employee": employee_insert_response.data[0],
            "auth_user_id": new_user_id,
            "assigned_role": data.initial_role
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
    

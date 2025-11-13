from datetime import datetime, time, timedelta
import json
import requests
from dotenv import load_dotenv
from os import getenv
from flask import g
import supabase

load_dotenv()


def calculate_status(emp_id, date, check_in, check_out):
    """
    Calculate attendance status based on shift schedule, leave requests, and check-in/check-out times.
    
    Args:
        emp_id (str): Employee ID from Supabase
        date (str): Date in "YYYY-MM-DD" format
        check_in (str or None): Check-in timestamp or None
        check_out (str or None): Check-out timestamp or None
    
    Returns:
        str or None: Status ('late', 'absent', 'early-departure', 'in-time', 'on-leave') or None if undetermined
    """
    date_time = datetime.fromisoformat(f"{date} 00:00:00")
    date_only = date_time.date()

    # Fetch active shift schedule for the employee on the given date
    shift_schedule = g.supabase_user_client.from_("shift_schedules").select("shift_type_id").eq("employee_id", emp_id).gte("start_date", date).lte("end_date", date).execute()
    if not shift_schedule.data:
        # Default to a standard shift if no schedule found (e.g., 9:00 AM - 5:00 PM)
        shift_start = time(9, 0)
        shift_end = time(17, 0)
    else:
        shift_type_id = shift_schedule.data[0]["shift_type_id"]
        shift_type = g.supabase_user_client.from_("shift_types").select("start_time", "end_time").eq("id", shift_type_id).execute()
        if shift_type.data:
            shift_start = time.fromisoformat(shift_type.data[0]["start_time"])
            shift_end = time.fromisoformat(shift_type.data[0]["end_time"])
        else:
            # Fallback to default shift
            shift_start = time(9, 0)
            shift_end = time(17, 0)

    # Check for approved leave
    leave_requests = g.supabase_user_client.from_("leave_requests").select("start_date", "end_date").eq("employee_id", emp_id).eq("status", "approved").execute()
    on_leave = any(
        date_only >= datetime.fromisoformat(l["start_date"]).date() and 
        date_only <= datetime.fromisoformat(l["end_date"]).date() 
        for l in leave_requests.data
    ) if leave_requests.data else False

    if on_leave:
        return "on-leave"

    # Convert check-in/check-out to time objects if they exist
    check_in_time = datetime.fromisoformat(check_in).time() if check_in else None
    check_out_time = datetime.fromisoformat(check_out).time() if check_out else None

    # Define grace period (e.g., 1 hour) for late/early departure
    grace_period = timedelta(minutes=30)

    if not check_in and not check_out:
        return "absent"

    if check_in_time:
        shift_start_with_grace = (datetime.combine(date_time.date(), shift_start) + grace_period).time()
        if check_in_time > shift_start_with_grace:
            return "late"

    if check_out_time:
        shift_end_with_grace = (datetime.combine(date_time.date(), shift_end) - grace_period).time()
        if check_out_time < shift_end_with_grace:
            return "early-departure"

    if check_in_time and check_in_time <= shift_start and check_out_time and check_out_time >= shift_end:
        return "in-time"

    return None


class BiometricService:
    ZKTECO_URL = getenv("ZKTECO_SERVICE_URL")
    
    def __init__(self):
        self.base_url = self.ZKTECO_URL
        self.headers = {
            'Content-Type': 'application/json',
            'Authorization': "JWT " + self.get_api_token()
        }
    
    @staticmethod
    def get_api_token():
        """Retrieve API token from ZKTeco service"""
        url = f"{BiometricService.ZKTECO_URL}/jwt-api-token-auth/"
        
        payload = {
            "username": getenv("ZKTECO_API_USERNAME"),
            "password": getenv("ZKTECO_API_PASSWORD")
        }
        headers = {
            'Content-Type': 'application/json'
        }
        response = requests.post(url, headers=headers, data=json.dumps(payload))
        if response.status_code == 200:
            return response.json().get('token')
        else:
            raise Exception(f"Failed to retrieve API token: {response.text}")
        
    
    def create_biometric_employee(self, emp_code, first_name, last_name):
        """Create a new employee biometric record in the ZKTeco system"""
        url = f"{self.base_url}/personnel/api/employees/"
        employee_data = {
            "first_name": first_name,
            "last_name": last_name,
            "department": 1,
            "area": [2],
            "emp_code": emp_code
        }
        response = requests.post(url, headers=self.headers, data=json.dumps(employee_data))
        if response.status_code == 201:
            return response.json()
        else:
            raise Exception(f"Failed to create employee: {response.text}")
        
    def delete_biometric_employee(self, emp_id):
        """Delete an employee biometric record from the ZKTeco system"""
        url = f"{self.base_url}/personnel/api/employees/{emp_id}/"
        response = requests.delete(url, headers=self.headers)
        if response.status_code == 204:
            return {"message": f"Employee {emp_id} deleted successfully"}
        else:
            raise Exception(f"Failed to delete employee: {response.text}")
    
    def get_transactions(self, start_date, end_date):
        """Retrieve biometric transactions for a specific employee within a date range, 
        ensuring one check-in and one check-out per employee per day"""
        url = f"{self.base_url}/iclock/api/transactions/?start_time={start_date} 00:00:00&end_time={end_date} 23:59:59&page_size=100"
        response = requests.get(url, headers=self.headers)
        if response.status_code == 200:
            all_transactions = response.json().get('data', [])
            # Group by employee and day, keeping earliest check-in and latest check-out
            employee_transactions = {}

            for transaction in all_transactions:
                emp_code = transaction['emp_code']
                transaction_type = transaction['punch_state_display'].lower().replace(" ", "-")
                punch_time = transaction['punch_time']
                date = punch_time.split(" ")[0]  # Extract date (e.g., "2025-11-13")

                # Initialize employee entry if not present
                if emp_code not in employee_transactions:
                    employee_transactions[emp_code] = {}

                # Initialize day entry if not present
                if date not in employee_transactions[emp_code]:
                    employee_transactions[emp_code][date] = {
                        "check-in": None,
                        "check-out": None
                    }

                # Update check-in with the earliest time
                if transaction_type == "check-in" and (employee_transactions[emp_code][date]["check-in"] is None or punch_time < employee_transactions[emp_code][date]["check-in"]["punch_time"]):
                    employee_transactions[emp_code][date]["check-in"] = {
                        "punch_time": punch_time,
                        "verify_type_display": transaction['verify_type_display'],
                        "upload_time": transaction['upload_time'],
                        "terminal_sn": transaction['terminal_sn']
                    }

                # Update check-out with the latest time
                if transaction_type == "check-out" and (employee_transactions[emp_code][date]["check-out"] is None or punch_time > employee_transactions[emp_code][date]["check-out"]["punch_time"]):
                    employee_transactions[emp_code][date]["check-out"] = {
                        "punch_time": punch_time,
                        "verify_type_display": transaction['verify_type_display'],
                        "upload_time": transaction['upload_time'],
                        "terminal_sn": transaction['terminal_sn']
                    }
            return employee_transactions
        else:
            raise Exception(f"Failed to retrieve transactions: {response.text}")

    def sync_attendance_transactions(self, transactions):
        """sync grouped BioTime transactions in the Supabase attendance_transactions table"""
        current_time = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        for emp_code, dates in transactions.items():
            for date, attendance in dates.items():
                # Handle check-in
                if attendance["check-in"]:
                    check_in_data = {
                        "biotime_id": emp_code,
                        "created_at": current_time,
                        "punch_time": attendance["check-in"]["punch_time"],
                        "verify_type_display": attendance["check-in"]["verify_type_display"],
                        "terminal_sn": attendance["check-in"]["terminal_sn"],
                        "transaction_type": "check-in",
                        "date": date  # Add date column if needed for filtering
                    }
                    try:
                        g.supabase_user_client.from_('attendance_transactions').upsert(check_in_data, on_conflict=['biotime_id', 'date', 'transaction_type']).execute()
                    except Exception as e:
                        raise Exception(f"Failed to store attendance transaction: {str(e)}")
                    
                # Handle check-out
                if attendance["check-out"]:
                    check_out_data = {
                        "biotime_id": emp_code,
                        "created_at": current_time,
                        "punch_time": attendance["check-out"]["punch_time"],
                        "verify_type_display": attendance["check-out"]["verify_type_display"],
                        "terminal_sn": attendance["check-out"]["terminal_sn"],
                        "transaction_type": "check-out",
                        "date": date  # Add date column if needed for filtering
                    }
                    # Check if record exists for this emp_code and date
                    try:
                        g.supabase_user_client.from_('attendance_transactions').upsert(check_out_data, on_conflict=['biotime_id', 'date', 'transaction_type']).execute()
                    except Exception as e:
                        raise Exception(f"Failed to store attendance transaction: {str(e)}")
        return {"message": "Attendance transactions synced successfully"}
    
    def sync_attendance(self, start_date, end_date):
        url = f"{self.base_url}/iclock/api/transactions/?start_time={start_date} 00:00:00&end_time={end_date} 23:59:59&page_size=100"
        response = requests.get(url, headers=self.headers)
        if response.status_code == 200:
            transactions = response.json().get("data", [])
            attendance_records = {}
            for trans in transactions:
                emp_code = trans.get("emp_code")
                punch_time = trans.get("punch_time")
                date = punch_time.split(" ")[0]

                biotime_emp = g.supabase_user_client.from_("employees").select("id, biotime_id").eq("biotime_id", emp_code).execute()
                if biotime_emp.data:
                    biotime_id = biotime_emp.data[0]["biotime_id"]
                    employee_id = biotime_emp.data[0]["id"]
                    emp_id = str(employee_id)
                    if emp_id not in attendance_records:
                        attendance_records[emp_id] = {}
                    if date not in attendance_records[emp_id]:
                        attendance_records[emp_id][date] = {"check_in": None, "check_out": None, "biotime_id": biotime_id}

                    if trans.get("punch_state_display", "").lower().replace(" ", "-") == "check-in" and (attendance_records[emp_id][date]["check_in"] is None or punch_time < attendance_records[emp_id][date]["check_in"]):
                        attendance_records[emp_id][date]["check_in"] = punch_time
                    elif trans.get("punch_state_display", "").lower().replace(" ", "-") == "check-out" and (attendance_records[emp_id][date]["check_out"] is None or punch_time > attendance_records[emp_id][date]["check_out"]):
                        attendance_records[emp_id][date]["check_out"] = punch_time

            for emp_id, dates in attendance_records.items():
                for date, attendance in dates.items():
                    data = {
                        "employee_id": emp_id,
                        "date": date,
                        "check_in": attendance["check_in"],
                        "check_out": attendance["check_out"],
                        "status": calculate_status(emp_id, date, attendance["check_in"], attendance["check_out"]),
                        "biotime_id": str(attendance["biotime_id"])
                    }
                    existing = g.supabase_user_client.from_("attendance_transactions").select("id").eq("biotime_id", str(attendance["biotime_id"])).eq("date", date).execute()
                    if existing.data:
                        g.supabase_user_client.from_("attendance_transactions").update(data).eq("id", existing.data[0]["id"]).execute()
                    else:
                        g.supabase_user_client.from_("attendance_transactions").insert(data).execute()
            return {"message": "Attendance synced successfully"}
        else:
            raise Exception(f"Failed to sync attendance: {response.text}")



if __name__ == "__main__":
    service = BiometricService()
    transaction = service.get_transactions(start_date="2025-11-13", end_date="2025-11-13")
    print(transaction)
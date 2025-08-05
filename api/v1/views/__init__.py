from flask import Blueprint

# Initialize the Blueprint for API v1 views
app_views = Blueprint('base', __name__, url_prefix='/api/v1')

from api.v1.views.hr import employees
from api.v1.views.hr import leave_requests
from api.v1.views.hr import shift_type
from api.v1.views.hr import tasks
from api.v1.views.hr import defaults
from api.v1.views.hr import deductions
from api.v1.views.hr import employee_payments
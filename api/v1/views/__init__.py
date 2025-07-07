from flask import Blueprint

# Initialize the Blueprint for API v1 views
app_views = Blueprint('base', __name__, url_prefix='/api/v1')


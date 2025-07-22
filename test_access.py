from supabase import create_client
from os import getenv
from dotenv import load_dotenv

load_dotenv()

SUPABASE_URL = getenv("SUPABASE_URL")
SERVICE_ROLE_KEY = getenv("SUPABASE_SERVICE_KEY")

email = "hr@mdj.com"
password = "hr.mdj.2025"

# Login user to get token
supabase = create_client(SUPABASE_URL, SERVICE_ROLE_KEY)

auth_response = supabase.auth.sign_in_with_password({
    "email": email,
    "password": password
})

# Use the token to make RLS-authenticated query
authed_client = create_client(
    SUPABASE_URL,
    SERVICE_ROLE_KEY,
)

supabase.auth.set_session(
    access_token=auth_response.session.access_token,
    refresh_token=auth_response.session.refresh_token
)

res = authed_client.from_("debug_user_context").select("*").execute()
print(res.data)

import smtplib
import os
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from typing import Optional

def send_welcome_email(
    email: str,
    name: str,
    password: str,
    role: str,
    login_url: Optional[str] = None
):
    """
    Sends a beautiful branded welcome email to new employees.
    Company: MadisonJay
    Brand color: #b88b1b
    """
    sender_email = os.getenv("SMTP_USER")
    sender_name = "MadisonJay HR"
    company_name = "MadisonJay"
    login_url = login_url or os.getenv("FRONTEND_URL", "https://madisonjay.com")

    if not sender_email:
        print("SMTP_USER not configured — skipping welcome email")
        return

    subject = f"Welcome to {company_name} – Your Account is Ready!"

    html = f"""
    <!DOCTYPE html>
    <html>
    <head>
        <meta charset="utf-8">
        <meta name="viewport" content="width=device-width, initial-scale=1.0">
        <title>Welcome to MadisonJay</title>
        <style>
            body {{ font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif; background: #f9f9fb; margin: 0; padding: 0; }}
            .container {{ max-width: 600px; margin: 40px auto; background: white; border-radius: 12px; overflow: hidden; box-shadow: 0 10px 30px rgba(0,0,0,0.1); }}
            .header {{ background: #b88b1b; padding: 40px 30px; text-align: center; color: white; }}
            .header h1 {{ margin: 0; font-size: 28px; font-weight: 600; }}
            .header p {{ margin: 10px 0 0; opacity: 0.9; font-size: 16px; }}
            .content {{ padding: 40px 30px; color: #333; line-height: 1.7; }}
            .highlight {{ background: #fff8e1; padding: 20px; border-radius: 10px; border-left: 5px solid #b88b1b; margin: 25px 0; }}
            .credentials {{ background: #f8f9fa; padding: 20px; border-radius: 10px; font-family: monospace; font-size: 15px; }}
            .btn {{ display: inline-block; background: #b88b1b; color: white; padding: 14px 32px; text-decoration: none; border-radius: 8px; font-weight: bold; margin: 20px 0; }}
            .footer {{ background: #f5f5f5; padding: 30px; text-align: center; color: #777; font-size: 13px; }}
        </style>
    </head>
    <body>
        <div class="container">
147            <div class="header">
                <h1>MadisonJay</h1>
                <p>Welcome to the team, {name.split()[0] if name else 'there'}!</p>
            </div>
            <div class="content">
                <h2 style="color: #b88b1b;">Your Account Has Been Created</h2>
                <p>Congratulations! Your MadisonJay employee account has been successfully created.</p>

                <div class="highlight">
                    <strong>Role:</strong> {role.replace('_', ' ').title()}
                </div>

                <p>Use the credentials below to log in:</p>

                <div class="credentials">
                    <p><strong>Login URL:</strong> <a href="{login_url}" style="color: #b88b1b;">{login_url}</a></p>
                    <p><strong>Email:</strong> {email}</p>
                    <p><strong>Temporary Password:</strong> <code>{password}</code></p>
                </div>

                <p style="margin-top: 25px;">
                    <a href="{login_url}" class="btn">Log In Now</a>
                </p>

                <div style="background: #fff3cd; padding: 15px; border-radius: 8px; border: 1px solid #ffeaa7; margin: 25px 0;">
                    <p style="margin: 0; color: #856404;">
                        <strong>Security Notice:</strong> For your security, <strong>you are required to change your password</strong> immediately after your first login.
                    </p>
                </div>

                <p>If you have any questions, feel free to reach out to HR.</p>
                <p>Welcome aboard!</p>
            </div>
            <div class="footer">
                <p>&copy; 2025 MadisonJay. All rights reserved.</p>
                <p>This is an automated message — please do not reply.</p>
            </div>
        </div>
    </body>
    </html>
    """

    try:
        msg = MIMEMultipart("alternative")
        msg["From"] = f"{sender_name} <{sender_email}>"
        msg["To"] = email
        msg["Subject"] = subject
        msg.attach(MIMEText(html, "html"))

        with smtplib.SMTP_SSL(
            os.getenv("SMTP_HOST", "smtp.gmail.com"),
            int(os.getenv("SMTP_PORT", "465"))
        ) as server:
            server.login(sender_email, os.getenv("SMTP_PASSWORD"))
            server.sendmail(sender_email, email, msg.as_string())

        print(f"Welcome email sent successfully to {email}")
    except Exception as e:
        print(f"Failed to send welcome email to {email}: {str(e)}")
        # Never crash user creation because email failed
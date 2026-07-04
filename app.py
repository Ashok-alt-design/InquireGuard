from flask import Flask, render_template, request, redirect, url_for, session, jsonify
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address
from flask_mysqldb import MySQL
from flask_mail import Mail, Message
from google import genai
import bcrypt
import re
import json
import requests
import pyotp
import qrcode
import io
import base64
import secrets
import hashlib
from datetime import datetime, timedelta

app = Flask(__name__)
app.secret_key = 'your_super_secret_flask_key_change_this'
# Security headers manually
@app.after_request
def add_security_headers(response):
    response.headers['X-Content-Type-Options'] = 'nosniff'
    response.headers['X-Frame-Options'] = 'SAMEORIGIN'
    response.headers['X-XSS-Protection'] = '1; mode=block'
    return response

limiter = Limiter(
    app=app,
    key_func=get_remote_address,
    default_limits=["200 per day", "50 per hour"],
    storage_uri="memory://"
)

# ── Gemini AI ─────────────────────────────────────────────────────────────────
GEMINI_API_KEY = 'AQ.Ab8RN6KwBHTSA5v9GnqOm38tiuXPi7iNAuF_PSdh9Rwhp2VntQ'
client = genai.Client(api_key=GEMINI_API_KEY)

# ── Google reCAPTCHA ──────────────────────────────────────────────────────────
RECAPTCHA_SITE_KEY   = '6Lea-awsAAAAAN8hrIwqK4a3E-KWaDay_jYWxLda'
RECAPTCHA_SECRET_KEY = '6Lea-awsAAAAAAPD1Iw6VYin_oaWZvojcNFxxHLm'
RECAPTCHA_VERIFY_URL = 'https://www.google.com/recaptcha/api/siteverify'

# ── MySQL ─────────────────────────────────────────────────────────────────────
app.config['MYSQL_HOST']        = 'localhost'
app.config['MYSQL_USER']        = 'root'
app.config['MYSQL_PASSWORD']    = ''
app.config['MYSQL_DB']          = 'inquireguard'
app.config['MYSQL_CURSORCLASS'] = 'DictCursor'

# ── Gmail ─────────────────────────────────────────────────────────────────────
app.config['MAIL_SERVER']         = 'smtp.gmail.com'
app.config['MAIL_PORT']           = 587
app.config['MAIL_USE_TLS']        = True
app.config['MAIL_USERNAME']       = 'rawal15ashok@gmail.com'
app.config['MAIL_PASSWORD']       = 'jiiqenxtrdxcebwf'
app.config['MAIL_DEFAULT_SENDER'] = 'rawal15ashok@gmail.com'

mysql = MySQL(app)
mail  = Mail(app)


# ════════════════════════════════════════════════════════════
# HELPER FUNCTIONS
# ════════════════════════════════════════════════════════════

def categorise_inquiry(inquiry_type, message):
    try:
        prompt = f"""
        You are an AI assistant for AI-Solutions, a tech company.
        Analyse this customer inquiry and provide:
        1. A category (one of: General, Sales, Technical Support, Partnership, Complaint, Other)
        2. A brief suggested response (2-3 sentences max)

        Inquiry Type: {inquiry_type}
        Message: {message}

        Respond in this exact format:
        Category: [category]
        Suggested Response: [response]
        """
        response = client.models.generate_content(
            model='gemini-2.0-flash-lite',
            contents=prompt
        )
        text = response.text.strip()
        print(f"Gemini Response: {text}")

        category = "General"
        suggested_response = "Thank you for your inquiry. Our team will get back to you shortly."

        for line in text.split('\n'):
            line = line.strip()
            if line.lower().startswith('category:'):
                category = line.split(':', 1)[1].strip()
            elif line.lower().startswith('suggested response:'):
                suggested_response = line.split(':', 1)[1].strip()

        return category, suggested_response

    except Exception as e:
        print(f"Gemini Error: {e}")
        message_lower = message.lower()
        inquiry_lower = inquiry_type.lower()

        if any(word in message_lower for word in ['buy', 'price', 'cost', 'purchase', 'plan', 'pricing']) or 'sales' in inquiry_lower:
            category = "Sales"
            suggested_response = "Thank you for your interest in our products. Our sales team will contact you shortly with pricing details and available plans."

        elif any(word in message_lower for word in ['error', 'bug', 'issue', 'problem', 'not working', 'broken', 'fix']) or 'support' in inquiry_lower:
            category = "Technical Support"
            suggested_response = "We apologise for the inconvenience. Our technical support team has been notified and will get back to you within 24 hours to resolve your issue."

        elif any(word in message_lower for word in ['partner', 'collaborate', 'partnership', 'joint', 'together']) or 'partnership' in inquiry_lower:
            category = "Partnership"
            suggested_response = "Thank you for your interest in partnering with AI-Solutions. Our partnerships team will review your proposal and be in touch shortly."

        elif any(word in message_lower for word in ['complaint', 'unhappy', 'disappointed', 'dissatisfied', 'terrible', 'awful']):
            category = "Complaint"
            suggested_response = "We sincerely apologise for your experience. A member of our team will contact you as soon as possible to address your concerns."

        else:
            category = "General"
            suggested_response = "Thank you for reaching out to AI-Solutions. Our team will review your inquiry and respond within 1-2 business days."

        return category, suggested_response
    
def verify_recaptcha(token):
    if not token:
        return False
    try:
        resp = requests.post(RECAPTCHA_VERIFY_URL, data={
            'secret': RECAPTCHA_SECRET_KEY,
            'response': token
        }, timeout=5)
        return resp.json().get('success', False)
    except Exception:
        return False


def check_password_strength(password):
    score    = 0
    feedback = []

    if len(password) >= 8:   score += 1
    else: feedback.append("At least 8 characters required")
    if len(password) >= 12:  score += 1
    if re.search(r'[A-Z]', password): score += 1
    else: feedback.append("Add at least one uppercase letter (A-Z)")
    if re.search(r'[a-z]', password): score += 1
    else: feedback.append("Add at least one lowercase letter (a-z)")
    if re.search(r'\d', password):    score += 1
    else: feedback.append("Add at least one number (0-9)")
    if re.search(r'[!@#$%^&*(),.?":{}|<>]', password): score += 1
    else: feedback.append("Add at least one special character (!@#$%^&*)")

    common = ['password','123456','password123','qwerty','abc123','letmein']
    if password.lower() in common:
        score    = 0
        feedback = ["This is a very common password. Please choose something more unique."]

    strength = (
        "Weak"        if score <= 2 else
        "Moderate"    if score <= 4 else
        "Strong"      if score == 5 else
        "Very Strong"
    )
    return strength, score, feedback


def send_verification_email(email, username, token):
    verify_url = url_for('verify_email', token=token, _external=True)
    msg = Message(
        subject='InquireGuard — Verify Your Email',
        recipients=[email]
    )
    msg.html = f"""
    <div style="font-family:Arial,sans-serif;max-width:500px;margin:0 auto;
                background:#0d1117;color:#e8edf5;padding:32px;border-radius:12px;">
        <h2 style="color:#6EE7B7;">Verify Your Email</h2>
        <p style="color:#7a8699;">Hello <strong style="color:#fff">{username}</strong>,</p>
        <p style="color:#7a8699;">Thank you for registering. Click the button below
           to verify your email address.</p>
        <a href="{verify_url}"
           style="display:inline-block;margin:24px 0;padding:14px 28px;
                  background:linear-gradient(135deg,#3B82F6,#6EE7B7);
                  color:#fff;text-decoration:none;border-radius:8px;
                  font-weight:bold;">
            Verify Email Address
        </a>
        <p style="color:#7a8699;font-size:13px;">
            This link expires in <strong>30 minutes</strong>.<br>
            If you did not register, please ignore this email.
        </p>
    </div>
    """
    mail.send(msg)


def send_device_verification_email(user_email, token, username):
    verify_url = url_for('verify_device', token=token, _external=True)
    msg = Message(
        subject='InquireGuard — New Device Verification',
        recipients=[user_email]
    )
    msg.html = f"""
    <div style="font-family:Arial,sans-serif;max-width:500px;margin:0 auto;
                background:#0d1117;color:#e8edf5;padding:32px;border-radius:12px;">
        <h2 style="color:#6EE7B7;">New Device Detected</h2>
        <p style="color:#7a8699;">Hello <strong style="color:#fff">{username}</strong>,</p>
        <p style="color:#7a8699;">A login attempt was made from a new device.</p>
        <a href="{verify_url}"
           style="display:inline-block;margin:24px 0;padding:14px 28px;
                  background:linear-gradient(135deg,#3B82F6,#6EE7B7);
                  color:#fff;text-decoration:none;border-radius:8px;
                  font-weight:bold;">
            Verify This Device
        </a>
        <p style="color:#7a8699;font-size:13px;">
            This link expires in <strong>15 minutes</strong>.<br>
            If you did not attempt to log in, please ignore this email.
        </p>
    </div>
    """
    mail.send(msg)


def send_password_reset_email(email, username, token):
    reset_url = url_for('reset_password', token=token, _external=True)
    msg = Message(
        subject='InquireGuard — Reset Your Password',
        recipients=[email]
    )
    msg.html = f"""
    <div style="font-family:Arial,sans-serif;max-width:500px;margin:0 auto;
                background:#0d1117;color:#e8edf5;padding:32px;border-radius:12px;">
        <h2 style="color:#6EE7B7;">Reset Your Password</h2>
        <p style="color:#7a8699;">Hello <strong style="color:#fff">{username}</strong>,</p>
        <p style="color:#7a8699;">We received a request to reset your password.
           Click the button below to set a new password.</p>
        <a href="{reset_url}"
           style="display:inline-block;margin:24px 0;padding:14px 28px;
                  background:linear-gradient(135deg,#3B82F6,#6EE7B7);
                  color:#fff;text-decoration:none;border-radius:8px;
                  font-weight:bold;">
            Reset Password
        </a>
        <p style="color:#7a8699;font-size:13px;">
            This link expires in <strong>30 minutes</strong>.<br>
            If you did not request a password reset, please ignore this email.
        </p>
    </div>
    """
    mail.send(msg)


def get_device_fingerprint(req):
    ua   = req.headers.get('User-Agent', '')
    lang = req.headers.get('Accept-Language', '')
    return hashlib.sha256(f"{ua}{lang}".encode()).hexdigest()


def is_trusted_device(user_id, device_fingerprint):
    cur = mysql.connection.cursor()
    cur.execute("""
        SELECT id FROM trusted_devices
        WHERE user_id=%s AND device_token=%s AND expires_at > NOW()
    """, (user_id, device_fingerprint))
    result = cur.fetchone()
    cur.close()
    return result is not None


def trust_device(user_id, device_fingerprint, device_name):
    expires = datetime.now() + timedelta(days=30)
    cur     = mysql.connection.cursor()
    cur.execute("DELETE FROM trusted_devices WHERE user_id=%s AND device_token=%s",
                (user_id, device_fingerprint))
    cur.execute("""
        INSERT INTO trusted_devices (user_id, device_token, device_name, expires_at)
        VALUES (%s, %s, %s, %s)
    """, (user_id, device_fingerprint, device_name, expires))
    mysql.connection.commit()
    cur.close()


# ════════════════════════════════════════════════════════════
# REGISTRATION FLOW
# ════════════════════════════════════════════════════════════

@app.route('/')
def index():
    cur = mysql.connection.cursor()
    cur.execute("SELECT * FROM feedback WHERE status='Approved' ORDER BY submitted_at DESC LIMIT 6")
    feedbacks = cur.fetchall()
    cur.execute("SELECT id, title, created_at FROM gallery ORDER BY created_at DESC LIMIT 6")
    gallery_photos = cur.fetchall()
    cur.execute("SELECT * FROM events WHERE event_date >= CURDATE() ORDER BY event_date ASC LIMIT 3")
    upcoming_events = cur.fetchall()
    cur.close()
    return render_template('landing.html', feedbacks=feedbacks, gallery_photos=gallery_photos, upcoming_events=upcoming_events)


@app.route('/register', methods=['GET', 'POST'])
def register():
    if not session.get('logged_in'):
        return redirect(url_for('login'))
    if request.method == 'GET':
        return render_template('register.html', site_key=RECAPTCHA_SITE_KEY)

    username = request.form.get('username', '').strip()
    email    = request.form.get('email',    '').strip()
    password = request.form.get('password', '')
    confirm  = request.form.get('confirm_password', '')
    token    = request.form.get('g-recaptcha-response', '')

    errors = []

    if not verify_recaptcha(token):
        errors.append("reCAPTCHA verification failed. Please try again.")

    if len(username) < 3:
        errors.append("Username must be at least 3 characters.")
    if not re.match(r'^[a-zA-Z0-9_]+$', username):
        errors.append("Username may only contain letters, numbers, and underscores.")

    if not re.match(r'^[\w\.-]+@[\w\.-]+\.\w+$', email):
        errors.append("Please enter a valid email address.")

    if password != confirm:
        errors.append("Passwords do not match.")
    else:
        strength, score, pw_feedback = check_password_strength(password)
        if score < 3:
            errors.extend(pw_feedback)

    cur = mysql.connection.cursor()
    cur.execute("SELECT id FROM users WHERE username=%s OR email=%s", (username, email))
    if cur.fetchone():
        errors.append("That username or email is already registered.")

    cur.execute("DELETE FROM pending_registrations WHERE email=%s AND expires_at <= NOW()", (email,))
    cur.execute("SELECT id FROM pending_registrations WHERE email=%s AND expires_at > NOW()", (email,))
    if cur.fetchone():
        errors.append("A verification email was already sent to this address. Please check your inbox.")

    if errors:
        cur.close()
        return render_template('register.html', errors=errors,
                               site_key=RECAPTCHA_SITE_KEY,
                               username=username, email=email)

    hashed  = bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()
    token   = secrets.token_urlsafe(32)
    expires = datetime.now() + timedelta(minutes=30)

    cur.execute("""
        INSERT INTO pending_registrations
        (username, email, password, verify_token, expires_at)
        VALUES (%s, %s, %s, %s, %s)
    """, (username, email, hashed, token, expires))
    mysql.connection.commit()
    cur.close()

    try:
        send_verification_email(email, username, token)
        return render_template('check_email.html', email=email, username=username)
    except Exception as e:
        return render_template('register.html',
                               errors=[f"Failed to send email: {str(e)}"],
                               site_key=RECAPTCHA_SITE_KEY,
                               username=username, email=email)


@app.route('/verify-email/<token>')
def verify_email(token):
    cur = mysql.connection.cursor()
    cur.execute("""
        SELECT * FROM pending_registrations
        WHERE verify_token=%s AND expires_at > NOW()
    """, (token,))
    pending = cur.fetchone()

    if not pending:
        cur.close()
        return render_template('email_expired.html')

    totp_secret = pyotp.random_base32()
    history     = json.dumps([pending['password']])

    cur.execute("""
        INSERT INTO users
        (username, email, password, password_history,
         totp_secret, totp_enabled, email_verified)
        VALUES (%s, %s, %s, %s, %s, %s, %s)
    """, (
        pending['username'],
        pending['email'],
        pending['password'],
        history,
        totp_secret,
        0,
        1
    ))

    cur.execute("DELETE FROM pending_registrations WHERE verify_token=%s", (token,))
    mysql.connection.commit()
    cur.close()

    totp    = pyotp.TOTP(totp_secret)
    otp_uri = totp.provisioning_uri(
        name=pending['email'],
        issuer_name="InquireGuard"
    )
    qr_img  = qrcode.make(otp_uri)
    buf     = io.BytesIO()
    qr_img.save(buf, format='PNG')

    session['setup_username'] = pending['username']
    session['setup_email']    = pending['email']
    session['setup_secret']   = totp_secret
    session['setup_qr']       = base64.b64encode(buf.getvalue()).decode()

    return redirect(url_for('setup_totp'))


@app.route('/setup-totp', methods=['GET', 'POST'])
def setup_totp():
    if 'setup_username' not in session:
        return redirect(url_for('register'))

    if request.method == 'GET':
        return render_template('setup_totp.html',
                               qr_b64=session['setup_qr'],
                               secret=session['setup_secret'],
                               username=session['setup_username'])

    code   = request.form.get('totp_code', '').strip()
    secret = session.get('setup_secret', '')
    totp   = pyotp.TOTP(secret)

    if not totp.verify(code, valid_window=1):
        return render_template('setup_totp.html',
                               qr_b64=session['setup_qr'],
                               secret=session['setup_secret'],
                               username=session['setup_username'],
                               error="Invalid code. Please try again.")

    cur = mysql.connection.cursor()
    cur.execute("UPDATE users SET totp_enabled=1 WHERE username=%s",
                (session['setup_username'],))
    mysql.connection.commit()
    cur.close()

    session.pop('setup_username', None)
    session.pop('setup_secret',   None)
    session.pop('setup_qr',       None)
    session.pop('setup_email',    None)

    return redirect(url_for('login', success='Registration complete! Please sign in.'))


# ════════════════════════════════════════════════════════════
# LOGIN FLOW
# ════════════════════════════════════════════════════════════

@app.route('/login', methods=['GET', 'POST'])
@limiter.limit("10 per minute")
def login():
    success_msg = request.args.get('success', '')

    if request.method == 'GET':
        return render_template('login.html',
                               site_key=RECAPTCHA_SITE_KEY,
                               success_msg=success_msg)

    username = request.form.get('username', '').strip()
    password = request.form.get('password', '')
    token    = request.form.get('g-recaptcha-response', '')

    errors = []

    if not verify_recaptcha(token):
        errors.append("reCAPTCHA verification failed. Please tick the checkbox.")

    cur  = mysql.connection.cursor()
    cur.execute("SELECT * FROM users WHERE username=%s", (username,))
    user = cur.fetchone()

    if not user:
        errors.append("Invalid username or password.")
    elif not errors:
        if user['locked_until'] and datetime.now() < user['locked_until']:
            mins = (user['locked_until'] - datetime.now()).seconds // 60
            errors.append(f"Account locked. Try again in {mins + 1} minute(s).")
        elif not bcrypt.checkpw(password.encode(), user['password'].encode()):
            attempts = user['login_attempts'] + 1
            if attempts >= 5:
                lock_until = datetime.now() + timedelta(minutes=15)
                cur.execute(
                    "UPDATE users SET login_attempts=%s, locked_until=%s WHERE username=%s",
                    (attempts, lock_until, username))
                errors.append("Too many failed attempts. Account locked for 15 minutes.")
            else:
                cur.execute("UPDATE users SET login_attempts=%s WHERE username=%s",
                            (attempts, username))
                errors.append(f"Invalid username or password. {5 - attempts} attempt(s) remaining.")
            mysql.connection.commit()

    if errors:
        cur.close()
        return render_template('login.html', errors=errors,
                               site_key=RECAPTCHA_SITE_KEY,
                               success_msg='')

    cur.execute("UPDATE users SET login_attempts=0, locked_until=NULL WHERE username=%s",
                (username,))
    mysql.connection.commit()
    cur.close()

    session['mfa_user_id']     = user['id']
    session['mfa_username']    = user['username']
    session['mfa_email']       = user['email']
    session['mfa_totp_secret'] = user['totp_secret']

    return redirect(url_for('verify_totp'))


@app.route('/verify-totp', methods=['GET', 'POST'])
def verify_totp():
    if 'mfa_user_id' not in session:
        return redirect(url_for('login'))

    if request.method == 'GET':
        return render_template('verify_totp.html',
                               username=session['mfa_username'])

    code   = request.form.get('totp_code', '').strip()
    secret = session.get('mfa_totp_secret', '')
    totp   = pyotp.TOTP(secret)

    if not totp.verify(code, valid_window=1):
        return render_template('verify_totp.html',
                               username=session['mfa_username'],
                               error="Invalid or expired code. Please try again.")

    session['logged_in'] = True
    session['username']  = session['mfa_username']
    session['email']     = session['mfa_email']
    session['user_id']   = session['mfa_user_id']
    return redirect(url_for('dashboard'))


@app.route('/verify-device/<token>')
def verify_device(token):
    cur = mysql.connection.cursor()
    cur.execute("""
        SELECT * FROM device_verify_tokens
        WHERE token=%s AND expires_at > NOW()
    """, (token,))
    record = cur.fetchone()

    if not record:
        cur.close()
        return render_template('device_expired.html')

    user_id = record['user_id']
    cur.execute("SELECT * FROM users WHERE id=%s", (user_id,))
    user = cur.fetchone()

    device_fp   = session.get('pending_device_fp', token[:64])
    device_name = session.get('pending_device_name', 'Unknown Device')
    trust_device(user_id, device_fp, device_name)

    cur.execute("DELETE FROM device_verify_tokens WHERE token=%s", (token,))
    mysql.connection.commit()
    cur.close()

    session['logged_in'] = True
    session['username']  = user['username']
    session['email']     = user['email']
    session['user_id']   = user_id

    return redirect(url_for('dashboard'))


# ════════════════════════════════════════════════════════════
# DASHBOARD & INQUIRY MANAGEMENT
# ════════════════════════════════════════════════════════════

@app.route('/dashboard')
def dashboard():
    from flask import make_response
    if not session.get('logged_in'):
        return redirect(url_for('login'))
    cur = mysql.connection.cursor()
    cur.execute("SELECT * FROM inquiries ORDER BY submitted_at DESC")
    inquiries = cur.fetchall()
    cur.execute("SELECT COUNT(*) as total FROM inquiries")
    total = cur.fetchone()['total']
    cur.execute("SELECT COUNT(*) as count FROM inquiries WHERE status='Unread'")
    unread = cur.fetchone()['count']
    cur.execute("SELECT COUNT(*) as count FROM inquiries WHERE status='Read'")
    read = cur.fetchone()['count']
    cur.execute("SELECT COUNT(*) as count FROM inquiries WHERE status='Resolved'")
    resolved = cur.fetchone()['count']
    cur.close()
    response = make_response(render_template('dashboard.html',
                           username=session['username'],
                           email=session['email'],
                           inquiries=inquiries,
                           total=total,
                           unread=unread,
                           read=read,
                           resolved=resolved))
    response.headers['Cache-Control'] = 'no-cache, no-store, must-revalidate'
    response.headers['Pragma'] = 'no-cache'
    response.headers['Expires'] = '0'
    return response

@app.route('/manage-admins')
def manage_admins():
    if not session.get('logged_in'):
        return redirect(url_for('login'))
    cur = mysql.connection.cursor()
    cur.execute("SELECT id, username, email, created_at, totp_enabled FROM users ORDER BY created_at DESC")
    admins = cur.fetchall()
    cur.close()
    is_main_admin = session.get('email') == 'rawal15ashok@gmail.com'
    return render_template('manage_admins.html',
                           username=session['username'],
                           admins=admins,
                           is_main_admin=is_main_admin,
                           current_email=session.get('email'))


@app.route('/admin/delete/<int:id>', methods=['POST'])
def delete_admin(id):
    if not session.get('logged_in'):
        return redirect(url_for('login'))
    if session.get('email') != 'rawal15ashok@gmail.com':
        return redirect(url_for('manage_admins'))
    cur = mysql.connection.cursor()
    cur.execute("SELECT email FROM users WHERE id=%s", (id,))
    target = cur.fetchone()
    if target and target['email'] == 'rawal15ashok@gmail.com':
        cur.close()
        return redirect(url_for('manage_admins'))
    cur.execute("DELETE FROM users WHERE id=%s", (id,))
    mysql.connection.commit()
    cur.close()
    return redirect(url_for('manage_admins'))

@app.route('/inquiry/update-status/<int:id>', methods=['POST'])
def update_status(id):
    if not session.get('logged_in'):
        return redirect(url_for('login'))
    status = request.form.get('status')
    cur = mysql.connection.cursor()
    cur.execute("UPDATE inquiries SET status=%s WHERE id=%s", (status, id))
    mysql.connection.commit()
    cur.close()
    return redirect(url_for('dashboard'))


@app.route('/inquiry/delete/<int:id>', methods=['POST'])
def delete_inquiry(id):
    if not session.get('logged_in'):
        return redirect(url_for('login'))
    cur = mysql.connection.cursor()
    cur.execute("DELETE FROM inquiries WHERE id=%s", (id,))
    mysql.connection.commit()
    cur.close()
    return redirect(url_for('dashboard'))


@app.route('/inquiry/view/<int:id>')
def view_inquiry(id):
    if not session.get('logged_in'):
        return redirect(url_for('login'))
    cur = mysql.connection.cursor()
    cur.execute("SELECT * FROM inquiries WHERE id=%s", (id,))
    inquiry = cur.fetchone()
    if not inquiry:
        cur.close()
        return redirect(url_for('dashboard'))
    # Auto change to Read if Unread
    if inquiry['status'] == 'Unread':
        cur.execute("UPDATE inquiries SET status='Read' WHERE id=%s", (id,))
        mysql.connection.commit()
    cur.close()
    
    # Fetch updated inquiry
    cur = mysql.connection.cursor()
    cur.execute("SELECT * FROM inquiries WHERE id=%s", (id,))
    inquiry = cur.fetchone()
    cur.close()
    category, suggested_response = categorise_inquiry(
        inquiry['inquiry_type'], inquiry['message']
    )
    return render_template('view_inquiry.html',
                           inquiry=inquiry,
                           category=category,
                           suggested_response=suggested_response)


@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('login'))


@app.route('/check_password_strength', methods=['POST'])
def pw_strength_api():
    pw = request.get_json().get('password', '')
    strength, score, feedback = check_password_strength(pw)
    return jsonify({'strength': strength, 'score': score, 'feedback': feedback})


# ════════════════════════════════════════════════════════════
# FORGOT PASSWORD FLOW
# ════════════════════════════════════════════════════════════

@app.route('/forgot-password', methods=['GET', 'POST'])
def forgot_password():
    if request.method == 'GET':
        return render_template('forgot_password.html')

    email = request.form.get('email', '').strip()

    if not re.match(r'^[\w\.-]+@[\w\.-]+\.\w+$', email):
        return render_template('forgot_password.html',
                               error="Please enter a valid email address.")

    cur = mysql.connection.cursor()
    cur.execute("SELECT * FROM users WHERE email=%s", (email,))
    user = cur.fetchone()

    if not user:
        cur.close()
        return render_template('forgot_password.html',
                               success="If that email exists, a reset link has been sent.")

    cur.execute("DELETE FROM password_reset_tokens WHERE user_id=%s", (user['id'],))

    token   = secrets.token_urlsafe(32)
    expires = datetime.now() + timedelta(minutes=30)

    cur.execute("""
        INSERT INTO password_reset_tokens (user_id, token, expires_at)
        VALUES (%s, %s, %s)
    """, (user['id'], token, expires))
    mysql.connection.commit()
    cur.close()

    try:
        send_password_reset_email(email, user['username'], token)
        return render_template('forgot_password.html',
                               success="Password reset link sent! Please check your email.")
    except Exception as e:
        return render_template('forgot_password.html',
                               error=f"Failed to send email: {str(e)}")


@app.route('/reset-password/<token>', methods=['GET', 'POST'])
def reset_password(token):
    cur = mysql.connection.cursor()
    cur.execute("""
        SELECT * FROM password_reset_tokens
        WHERE token=%s AND expires_at > NOW()
    """, (token,))
    record = cur.fetchone()

    if not record:
        cur.close()
        return render_template('reset_password.html', expired=True)

    if request.method == 'GET':
        cur.close()
        return render_template('reset_password.html', token=token, expired=False)

    password = request.form.get('password', '')
    confirm  = request.form.get('confirm_password', '')

    errors = []

    if password != confirm:
        errors.append("Passwords do not match.")
    else:
        strength, score, pw_feedback = check_password_strength(password)
        if score < 3:
            errors.extend(pw_feedback)

    if errors:
        cur.close()
        return render_template('reset_password.html',
                               token=token, expired=False, errors=errors)

    hashed = bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()

    cur.execute("SELECT * FROM users WHERE id=%s", (record['user_id'],))
    user = cur.fetchone()

    try:
        history = json.loads(user['password_history'] or '[]')
    except Exception:
        history = []
    history.append(hashed)
    history = history[-5:]

    cur.execute("""
        UPDATE users SET password=%s, password_history=%s
        WHERE id=%s
    """, (hashed, json.dumps(history), record['user_id']))

    cur.execute("DELETE FROM password_reset_tokens WHERE token=%s", (token,))
    mysql.connection.commit()
    cur.close()

    return redirect(url_for('login', success='Password reset successfully! Please sign in.'))


# ════════════════════════════════════════════════════════════
# CUSTOMER INQUIRY FORM
# ════════════════════════════════════════════════════════════

@app.route('/inquiry', methods=['GET', 'POST'])
def inquiry():
    if request.method == 'GET':
        return render_template('inquiry.html')

    full_name    = request.form.get('full_name', '').strip()
    email        = request.form.get('email', '').strip()
    phone        = request.form.get('phone', '').strip()
    company      = request.form.get('company', '').strip()
    country      = request.form.get('country', '').strip()
    job_title    = request.form.get('job_title', '').strip()
    inquiry_type = request.form.get('inquiry_type', '').strip()
    message      = request.form.get('message', '').strip()

    errors = []

    if not full_name:    errors.append("Full name is required.")
    if not re.match(r'^[\w\.-]+@[\w\.-]+\.\w+$', email): errors.append("Valid email is required.")
    if not phone:        errors.append("Phone number is required.")
    if not company:      errors.append("Company name is required.")
    if not country:      errors.append("Country is required.")
    if not job_title:    errors.append("Job title is required.")
    if not inquiry_type: errors.append("Inquiry type is required.")
    if not message:      errors.append("Message is required.")

    if errors:
        return render_template('inquiry.html', errors=errors,
                               full_name=full_name, email=email,
                               phone=phone, company=company,
                               country=country, job_title=job_title,
                               inquiry_type=inquiry_type, message=message)

    cur = mysql.connection.cursor()
    cur.execute("""
        INSERT INTO inquiries
        (full_name, email, phone, company, country, job_title, inquiry_type, message)
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
    """, (full_name, email, phone, company, country, job_title, inquiry_type, message))
    mysql.connection.commit()
    cur.close()

    # Send email notification to admin
    try:
        msg = Message(
            subject=f'InquireGuard — New Inquiry from {full_name}',
            recipients=['rawal15ashok@gmail.com']
        )
        msg.html = f"""
        <div style="font-family:Arial,sans-serif;max-width:500px;margin:0 auto;
                    background:#0d1117;color:#e8edf5;padding:32px;border-radius:12px;">
            <h2 style="color:#3B9EDD;">New Customer Inquiry Received</h2>
            <p style="color:#7a8699;">A new inquiry has been submitted through InquireGuard.</p>
            <table style="width:100%;border-collapse:collapse;margin-top:16px;">
                <tr><td style="padding:8px;color:#7a8699;font-size:13px;">Name</td>
                    <td style="padding:8px;color:#fff;font-size:13px;">{full_name}</td></tr>
                <tr><td style="padding:8px;color:#7a8699;font-size:13px;">Email</td>
                    <td style="padding:8px;color:#fff;font-size:13px;">{email}</td></tr>
                <tr><td style="padding:8px;color:#7a8699;font-size:13px;">Phone</td>
                    <td style="padding:8px;color:#fff;font-size:13px;">{phone}</td></tr>
                <tr><td style="padding:8px;color:#7a8699;font-size:13px;">Company</td>
                    <td style="padding:8px;color:#fff;font-size:13px;">{company}</td></tr>
                <tr><td style="padding:8px;color:#7a8699;font-size:13px;">Country</td>
                    <td style="padding:8px;color:#fff;font-size:13px;">{country}</td></tr>
                <tr><td style="padding:8px;color:#7a8699;font-size:13px;">Job Title</td>
                    <td style="padding:8px;color:#fff;font-size:13px;">{job_title}</td></tr>
                <tr><td style="padding:8px;color:#7a8699;font-size:13px;">Inquiry Type</td>
                    <td style="padding:8px;color:#fff;font-size:13px;">{inquiry_type}</td></tr>
                <tr><td style="padding:8px;color:#7a8699;font-size:13px;">Message</td>
                    <td style="padding:8px;color:#fff;font-size:13px;">{message}</td></tr>
            </table>
            <p style="color:#7a8699;font-size:13px;margin-top:24px;">
                Login to your admin dashboard to view and manage this inquiry.
            </p>
        </div>
        """
        mail.send(msg)
    except Exception as e:
        print(f"Email notification error: {e}")

    return render_template('inquiry.html',
                           success="Your inquiry has been submitted successfully! We will get back to you soon.")

# ════════════════════════════════════════════════════════════
# FEEDBACK
# ════════════════════════════════════════════════════════════

@app.route('/feedback', methods=['POST'])
def submit_feedback():
    full_name = request.form.get('full_name', '').strip()
    company   = request.form.get('company', '').strip()
    rating    = request.form.get('rating', '').strip()
    message   = request.form.get('message', '').strip()

    if not full_name or not company or not rating or not message:
        return redirect(url_for('index') + '#feedback')

    cur = mysql.connection.cursor()
    cur.execute("""
        INSERT INTO feedback (full_name, company, rating, message)
        VALUES (%s, %s, %s, %s)
    """, (full_name, company, rating, message))
    mysql.connection.commit()
    cur.close()
    return redirect(url_for('index') + '#feedback')


@app.route('/admin/feedback')
def admin_feedback():
    if not session.get('logged_in'):
        return redirect(url_for('login'))
    cur = mysql.connection.cursor()
    cur.execute("SELECT * FROM feedback ORDER BY submitted_at DESC")
    feedbacks = cur.fetchall()
    cur.close()
    return render_template('admin_feedback.html',
                           username=session['username'],
                           feedbacks=feedbacks)


@app.route('/admin/feedback/update/<int:id>', methods=['POST'])
def update_feedback(id):
    if not session.get('logged_in'):
        return redirect(url_for('login'))
    status = request.form.get('status')
    cur = mysql.connection.cursor()
    cur.execute("UPDATE feedback SET status=%s WHERE id=%s", (status, id))
    mysql.connection.commit()
    cur.close()
    return redirect(url_for('admin_feedback'))


@app.route('/admin/feedback/delete/<int:id>', methods=['POST'])
def delete_feedback(id):
    if not session.get('logged_in'):
        return redirect(url_for('login'))
    cur = mysql.connection.cursor()
    cur.execute("DELETE FROM feedback WHERE id=%s", (id,))
    mysql.connection.commit()
    cur.close()
    return redirect(url_for('admin_feedback'))
# ════════════════════════════════════════════════════════════
# ARTICLES
# ════════════════════════════════════════════════════════════

@app.route('/articles')
def articles():
    cur = mysql.connection.cursor()
    cur.execute("SELECT * FROM articles ORDER BY created_at DESC")
    articles = cur.fetchall()
    cur.close()
    return render_template('articles.html', articles=articles)

@app.route('/articles/<int:id>')
def view_article(id):
    cur = mysql.connection.cursor()
    cur.execute("SELECT * FROM articles WHERE id=%s", (id,))
    article = cur.fetchone()
    cur.close()
    if not article:
        return redirect(url_for('articles'))
    return render_template('view_article.html', article=article)

@app.route('/admin/articles')
def admin_articles():
    if not session.get('logged_in'):
        return redirect(url_for('login'))
    cur = mysql.connection.cursor()
    cur.execute("SELECT * FROM articles ORDER BY created_at DESC")
    articles = cur.fetchall()
    cur.close()
    return render_template('admin_articles.html',
                           username=session['username'],
                           articles=articles)

@app.route('/admin/articles/add', methods=['GET', 'POST'])
def add_article():
    if not session.get('logged_in'):
        return redirect(url_for('login'))
    if request.method == 'GET':
        return render_template('add_article.html', username=session['username'])
    title   = request.form.get('title', '').strip()
    content = request.form.get('content', '').strip()
    author  = session['username']
    if not title or not content:
        return render_template('add_article.html', username=session['username'], error="All fields required.")
    cur = mysql.connection.cursor()
    cur.execute("INSERT INTO articles (title, content, author) VALUES (%s, %s, %s)", (title, content, author))
    mysql.connection.commit()
    cur.close()
    return redirect(url_for('admin_articles'))

@app.route('/admin/articles/delete/<int:id>', methods=['POST'])
def delete_article(id):
    if not session.get('logged_in'):
        return redirect(url_for('login'))
    cur = mysql.connection.cursor()
    cur.execute("DELETE FROM articles WHERE id=%s", (id,))
    mysql.connection.commit()
    cur.close()
    return redirect(url_for('admin_articles'))

# ════════════════════════════════════════════════════════════
# GALLERY
# ════════════════════════════════════════════════════════════

@app.route('/gallery')
def gallery():
    cur = mysql.connection.cursor()
    cur.execute("SELECT id, title, image_type, created_at FROM gallery ORDER BY created_at DESC")
    photos = cur.fetchall()
    cur.close()
    return render_template('gallery.html', photos=photos)

@app.route('/gallery/image/<int:id>')
def gallery_image(id):
    cur = mysql.connection.cursor()
    cur.execute("SELECT image_data, image_type FROM gallery WHERE id=%s", (id,))
    photo = cur.fetchone()
    cur.close()
    if not photo:
        return '', 404
    from flask import Response
    return Response(photo['image_data'], mimetype=photo['image_type'])

@app.route('/admin/gallery')
def admin_gallery():
    if not session.get('logged_in'):
        return redirect(url_for('login'))
    cur = mysql.connection.cursor()
    cur.execute("SELECT id, title, image_type, created_at FROM gallery ORDER BY created_at DESC")
    photos = cur.fetchall()
    cur.close()
    return render_template('admin_gallery.html', username=session['username'], photos=photos)

@app.route('/admin/gallery/add', methods=['GET', 'POST'])
def add_gallery_photo():
    if not session.get('logged_in'):
        return redirect(url_for('login'))
    if request.method == 'GET':
        return render_template('add_gallery_photo.html', username=session['username'])
    title = request.form.get('title', '').strip()
    photo = request.files.get('photo')
    if not title or not photo:
        return render_template('add_gallery_photo.html', username=session['username'], error="All fields required.")
    image_data = photo.read()
    image_type = photo.mimetype
    cur = mysql.connection.cursor()
    cur.execute("INSERT INTO gallery (title, image_data, image_type) VALUES (%s, %s, %s)",
                (title, image_data, image_type))
    mysql.connection.commit()
    cur.close()
    return redirect(url_for('admin_gallery'))

@app.route('/admin/gallery/delete/<int:id>', methods=['POST'])
def delete_gallery_photo(id):
    if not session.get('logged_in'):
        return redirect(url_for('login'))
    cur = mysql.connection.cursor()
    cur.execute("DELETE FROM gallery WHERE id=%s", (id,))
    mysql.connection.commit()
    cur.close()
    return redirect(url_for('admin_gallery'))
# ════════════════════════════════════════════════════════════
# EVENTS
# ════════════════════════════════════════════════════════════

@app.route('/events')
def events():
    cur = mysql.connection.cursor()
    cur.execute("SELECT * FROM events WHERE event_date >= CURDATE() ORDER BY event_date ASC")
    upcoming = cur.fetchall()
    cur.execute("SELECT * FROM events WHERE event_date < CURDATE() ORDER BY event_date DESC")
    past = cur.fetchall()
    cur.close()
    return render_template('events.html', upcoming=upcoming, past=past)

@app.route('/admin/events')
def admin_events():
    if not session.get('logged_in'):
        return redirect(url_for('login'))
    cur = mysql.connection.cursor()
    cur.execute("SELECT * FROM events ORDER BY event_date DESC")
    events = cur.fetchall()
    cur.close()
    return render_template('admin_events.html', username=session['username'], events=events)

@app.route('/admin/events/add', methods=['GET', 'POST'])
def add_event():
    if not session.get('logged_in'):
        return redirect(url_for('login'))
    if request.method == 'GET':
        return render_template('add_event.html', username=session['username'])
    title       = request.form.get('title', '').strip()
    description = request.form.get('description', '').strip()
    event_date  = request.form.get('event_date', '').strip()
    location    = request.form.get('location', '').strip()
    if not title or not description or not event_date or not location:
        return render_template('add_event.html', username=session['username'], error="All fields required.")
    cur = mysql.connection.cursor()
    cur.execute("INSERT INTO events (title, description, event_date, location) VALUES (%s, %s, %s, %s)",
                (title, description, event_date, location))
    mysql.connection.commit()
    cur.close()
    return redirect(url_for('admin_events'))

@app.route('/admin/events/delete/<int:id>', methods=['POST'])
def delete_event(id):
    if not session.get('logged_in'):
        return redirect(url_for('login'))
    cur = mysql.connection.cursor()
    cur.execute("DELETE FROM events WHERE id=%s", (id,))
    mysql.connection.commit()
    cur.close()
    return redirect(url_for('admin_events'))

if __name__ == '__main__':
    app.run(debug=True)
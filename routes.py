import re
import secrets
import logging
from datetime import datetime, timedelta

from flask import Blueprint, request, jsonify, session, render_template, current_app
from flask_login import login_user, logout_user, login_required, current_user

from models import db, Admin, Opportunity, PasswordResetToken

logger = logging.getLogger(__name__)

bp = Blueprint('main', __name__)

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _is_valid_email(email: str) -> bool:
    return bool(re.match(r'^[^\s@]+@[^\s@]+\.[^\s@]+$', email))


def _json_error(message: str, status: int = 400):
    return jsonify({'status': 'error', 'message': message}), status


def _json_ok(data=None, message: str = 'success', status: int = 200):
    payload = {'status': 'success', 'message': message}
    if data is not None:
        payload['data'] = data
    return jsonify(payload), status


# ---------------------------------------------------------------------------
# Page Routes
# ---------------------------------------------------------------------------

@bp.route('/')
def index():
    return render_template('admin.html')


# ---------------------------------------------------------------------------
# US-1.1  Admin Sign Up
# ---------------------------------------------------------------------------

@bp.route('/api/signup', methods=['POST'])
def signup():
    data = request.get_json(silent=True) or {}

    full_name        = (data.get('full_name') or '').strip()
    email            = (data.get('email') or '').strip().lower()
    password         = data.get('password', '')
    confirm_password = data.get('confirm_password', '')

    # --- Validation ---
    if not full_name:
        return _json_error('Full name is required.')
    if not email or not _is_valid_email(email):
        return _json_error('A valid email address is required.')
    if not password or len(password) < 8:
        return _json_error('Password must be at least 8 characters.')
    if password != confirm_password:
        return _json_error('Password and confirm password do not match.')

    # --- Duplicate check ---
    if Admin.query.filter_by(email=email).first():
        return _json_error('An account with this email already exists.', 409)

    # --- Create admin ---
    admin = Admin(full_name=full_name, email=email)
    admin.set_password(password)
    db.session.add(admin)
    db.session.commit()

    logger.info('New admin registered: %s', email)
    return _json_ok(message='Account created successfully. Please log in.', status=201)


# ---------------------------------------------------------------------------
# US-1.2  Admin Login
# ---------------------------------------------------------------------------

@bp.route('/api/login', methods=['POST'])
def login():
    data = request.get_json(silent=True) or {}

    email       = (data.get('email') or '').strip().lower()
    password    = data.get('password', '')
    remember_me = bool(data.get('remember_me', False))

    GENERIC_ERROR = 'Invalid email or password.'

    if not email or not password:
        return _json_error(GENERIC_ERROR, 401)

    admin = Admin.query.filter_by(email=email).first()

    if not admin or not admin.check_password(password):
        return _json_error(GENERIC_ERROR, 401)

    # Flask-Login: set permanent session if "remember me" is checked
    if remember_me:
        session.permanent = True
    else:
        session.permanent = False

    login_user(admin, remember=remember_me)

    logger.info('Admin logged in: %s  remember=%s', email, remember_me)
    return _json_ok(
        data=admin.to_dict(),
        message='Login successful.'
    )


# ---------------------------------------------------------------------------
# US-1.3  Forgot Password
# ---------------------------------------------------------------------------

@bp.route('/api/forgot-password', methods=['POST'])
def forgot_password():
    data  = request.get_json(silent=True) or {}
    email = (data.get('email') or '').strip().lower()

    # Always return success (privacy – don't reveal if email exists)
    SUCCESS_MSG = 'If that email is registered, a reset link has been sent.'

    if not email or not _is_valid_email(email):
        return _json_error('A valid email address is required.')

    admin = Admin.query.filter_by(email=email).first()
    if admin:
        # Invalidate any previous unused tokens for this admin
        PasswordResetToken.query.filter_by(admin_id=admin.id, used=False).delete()

        token_value = secrets.token_urlsafe(48)
        token = PasswordResetToken(token=token_value, admin_id=admin.id)
        db.session.add(token)
        db.session.commit()

        reset_link = f'http://localhost:5000/api/reset-password/{token_value}'
        logger.info('=== PASSWORD RESET LINK (log only) ===')
        logger.info('Admin: %s', email)
        logger.info('Link:  %s', reset_link)
        logger.info('Expires in 1 hour.')
        logger.info('======================================')
        # Also print to console for easy visibility during development
        print(f'\n[RESET LINK] {email} → {reset_link}\n')

    return _json_ok(message=SUCCESS_MSG)


# ---------------------------------------------------------------------------
# US-1.3  Reset Password (consume token)
# ---------------------------------------------------------------------------

@bp.route('/api/reset-password/<token_value>', methods=['POST'])
def reset_password(token_value):
    token = PasswordResetToken.query.filter_by(
        token=token_value, used=False
    ).first()

    if not token:
        return _json_error('Invalid or already-used reset link.', 400)

    expiry = token.created_at + timedelta(
        seconds=current_app.config['PASSWORD_RESET_EXPIRY']
    )
    if datetime.utcnow() > expiry:
        return _json_error('This reset link has expired. Please request a new one.', 400)

    data         = request.get_json(silent=True) or {}
    new_password = data.get('password', '')

    if not new_password or len(new_password) < 8:
        return _json_error('New password must be at least 8 characters.')

    admin = Admin.query.get(token.admin_id)
    admin.set_password(new_password)
    token.used = True
    db.session.commit()

    logger.info('Password reset for admin id=%s', admin.id)
    return _json_ok(message='Password updated. You can now log in.')


# ---------------------------------------------------------------------------
# Logout
# ---------------------------------------------------------------------------

@bp.route('/api/logout', methods=['POST'])
@login_required
def logout():
    logout_user()
    return _json_ok(message='Signed out successfully.')


# ---------------------------------------------------------------------------
# US-2.1  View All Opportunities  (GET /api/opportunities)
# ---------------------------------------------------------------------------

@bp.route('/api/opportunities', methods=['GET'])
@login_required
def get_opportunities():
    ops = Opportunity.query.filter_by(admin_id=current_user.id)\
                           .order_by(Opportunity.created_at.desc()).all()
    return _json_ok(data=[op.to_dict() for op in ops])


# ---------------------------------------------------------------------------
# US-2.2  Add a New Opportunity   (POST /api/opportunities)
# ---------------------------------------------------------------------------

@bp.route('/api/opportunities', methods=['POST'])
@login_required
def create_opportunity():
    data = request.get_json(silent=True) or {}

    name                 = (data.get('name') or '').strip()
    duration             = (data.get('duration') or '').strip()
    start_date           = (data.get('start_date') or '').strip()
    description          = (data.get('description') or '').strip()
    skills_raw           = (data.get('skills') or '').strip()
    category             = (data.get('category') or '').strip()
    future_opportunities = (data.get('future_opportunities') or '').strip()
    max_applicants_raw   = data.get('max_applicants')

    # --- Required field validation ---
    required = {
        'name':                 name,
        'duration':             duration,
        'start_date':           start_date,
        'description':          description,
        'skills':               skills_raw,
        'category':             category,
        'future_opportunities': future_opportunities,
    }
    missing = [k for k, v in required.items() if not v]
    if missing:
        return _json_error(f'Missing required fields: {", ".join(missing)}')

    if category not in Opportunity.ALLOWED_CATEGORIES:
        return _json_error(
            f'Category must be one of: {", ".join(Opportunity.ALLOWED_CATEGORIES)}'
        )

    # --- Max applicants (optional) ---
    max_applicants = None
    if max_applicants_raw not in (None, ''):
        try:
            max_applicants = int(max_applicants_raw)
            if max_applicants < 0:
                raise ValueError
        except (ValueError, TypeError):
            return _json_error('Max applicants must be a positive integer.')

    opp = Opportunity(
        name=name,
        duration=duration,
        start_date=start_date,
        description=description,
        skills=skills_raw,
        category=category,
        future_opportunities=future_opportunities,
        max_applicants=max_applicants,
        admin_id=current_user.id,
    )
    db.session.add(opp)
    db.session.commit()

    return _json_ok(data=opp.to_dict(), message='Opportunity created.', status=201)


# ---------------------------------------------------------------------------
# US-2.4  View Opportunity Details   (GET /api/opportunities/<id>)
# ---------------------------------------------------------------------------

@bp.route('/api/opportunities/<int:opp_id>', methods=['GET'])
@login_required
def get_opportunity(opp_id):
    opp = Opportunity.query.filter_by(id=opp_id, admin_id=current_user.id).first()
    if not opp:
        return _json_error('Opportunity not found.', 404)
    return _json_ok(data=opp.to_dict())


# ---------------------------------------------------------------------------
# US-2.5  Edit an Opportunity   (PUT /api/opportunities/<id>)
# ---------------------------------------------------------------------------

@bp.route('/api/opportunities/<int:opp_id>', methods=['PUT'])
@login_required
def update_opportunity(opp_id):
    opp = Opportunity.query.filter_by(id=opp_id, admin_id=current_user.id).first()
    if not opp:
        return _json_error('Opportunity not found.', 404)

    data = request.get_json(silent=True) or {}

    name                 = (data.get('name') or '').strip()
    duration             = (data.get('duration') or '').strip()
    start_date           = (data.get('start_date') or '').strip()
    description          = (data.get('description') or '').strip()
    skills_raw           = (data.get('skills') or '').strip()
    category             = (data.get('category') or '').strip()
    future_opportunities = (data.get('future_opportunities') or '').strip()
    max_applicants_raw   = data.get('max_applicants')

    required = {
        'name':                 name,
        'duration':             duration,
        'start_date':           start_date,
        'description':          description,
        'skills':               skills_raw,
        'category':             category,
        'future_opportunities': future_opportunities,
    }
    missing = [k for k, v in required.items() if not v]
    if missing:
        return _json_error(f'Missing required fields: {", ".join(missing)}')

    if category not in Opportunity.ALLOWED_CATEGORIES:
        return _json_error(
            f'Category must be one of: {", ".join(Opportunity.ALLOWED_CATEGORIES)}'
        )

    max_applicants = None
    if max_applicants_raw not in (None, ''):
        try:
            max_applicants = int(max_applicants_raw)
            if max_applicants < 0:
                raise ValueError
        except (ValueError, TypeError):
            return _json_error('Max applicants must be a positive integer.')

    opp.name                 = name
    opp.duration             = duration
    opp.start_date           = start_date
    opp.description          = description
    opp.skills               = skills_raw
    opp.category             = category
    opp.future_opportunities = future_opportunities
    opp.max_applicants       = max_applicants
    opp.updated_at           = datetime.utcnow()

    db.session.commit()
    return _json_ok(data=opp.to_dict(), message='Opportunity updated.')


# ---------------------------------------------------------------------------
# US-2.6  Delete an Opportunity   (DELETE /api/opportunities/<id>)
# ---------------------------------------------------------------------------

@bp.route('/api/opportunities/<int:opp_id>', methods=['DELETE'])
@login_required
def delete_opportunity(opp_id):
    opp = Opportunity.query.filter_by(id=opp_id, admin_id=current_user.id).first()
    if not opp:
        return _json_error('Opportunity not found.', 404)

    db.session.delete(opp)
    db.session.commit()
    return _json_ok(message='Opportunity deleted.')


# ---------------------------------------------------------------------------
# Auth status helper (used by JS on page load)
# ---------------------------------------------------------------------------

@bp.route('/api/auth/status', methods=['GET'])
def auth_status():
    if current_user.is_authenticated:
        return _json_ok(data=current_user.to_dict())
    return _json_error('Not authenticated.', 401)

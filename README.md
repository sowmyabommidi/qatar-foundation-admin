# Qatar Foundation Admin Portal — Backend

A Flask backend for the Qatar Foundation Admin Portal, built as part of the CertifyMe Full Stack Intern Assessment.

---

## Project Structure

```
qatar_foundation_admin/
├── app.py              # Flask app factory + entry point
├── config.py           # Configuration (secret key, DB URI, session settings)
├── models.py           # SQLAlchemy models: Admin, Opportunity, PasswordResetToken
├── routes.py           # All API endpoints (Auth + Opportunity CRUD)
├── requirements.txt    # Python dependencies
├── static/
│   ├── css/
│   │   └── admin.css   # Original frontend CSS (unchanged)
│   └── js/
│       └── admin.js    # Frontend JS — wired to Flask API
└── templates/
    └── admin.html      # Original frontend HTML (structure unchanged)
```

---

## Setup Instructions

### 1. Clone / unzip the project

```bash
cd qatar_foundation_admin
```

### 2. Create and activate a virtual environment

```bash
python -m venv venv

# Windows
venv\Scripts\activate

# macOS / Linux
source venv/bin/activate
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

### 4. Run the application

```bash
python app.py
```

The app will start at **http://localhost:5000**

---

## API Endpoints

### Authentication

| Method | URL | Description |
|--------|-----|-------------|
| POST | `/api/signup` | Register a new admin |
| POST | `/api/login` | Login (supports Remember Me) |
| POST | `/api/logout` | Logout current session |
| POST | `/api/forgot-password` | Request a password reset link |
| POST | `/api/reset-password/<token>` | Consume token and reset password |
| GET  | `/api/auth/status` | Check if user is currently logged in |

### Opportunity Management (login required)

| Method | URL | Description |
|--------|-----|-------------|
| GET    | `/api/opportunities` | List all opportunities for logged-in admin |
| POST   | `/api/opportunities` | Create a new opportunity |
| GET    | `/api/opportunities/<id>` | Get a single opportunity |
| PUT    | `/api/opportunities/<id>` | Update an existing opportunity |
| DELETE | `/api/opportunities/<id>` | Delete an opportunity |

---

## Key Design Decisions

- **Passwords** are never stored as plain text — `werkzeug.security.generate_password_hash` is used.
- **Login** returns a generic error message regardless of which field is wrong (prevents enumeration).
- **Forgot Password** always returns success, even if the email is not registered (prevents email enumeration). The reset link is printed to the console — no email is sent.
- **Reset tokens** expire after 1 hour and can only be used once.
- **Data isolation** — each admin can only see and manage their own opportunities. The `admin_id` foreign key is enforced on every query.
- **Remember Me** — uses Flask's permanent session with a 30-day cookie lifetime.
- **Session-on-load** — the frontend checks `/api/auth/status` on page load to restore remembered sessions automatically.

---

## Tech Stack

- Python 3.8+
- Flask 3.x
- Flask-SQLAlchemy (SQLite)
- Flask-Login
- Werkzeug (password hashing)

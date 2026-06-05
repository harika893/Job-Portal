# Design Document: Professional Job Portal

## Overview

The professional job portal is a Flask web application that upgrades the existing prototype into a production-ready job board. It keeps the original Python/Flask/SQLite stack while adding a proper application factory pattern, SQLAlchemy ORM models, blueprint-based routing, admin authentication, secure file handling, a modern Jinja2 template hierarchy, and a fully responsive pure-CSS UI.

The upgrade replaces:
- Hardcoded HTML job listings → database-driven listings via SQLAlchemy
- Single `app.py` file → application factory with blueprints
- No authentication → session-based admin panel
- Unsafe file saves → UUID-prepended `secure_filename` saves
- Minimal inline CSS → single structured CSS file with responsive grid

The design follows Flask's recommended application factory pattern so the app object is never imported before configuration is applied, enabling clean testing and environment-specific configuration.

---

## Architecture

### Application Factory Pattern

The entry point is `run.py`. It imports and calls `create_app()` from `app/__init__.py`. `create_app()` reads configuration, initialises extensions (SQLAlchemy, session secret), registers blueprints, registers error handlers, and returns the configured `Flask` instance.

```
run.py
  └── create_app()          # app/__init__.py
        ├── Config           # app/config.py
        ├── db.init_app()    # SQLAlchemy extension
        ├── Blueprint: main  # app/main/routes.py   (public pages)
        ├── Blueprint: admin # app/admin/routes.py  (admin panel)
        └── Error handlers   # 400, 403, 404, 500
```

### Request Flow

```
Browser → Flask router → Blueprint route handler
             → SQLAlchemy ORM (models.py)
             → SQLite file (instance/jobs.db)
             → Jinja2 template (templates/)
             → Response
```

Admin routes additionally pass through an `@admin_required` decorator that inspects `session['admin_logged_in']` and redirects to `/admin/login` if the session is missing.

---

## Project File / Folder Structure

```
job portal/
├── run.py                         # Entry point: calls create_app() and runs
├── requirements.txt               # Pinned dependencies
├── README.md                      # Setup instructions
├── seed_data.py                   # Populates DB with sample jobs
├── .env.example                   # Template for required environment variables
│
├── instance/                      # Created at runtime, gitignored
│   └── jobs.db                    # SQLite database file
│
├── uploads/                       # Resume files (gitignored)
│
├── app/
│   ├── __init__.py                # create_app() factory
│   ├── config.py                  # Config class (reads env vars)
│   ├── models.py                  # Job and Application ORM models
│   ├── extensions.py              # SQLAlchemy db = SQLAlchemy() singleton
│   │
│   ├── main/
│   │   ├── __init__.py            # Blueprint('main', ...)
│   │   └── routes.py              # Public routes: home, job detail, apply, confirm
│   │
│   ├── admin/
│   │   ├── __init__.py            # Blueprint('admin', url_prefix='/admin')
│   │   ├── routes.py              # Admin routes: login, logout, dashboard, jobs, apps
│   │   └── decorators.py         # @admin_required decorator
│   │
│   └── utils.py                   # Shared helpers: allowed_file, save_resume
│
├── static/
│   ├── css/
│   │   └── style.css              # Single CSS file for entire site
│   └── img/                       # Logo / icons (optional)
│
└── templates/
    ├── base.html                  # Master layout
    ├── index.html                 # Job listings page
    ├── job_detail.html            # Single job detail
    ├── apply.html                 # Application form
    ├── confirmation.html          # Post-submission confirmation
    ├── errors/
    │   ├── 400.html
    │   ├── 403.html
    │   ├── 404.html
    │   └── 500.html
    └── admin/
        ├── login.html
        ├── dashboard.html
        ├── job_form.html          # Create + edit (same template, context-driven)
        ├── applications.html      # Applications list for a job
        └── application_detail.html
```

---

## Components and Interfaces

### `run.py`

```python
from app import create_app

app = create_app()

if __name__ == '__main__':
    app.run()
```

Starts with `python run.py` or `flask run` (with `FLASK_APP=run.py`).

---

### `app/config.py`

```python
import os

class Config:
    SECRET_KEY = os.environ.get('SECRET_KEY')          # Required; raises on startup if absent
    SQLALCHEMY_DATABASE_URI = os.environ.get(
        'DATABASE_URL', 'sqlite:///jobs.db'
    )
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    UPLOAD_FOLDER = os.environ.get('UPLOAD_FOLDER', 'uploads')
    MAX_CONTENT_LENGTH = 5 * 1024 * 1024              # 5 MB hard limit at Flask layer
    ALLOWED_EXTENSIONS = {'pdf', 'doc', 'docx'}
    ADMIN_USERNAME = os.environ.get('ADMIN_USERNAME', 'admin')
    ADMIN_PASSWORD_HASH = os.environ.get('ADMIN_PASSWORD_HASH')  # Pre-hashed value
    JOBS_PER_PAGE = 10
```

`create_app()` checks that `SECRET_KEY` is set and raises `RuntimeError` if it is missing, satisfying Requirement 5.7.

---

### `app/extensions.py`

```python
from flask_sqlalchemy import SQLAlchemy

db = SQLAlchemy()
```

Single instance imported by both `__init__.py` (for `init_app`) and `models.py` (for model definitions), avoiding circular imports.

---

### `app/__init__.py` — Application Factory

```python
def create_app(config_class=Config):
    app = Flask(__name__, instance_relative_config=True)
    app.config.from_object(config_class)

    if not app.config.get('SECRET_KEY'):
        raise RuntimeError("SECRET_KEY environment variable must be set.")

    os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)
    os.makedirs(app.instance_path, exist_ok=True)

    from app.extensions import db
    db.init_app(app)

    from app.main import main_bp
    from app.admin import admin_bp
    app.register_blueprint(main_bp)
    app.register_blueprint(admin_bp, url_prefix='/admin')

    from app import error_handlers  # registers 400/403/404/500 handlers

    with app.app_context():
        db.create_all()

    return app
```

---

### `app/admin/decorators.py` — Auth Guard

```python
from functools import wraps
from flask import session, redirect, url_for

def admin_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if not session.get('admin_logged_in'):
            return redirect(url_for('admin.login'))
        return f(*args, **kwargs)
    return decorated
```

Applied as `@admin_required` to every admin route except `/admin/login` and `/admin/logout`.

---

### `app/utils.py` — File Handling Helpers

```python
import uuid
from werkzeug.utils import secure_filename
from flask import current_app

ALLOWED_EXTENSIONS = {'pdf', 'doc', 'docx'}

def allowed_file(filename: str) -> bool:
    return (
        '.' in filename
        and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS
    )

def save_resume(file) -> str:
    """
    Generates a UUID-prefixed secure filename, saves the file,
    and returns the stored filename (not the full path).
    Raises ValueError if the extension is not allowed.
    """
    if not allowed_file(file.filename):
        raise ValueError("File type not allowed.")
    safe_name = secure_filename(file.filename)
    unique_name = f"{uuid.uuid4().hex}_{safe_name}"
    save_path = os.path.join(current_app.config['UPLOAD_FOLDER'], unique_name)
    file.save(save_path)
    return unique_name
```

---

## Data Models

### `app/models.py`

```python
from datetime import datetime
from app.extensions import db

class Job(db.Model):
    __tablename__ = 'jobs'

    id              = db.Column(db.Integer, primary_key=True)
    title           = db.Column(db.String(200), nullable=False)
    company         = db.Column(db.String(200), nullable=False)
    location        = db.Column(db.String(200), nullable=False)
    employment_type = db.Column(db.String(50),  nullable=False)   # Full-time, Part-time, Contract, Internship
    description     = db.Column(db.Text,         nullable=False)
    salary_range    = db.Column(db.String(100),  nullable=True)
    is_active       = db.Column(db.Boolean,      default=True, nullable=False)
    created_at      = db.Column(db.DateTime,     default=datetime.utcnow, nullable=False)

    applications = db.relationship(
        'Application',
        backref='job',
        cascade='all, delete-orphan',
        lazy='dynamic'
    )

    @property
    def application_count(self):
        return self.applications.count()


class Application(db.Model):
    __tablename__ = 'applications'

    id               = db.Column(db.Integer,     primary_key=True)
    job_id           = db.Column(db.Integer,     db.ForeignKey('jobs.id', ondelete='CASCADE'), nullable=False)
    applicant_name   = db.Column(db.String(200), nullable=False)
    applicant_email  = db.Column(db.String(200), nullable=False)
    cover_letter     = db.Column(db.Text,        nullable=True)
    resume_filename  = db.Column(db.String(300), nullable=False)
    submitted_at     = db.Column(db.DateTime,    default=datetime.utcnow, nullable=False)
    status           = db.Column(
        db.String(20),
        nullable=False,
        default='pending'
    )  # Values: 'pending', 'reviewed', 'rejected'
```

**Relationships and constraints:**
- `Job.applications` uses `cascade='all, delete-orphan'` so deleting a `Job` removes all its `Application` rows automatically.
- `Application.job_id` has `ondelete='CASCADE'` at the database level for consistency with SQLite foreign key enforcement (`PRAGMA foreign_keys = ON`).
- `status` is validated at the route level (whitelist check before save).

---

## Flask Routes

### Public Blueprint (`main`) — prefix: `/`

| Method | URL | Handler | Description |
|--------|-----|---------|-------------|
| GET | `/` | `index` | Job listings with search, filter, pagination |
| GET | `/jobs/<int:job_id>` | `job_detail` | Full job details |
| GET | `/jobs/<int:job_id>/apply` | `apply` | Application form |
| POST | `/jobs/<int:job_id>/apply` | `apply` | Process application submission |
| GET | `/confirmation` | `confirmation` | Post-submission confirmation page |

#### `index` route logic
```
1. Read query params: q (search), location, employment_type, page (default 1)
2. Base query: Job.query.filter_by(is_active=True)
3. If q: filter title/company/description via ilike('%q%') with OR
4. If location: filter by Job.location
5. If employment_type: filter by Job.employment_type
6. Count total for display above cards
7. Paginate: .paginate(page=page, per_page=10, error_out=False)
8. Collect distinct locations and employment_types for filter dropdowns
9. Render index.html with jobs, pagination, filter state, total_count
```

#### `apply` route logic (POST)
```
1. Fetch job by id; 404 if not found or not active
2. Validate name (non-empty), email (non-empty, basic format)
3. Check 'resume' in request.files and filename != ''
4. Call allowed_file(); if False → flash error, re-render form with entered data
5. Check file content length ≤ 5 MB (belt-and-suspenders after MAX_CONTENT_LENGTH)
6. Call save_resume(file) → unique_filename
7. Create Application(job_id, name, email, cover_letter, resume_filename=unique_filename)
8. db.session.add(); db.session.commit()
9. On success: redirect to /confirmation with job title/company in session or query params
10. On db error: db.session.rollback(), flash error, re-render form
```

---

### Admin Blueprint (`admin`) — prefix: `/admin`

| Method | URL | Handler | Description |
|--------|-----|---------|-------------|
| GET/POST | `/login` | `login` | Admin login form |
| GET | `/logout` | `logout` | Clear session, redirect to login |
| GET | `/` | `dashboard` | All jobs table with counts |
| GET/POST | `/jobs/new` | `create_job` | New job form |
| GET/POST | `/jobs/<int:job_id>/edit` | `edit_job` | Edit job form |
| POST | `/jobs/<int:job_id>/toggle` | `toggle_job` | Flip is_active |
| POST | `/jobs/<int:job_id>/delete` | `delete_job` | Delete job + applications |
| GET | `/jobs/<int:job_id>/applications` | `applications` | Application list for job |
| GET | `/applications/<int:app_id>` | `application_detail` | Single application view |
| POST | `/applications/<int:app_id>/status` | `update_status` | Update status field |
| GET | `/resumes/<filename>` | `download_resume` | Serve file via send_from_directory |

#### Login route logic
```
POST:
1. Read username, password from form
2. Compare username to Config.ADMIN_USERNAME
3. Call check_password_hash(Config.ADMIN_PASSWORD_HASH, submitted_password)
4. If valid: session['admin_logged_in'] = True; redirect to admin.dashboard
5. If invalid: flash "Invalid username or password.", re-render login (no redirect)
```

#### Delete job route logic
```
1. Fetch job; 404 if not found
2. For each application of job: attempt os.remove(uploads/resume_filename)
   - If OSError: log warning, continue
3. db.session.delete(job)
4. db.session.commit()
5. Flash success, redirect to dashboard
```

#### Download resume route logic
```
1. @admin_required
2. send_from_directory(current_app.config['UPLOAD_FOLDER'], filename, as_attachment=True)
   - send_from_directory raises 404 on path traversal attempts
```

---

## Template Hierarchy

All templates extend `base.html`. The template tree:

```
base.html
├── index.html              (block: title, content)
├── job_detail.html         (block: title, content)
├── apply.html              (block: title, content)
├── confirmation.html       (block: title, content)
├── errors/
│   ├── 400.html
│   ├── 403.html
│   ├── 404.html
│   └── 500.html
└── admin/
    ├── login.html
    ├── dashboard.html
    ├── job_form.html
    ├── applications.html
    └── application_detail.html
```

### `base.html` structure

```html
<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>{% block title %}Job Portal{% endblock %}</title>
  <link rel="stylesheet" href="{{ url_for('static', filename='css/style.css') }}">
</head>
<body>
  <header>
    <nav class="navbar">
      <a class="brand" href="{{ url_for('main.index') }}">Job Portal</a>
      <ul class="nav-links">
        <li><a href="{{ url_for('main.index') }}"
               class="{{ 'active' if request.endpoint == 'main.index' else '' }}">Jobs</a></li>
        <li><a href="{{ url_for('admin.login') }}">Admin</a></li>
      </ul>
    </nav>
  </header>

  <main>
    <!-- Flash messages -->
    {% with messages = get_flashed_messages(with_categories=true) %}
      {% if messages %}
        <div class="flash-container">
          {% for category, message in messages %}
            <div class="flash flash--{{ category }}">{{ message }}</div>
          {% endfor %}
        </div>
      {% endif %}
    {% endwith %}

    {% block content %}{% endblock %}
  </main>

  <footer>
    <p>&copy; {{ now.year }} Job Portal</p>
  </footer>
</body>
</html>
```

`now` is injected via a context processor in `create_app()`:
```python
@app.context_processor
def inject_now():
    from datetime import datetime
    return {'now': datetime.utcnow()}
```

### Key template notes

- `index.html`: iterates `jobs.items` (pagination object), renders search/filter form above cards, renders `pagination` macro for page controls, shows `total_count`.
- `apply.html`: action points to `url_for('main.apply', job_id=job.id)`, pre-populates job title/company. On validation error re-render, field values come from `form_data` dict passed from route.
- `job_form.html`: single template used for both create and edit. When `job` is not `None` the form inputs are pre-filled with `job.title`, etc. The `action` URL is set by context variable `form_action`.
- `admin/applications.html`: status dropdown POSTs to `/admin/applications/<id>/status`.
- Error templates: each receives `error_code` and `message` from the error handler.

---

## Admin Authentication Mechanism

### Session-Based Flow

1. Admin visits any `/admin/*` route.
2. `@admin_required` checks `session.get('admin_logged_in')`. If `False`/missing → `redirect(url_for('admin.login'))`.
3. Admin submits username + password via POST to `/admin/login`.
4. Route compares credentials using `check_password_hash`.
5. On success: `session['admin_logged_in'] = True` → redirect to dashboard.
6. On logout: `session.pop('admin_logged_in', None)` → redirect to login.

### Password Setup (one-time, CLI)

Admins set their password by running:

```bash
python -c "from werkzeug.security import generate_password_hash; print(generate_password_hash('yourpassword'))"
```

The output hash is stored in the `ADMIN_PASSWORD_HASH` environment variable. The plaintext password is never stored anywhere in the codebase.

### Session Security

- `SECRET_KEY` is required at startup (32+ cryptographically random bytes).
- Flask signs the session cookie with the secret key; tampering invalidates it.
- Session has no explicit expiry in development; production deployments should set `PERMANENT_SESSION_LIFETIME`.

---

## File Upload Handling

### Upload Pipeline

```
1. Browser POSTs multipart/form-data to /jobs/<id>/apply
2. Flask enforces MAX_CONTENT_LENGTH = 5 MB; returns 413 if exceeded
   → Custom 413 handler flashes "File size must not exceed 5 MB." and returns to form
3. Route checks file presence and calls allowed_file()
4. werkzeug.utils.secure_filename() strips path components and unsafe characters
5. uuid.uuid4().hex prepended to the safe name → "a3f2..._{safe_name}.pdf"
6. file.save(os.path.join(UPLOAD_FOLDER, unique_name))
7. unique_name stored in Application.resume_filename
```

### Download Pipeline

```
1. Admin visits /admin/resumes/<filename>
2. @admin_required gate
3. send_from_directory(UPLOAD_FOLDER, filename, as_attachment=True)
   - send_from_directory validates the filename is within UPLOAD_FOLDER
   - Returns 404 for traversal attempts ("../../etc/passwd")
```

### Cleanup on Job Delete

```python
for application in job.applications:
    try:
        os.remove(os.path.join(app.config['UPLOAD_FOLDER'], application.resume_filename))
    except OSError as e:
        current_app.logger.warning(f"Could not delete resume file {application.resume_filename}: {e}")
db.session.delete(job)
db.session.commit()
```

---

## Configuration Management

### Environment Variables

| Variable | Required | Default | Purpose |
|----------|----------|---------|---------|
| `SECRET_KEY` | **Yes** | — | Flask session signing; startup fails if absent |
| `ADMIN_USERNAME` | No | `admin` | Admin login username |
| `ADMIN_PASSWORD_HASH` | **Yes** | — | Werkzeug-hashed admin password |
| `DATABASE_URL` | No | `sqlite:///jobs.db` | SQLAlchemy DB URI |
| `UPLOAD_FOLDER` | No | `uploads` | Relative path for resume storage |

### `.env.example`

```
SECRET_KEY=replace_with_32_random_bytes
ADMIN_USERNAME=admin
ADMIN_PASSWORD_HASH=replace_with_generate_password_hash_output
DATABASE_URL=sqlite:///jobs.db
UPLOAD_FOLDER=uploads
```

Developers copy `.env.example` to `.env` and use `python-dotenv` (loaded in `run.py`) to populate `os.environ` in development.

### `run.py` with dotenv

```python
from dotenv import load_dotenv
load_dotenv()

from app import create_app

app = create_app()

if __name__ == '__main__':
    app.run(debug=False)
```

---

## CSS / UI Approach

### Design Principles

- Single `static/css/style.css` file; no JavaScript frameworks, no CSS preprocessors.
- CSS custom properties (variables) for the color palette, ensuring one-place theming.
- Responsive layout via CSS Grid for the job cards and Flexbox for the navbar and forms.
- Semantic HTML5 elements (`<header>`, `<nav>`, `<main>`, `<section>`, `<article>`, `<footer>`).

### Color Palette (CSS variables)

```css
:root {
  --color-primary:    #2563eb;   /* Blue — buttons, links, active states */
  --color-primary-dk: #1d4ed8;   /* Hover state */
  --color-success:    #16a34a;   /* Green flash messages */
  --color-error:      #dc2626;   /* Red flash messages */
  --color-warning:    #d97706;   /* Yellow flash messages */
  --color-bg:         #f8fafc;   /* Page background */
  --color-surface:    #ffffff;   /* Card / form background */
  --color-border:     #e2e8f0;   /* Input borders */
  --color-text:       #1e293b;   /* Primary text */
  --color-muted:      #64748b;   /* Secondary / meta text */
  --radius:           0.5rem;
  --shadow:           0 1px 3px rgba(0,0,0,.12);
}
```

### Responsive Grid (Job Cards)

```css
.job-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(300px, 1fr));
  gap: 1.5rem;
}

@media (max-width: 600px) {
  .job-grid {
    grid-template-columns: 1fr;
  }
}
```

### Flash Message Styling

```css
.flash { padding: .75rem 1rem; border-radius: var(--radius); margin-bottom: .5rem; }
.flash--success  { background: #dcfce7; color: #166534; border-left: 4px solid var(--color-success); }
.flash--error    { background: #fee2e2; color: #991b1b; border-left: 4px solid var(--color-error); }
.flash--warning  { background: #fef3c7; color: #92400e; border-left: 4px solid var(--color-warning); }
```

### Admin Table

```css
.admin-table { width: 100%; border-collapse: collapse; }
.admin-table th, .admin-table td {
  padding: .75rem 1rem;
  border-bottom: 1px solid var(--color-border);
  text-align: left;
}
.admin-table th { background: var(--color-bg); font-weight: 600; }
```

### Navigation Bar

```css
.navbar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 0 2rem;
  height: 3.5rem;
  background: var(--color-primary);
  color: #fff;
}
.nav-links { display: flex; gap: 1.5rem; list-style: none; margin: 0; padding: 0; }
.nav-links a { color: #fff; text-decoration: none; font-weight: 500; }
.nav-links a.active { border-bottom: 2px solid #fff; }
```

---

## Error Handling Strategy

### Registered Error Handlers

Registered in `app/error_handlers.py`, imported by `create_app()`:

```python
from flask import render_template

def register_error_handlers(app):
    @app.errorhandler(400)
    def bad_request(e):
        return render_template('errors/400.html', error_code=400,
                               message="Bad request."), 400

    @app.errorhandler(403)
    def forbidden(e):
        return render_template('errors/403.html', error_code=403,
                               message="Access forbidden."), 403

    @app.errorhandler(404)
    def not_found(e):
        return render_template('errors/404.html', error_code=404,
                               message="Page not found."), 404

    @app.errorhandler(413)
    def request_too_large(e):
        # Triggered by MAX_CONTENT_LENGTH before route code runs
        from flask import flash, redirect, request
        flash("File size must not exceed 5 MB.", "error")
        # Redirect back is best-effort; fallback to home
        referrer = request.referrer or '/'
        return redirect(referrer)

    @app.errorhandler(500)
    def server_error(e):
        import logging
        logging.exception("Unhandled exception")
        return render_template('errors/500.html', error_code=500,
                               message="An internal error occurred."), 500
```

### Application-Level Error Handling

- All `db.session.commit()` calls in routes are wrapped in `try/except SQLAlchemyError`. On exception: `db.session.rollback()`, `current_app.logger.exception(...)`, flash error message, re-render form.
- `abort(404)` is used for missing or inactive jobs in `job_detail` and `apply` routes.
- Form validation errors are collected into an `errors` dict and passed back to the template for inline display. HTTP status code 400 is returned with the re-rendered form.
- Stack traces and exception details are never passed to templates; only safe, user-facing strings are rendered.

### Logging

Python's built-in `logging` module is used. In development, `app.logger` defaults to `DEBUG`. The factory sets:

```python
import logging
logging.basicConfig(level=logging.INFO)
```

Errors are logged with `current_app.logger.exception(msg)` which captures the full traceback in logs without exposing it to the browser.

---

## Seed Data Script (`seed_data.py`)

```python
"""
Run once to populate the database with sample jobs.
Usage: python seed_data.py
"""
from dotenv import load_dotenv
load_dotenv()

from app import create_app
from app.extensions import db
from app.models import Job

SAMPLE_JOBS = [
    dict(title="Software Engineer",       company="Acme Corp",     location="Remote",       employment_type="Full-time",  description="Build backend services in Python.", salary_range="$80k – $110k"),
    dict(title="Data Scientist",          company="DataWorks",     location="New York, NY", employment_type="Full-time",  description="Analyze large datasets and build ML models.", salary_range="$90k – $130k"),
    dict(title="Frontend Developer",      company="WebStudio",     location="Austin, TX",   employment_type="Full-time",  description="Build responsive UIs with HTML, CSS, JS.", salary_range="$70k – $95k"),
    dict(title="DevOps Engineer",         company="CloudSys",      location="Remote",       employment_type="Contract",   description="Manage CI/CD pipelines and cloud infra.", salary_range="$100k – $140k"),
    dict(title="UX Designer",             company="DesignHub",     location="San Francisco, CA", employment_type="Part-time", description="Create intuitive user experiences.", salary_range="$60k – $80k"),
    dict(title="Product Manager",         company="Launchpad Inc", location="Chicago, IL",  employment_type="Full-time",  description="Drive product roadmap and stakeholder alignment.", salary_range="$95k – $125k"),
    dict(title="Junior Python Developer", company="StartupXYZ",   location="Remote",       employment_type="Internship", description="Learn and contribute to Flask microservices.", salary_range="$25/hr"),
]

def seed():
    app = create_app()
    with app.app_context():
        if Job.query.count() > 0:
            print("Database already has jobs. Skipping seed.")
            return
        for data in SAMPLE_JOBS:
            db.session.add(Job(**data))
        db.session.commit()
        print(f"Seeded {len(SAMPLE_JOBS)} jobs.")

if __name__ == '__main__':
    seed()
```

---

## Correctness Properties


*A property is a characteristic or behavior that should hold true across all valid executions of a system — essentially, a formal statement about what the system should do. Properties serve as the bridge between human-readable specifications and machine-verifiable correctness guarantees.*

### Property 1: Only active jobs appear on the listing page

*For any* collection of jobs in the database with varying `is_active` values, the home page response body SHALL contain only jobs where `is_active` is `True` and SHALL NOT reference any job where `is_active` is `False`.

**Validates: Requirements 2.1**

---

### Property 2: Job listing cards contain all required fields

*For any* active job stored in the database, the rendered index page SHALL include that job's title, company, location, employment_type, and salary_range within the job card HTML.

**Validates: Requirements 2.2**

---

### Property 3: Search and filter results satisfy all applied criteria

*For any* combination of search query (`q`), `location` filter, and `employment_type` filter, every job returned in the response SHALL satisfy all applied criteria: the title, company, or description contains the query string (case-insensitive), and the location and employment_type match the selected filter values exactly.

**Validates: Requirements 2.4, 2.5**

---

### Property 4: Pagination limits results to at most 10 per page

*For any* number of active jobs N greater than 10, a request to page 1 of the listing SHALL return exactly 10 job cards, and a request to the final page SHALL return the remaining N mod 10 cards (or 10 if N is a multiple of 10).

**Validates: Requirements 2.3**

---

### Property 5: Displayed job count matches actual active result count

*For any* search/filter state, the total count displayed above the job cards SHALL equal the number of active jobs that satisfy the current search and filter criteria.

**Validates: Requirements 2.7**

---

### Property 6: Job detail page contains all required fields

*For any* active job in the database, the detail page at `/jobs/<id>` SHALL include the job's title, company, location, employment_type, salary_range, and full description in the response body.

**Validates: Requirements 3.1**

---

### Property 7: Application form pre-populates with correct job context

*For any* active job in the database, the GET response for `/jobs/<id>/apply` SHALL include that job's title and company in the response body, ensuring the applicant can confirm the correct role.

**Validates: Requirements 4.1**

---

### Property 8: Required-field validation rejects incomplete form submissions

*For any* form submission (application form or job form) that omits one or more required fields, the portal SHALL NOT persist any new or updated record to the database, SHALL return the form page with HTTP 400, and SHALL include error indicators in the response body.

**Validates: Requirements 4.2, 6.6**

---

### Property 9: File upload produces a UUID-prefixed secure filename with no path components

*For any* filename passed to `save_resume()` — including names with path traversal sequences (`../../etc/passwd`), spaces, special characters, or directory separators — the returned stored filename SHALL contain no directory separator characters, SHALL start with a 32-character hex UUID prefix, and SHALL have an allowed extension.

**Validates: Requirements 4.5, 10.1**

---

### Property 10: Files with disallowed extensions are rejected at the route level

*For any* file upload whose extension is not in `{pdf, doc, docx}`, the POST to `/jobs/<id>/apply` SHALL NOT create an Application record in the database, SHALL NOT write any file to the uploads directory, and SHALL include an error flash message in the subsequent response.

**Validates: Requirements 4.6**

---

### Property 11: Invalid credentials never grant admin session access

*For any* (username, password) pair that does not match the configured `ADMIN_USERNAME` and `ADMIN_PASSWORD_HASH`, a POST to `/admin/login` SHALL return the login page, SHALL NOT set `session['admin_logged_in']`, and SHALL include the error message "Invalid username or password." in the response body.

**Validates: Requirements 5.3**

---

### Property 12: Unauthenticated requests to any admin route receive a redirect to login

*For any* URL under the `/admin/` prefix (except `/admin/login`), a request made without `session['admin_logged_in']` set SHALL receive an HTTP 302 response with a `Location` header pointing to `/admin/login` and SHALL NOT include any application data in the response body.

**Validates: Requirements 5.4, 10.5**

---

### Property 13: Job deletion removes the job and all its applications from the database

*For any* job with any number N of associated applications, after the admin executes the delete action, a query for that job's id SHALL return no results, and a query for applications with that job's `job_id` SHALL return an empty list.

**Validates: Requirements 1.4, 6.5**

---

### Property 14: Admin dashboard displays all jobs with accurate application counts

*For any* set of jobs and associated applications in the database, the admin dashboard response SHALL include a table row for every job, and each row SHALL display an application count equal to the number of Application records with that `job_id`.

**Validates: Requirements 6.1, 7.5**

---

### Property 15: Application status round-trip persists to the database

*For any* Application record and *for any* status value in `{"pending", "reviewed", "rejected"}`, after a POST to `/admin/applications/<id>/status` with that value, a fresh database query for the Application SHALL return `status` equal to the submitted value.

**Validates: Requirements 7.4**

---

## Error Handling

### HTTP Error Handlers

| Code | Trigger | Response |
|------|---------|----------|
| 400 | Malformed requests | `errors/400.html` with message and home link |
| 403 | Forbidden access | `errors/403.html` |
| 404 | Missing/inactive job, unknown route | `errors/404.html` with breadcrumb to listings |
| 413 | File exceeds MAX_CONTENT_LENGTH | Flash "File size must not exceed 5 MB." → redirect back |
| 500 | Unhandled exception | `errors/500.html` (no stack trace) |

### Route-Level Error Handling

```
Route error handling pattern:
try:
    ... business logic ...
    db.session.commit()
    flash("Success message.", "success")
    return redirect(...)
except SQLAlchemyError as e:
    db.session.rollback()
    current_app.logger.exception("DB error in <route>")
    flash("An error occurred. Please try again.", "error")
    return render_template(..., form_data=request.form), 400
```

### Validation Error Pattern

Form routes collect validation failures into a dict before any DB interaction:

```python
errors = {}
if not form.get('name', '').strip():
    errors['name'] = "Full name is required."
if not form.get('email', '').strip():
    errors['email'] = "Email address is required."
if errors:
    return render_template('apply.html', job=job, errors=errors, form_data=form), 400
```

Templates display errors adjacent to their fields:
```html
{% if errors.name %}
  <span class="field-error">{{ errors.name }}</span>
{% endif %}
```

---

## Testing Strategy

### Dual Testing Approach

Both unit/example tests and property-based tests are used. They are complementary:

- **Unit / example tests** verify specific scenarios, edge cases, and error paths.
- **Property-based tests** verify universal invariants across randomised inputs.

### Property-Based Testing Library

**`hypothesis`** is used for property-based testing (Python). It integrates with `pytest` and generates random test data across hundreds of iterations.

```
pip install hypothesis pytest pytest-flask
```

Each property-based test runs a minimum of **100 iterations** (Hypothesis default is 100; set via `@settings(max_examples=100)`).

### Unit Test Structure

```
tests/
├── conftest.py          # App factory with test config, test client, seeded DB
├── test_models.py       # ORM model tests (cascade, field defaults)
├── test_main.py         # Public route tests (listing, detail, apply)
├── test_admin.py        # Admin route tests (login, CRUD, status update)
├── test_utils.py        # save_resume(), allowed_file() unit tests
└── test_properties.py   # Hypothesis property-based tests
```

### Property Test Configuration

Each property-based test is tagged with the property it validates:

```python
# Feature: professional-job-portal, Property 1: Only active jobs appear on the listing page
@settings(max_examples=100)
@given(jobs=st.lists(job_strategy(), min_size=1, max_size=20))
def test_only_active_jobs_shown(client, jobs, app):
    ...
```

### Test Coverage Targets

| Area | Approach | Target |
|------|----------|--------|
| ORM models | Unit tests | Field defaults, relationships, cascade |
| Public routes | Example + property tests | All 5 routes, edge cases |
| Admin routes | Example + property tests | All 11 routes, auth guard |
| File upload utilities | Unit + property tests | `allowed_file`, `save_resume` |
| Error handlers | Example tests (one per code) | 400, 403, 404, 413, 500 |
| Flash messages | Property tests | All categories rendered correctly |

### Property Test Mapping

| Property | Test function | Library |
|----------|--------------|---------|
| P1: Only active jobs shown | `test_only_active_jobs_shown` | Hypothesis |
| P2: Card contains all fields | `test_job_card_contains_fields` | Hypothesis |
| P3: Search/filter results satisfy criteria | `test_search_filter_results` | Hypothesis |
| P4: Pagination ≤ 10 per page | `test_pagination_limit` | Hypothesis |
| P5: Count matches result set | `test_displayed_count_matches` | Hypothesis |
| P6: Detail page contains all fields | `test_job_detail_fields` | Hypothesis |
| P7: Apply form pre-populates | `test_apply_form_pre_population` | Hypothesis |
| P8: Required-field validation | `test_required_field_validation` | Hypothesis |
| P9: UUID-prefixed secure filename | `test_save_resume_secure_filename` | Hypothesis |
| P10: Disallowed extension rejected | `test_disallowed_extension_rejected` | Hypothesis |
| P11: Invalid login never grants session | `test_invalid_login_no_session` | Hypothesis |
| P12: Unauthenticated admin redirect | `test_unauthenticated_admin_redirect` | Hypothesis |
| P13: Job deletion removes job and apps | `test_job_deletion_cascade` | Hypothesis |
| P14: Dashboard shows all jobs with counts | `test_dashboard_job_counts` | Hypothesis |
| P15: Status round-trip persists | `test_status_update_persists` | Hypothesis |

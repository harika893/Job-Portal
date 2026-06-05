# Implementation Plan: Professional Job Portal

## Notes

- Upgrade path: the existing `app.py` prototype is replaced by the application factory pattern. Old files are removed in Task 14.
- All database access uses SQLAlchemy ORM — no raw SQL strings anywhere.
- `SECRET_KEY` must be set in the environment before the app will start. Use `.env.example` as a template.
- Run `python seed_data.py` after first boot to populate sample job records.
- Property-based tests use **Hypothesis** and require `pytest-flask` in the test environment.
- The `tests/conftest.py` app fixture uses an in-memory SQLite database so tests never touch the production DB.

## Overview

This plan upgrades the existing single-file Flask prototype (`app.py`) into a production-ready application using the factory pattern, blueprints, SQLAlchemy ORM, admin authentication, secure file handling, a responsive UI, and full test coverage.

---

## Task Dependency Graph

```json
{
  "waves": [
    { "wave": 1, "tasks": ["1"] },
    { "wave": 2, "tasks": ["2"] },
    { "wave": 3, "tasks": ["3"] },
    { "wave": 4, "tasks": ["4", "5", "6"] },
    { "wave": 5, "tasks": ["7", "8", "9", "11"] },
    { "wave": 6, "tasks": ["10", "12", "13"] },
    { "wave": 7, "tasks": ["14"] }
  ]
}
```

## Tasks

- [ ] 1. Set up project structure and configuration files
  - [x] 1.1 Create the `app/` package with `__init__.py` (application factory), `config.py`, `extensions.py`, `models.py`, `utils.py`, and `error_handlers.py`
  - [x] 1.2 Create `app/main/__init__.py` (main Blueprint) and `app/admin/__init__.py` (admin Blueprint)
  - [ ] 1.3 Create stub `app/main/routes.py` and `app/admin/routes.py` (empty or `pass` bodies)
  - [ ] 1.4 Create `app/admin/decorators.py` with the `@admin_required` decorator
  - [ ] 1.5 Create `run.py` entry point that loads `.env` via `python-dotenv` and calls `create_app()`
  - [ ] 1.6 Create `requirements.txt` with all pinned dependencies (`Flask`, `Flask-SQLAlchemy`, `Werkzeug`, `python-dotenv`, `pytest`, `pytest-flask`, `hypothesis`)
  - [ ] 1.7 Create `.env.example` with all required environment variable keys and placeholder values
  - [ ] 1.8 Create `README.md` with step-by-step setup instructions (virtual env, install, env vars, DB init, admin password, seed, run server)
  - [ ] 1.9 Create `instance/` and `uploads/` directories (add `.gitkeep` files so they are tracked by git)

- [ ] 2. Implement `app/config.py` and `app/extensions.py`
  - [ ] 2.1 Implement `Config` class reading `SECRET_KEY`, `DATABASE_URL`, `UPLOAD_FOLDER`, `ADMIN_USERNAME`, `ADMIN_PASSWORD_HASH`, `MAX_CONTENT_LENGTH` (5 MB), `ALLOWED_EXTENSIONS`, and `JOBS_PER_PAGE` from environment variables with safe defaults where specified in the design
  - [ ] 2.2 Implement `app/extensions.py` with the single `db = SQLAlchemy()` instance

- [ ] 3. Implement `app/models.py` — ORM data models
  - [ ] 3.1 Implement the `Job` model with all required columns: `id`, `title`, `company`, `location`, `employment_type`, `description`, `salary_range`, `is_active`, `created_at`, and the `applications` relationship with `cascade='all, delete-orphan'`
  - [ ] 3.2 Add the `application_count` property to `Job` that returns `self.applications.count()`
  - [ ] 3.3 Implement the `Application` model with all required columns: `id`, `job_id` (FK with `ondelete='CASCADE'`), `applicant_name`, `applicant_email`, `cover_letter`, `resume_filename`, `submitted_at`, and `status` (default `'pending'`)

- [ ] 4. Implement `app/__init__.py` — application factory
  - [ ] 4.1 Implement `create_app(config_class=Config)`: load config, raise `RuntimeError` if `SECRET_KEY` is missing, create `uploads/` and `instance/` dirs, call `db.init_app(app)`, register both blueprints, call `register_error_handlers(app)`, run `db.create_all()` inside an app context, and inject the `now` context processor
  - [ ] 4.2 Verify the app starts without error when `SECRET_KEY` is set, and raises `RuntimeError` when it is absent

- [ ] 5. Implement `app/utils.py` — file upload helpers
  - [ ] 5.1 Implement `allowed_file(filename: str) -> bool` using the `ALLOWED_EXTENSIONS` set
  - [ ] 5.2 Implement `save_resume(file) -> str`: validate extension via `allowed_file`, apply `secure_filename`, prepend `uuid.uuid4().hex`, save to `UPLOAD_FOLDER`, and return the stored filename
  - [ ] 5.3 Ensure `save_resume` raises `ValueError` for disallowed extensions without writing any file

- [ ] 6. Implement `app/admin/decorators.py`
  - [ ] 6.1 Implement `admin_required` decorator that checks `session.get('admin_logged_in')` and redirects to `url_for('admin.login')` when the session flag is absent or falsy

- [ ] 7. Implement public routes — `app/main/routes.py`
  - [ ] 7.1 Implement `GET /` (`index`): query only active jobs, apply `q` (case-insensitive ilike on title/company/description), `location`, and `employment_type` filters, paginate to 10 per page, compute `total_count`, collect distinct filter values, and render `index.html`
  - [ ] 7.2 Implement `GET /jobs/<int:job_id>` (`job_detail`): fetch job, `abort(404)` if not found or inactive, render `job_detail.html`
  - [ ] 7.3 Implement `GET /jobs/<int:job_id>/apply` (`apply` GET): fetch job (abort 404 if missing/inactive), render `apply.html` with job context
  - [ ] 7.4 Implement `POST /jobs/<int:job_id>/apply` (`apply` POST): validate name, email, and resume presence; call `allowed_file` and flash error if extension invalid; call `save_resume`; create `Application` record; commit; redirect to `/confirmation`; handle DB errors with rollback and flash
  - [ ] 7.5 Implement `GET /confirmation` (`confirmation`): render `confirmation.html` using job/applicant data passed as query params or session variables

- [ ] 8. Implement admin routes — `app/admin/routes.py`
  - [ ] 8.1 Implement `GET/POST /admin/login` (`login`): compare username against `ADMIN_USERNAME`; verify password with `check_password_hash` against `ADMIN_PASSWORD_HASH`; set `session['admin_logged_in'] = True` on success; flash "Invalid username or password." on failure
  - [ ] 8.2 Implement `GET /admin/logout` (`logout`): pop `admin_logged_in` from session, redirect to `admin.login`
  - [ ] 8.3 Implement `GET /admin/` (`dashboard`): fetch all jobs ordered by `created_at` desc, render `admin/dashboard.html`; decorate with `@admin_required`
  - [ ] 8.4 Implement `GET/POST /admin/jobs/new` (`create_job`): render `admin/job_form.html` on GET; on POST validate required fields (title, company, location, employment_type, description), flash inline errors on failure, save new `Job` with `is_active=True` on success; decorate with `@admin_required`
  - [ ] 8.5 Implement `GET/POST /admin/jobs/<int:job_id>/edit` (`edit_job`): pre-fill form on GET; on POST validate and update job fields; redirect to dashboard on success; decorate with `@admin_required`
  - [ ] 8.6 Implement `POST /admin/jobs/<int:job_id>/toggle` (`toggle_job`): invert `job.is_active`, commit, flash status message, redirect to dashboard; decorate with `@admin_required`
  - [ ] 8.7 Implement `POST /admin/jobs/<int:job_id>/delete` (`delete_job`): iterate applications and attempt `os.remove` on resume files (log `OSError` warnings, do not abort); delete job record; commit; flash success; decorate with `@admin_required`
  - [ ] 8.8 Implement `GET /admin/jobs/<int:job_id>/applications` (`applications`): fetch all applications for job, render `admin/applications.html`; decorate with `@admin_required`
  - [ ] 8.9 Implement `GET /admin/applications/<int:app_id>` (`application_detail`): fetch application, render `admin/application_detail.html`; decorate with `@admin_required`
  - [ ] 8.10 Implement `POST /admin/applications/<int:app_id>/status` (`update_status`): validate status is in `{"pending","reviewed","rejected"}`; update and commit; flash success; decorate with `@admin_required`
  - [ ] 8.11 Implement `GET /admin/resumes/<filename>` (`download_resume`): serve file with `send_from_directory(UPLOAD_FOLDER, filename, as_attachment=True)`; decorate with `@admin_required`

- [ ] 9. Implement `app/error_handlers.py`
  - [ ] 9.1 Implement `register_error_handlers(app)` registering handlers for 400, 403, 404, 500, each rendering the corresponding template in `templates/errors/` with `error_code` and `message` context
  - [ ] 9.2 Implement the 413 handler: flash "File size must not exceed 5 MB.", redirect to `request.referrer` or `/`
  - [ ] 9.3 Wire `register_error_handlers` into `create_app()`

- [ ] 10. Create all Jinja2 templates
  - [ ] 10.1 Create `templates/base.html`: `<!DOCTYPE html>` skeleton with `<header>`, navbar (portal brand + Jobs link + Admin link), flash message container, `<main>` with `{% block content %}`, `<footer>`, and `link` to `static/css/style.css`
  - [ ] 10.2 Create `templates/index.html`: extends `base.html`; search/filter form; job count display; `{% for job in jobs.items %}` loop rendering job cards in `.job-grid`; "No jobs found" message when result set is empty; pagination controls
  - [ ] 10.3 Create `templates/job_detail.html`: extends `base.html`; breadcrumb back to listings; full job fields; "Apply Now" button
  - [ ] 10.4 Create `templates/apply.html`: extends `base.html`; job title/company header; form fields for name, email, cover letter, resume upload; inline error display using `errors` dict; preserve `form_data` values on re-render
  - [ ] 10.5 Create `templates/confirmation.html`: extends `base.html`; display job title, company, applicant name, and email from query params or context
  - [ ] 10.6 Create `templates/errors/400.html`, `403.html`, `404.html`, `500.html`: each extends `base.html`; display `error_code`, `message`, and a link to the home page; 404 template includes a breadcrumb to the job listings page
  - [ ] 10.7 Create `templates/admin/login.html`: extends `base.html`; username and password fields; show flash errors only after a submission attempt
  - [ ] 10.8 Create `templates/admin/dashboard.html`: extends `base.html`; table of all jobs with title, company, employment_type, is_active, application_count, and Edit / Toggle / Delete action links
  - [ ] 10.9 Create `templates/admin/job_form.html`: extends `base.html`; single template used for both create and edit (pre-filled when `job` is not `None`); `action` URL set by `form_action` context variable; inline validation error display
  - [ ] 10.10 Create `templates/admin/applications.html`: extends `base.html`; table of all applications for a job with name, email, submitted_at, status, "View" link, and status-update dropdown POSTing to `/admin/applications/<id>/status`
  - [ ] 10.11 Create `templates/admin/application_detail.html`: extends `base.html`; display all application fields; resume download link pointing to `admin.download_resume`; status update form

- [ ] 11. Create `static/css/style.css`
  - [ ] 11.1 Define CSS custom properties (`:root` variables) for the full color palette, border-radius, and box-shadow as specified in the design
  - [ ] 11.2 Implement base reset and typography styles (box-sizing, font-family, color, spacing)
  - [ ] 11.3 Implement `.navbar` and `.nav-links` styles using Flexbox; include `.active` indicator
  - [ ] 11.4 Implement `.flash`, `.flash--success`, `.flash--error`, `.flash--warning` styles
  - [ ] 11.5 Implement `.job-grid` with `display: grid; grid-template-columns: repeat(auto-fill, minmax(300px, 1fr))` and a `@media (max-width: 600px)` breakpoint collapsing to single column
  - [ ] 11.6 Implement `.job-card` styles (surface background, border-radius, shadow, padding)
  - [ ] 11.7 Implement form styles (input, select, textarea, button, `.field-error`)
  - [ ] 11.8 Implement `.admin-table` styles (full width, bordered rows, header background)
  - [ ] 11.9 Implement error page styles and confirmation page styles
  - [ ] 11.10 Implement responsive layout so all pages render correctly from 320px to 1440px without horizontal scrolling

- [ ] 12. Create `seed_data.py`
  - [ ] 12.1 Implement `seed()` function that creates the app context, checks if jobs already exist (skips if so), and inserts at least 7 sample `Job` records covering diverse employment types and locations
  - [ ] 12.2 Add `if __name__ == '__main__': seed()` guard

- [ ] 13. Create the test suite
  - [ ] 13.1 Create `tests/conftest.py`: define `app` fixture (factory with in-memory SQLite test config and `TESTING=True`), `client` fixture (test client), and a `db_session` fixture that rolls back after each test
  - [ ] 13.2 Create `tests/test_models.py`: unit tests for `Job` field defaults, `Application` field defaults, cascade delete behaviour (deleting a Job removes its Applications), and the `application_count` property
  - [ ] 13.3 Create `tests/test_utils.py`: unit tests for `allowed_file` (valid and invalid extensions) and `save_resume` (UUID prefix present, no path components in stored name, `ValueError` for bad extension)
  - [ ] 13.4 Create `tests/test_main.py`: example-based tests for each public route (index renders active jobs, inactive jobs excluded, search/filter, 404 on missing/inactive job detail, apply form GET/POST success path, apply POST with bad extension, apply POST with missing fields, confirmation page)
  - [ ] 13.5 Create `tests/test_admin.py`: example-based tests for login (valid/invalid credentials), `@admin_required` redirect, dashboard rendering, create/edit/toggle/delete job, applications list, application detail, status update, and resume download
  - [ ] 13.6 Create `tests/test_properties.py`: implement all 15 Hypothesis property-based tests (P1–P15) as listed in the design, each tagged with `# Validates: Requirements X.Y` and using `@settings(max_examples=100)`
  - [ ] 13.7 Write property test P1: `test_only_active_jobs_shown` — for any mix of active/inactive jobs, the index page body contains only active job titles
  - [ ] 13.8 Write property test P2: `test_job_card_contains_fields` — for any active job, the index page HTML includes title, company, location, employment_type, and salary_range
  - [ ] 13.9 Write property test P3: `test_search_filter_results` — for any combination of `q`, `location`, `employment_type` filters every returned job satisfies all criteria
  - [ ] 13.10 Write property test P4: `test_pagination_limit` — for N > 10 active jobs, page 1 returns exactly 10 cards
  - [ ] 13.11 Write property test P5: `test_displayed_count_matches` — displayed total count equals number of active jobs satisfying current criteria
  - [ ] 13.12 Write property test P6: `test_job_detail_fields` — detail page for any active job includes all required fields
  - [ ] 13.13 Write property test P7: `test_apply_form_pre_population` — GET `/jobs/<id>/apply` includes the job's title and company
  - [ ] 13.14 Write property test P8: `test_required_field_validation` — any submission missing a required field returns HTTP 400 and does not persist a record
  - [ ] 13.15 Write property test P9: `test_save_resume_secure_filename` — `save_resume` output has no directory separators, starts with 32-char hex UUID, and has an allowed extension
  - [ ] 13.16 Write property test P10: `test_disallowed_extension_rejected` — disallowed-extension upload creates no DB record and writes no file
  - [ ] 13.17 Write property test P11: `test_invalid_login_no_session` — any wrong credential pair does not set `session['admin_logged_in']` and includes the error message
  - [ ] 13.18 Write property test P12: `test_unauthenticated_admin_redirect` — any admin URL without session returns 302 to `/admin/login` with no application data
  - [ ] 13.19 Write property test P13: `test_job_deletion_cascade` — after delete, no Job or Application row with that ID remains
  - [ ] 13.20 Write property test P14: `test_dashboard_job_counts` — dashboard table row for each job shows count matching actual Application rows
  - [ ] 13.21 Write property test P15: `test_status_update_persists` — after POST to status endpoint with a valid status, fresh DB query returns that status

- [ ] 14. Final integration and cleanup
  - [ ] 14.1 Remove or archive the old `app.py`, `templates/index.html`, `templates/apply.html`, and `static/style.css` files (replaced by the new structure)
  - [ ] 14.2 Move any existing uploads from `uploads/` that are not resume files to a backup location, then verify `uploads/` is empty and gitignored
  - [ ] 14.3 Run `python run.py` (with `SECRET_KEY` set) and confirm the server starts, the DB is created, and the home page loads with zero errors
  - [ ] 14.4 Run `python seed_data.py` and confirm 7 sample jobs appear on the home page
  - [ ] 14.5 Run `pytest --tb=short` and confirm all unit and property-based tests pass
  - [ ] 14.6 Manually test the complete applicant flow end-to-end: browse jobs → view detail → submit application with a PDF resume → see confirmation page
  - [ ] 14.7 Manually test the complete admin flow end-to-end: log in → create a job → edit the job → toggle its status → view applications → update application status → download resume → delete the job
  - [ ] 14.8 Verify that all error pages (400, 403, 404, 500) render correctly with the custom branded layout

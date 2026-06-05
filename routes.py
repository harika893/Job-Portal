"""Admin routes for the Job Portal."""
import os
from flask import render_template, request, redirect, url_for, flash, session
from werkzeug.security import check_password_hash
from sqlalchemy.exc import SQLAlchemyError

from app.admin import admin_bp
from app.admin.decorators import admin_required
from app.extensions import db
from app.models import Job, Application


@admin_bp.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        from flask import current_app
        username = request.form.get('username', '').strip()
        password = request.form.get('password', '')
        valid_username = current_app.config.get('ADMIN_USERNAME', 'admin')
        password_hash = current_app.config.get('ADMIN_PASSWORD_HASH')

        if (username == valid_username and password_hash and
                check_password_hash(password_hash, password)):
            session['admin_logged_in'] = True
            return redirect(url_for('admin.dashboard'))
        else:
            flash("Invalid username or password.", "error")
    return render_template('admin/login.html')


@admin_bp.route('/logout')
def logout():
    session.pop('admin_logged_in', None)
    return redirect(url_for('admin.login'))


@admin_bp.route('/')
@admin_required
def dashboard():
    jobs = Job.query.order_by(Job.created_at.desc()).all()
    return render_template('admin/dashboard.html', jobs=jobs)


@admin_bp.route('/jobs/new', methods=['GET', 'POST'])
@admin_required
def create_job():
    errors = {}
    form_data = {}
    if request.method == 'POST':
        form_data = {
            'title': request.form.get('title', '').strip(),
            'company': request.form.get('company', '').strip(),
            'location': request.form.get('location', '').strip(),
            'employment_type': request.form.get('employment_type', '').strip(),
            'description': request.form.get('description', '').strip(),
            'salary_range': request.form.get('salary_range', '').strip(),
        }
        for field in ['title', 'company', 'location', 'employment_type', 'description']:
            if not form_data[field]:
                errors[field] = f'{field.replace("_", " ").title()} is required.'

        if not errors:
            try:
                job = Job(
                    title=form_data['title'],
                    company=form_data['company'],
                    location=form_data['location'],
                    employment_type=form_data['employment_type'],
                    description=form_data['description'],
                    salary_range=form_data['salary_range'] or None,
                    is_active=True
                )
                db.session.add(job)
                db.session.commit()
                flash("Job created successfully.", "success")
                return redirect(url_for('admin.dashboard'))
            except SQLAlchemyError:
                db.session.rollback()
                flash("An error occurred. Please try again.", "error")

    return render_template('admin/job_form.html', job=None, errors=errors,
                           form_data=form_data,
                           form_action=url_for('admin.create_job'),
                           form_title="Create Job")


@admin_bp.route('/jobs/<int:job_id>/edit', methods=['GET', 'POST'])
@admin_required
def edit_job(job_id):
    job = Job.query.get_or_404(job_id)
    errors = {}
    form_data = {}
    if request.method == 'POST':
        form_data = {
            'title': request.form.get('title', '').strip(),
            'company': request.form.get('company', '').strip(),
            'location': request.form.get('location', '').strip(),
            'employment_type': request.form.get('employment_type', '').strip(),
            'description': request.form.get('description', '').strip(),
            'salary_range': request.form.get('salary_range', '').strip(),
        }
        for field in ['title', 'company', 'location', 'employment_type', 'description']:
            if not form_data[field]:
                errors[field] = f'{field.replace("_", " ").title()} is required.'

        if not errors:
            try:
                job.title = form_data['title']
                job.company = form_data['company']
                job.location = form_data['location']
                job.employment_type = form_data['employment_type']
                job.description = form_data['description']
                job.salary_range = form_data['salary_range'] or None
                db.session.commit()
                flash("Job updated successfully.", "success")
                return redirect(url_for('admin.dashboard'))
            except SQLAlchemyError:
                db.session.rollback()
                flash("An error occurred. Please try again.", "error")

    return render_template('admin/job_form.html', job=job, errors=errors,
                           form_data=form_data,
                           form_action=url_for('admin.edit_job', job_id=job.id),
                           form_title="Edit Job")


@admin_bp.route('/jobs/<int:job_id>/toggle', methods=['POST'])
@admin_required
def toggle_job(job_id):
    job = Job.query.get_or_404(job_id)
    job.is_active = not job.is_active
    db.session.commit()
    status = "activated" if job.is_active else "deactivated"
    flash(f'Job "{job.title}" has been {status}.', "success")
    return redirect(url_for('admin.dashboard'))


@admin_bp.route('/jobs/<int:job_id>/delete', methods=['POST'])
@admin_required
def delete_job(job_id):
    from flask import current_app
    job = Job.query.get_or_404(job_id)
    for application in job.applications:
        try:
            os.remove(os.path.join(current_app.config['UPLOAD_FOLDER'], application.resume_filename))
        except OSError as e:
            current_app.logger.warning(f"Could not delete resume file {application.resume_filename}: {e}")
    try:
        db.session.delete(job)
        db.session.commit()
        flash("Job deleted successfully.", "success")
    except SQLAlchemyError:
        db.session.rollback()
        flash("An error occurred while deleting the job.", "error")
    return redirect(url_for('admin.dashboard'))


@admin_bp.route('/jobs/<int:job_id>/applications')
@admin_required
def applications(job_id):
    job = Job.query.get_or_404(job_id)
    apps = job.applications.order_by(Application.submitted_at.desc()).all()
    return render_template('admin/applications.html', job=job, applications=apps)


@admin_bp.route('/applications/<int:app_id>')
@admin_required
def application_detail(app_id):
    application = Application.query.get_or_404(app_id)
    return render_template('admin/application_detail.html', application=application)


@admin_bp.route('/applications/<int:app_id>/status', methods=['POST'])
@admin_required
def update_status(app_id):
    application = Application.query.get_or_404(app_id)
    new_status = request.form.get('status', '').strip()
    if new_status not in {'pending', 'reviewed', 'rejected'}:
        flash("Invalid status value.", "error")
        return redirect(url_for('admin.application_detail', app_id=app_id))
    try:
        application.status = new_status
        db.session.commit()
        flash("Application status updated.", "success")
    except SQLAlchemyError:
        db.session.rollback()
        flash("An error occurred. Please try again.", "error")
    return redirect(url_for('admin.application_detail', app_id=app_id))


@admin_bp.route('/resumes/<filename>')
@admin_required
def download_resume(filename):
    from flask import current_app, send_from_directory
    return send_from_directory(current_app.config['UPLOAD_FOLDER'], filename, as_attachment=True)

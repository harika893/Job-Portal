"""Shared utility helpers for the Job Portal application."""
import os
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
    """Generate a UUID-prefixed secure filename, save the file, and return the stored filename."""
    if not allowed_file(file.filename):
        raise ValueError("File type not allowed.")
    safe_name = secure_filename(file.filename)
    unique_name = f"{uuid.uuid4().hex}_{safe_name}"
    save_path = os.path.join(current_app.config['UPLOAD_FOLDER'], unique_name)
    file.save(save_path)
    return unique_name

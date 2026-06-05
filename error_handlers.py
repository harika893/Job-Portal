"""Error handlers for the Job Portal application."""
import logging
from flask import render_template, flash, redirect, request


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
        flash("File size must not exceed 5 MB.", "error")
        referrer = request.referrer or '/'
        return redirect(referrer)

    @app.errorhandler(500)
    def server_error(e):
        logging.exception("Unhandled exception")
        return render_template('errors/500.html', error_code=500,
                               message="An internal error occurred."), 500

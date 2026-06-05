# Requirements Document

## Introduction

This document defines the requirements for upgrading the existing Flask job portal from a basic prototype into a professional, production-ready web application. The upgraded portal will support a SQLite/SQLAlchemy-backed database for jobs and applications, an admin panel for managing listings and reviewing applicants, a modern responsive UI, proper authentication, secure file handling, and a polished applicant experience — all within the existing Python/Flask tech stack.

---

## Glossary

- **Portal**: The Flask web application serving as the job board.
- **Applicant**: An anonymous visitor who browses job listings and submits applications.
- **Admin**: An authenticated user with elevated privileges who can create, edit, and delete job listings, and review submitted applications.
- **Job**: A job listing record stored in the database, containing a title, company name, description, location, employment type, salary range, and active/inactive status.
- **Application**: A record stored in the database representing an Applicant's submission for a specific Job, containing the applicant's name, email, optional cover letter, resume file path, submission timestamp, and review status.
- **Admin_Panel**: The set of admin-only pages for managing Jobs and Applications.
- **Database**: The SQLite database accessed via SQLAlchemy ORM.
- **Resume**: A file uploaded by an Applicant in PDF, DOC, or DOCX format as part of an Application.
- **Secure_Filename**: A sanitized filename produced by `werkzeug.utils.secure_filename` that prevents path traversal attacks.
- **Session**: A server-side Flask session used to track Admin login state.
- **Flash_Message**: A one-time UI notification displayed to the user after a form action.
- **Pagination**: Division of a list into discrete pages to limit the number of records shown at once.
- **Search**: A keyword-based filter applied to Job listings by title, company, or description.
- **Filter**: A criteria-based restriction applied to Job listings by location or employment type.

---

## Requirements

### Requirement 1: Database and Data Model

**User Story:** As a developer, I want all job listings and applications stored in a relational database, so that the Portal does not rely on hardcoded HTML data and the data persists across server restarts.

#### Acceptance Criteria

1. THE Database SHALL store Job records with the following fields: id (primary key), title, company, location, employment_type, description, salary_range, is_active (boolean), and created_at (timestamp).
2. THE Database SHALL store Application records with the following fields: id (primary key), job_id (foreign key referencing Job), applicant_name, applicant_email, cover_letter, resume_filename, submitted_at (timestamp), and status (one of: "pending", "reviewed", "rejected").
3. WHEN the Portal starts and the Database does not yet exist, THE Portal SHALL create all required tables automatically using SQLAlchemy's `create_all`.
4. THE Database SHALL enforce a foreign key relationship between Application.job_id and Job.id, cascading deletes so that Applications are removed when their associated Job is deleted.
5. THE Portal SHALL use SQLAlchemy ORM models to access and modify all database records, with no raw SQL string construction.

---

### Requirement 2: Job Listings Page

**User Story:** As an Applicant, I want to browse a paginated, searchable list of active job listings, so that I can find relevant opportunities quickly.

#### Acceptance Criteria

1. WHEN an Applicant visits the home page, THE Portal SHALL display only Jobs where is_active is true.
2. THE Portal SHALL display each Job listing card showing: title, company, location, employment_type, salary_range, and a "View Details" link.
3. THE Portal SHALL display a maximum of 10 Job cards per page, with navigation controls to move between pages.
4. WHEN an Applicant submits a search query, THE Portal SHALL return only Jobs where the title, company, or description contains the query string (case-insensitive).
5. WHEN an Applicant selects a location or employment_type filter, THE Portal SHALL return only Jobs matching the selected filter values.
6. WHEN no Jobs match the search or filter criteria, THE Portal SHALL display a message stating "No jobs found matching your criteria." in place of Job cards; this message SHALL always be shown when the result set is empty.
7. WHEN the Job listings page is rendered, THE Portal SHALL display the total count of matching active Jobs above the listing cards.

---

### Requirement 3: Job Detail Page

**User Story:** As an Applicant, I want to view the full details of a job listing, so that I can decide whether to apply before submitting an application.

#### Acceptance Criteria

1. WHEN an Applicant clicks "View Details" for a Job, THE Portal SHALL render a Job detail page displaying: title, company, location, employment_type, salary_range, full description, and a prominent "Apply Now" button.
2. WHEN an Applicant requests a Job detail page for a job_id that does not exist in the Database, THE Portal SHALL return a 404 response and render a user-friendly error page.
3. WHEN an Applicant requests a Job detail page for a Job where is_active is false, THE Portal SHALL return a 404 response and render a user-friendly error page.
4. THE Portal SHALL include a breadcrumb navigation on the Job detail page and on 404 error pages linking back to the Job listings page, maintaining consistent navigation even when a job cannot be found.

---

### Requirement 4: Job Application Submission

**User Story:** As an Applicant, I want to submit my name, email, cover letter, and resume for a specific job, so that the company can review my application.

#### Acceptance Criteria

1. WHEN an Applicant navigates to the application form for a Job, THE Portal SHALL pre-populate the page with the Job's title and company so the Applicant can confirm they are applying for the correct role.
2. THE Portal SHALL require the following fields on the application form: full name, email address, and Resume file upload.
3. THE Portal SHALL accept an optional cover letter text field on the application form.
4. WHEN an Applicant submits the application form with all required fields valid, THE Portal SHALL save an Application record to the Database and save the Resume to the uploads directory.
5. WHEN saving the Resume file, THE Portal SHALL generate a Secure_Filename and prepend a UUID to ensure uniqueness, preventing both path traversal and filename collisions.
6. WHEN an Applicant submits the application form with a Resume file whose extension is not in {pdf, doc, docx}, THE Portal SHALL reject the file upload and display a Flash_Message stating "Only PDF, DOC, and DOCX files are accepted." Application data (name, email, cover letter) SHALL still be preserved in the form.
7. WHEN an Applicant submits the application form and the Resume file exceeds 5 MB, THE Portal SHALL reject the submission and display a Flash_Message stating "File size must not exceed 5 MB."
8. WHEN an application is successfully saved, THE Portal SHALL redirect the Applicant to a confirmation page displaying the Job title, company, and the Applicant's submitted name and email.
9. IF a database error occurs during application submission, THEN THE Portal SHALL always follow the error path: display a Flash_Message stating "An error occurred. Please try again." and return the Applicant to the application form with their previously entered data preserved, regardless of whether any data was partially saved.

---

### Requirement 5: Admin Authentication

**User Story:** As an Admin, I want to log in with a username and password, so that only authorized users can access the Admin_Panel.

#### Acceptance Criteria

1. THE Portal SHALL expose a `/admin/login` route that renders a login form accepting a username and password.
2. WHEN an Admin submits valid credentials, THE Portal SHALL set a Session variable marking the user as authenticated and redirect to the Admin_Panel dashboard.
3. WHEN an Admin submits a login form with invalid credentials, THE Portal SHALL display a Flash_Message stating "Invalid username or password." and remain on the login page. The error message SHALL NOT appear until a form submission attempt is made.
4. WHILE an Admin is not authenticated, THE Portal SHALL redirect any request to an `/admin/*` route to the login page.
5. THE Portal SHALL expose a `/admin/logout` route that clears the admin Session and redirects to the login page.
6. THE Portal SHALL store the admin password as a hashed value using Werkzeug's `generate_password_hash`, and validate it using `check_password_hash`. Plaintext passwords SHALL NOT be stored.
7. THE Portal SHALL set the Flask `SECRET_KEY` from an environment variable; IF the environment variable is not set, THEN THE Portal SHALL raise a startup error and refuse to start.

---

### Requirement 6: Admin — Job Management

**User Story:** As an Admin, I want to create, edit, activate/deactivate, and delete job listings, so that the Portal always displays current and accurate openings.

#### Acceptance Criteria

1. WHEN an authenticated Admin visits the Admin_Panel dashboard, THE Portal SHALL display a table of all Jobs (active and inactive) showing: title, company, employment_type, is_active status, application count, and action links for Edit, Toggle Status, and Delete.
2. WHEN an authenticated Admin submits the "Create Job" form with all required fields (title, company, location, employment_type, description), THE Portal SHALL save the new Job to the Database with is_active set to true and redirect to the job management table with a success Flash_Message.
3. WHEN an authenticated Admin submits the "Edit Job" form, THE Portal SHALL update the corresponding Job record in the Database and redirect to the job management table with a success Flash_Message.
4. WHEN an authenticated Admin clicks "Toggle Status" for a Job, THE Portal SHALL invert the Job's is_active value in the Database and redirect to the job management table with a Flash_Message indicating the new status.
5. WHEN an authenticated Admin clicks "Delete" for a Job, THE Portal SHALL permanently remove the Job and all associated Applications from the Database and attempt to delete the associated Resume files from disk; IF Resume file deletion fails, THE Portal SHALL proceed with the database deletion and log a warning, rather than rolling back the operation.
6. WHEN an authenticated Admin submits the "Create Job" or "Edit Job" form with any required field missing, THE Portal SHALL display inline validation errors, prevent the Job from being saved, and return the Admin to the form with previously entered data preserved.

---

### Requirement 7: Admin — Application Review

**User Story:** As an Admin, I want to view and manage all applications for each job, so that I can track the hiring pipeline.

#### Acceptance Criteria

1. WHEN an authenticated Admin visits the applications list for a Job, THE Portal SHALL display a table of all Applications for that Job showing: applicant_name, applicant_email, submitted_at, status, a "View" link, and a status-update dropdown.
2. WHEN an authenticated Admin views a single Application, THE Portal SHALL display: applicant_name, applicant_email, cover_letter (if provided), submitted_at, status, the Job title, and a download link for the Resume.
3. WHEN an authenticated Admin downloads a Resume, THE Portal SHALL serve the file with `send_from_directory` using the stored Secure_Filename, preventing directory traversal.
4. WHEN an authenticated Admin updates the status of an Application to one of {"pending", "reviewed", "rejected"}, THE Portal SHALL save the updated status to the Database and display a success Flash_Message.
5. THE Portal SHALL display the total application count per Job on the job management table, updating in real time as Applications are added or deleted.

---

### Requirement 8: Modern Responsive UI

**User Story:** As an Applicant or Admin, I want a clean, modern interface that works on both desktop and mobile screens, so that the Portal feels professional and is easy to use.

#### Acceptance Criteria

1. THE Portal SHALL use a consistent base layout template (Jinja2 `base.html`) shared by all pages, containing the navigation bar, Flash_Message display area, and footer.
2. THE Portal SHALL render all pages correctly on viewport widths from 320px to 1440px without horizontal scrolling.
3. THE Portal SHALL display Flash_Messages as visually distinct banners (color-coded: green for success, red for error, yellow for warning) that appear at the top of the page content area.
4. THE Portal SHALL include a navigation bar on all public pages containing: the Portal name/logo, a link to the Job listings page, and a link to the Admin login page.
5. THE Portal SHALL apply a consistent color scheme, typography, and spacing across all pages using a single CSS file.
6. THE Job listings page SHALL display Job cards in a responsive grid layout that collapses to a single column on screens narrower than 600px.
7. THE Portal SHALL use semantic HTML5 elements (header, nav, main, section, article, footer) across all templates to support accessibility and screen readers.
8. WHEN a page is loading data, THE Portal SHALL display a visible loading indicator to inform the Applicant that content is being fetched.

---

### Requirement 9: Error Handling and User Feedback

**User Story:** As an Applicant or Admin, I want clear, helpful feedback for every action I take, so that I always know whether something succeeded or failed and what to do next.

#### Acceptance Criteria

1. THE Portal SHALL register custom error handlers for all HTTP error responses, including at minimum 400, 403, 404, and 500, that render branded error pages with a human-readable message, the error code, and a link back to the home page.
2. WHEN a form submission fails validation, THE Portal SHALL re-render the form with the invalid fields highlighted and a descriptive error message adjacent to each invalid field.
3. WHEN an application is successfully submitted, THE Portal SHALL redirect to a confirmation page — not return a raw string — confirming the submission details.
4. WHEN an Admin action (create, edit, delete, status-update) succeeds, THE Portal SHALL display a green success Flash_Message.
5. WHEN an Admin action fails due to a server or database error, THE Portal SHALL display a red error Flash_Message and log the exception using Python's `logging` module.
6. THE Portal SHALL set appropriate HTTP status codes on all responses: 200 for success, 400 for bad requests, 404 for not found, 403 for forbidden, and 500 for server errors.

---

### Requirement 10: Security

**User Story:** As a developer, I want the Portal to follow secure coding practices, so that it is not vulnerable to common web exploits.

#### Acceptance Criteria

1. WHEN saving a Resume file, THE Portal SHALL apply `werkzeug.utils.secure_filename` before constructing the file path, ensuring the filename contains no path traversal sequences.
2. THE Portal SHALL set Flask's `MAX_CONTENT_LENGTH` configuration to 5 MB to reject oversized uploads at the framework level before application code runs.
3. THE Portal SHALL use SQLAlchemy ORM parameterized queries for all Database reads and writes, with no string-concatenated SQL.
4. THE Portal SHALL set the `SECRET_KEY` to a cryptographically random value of at least 32 bytes, loaded from an environment variable.
5. WHEN an unauthenticated request is made to any `/admin/*` route, THE Portal SHALL return a 302 redirect to the login page with an empty response body, returning no application data in the response.
6. THE Portal SHALL not expose internal stack traces or exception details in HTTP responses rendered to end users.

---

### Requirement 11: Local Runability and Project Setup

**User Story:** As a developer, I want clear setup instructions and a working local development configuration, so that I can run the Portal on my machine without external dependencies.

#### Acceptance Criteria

1. THE Portal SHALL include a `requirements.txt` file listing all Python dependencies with pinned versions.
2. THE Portal SHALL include a `README.md` file with step-by-step instructions to: create a virtual environment, install dependencies, set required environment variables, initialize the database, create an admin user, and start the development server.
3. THE Portal SHALL include a `seed_data.py` script (or equivalent CLI command) that populates the Database with at least 5 sample Job records so the Portal is immediately usable after setup.
4. WHEN the Portal starts for the first time and the Database file does not exist, THE Portal SHALL create the Database file and all tables automatically without requiring manual migration steps.
5. THE Portal SHALL read configuration values (SECRET_KEY, upload folder path, database URI) from environment variables, falling back to safe development defaults where noted, so that deployment configuration does not require modifying source code.

# ROVEXA — See It. Report It. Fix It.

A Flask civic-tech mini-project for reporting and monitoring road issues.

## Included
- Separate citizen and administrator sign-in flows with role checks
- Citizen registration, dashboard and complaint submission
- Image upload (JPG/JPEG/PNG/WEBP, max 5 MB)
- Optional GPS coordinates and manual location text
- Location/category-based potential duplicate suggestions
- Community support with one support per user per complaint
- Complaint status timeline and administrator updates
- Repair photo upload and citizen verification/reopening
- Public issue explorer and Leaflet map
- Database-driven admin statistics and Chart.js analytics

## Technology
Python, Flask, SQLite, HTML, CSS, Bootstrap 5, Bootstrap Icons, JavaScript,
Leaflet/OpenStreetMap and Chart.js.

**Database note:** This ready-to-run student build uses SQLite so it works locally
without installing a separate database server. The database file `rovexa.db` is
created automatically. The project brief originally mentioned MySQL; this
package does not claim to use MySQL.

## Run on Windows
1. Extract the ZIP.
2. Open the extracted `ROVEXA_Professional` folder in VS Code.
3. Open Terminal > New Terminal. Ensure the terminal is in this folder
   (run `dir`; you should see `app.py` and `requirements.txt`).
4. Create a virtual environment:
   `py -m venv .venv`
5. Activate it:
   ` .venv\Scripts\activate `
6. Install:
   `py -m pip install -r requirements.txt`
7. Run:
   `py app.py`
8. Open `http://127.0.0.1:5000`

## Development administrator
- Login page: Landing page > Administrator
- Email: `admin@rovexa.local`
- Password: `Admin@123`

The demo administrator is created automatically only if no admin exists in the
database. Change the password before any real deployment. To configure the
initial admin before first run, set `ROVEXA_ADMIN_EMAIL` and
`ROVEXA_ADMIN_PASSWORD` environment variables.

## Citizen demo
Register a new account from the Citizen portal. Use a valid email format and
a password of at least 8 characters.

## Important
This is an academic prototype. It stores and tracks reports inside ROVEXA; it
does not forward complaints to BBMP or another government authority. GPS is
optional and depends on browser permission. Map markers show only reports with
coordinates. Duplicate matching is a configurable proximity/category heuristic,
not AI image recognition. Before public deployment, add CSRF protection,
rate limiting, secure production secret management, image scanning, backups,
and HTTPS.

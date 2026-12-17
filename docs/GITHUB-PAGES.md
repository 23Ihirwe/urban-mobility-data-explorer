# GitHub Pages

In the repository settings, open **Pages**, choose **Deploy from a branch**, select the branch containing this commit, and set the folder to `/docs`. The page uses `dashboard-snapshot.json`, generated from the local SQLite database, so the summary charts and recent trip table render on static hosting. The browser filters query the Flask API and therefore are disabled in this Pages snapshot.

GitHub Pages does not run Python, Flask, or SQLite. To enable date, hour, passenger, and vendor filtering online, deploy the Flask app and SQLite database to a Python-capable host, enable CORS for the Pages origin, and configure the frontend API URL. Locally, run `python backend/app.py` and use the Flask-served frontend.

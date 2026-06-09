# Face Recognition Authentication Example

This project demonstrates a simple web-based face authentication system using Python, Flask, and OpenCV.

## Setup

1. Create a Python virtual environment:

   ```powershell
   python -m venv venv
   .\venv\Scripts\Activate.ps1
   ```

2. Install dependencies:

   ```powershell
   pip install -r requirements.txt
   ```

3. Run the Flask app:

   ```powershell
   python app.py
   ```

4. Open your browser at `http://127.0.0.1:5000`

## How it works

- `GET /register` opens the registration page.
- `GET /login` opens the login page.
- Webcam captures a user photo in the browser.
- The server detects the face and saves the cropped face image during registration.
- During login, the server compares the captured face against stored faces using OpenCV LBPH.

## Notes

- Stored face images are saved under `data/faces/`.
- The user database is saved in `data/users.json` unless MySQL is enabled.
- This example is intended for local testing and learning.

## Optional MySQL storage

Set environment variables before running the app:

```powershell
$env:USE_MYSQL = "1"
$env:MYSQL_HOST = "localhost"
$env:MYSQL_USER = "root"
$env:MYSQL_PASSWORD = "your_password"
$env:MYSQL_DB = "face_auth"
python app.py
```

If MySQL is configured, the app will create `users` and `faces` tables automatically.

## Multi-frame verification and liveness

- The registration and login flows now capture multiple frames from the webcam.
- Login requires at least two consistent frame matches.
- A basic liveness check ensures the face moves slightly during capture.

## PHP backend integration sample

A sample PHP backend is available in the `php/` folder to demonstrate how a separate PHP service can receive webcam images.

To run the PHP sample:

1. Serve the `php/` directory with your PHP-enabled server.
2. Open `php/index.php` in your browser.
3. Click the capture button and submit the photo to `php/process.php`.

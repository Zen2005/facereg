import base64
import json
import os
import time
from pathlib import Path

from flask import Flask, render_template, request, jsonify
import cv2
import numpy as np

try:
    import mysql.connector
    MYSQL_AVAILABLE = True
except ImportError:
    MYSQL_AVAILABLE = False

app = Flask(__name__)
DATA_DIR = Path("data")
USER_DIR = DATA_DIR / "faces"
DB_FILE = DATA_DIR / "users.json"
DATA_DIR.mkdir(exist_ok=True)
USER_DIR.mkdir(parents=True, exist_ok=True)

CASCADE_PATH = cv2.data.haarcascades + "haarcascade_frontalface_default.xml"
FACE_CASCADE = cv2.CascadeClassifier(CASCADE_PATH)

MYSQL_CONFIG = {
    "host": os.getenv("MYSQL_HOST", "localhost"),
    "user": os.getenv("MYSQL_USER", "root"),
    "password": os.getenv("MYSQL_PASSWORD", ""),
    "database": os.getenv("MYSQL_DB", "face_auth"),
}
USE_MYSQL = os.getenv("USE_MYSQL", "0") == "1" and MYSQL_AVAILABLE


def get_mysql_connection(use_db=True):
    kwargs = MYSQL_CONFIG.copy()
    if not use_db:
        kwargs.pop("database", None)
    return mysql.connector.connect(**kwargs)


def ensure_mysql_schema():
    if not USE_MYSQL:
        return
    conn = get_mysql_connection(use_db=False)
    cursor = conn.cursor()
    cursor.execute(f"CREATE DATABASE IF NOT EXISTS `{MYSQL_CONFIG['database']}`")
    conn.database = MYSQL_CONFIG["database"]
    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS users (
            id INT AUTO_INCREMENT PRIMARY KEY,
            name VARCHAR(255) NOT NULL,
            label INT NOT NULL,
            UNIQUE KEY(label)
        )
        """
    )
    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS faces (
            id INT AUTO_INCREMENT PRIMARY KEY,
            user_id INT NOT NULL,
            image_path VARCHAR(1024) NOT NULL,
            FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
        )
        """
    )
    conn.commit()
    cursor.close()
    conn.close()


def load_db():
    if USE_MYSQL:
        records = []
        conn = get_mysql_connection()
        cursor = conn.cursor(dictionary=True)
        cursor.execute(
            "SELECT u.name, u.label, f.image_path FROM users u JOIN faces f ON u.id = f.user_id"
        )
        for row in cursor:
            records.append({"name": row["name"], "label": row["label"], "image_path": row["image_path"]})
        cursor.close()
        conn.close()
        return records

    if not DB_FILE.exists():
        return []
    with DB_FILE.open("r", encoding="utf-8") as f:
        return json.load(f)


def save_db(records):
    with DB_FILE.open("w", encoding="utf-8") as f:
        json.dump(records, f, indent=2)


def save_face_record(name, label, image_path, user_id=None):
    if USE_MYSQL:
        conn = get_mysql_connection()
        cursor = conn.cursor()
        cursor.execute("INSERT INTO faces (user_id, image_path) VALUES (%s, %s)", (user_id, str(image_path)))
        conn.commit()
        cursor.close()
        conn.close()
        return

    records = load_db()
    records.append({"name": name, "label": label, "image_path": str(image_path)})
    save_db(records)


def ensure_user(name):
    if USE_MYSQL:
        conn = get_mysql_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT id, label FROM users WHERE LOWER(name) = LOWER(%s)", (name,))
        result = cursor.fetchone()
        if result:
            user_id, label = result
            cursor.close()
            conn.close()
            return user_id, label

        cursor.execute("SELECT COALESCE(MAX(label), -1) + 1 FROM users")
        label = cursor.fetchone()[0]
        cursor.execute("INSERT INTO users (name, label) VALUES (%s, %s)", (name, label))
        conn.commit()
        user_id = cursor.lastrowid
        cursor.close()
        conn.close()
        return user_id, label

    records = load_db()
    for record in records:
        if record["name"].lower() == name.lower():
            return None, record["label"]
    labels = [record["label"] for record in records]
    return None, max(labels, default=-1) + 1


def decode_image(base64_data):
    if "," in base64_data:
        _, base64_data = base64_data.split(",", 1)
    raw_data = base64.b64decode(base64_data)
    array = np.frombuffer(raw_data, dtype=np.uint8)
    image = cv2.imdecode(array, cv2.IMREAD_COLOR)
    return image


def detect_face(image):
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    faces = FACE_CASCADE.detectMultiScale(gray, scaleFactor=1.1, minNeighbors=5, minSize=(80, 80))
    if len(faces) == 0:
        return None, None
    x, y, w, h = sorted(faces, key=lambda item: item[2] * item[3], reverse=True)[0]
    face = gray[y : y + h, x : x + w]
    face = cv2.resize(face, (200, 200))
    center = (x + w // 2, y + h // 2)
    return face, center


def prepare_training_data(records):
    face_images = []
    labels = []
    for record in records:
        path = Path(record["image_path"])
        if not path.exists():
            continue
        image = cv2.imread(str(path), cv2.IMREAD_GRAYSCALE)
        if image is None:
            continue
        face_images.append(image)
        labels.append(record["label"])
    return face_images, labels


def get_request_frames():
    frames = request.form.getlist("frames[]")
    if not frames:
        image = request.form.get("image")
        if image:
            frames = [image]
    return frames


def average_center_distance(centers):
    if len(centers) < 2:
        return 0.0
    total = 0.0
    pairs = 0
    for i in range(len(centers)):
        for j in range(i + 1, len(centers)):
            dx = centers[i][0] - centers[j][0]
            dy = centers[i][1] - centers[j][1]
            total += (dx * dx + dy * dy) ** 0.5
            pairs += 1
    return total / pairs if pairs else 0.0


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/register", methods=["GET"])
def register_form():
    return render_template("register.html")


@app.route("/login", methods=["GET"])
def login_form():
    return render_template("login.html")


@app.route("/register", methods=["POST"])
def register():
    name = request.form.get("name", "").strip()
    if not name:
        return jsonify(success=False, message="Name is required."), 400

    frames = get_request_frames()
    if not frames:
        return jsonify(success=False, message="No frames found. Try again."), 400

    face = None
    for frame in frames:
        image = decode_image(frame)
        if image is None:
            continue
        detected_face, _ = detect_face(image)
        if detected_face is not None:
            face = detected_face
            break

    if face is None:
        return jsonify(success=False, message="No face detected in the provided frames."), 400

    user_id, label = ensure_user(name)
    timestamp = int(time.time())
    safe_name = "".join(c for c in name if c.isalnum() or c in "_- ").strip().replace(" ", "_")
    image_path = USER_DIR / f"{safe_name}_{label}_{timestamp}.jpg"
    cv2.imwrite(str(image_path), face)
    save_face_record(name, label, image_path, user_id=user_id)

    return jsonify(success=True, message=f"User '{name}' registered successfully with label {label}.")


@app.route("/login", methods=["POST"])
def login():
    frames = get_request_frames()
    if not frames:
        return jsonify(success=False, message="No frames found. Try again."), 400

    face_list = []
    centers = []
    for frame in frames:
        image = decode_image(frame)
        if image is None:
            continue
        detected_face, center = detect_face(image)
        if detected_face is not None:
            face_list.append(detected_face)
            centers.append(center)

    if len(face_list) < 2:
        return jsonify(success=False, message="Please capture multiple frames with a visible face."), 400

    records = load_db()
    if len(records) == 0:
        return jsonify(success=False, message="No registered users found."), 400

    face_images, labels = prepare_training_data(records)
    if len(face_images) == 0:
        return jsonify(success=False, message="No stored face images available."), 400

    recognizer = cv2.face.LBPHFaceRecognizer_create()
    recognizer.train(face_images, np.array(labels))

    predictions = []
    for face in face_list:
        try:
            label, confidence = recognizer.predict(face)
            predictions.append((label, confidence))
        except cv2.error:
            continue

    if len(predictions) < 2:
        return jsonify(success=False, message="Unable to recognize face in multiple frames."), 401

    best_label = max(set(p[0] for p in predictions), key=lambda l: sum(1 for x in predictions if x[0] == l))
    best_scores = [confidence for label, confidence in predictions if label == best_label]
    confidence = sum(best_scores) / len(best_scores)
    movement = average_center_distance(centers)

    if len([label for label, _ in predictions if label == best_label]) < 2:
        return jsonify(success=False, message="Face did not match a consistent registered user."), 401

    if confidence > 70:
        return jsonify(success=False, message=f"Access denied. Confidence={confidence:.1f}."), 401

    if movement < 10:
        return jsonify(success=False, message="Liveness check failed. Please move your head slightly and try again."), 401

    matched_name = next(record["name"] for record in records if record["label"] == best_label)
    return jsonify(success=True, message=f"Authenticated as {matched_name}. Confidence={confidence:.1f}. Movement={movement:.1f}.")


if __name__ == "__main__":
    if USE_MYSQL:
        try:
            ensure_mysql_schema()
        except Exception as exc:
            print("MySQL initialization failed:", exc)
            print("Falling back to JSON storage.")
            USE_MYSQL = False
    app.run(host="0.0.0.0", port=5000, debug=True)

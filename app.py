from flask import Flask, render_template, request, redirect, session, jsonify
from datetime import datetime, timedelta
import sqlite3, random, string
import cloudinary.uploader, os

# ----------------- CONFIG -----------------
app = Flask(__name__)
app.secret_key = "gameshark-secret"

DB = "chat.db"

# ----------------- CLOUDINARY -----------------
cloudinary.config(
    cloud_name="YOUR_CLOUD_NAME",
    api_key="YOUR_API_KEY",
    api_secret="YOUR_API_SECRET"
)

# ----------------- DATABASE -----------------
def get_db():
    return sqlite3.connect(DB, check_same_thread=False)

def init_db():
    db = get_db()
    c = db.cursor()

    # ROOMS
    c.execute("""
    CREATE TABLE IF NOT EXISTS rooms (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        room_name TEXT,
        password TEXT,
        created_at DATETIME,
        last_message_at DATETIME
    )
    """)

    # MESSAGES
    c.execute("""
    CREATE TABLE IF NOT EXISTS messages (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        room_id INTEGER,
        sender TEXT,
        message TEXT,
        file_id TEXT,
        created_at DATETIME
    )
    """)
    db.commit()

# ----------------- CLEANUP -----------------
def cleanup():
    db = get_db()
    c = db.cursor()

    msg_cutoff = datetime.now() - timedelta(days=3)
    room_cutoff = datetime.now() - timedelta(days=30)

    # DELETE OLD MESSAGES + CLOUDINARY FILES
    c.execute("SELECT id, file_id FROM messages WHERE created_at < ?", (msg_cutoff,))
    old_msgs = c.fetchall()
    for msg_id, file_id in old_msgs:
        if file_id:
            try:
                cloudinary.uploader.destroy(file_id)
            except:
                pass
        c.execute("DELETE FROM messages WHERE id=?", (msg_id,))

    # DELETE INACTIVE ROOMS
    c.execute("DELETE FROM rooms WHERE last_message_at < ?", (room_cutoff,))
    db.commit()

# Cleanup init + every request
init_db()
cleanup()
@app.before_request
def auto_cleanup():
    cleanup()

# ----------------- UTIL -----------------
def gen_password(n=6):
    return ''.join(random.choices(string.ascii_letters + string.digits, k=n))

# ----------------- ROUTES -----------------
@app.route("/", methods=["GET", "POST"])
def index():
    if request.method == "POST":
        session["name"] = request.form.get("name", "Anonymous")
        return redirect("/home")
    return render_template("index.html")

@app.route("/home")
def home():
    return render_template("home.html")

@app.route("/create_room", methods=["POST"])
def create_room():
    room = request.form["room"]
    password = gen_password()
    now = datetime.now()

    db = get_db()
    c = db.cursor()
    c.execute(
        "INSERT INTO rooms (room_name, password, created_at, last_message_at) VALUES (?,?,?,?)",
        (room, password, now, now)
    )
    db.commit()

    return jsonify({"room": room, "password": password})

@app.route("/join_room", methods=["POST"])
def join_room():
    room = request.form["room"]
    password = request.form["password"]

    db = get_db()
    c = db.cursor()
    c.execute("SELECT id FROM rooms WHERE room_name=? AND password=?", (room, password))
    r = c.fetchone()

    if r:
        return redirect(f"/room/{r[0]}")
    return "Wrong password"

@app.route("/room/<int:room_id>")
def room(room_id):
    return render_template("room.html", room_id=room_id, name=session.get("name", "Anonymous"))

@app.route("/send", methods=["POST"])
def send():
    room_id = request.form["room_id"]
    msg = request.form.get("message")
    name = session.get("name", "Anonymous")

    db = get_db()
    c = db.cursor()
    c.execute(
        "INSERT INTO messages VALUES (NULL,?,?,?,NULL,?)",
        (room_id, name, msg, datetime.now())
    )
    c.execute("UPDATE rooms SET last_message_at=? WHERE id=?", (datetime.now(), room_id))
    db.commit()

    return "ok"

@app.route("/messages/<int:room_id>")
def messages(room_id):
    db = get_db()
    c = db.cursor()
    c.execute("SELECT sender,message,file_id FROM messages WHERE room_id=? ORDER BY id", (room_id,))
    return jsonify(c.fetchall())

# ----------------- IMAGE UPLOAD -----------------
@app.route("/upload", methods=["POST"])
def upload():
    file = request.files.get("file")
    room_id = request.form.get("room_id")
    name = session.get("name", "Anonymous")

    if file:
        ext = file.filename.rsplit(".",1)[-1].lower()
        if ext not in ["png","jpg","jpeg","gif","webp"]:
            return "Invalid file type", 400

        # Upload to Cloudinary
        result = cloudinary.uploader.upload(file)
        file_id = result["public_id"]

        db = get_db()
        c = db.cursor()
        c.execute(
            "INSERT INTO messages VALUES (NULL,?,?,?, ?, ?)",
            (room_id, name, f"[FILE] {file.filename}", file_id, datetime.now())
        )
        c.execute("UPDATE rooms SET last_message_at=? WHERE id=?", (datetime.now(), room_id))
        db.commit()
        return "ok"

    return "No file uploaded", 400

if __name__ == "__main__":
    app.run(debug=True)

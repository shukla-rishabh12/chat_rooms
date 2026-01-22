from flask import Flask, render_template, request, redirect, session, jsonify, send_from_directory
import sqlite3, os, random, string, uuid
from datetime import datetime, timedelta
from werkzeug.utils import secure_filename

app = Flask(__name__)
app.secret_key = "gameshark-secret"

DB = "chat.db"
BASE_DIR = os.path.abspath(os.path.dirname(__file__))

# COMMENT: uploads folder config SAME
UPLOAD_FOLDER = os.path.join(BASE_DIR, "uploads")
os.makedirs(UPLOAD_FOLDER, exist_ok=True)
app.config["UPLOAD_FOLDER"] = UPLOAD_FOLDER

# ----------------- DATABASE -----------------
def get_db():
    return sqlite3.connect(DB, check_same_thread=False)

def init_db():
    db = get_db()
    c = db.cursor()

    c.execute("""
    CREATE TABLE IF NOT EXISTS rooms (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        room_name TEXT,
        password TEXT,
        created_at DATETIME,
        last_message_at DATETIME
    )
    """)

    c.execute("""
    CREATE TABLE IF NOT EXISTS messages (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        room_id INTEGER,
        sender TEXT,
        message TEXT,
        created_at DATETIME
    )
    """)
    db.commit()

# ----------------- CLEANUP LOGIC -----------------
def cleanup():
    """
    COMMENT:
    - 3 din purane messages delete
    - Agar message image hai → uploads/ se file delete
    - 30 din inactive rooms delete
    """

    db = get_db()
    c = db.cursor()

    msg_cutoff = datetime.now() - timedelta(days=3)
    room_cutoff = datetime.now() - timedelta(days=30)

    # 🔥 OLD MESSAGES FETCH
    c.execute(
        "SELECT id, message FROM messages WHERE created_at < ?",
        (msg_cutoff,)
    )
    old_msgs = c.fetchall()

    for msg_id, message in old_msgs:
        # COMMENT: image message pehchaan
        if message.startswith("[FILE]"):
            filename = message.replace("[FILE]", "").strip()
            file_path = os.path.join(app.config["UPLOAD_FOLDER"], filename)

            # COMMENT: actual file delete
            if os.path.exists(file_path):
                try:
                    os.remove(file_path)
                except:
                    pass

        # COMMENT: DB se message delete
        c.execute("DELETE FROM messages WHERE id=?", (msg_id,))

    # COMMENT: inactive rooms delete
    c.execute(
        "DELETE FROM rooms WHERE last_message_at < ?",
        (room_cutoff,)
    )

    db.commit()

# COMMENT: DB init + cleanup
init_db()
cleanup()

# COMMENT: har request pe cleanup (Render free ke liye best)
@app.before_request
def auto_cleanup():
    cleanup()

# ----------------- UTILS -----------------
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
    msg = request.form["message"]
    name = session.get("name", "Anonymous")

    db = get_db()
    c = db.cursor()
    c.execute("INSERT INTO messages VALUES (NULL,?,?,?,?)",
              (room_id, name, msg, datetime.now()))
    c.execute("UPDATE rooms SET last_message_at=? WHERE id=?",
              (datetime.now(), room_id))
    db.commit()

    return "ok"

@app.route("/messages/<int:room_id>")
def messages(room_id):
    db = get_db()
    c = db.cursor()
    c.execute("SELECT sender,message FROM messages WHERE room_id=? ORDER BY id", (room_id,))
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

        # COMMENT: secure random filename
        filename = f"{uuid.uuid4().hex}.{ext}"
        path = os.path.join(app.config["UPLOAD_FOLDER"], filename)
        file.save(path)

        db = get_db()
        c = db.cursor()
        c.execute(
            "INSERT INTO messages VALUES (NULL,?,?,?,?)",
            (room_id, name, f"[FILE] {filename}", datetime.now())
        )
        c.execute("UPDATE rooms SET last_message_at=? WHERE id=?",
                  (datetime.now(), room_id))
        db.commit()

        return "ok"

    return "No file uploaded", 400

@app.route("/uploads/<filename>")
def uploaded_file(filename):
    return send_from_directory(app.config["UPLOAD_FOLDER"], filename)

if __name__ == "__main__":
    app.run(debug=True)

import os
import sqlite3
from functools import wraps
from dotenv import load_dotenv
from flask import Flask, render_template, request, redirect, url_for, session, flash, abort
from auth_utils import hash_password, verify_password
from crypto_utils import encrypt_data, decrypt_data

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
load_dotenv(os.path.join(BASE_DIR, ".env"))
DB_PATH = os.path.join(BASE_DIR, "absensi.db")

app = Flask(__name__)
app.secret_key = os.environ["FLASK_SECRET_KEY"]

# [SYARAT 10 - AMAN] Pengaturan keamanan cookie sesi
app.config.update(
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SECURE=True,
    SESSION_COOKIE_SAMESITE="Lax",
)


# [SYARAT 9 - AMAN] Header Content-Security-Policy dasar
@app.after_request
def set_security_headers(response):
    response.headers["Content-Security-Policy"] = "default-src 'self'; script-src 'self'; style-src 'self'"
    return response


def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    conn = get_db()
    cur = conn.cursor()

    cur.execute("""
        CREATE TABLE IF NOT EXISTS kelas (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            kode_kelas TEXT NOT NULL,
            nama_kelas TEXT NOT NULL,
            dosen TEXT NOT NULL
        )
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS mahasiswa (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            nim TEXT UNIQUE NOT NULL,
            nama TEXT NOT NULL,
            username TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL,
            role TEXT NOT NULL DEFAULT 'mahasiswa'
        )
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS kehadiran (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            mahasiswa_id INTEGER NOT NULL,
            kelas_id INTEGER NOT NULL,
            tanggal TEXT NOT NULL,
            status TEXT NOT NULL,
            catatan_izin TEXT DEFAULT '',
            FOREIGN KEY (mahasiswa_id) REFERENCES mahasiswa(id),
            FOREIGN KEY (kelas_id) REFERENCES kelas(id)
        )
    """)

    cur.execute("SELECT COUNT(*) FROM mahasiswa")
    if cur.fetchone()[0] == 0:
        cur.executemany(
            "INSERT INTO kelas (kode_kelas, nama_kelas, dosen) VALUES (?, ?, ?)",
            [
                ("IF301", "Keamanan Sistem Komputer", "Dr. Andi Wijaya"),
                ("IF302", "Jaringan Komputer", "Sari Lestari, M.Kom"),
            ],
        )

        # [SYARAT 2 - AMAN] Password di-hash dengan bcrypt + salt unik
        cur.executemany(
            "INSERT INTO mahasiswa (nim, nama, username, password, role) VALUES (?, ?, ?, ?, ?)",
            [
                ("ADM001", "Admin Sistem", "admin", hash_password("admin123"), "admin"),
                ("2201001", "Budi Santoso", "budi", hash_password("rahasia123"), "mahasiswa"),
                ("2201002", "Siti Aminah", "siti", hash_password("rahasia123"), "mahasiswa"),
            ],
        )

        # [SYARAT 3 - AMAN] Kolom catatan_izin dienkripsi AES-GCM
        cur.executemany(
            "INSERT INTO kehadiran (mahasiswa_id, kelas_id, tanggal, status, catatan_izin) VALUES (?, ?, ?, ?, ?)",
            [
                (2, 1, "2026-11-01", "Hadir", encrypt_data("Hadir tepat waktu")),
                (2, 2, "2026-11-02", "Izin", encrypt_data("Izin mengurus dokumen keluarga di kecamatan")),
                (3, 1, "2026-11-01", "Sakit", encrypt_data("Sakit demam, surat dokter klinik terlampir")),
                (3, 2, "2026-11-02", "Hadir", encrypt_data("Mengikuti praktikum penuh")),
            ],
        )

    conn.commit()
    conn.close()


def login_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if "user_id" not in session:
            return redirect(url_for("login"))
        return f(*args, **kwargs)
    return decorated


def admin_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if "user_id" not in session:
            return redirect(url_for("login"))
        if session.get("role") != "admin":
            abort(403)
        return f(*args, **kwargs)
    return decorated


def cek_hak_akses_kehadiran(owner_id: int):
    """[SYARAT 10 - AMAN] Tolak akses (403) jika bukan pemilik data dan bukan admin."""
    if owner_id != session["user_id"] and session.get("role") != "admin":
        abort(403)


@app.route("/")
def index():
    if "user_id" in session:
        return redirect(url_for("dashboard"))
    return redirect(url_for("login"))


@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        nim = request.form["nim"].strip()
        nama = request.form["nama"].strip()
        username = request.form["username"].strip()
        password = request.form["password"]

        if len(password) < 8:
            flash("Password minimal harus 8 karakter.", "danger")
            return render_template("register.html")

        hashed_pw = hash_password(password)

        conn = get_db()
        try:
            conn.execute(
                "INSERT INTO mahasiswa (nim, nama, username, password, role) VALUES (?, ?, ?, ?, 'mahasiswa')",
                (nim, nama, username, hashed_pw),
            )
            conn.commit()
            flash("Registrasi berhasil! Silakan login.", "success")
            return redirect(url_for("login"))
        except sqlite3.IntegrityError:
            flash("NIM atau username sudah terdaftar.", "danger")
        finally:
            conn.close()

    return render_template("register.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form["username"].strip()
        password = request.form["password"]

        conn = get_db()
        user = conn.execute(
            "SELECT * FROM mahasiswa WHERE username = ?", (username,)
        ).fetchone()
        conn.close()

        if user and verify_password(password, user["password"]):
            session.clear()
            session["user_id"] = user["id"]
            session["username"] = user["username"]
            session["nama"] = user["nama"]
            session["role"] = user["role"]
            flash(f"Selamat datang, {user['nama']}!", "success")
            return redirect(url_for("dashboard"))
        else:
            flash("Username atau password salah.", "danger")

    return render_template("login.html")


@app.route("/logout")
def logout():
    session.clear()
    flash("Anda telah logout.", "info")
    return redirect(url_for("login"))


@app.route("/dashboard")
@login_required
def dashboard():
    q = request.args.get("q", "").strip()
    like_q = f"%{q}%"
    conn = get_db()

    base_select = """
        SELECT k.id, k.tanggal, k.status, k.catatan_izin,
               m.nim, m.nama AS nama_mahasiswa,
               kl.kode_kelas, kl.nama_kelas
        FROM kehadiran k
        JOIN mahasiswa m ON k.mahasiswa_id = m.id
        JOIN kelas kl ON k.kelas_id = kl.id
    """

    if session["role"] == "admin":
        if q:
            rows = conn.execute(
                base_select + " WHERE kl.nama_kelas LIKE ? OR m.nama LIKE ? OR k.status LIKE ? ORDER BY k.id DESC",
                (like_q, like_q, like_q),
            ).fetchall()
        else:
            rows = conn.execute(base_select + " ORDER BY k.id DESC").fetchall()
    else:
        uid = session["user_id"]
        if q:
            rows = conn.execute(
                base_select + " WHERE k.mahasiswa_id = ? AND kl.nama_kelas LIKE ? ORDER BY k.id DESC",
                (uid, like_q),
            ).fetchall()
        else:
            rows = conn.execute(
                base_select + " WHERE k.mahasiswa_id = ? ORDER BY k.id DESC", (uid,)
            ).fetchall()

    conn.close()

    daftar_kehadiran = []
    for row in rows:
        item = dict(row)
        item["catatan_izin"] = decrypt_data(item["catatan_izin"])
        daftar_kehadiran.append(item)

    return render_template("dashboard.html", daftar_kehadiran=daftar_kehadiran, q=q)


@app.route("/kehadiran/<int:id>")
@login_required
def detail_kehadiran(id):
    conn = get_db()
    row = conn.execute("""
        SELECT k.*, m.nim, m.nama AS nama_mahasiswa, kl.kode_kelas, kl.nama_kelas
        FROM kehadiran k
        JOIN mahasiswa m ON k.mahasiswa_id = m.id
        JOIN kelas kl ON k.kelas_id = kl.id
        WHERE k.id = ?
    """, (id,)).fetchone()
    conn.close()

    if not row:
        abort(404)

    # [SYARAT 10 - AMAN] Periksa kepemilikan data di sisi server
    cek_hak_akses_kehadiran(row["mahasiswa_id"])

    item = dict(row)
    item["catatan_izin"] = decrypt_data(item["catatan_izin"])
    return render_template("kehadiran_detail.html", item=item)


@app.route("/kehadiran/tambah", methods=["GET", "POST"])
@login_required
def tambah_kehadiran():
    conn = get_db()
    daftar_kelas = conn.execute("SELECT * FROM kelas").fetchall()
    daftar_mhs = conn.execute("SELECT * FROM mahasiswa WHERE role = 'mahasiswa'").fetchall()

    if request.method == "POST":
        kelas_id = request.form["kelas_id"]
        tanggal = request.form["tanggal"]
        status = request.form["status"]
        catatan_terenkripsi = encrypt_data(request.form["catatan_izin"])
        mahasiswa_id = request.form["mahasiswa_id"] if session["role"] == "admin" else session["user_id"]

        conn.execute(
            "INSERT INTO kehadiran (mahasiswa_id, kelas_id, tanggal, status, catatan_izin) VALUES (?, ?, ?, ?, ?)",
            (mahasiswa_id, kelas_id, tanggal, status, catatan_terenkripsi),
        )
        conn.commit()
        conn.close()
        flash("Data kehadiran berhasil ditambahkan.", "success")
        return redirect(url_for("dashboard"))

    conn.close()
    return render_template(
        "kehadiran_form.html", mode="Tambah", item=None,
        daftar_kelas=daftar_kelas, daftar_mhs=daftar_mhs,
    )


@app.route("/kehadiran/<int:id>/edit", methods=["GET", "POST"])
@login_required
def edit_kehadiran(id):
    conn = get_db()
    row = conn.execute("SELECT * FROM kehadiran WHERE id = ?", (id,)).fetchone()
    if not row:
        conn.close()
        abort(404)

    # [SYARAT 10 - AMAN] Tolak jika mencoba mengubah data milik mahasiswa lain
    if row["mahasiswa_id"] != session["user_id"] and session.get("role") != "admin":
        conn.close()
        abort(403)

    daftar_kelas = conn.execute("SELECT * FROM kelas").fetchall()
    daftar_mhs = conn.execute("SELECT * FROM mahasiswa WHERE role = 'mahasiswa'").fetchall()

    if request.method == "POST":
        kelas_id = request.form["kelas_id"]
        tanggal = request.form["tanggal"]
        status = request.form["status"]
        catatan_terenkripsi = encrypt_data(request.form["catatan_izin"])
        mahasiswa_id = request.form["mahasiswa_id"] if session["role"] == "admin" else row["mahasiswa_id"]

        conn.execute(
            "UPDATE kehadiran SET mahasiswa_id=?, kelas_id=?, tanggal=?, status=?, catatan_izin=? WHERE id=?",
            (mahasiswa_id, kelas_id, tanggal, status, catatan_terenkripsi, id),
        )
        conn.commit()
        conn.close()
        flash("Data kehadiran berhasil diubah.", "success")
        return redirect(url_for("dashboard"))

    item = dict(row)
    item["catatan_izin"] = decrypt_data(item["catatan_izin"])
    conn.close()
    return render_template(
        "kehadiran_form.html", mode="Ubah", item=item,
        daftar_kelas=daftar_kelas, daftar_mhs=daftar_mhs,
    )


@app.route("/kehadiran/<int:id>/hapus", methods=["POST"])
@login_required
def hapus_kehadiran(id):
    conn = get_db()
    row = conn.execute("SELECT mahasiswa_id FROM kehadiran WHERE id = ?", (id,)).fetchone()
    if not row:
        conn.close()
        abort(404)

    # [SYARAT 10 - AMAN] Tolak jika mencoba menghapus data milik mahasiswa lain
    if row["mahasiswa_id"] != session["user_id"] and session.get("role") != "admin":
        conn.close()
        abort(403)

    conn.execute("DELETE FROM kehadiran WHERE id = ?", (id,))
    conn.commit()
    conn.close()
    flash("Data kehadiran berhasil dihapus.", "info")
    return redirect(url_for("dashboard"))


@app.route("/kelas", methods=["GET", "POST"])
@admin_required
def kelola_kelas():
    conn = get_db()
    if request.method == "POST":
        conn.execute(
            "INSERT INTO kelas (kode_kelas, nama_kelas, dosen) VALUES (?, ?, ?)",
            (request.form["kode_kelas"].strip(), request.form["nama_kelas"].strip(), request.form["dosen"].strip()),
        )
        conn.commit()
        flash("Kelas berhasil ditambahkan.", "success")
        return redirect(url_for("kelola_kelas"))

    edit_id = request.args.get("edit_id")
    kelas_edit = conn.execute("SELECT * FROM kelas WHERE id = ?", (edit_id,)).fetchone() if edit_id else None
    daftar_kelas = conn.execute("SELECT * FROM kelas ORDER BY id DESC").fetchall()
    conn.close()
    return render_template("kelas.html", daftar_kelas=daftar_kelas, kelas_edit=kelas_edit)


@app.route("/kelas/<int:id>/edit", methods=["POST"])
@admin_required
def edit_kelas(id):
    conn = get_db()
    conn.execute(
        "UPDATE kelas SET kode_kelas=?, nama_kelas=?, dosen=? WHERE id=?",
        (request.form["kode_kelas"].strip(), request.form["nama_kelas"].strip(), request.form["dosen"].strip(), id),
    )
    conn.commit()
    conn.close()
    flash("Kelas berhasil diperbarui.", "success")
    return redirect(url_for("kelola_kelas"))


@app.route("/kelas/<int:id>/hapus", methods=["POST"])
@admin_required
def hapus_kelas(id):
    conn = get_db()
    conn.execute("DELETE FROM kelas WHERE id = ?", (id,))
    conn.commit()
    conn.close()
    flash("Kelas berhasil dihapus.", "info")
    return redirect(url_for("kelola_kelas"))


if __name__ == "__main__":
    init_db()
    app.run(host="127.0.0.1", port=5000, debug=False)
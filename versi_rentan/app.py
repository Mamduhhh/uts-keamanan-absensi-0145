import sqlite3
from functools import wraps
from flask import Flask, render_template, request, redirect, url_for, session, flash

app = Flask(__name__)
app.secret_key = "kunci-rahasia-sementara-rentan"

# [SYARAT 10 - RENTAN] Cookie sesi sengaja dibuat tidak aman untuk bukti "Sebelum"
app.config.update(
    SESSION_COOKIE_HTTPONLY=False,
    SESSION_COOKIE_SECURE=False,
    SESSION_COOKIE_SAMESITE=None,
)

DB_PATH = "absensi.db"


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

    # Seed data fiktif (hanya dijalankan jika tabel mahasiswa masih kosong)
    cur.execute("SELECT COUNT(*) FROM mahasiswa")
    if cur.fetchone()[0] == 0:
        cur.executemany(
            "INSERT INTO kelas (kode_kelas, nama_kelas, dosen) VALUES (?, ?, ?)",
            [
                ("IF301", "Keamanan Sistem Komputer", "Dr. Andi Wijaya"),
                ("IF302", "Jaringan Komputer", "Sari Lestari, M.Kom"),
            ],
        )

        # [SYARAT 2 - RENTAN] Password disimpan teks asli (plaintext)
        cur.executemany(
            "INSERT INTO mahasiswa (nim, nama, username, password, role) VALUES (?, ?, ?, ?, ?)",
            [
                ("ADM001", "Admin Sistem", "admin", "admin123", "admin"),
                ("2201001", "Budi Santoso", "budi", "rahasia123", "mahasiswa"),
                ("2201002", "Siti Aminah", "siti", "rahasia123", "mahasiswa"),
            ],
        )

        # [SYARAT 3 - RENTAN] Kolom catatan_izin disimpan teks asli (belum dienkripsi AES-GCM)
        cur.executemany(
            "INSERT INTO kehadiran (mahasiswa_id, kelas_id, tanggal, status, catatan_izin) VALUES (?, ?, ?, ?, ?)",
            [
                (2, 1, "2026-11-01", "Hadir", "Hadir tepat waktu"),
                (2, 2, "2026-11-02", "Izin", "Izin mengurus dokumen keluarga di kecamatan"),
                (3, 1, "2026-11-01", "Sakit", "Sakit demam, surat dokter klinik terlampir"),
                (3, 2, "2026-11-02", "Hadir", "Mengikuti praktikum penuh"),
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
            flash("Akses khusus admin.", "danger")
            return redirect(url_for("dashboard"))
        return f(*args, **kwargs)
    return decorated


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

        # [SYARAT 2 - RENTAN] Belum ada validasi minimal 8 karakter dan belum di-hash bcrypt
        conn = get_db()
        try:
            conn.execute(
                "INSERT INTO mahasiswa (nim, nama, username, password, role) VALUES (?, ?, ?, ?, 'mahasiswa')",
                (nim, nama, username, password),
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
        username = request.form["username"]
        password = request.form["password"]

        conn = get_db()
        # [SYARAT 8 - RENTAN] SQL Injection lewat penggabungan string langsung
        query = f"SELECT * FROM mahasiswa WHERE username = '{username}' AND password = '{password}'"
        try:
            user = conn.execute(query).fetchone()
        except sqlite3.Error as e:
            conn.close()
            flash(f"Error SQL: {e}", "danger")
            return render_template("login.html")
        conn.close()

        if user:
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
    conn = get_db()

    base_select = """
        SELECT k.id, k.tanggal, k.status, k.catatan_izin,
               m.nim, m.nama AS nama_mahasiswa,
               kl.kode_kelas, kl.nama_kelas
        FROM kehadiran k
        JOIN mahasiswa m ON k.mahasiswa_id = m.id
        JOIN kelas kl ON k.kelas_id = kl.id
    """

    try:
        if session["role"] == "admin":
            if q:
                # [SYARAT 8 - RENTAN] Pencarian dengan penggabungan string
                query = base_select + f" WHERE kl.nama_kelas LIKE '%{q}%' OR m.nama LIKE '%{q}%' OR k.status LIKE '%{q}%'"
                daftar_kehadiran = conn.execute(query).fetchall()
            else:
                daftar_kehadiran = conn.execute(base_select + " ORDER BY k.id DESC").fetchall()
        else:
            uid = session["user_id"]
            if q:
                # [SYARAT 8 - RENTAN] Pencarian dengan penggabungan string (bisa membocorkan data mahasiswa lain)
                query = base_select + f" WHERE k.mahasiswa_id = {uid} AND kl.nama_kelas LIKE '%{q}%'"
                daftar_kehadiran = conn.execute(query).fetchall()
            else:
                daftar_kehadiran = conn.execute(
                    base_select + " WHERE k.mahasiswa_id = ? ORDER BY k.id DESC", (uid,)
                ).fetchall()
    except sqlite3.Error as e:
        flash(f"Error kueri pencarian: {e}", "danger")
        daftar_kehadiran = []

    conn.close()
    return render_template("dashboard.html", daftar_kehadiran=daftar_kehadiran, q=q)


@app.route("/kehadiran/<int:id>")
@login_required
def detail_kehadiran(id):
    conn = get_db()
    # [SYARAT 10 - RENTAN (IDOR)] Tidak memeriksa apakah data milik user yang sedang login atau admin
    item = conn.execute("""
        SELECT k.*, m.nim, m.nama AS nama_mahasiswa, kl.kode_kelas, kl.nama_kelas
        FROM kehadiran k
        JOIN mahasiswa m ON k.mahasiswa_id = m.id
        JOIN kelas kl ON k.kelas_id = kl.id
        WHERE k.id = ?
    """, (id,)).fetchone()
    conn.close()

    if not item:
        flash("Data kehadiran tidak ditemukan.", "warning")
        return redirect(url_for("dashboard"))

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
        catatan_izin = request.form["catatan_izin"]  # [SYARAT 3 - RENTAN] belum dienkripsi

        if session["role"] == "admin":
            mahasiswa_id = request.form["mahasiswa_id"]
        else:
            mahasiswa_id = session["user_id"]

        conn.execute(
            "INSERT INTO kehadiran (mahasiswa_id, kelas_id, tanggal, status, catatan_izin) VALUES (?, ?, ?, ?, ?)",
            (mahasiswa_id, kelas_id, tanggal, status, catatan_izin),
        )
        conn.commit()
        conn.close()
        flash("Data kehadiran berhasil ditambahkan.", "success")
        return redirect(url_for("dashboard"))

    conn.close()
    return render_template(
        "kehadiran_form.html",
        mode="Tambah",
        item=None,
        daftar_kelas=daftar_kelas,
        daftar_mhs=daftar_mhs,
    )


@app.route("/kehadiran/<int:id>/edit", methods=["GET", "POST"])
@login_required
def edit_kehadiran(id):
    conn = get_db()
    # [SYARAT 10 - RENTAN (IDOR)] Belum memeriksa kepemilikan data sebelum edit
    item = conn.execute("SELECT * FROM kehadiran WHERE id = ?", (id,)).fetchone()
    if not item:
        conn.close()
        flash("Data tidak ditemukan.", "warning")
        return redirect(url_for("dashboard"))

    daftar_kelas = conn.execute("SELECT * FROM kelas").fetchall()
    daftar_mhs = conn.execute("SELECT * FROM mahasiswa WHERE role = 'mahasiswa'").fetchall()

    if request.method == "POST":
        kelas_id = request.form["kelas_id"]
        tanggal = request.form["tanggal"]
        status = request.form["status"]
        catatan_izin = request.form["catatan_izin"]
        mahasiswa_id = request.form["mahasiswa_id"] if session["role"] == "admin" else item["mahasiswa_id"]

        conn.execute(
            "UPDATE kehadiran SET mahasiswa_id=?, kelas_id=?, tanggal=?, status=?, catatan_izin=? WHERE id=?",
            (mahasiswa_id, kelas_id, tanggal, status, catatan_izin, id),
        )
        conn.commit()
        conn.close()
        flash("Data kehadiran berhasil diubah.", "success")
        return redirect(url_for("dashboard"))

    conn.close()
    return render_template(
        "kehadiran_form.html",
        mode="Ubah",
        item=item,
        daftar_kelas=daftar_kelas,
        daftar_mhs=daftar_mhs,
    )


@app.route("/kehadiran/<int:id>/hapus", methods=["POST"])
@login_required
def hapus_kehadiran(id):
    conn = get_db()
    # [SYARAT 10 - RENTAN (IDOR)] Belum memeriksa kepemilikan data sebelum hapus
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
        kode_kelas = request.form["kode_kelas"].strip()
        nama_kelas = request.form["nama_kelas"].strip()
        dosen = request.form["dosen"].strip()
        conn.execute(
            "INSERT INTO kelas (kode_kelas, nama_kelas, dosen) VALUES (?, ?, ?)",
            (kode_kelas, nama_kelas, dosen),
        )
        conn.commit()
        flash("Kelas berhasil ditambahkan.", "success")
        return redirect(url_for("kelola_kelas"))

    edit_id = request.args.get("edit_id")
    kelas_edit = None
    if edit_id:
        kelas_edit = conn.execute("SELECT * FROM kelas WHERE id = ?", (edit_id,)).fetchone()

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
    # Aturan wajib: versi rentan HANYA dijalankan di localhost (127.0.0.1)
    app.run(host="127.0.0.1", port=5000, debug=True)
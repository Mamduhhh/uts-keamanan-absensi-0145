# Project Pengganti UTS — Keamanan Sistem Komputer
## Sistem Absensi Kelas (Tema Digit Akhir NIM: 5)

* **Nama:** Mamduh Ihsan
* **NIM:** 250170145
* **Lingkungan Lab:** Ubuntu Server 24.04.5 LTS (VirtualBox, Host-Only `192.168.56.102`)
* **Teknologi:** Python 3, Flask, SQLite, Bootstrap 5, Nginx, OpenSSL, bcrypt, AES-GCM (`cryptography`), UFW, Cron

---

## 1. Struktur Repositori

```text
project-absensi/
├── versi_rentan/           # Baseline aplikasi sebelum diamankan (hanya dijalankan di localhost)
│   ├── app.py
│   ├── requirements.txt
│   ├── static/
│   └── templates/
├── versi_aman/             # Aplikasi setelah memenuhi Syarat 2, 3, 8, 9, dan 10
│   ├── app.py
│   ├── auth_utils.py       # Hashing & verifikasi password (bcrypt + salt)
│   ├── crypto_utils.py     # Enkripsi & dekripsi kolom catatan_izin (AES-GCM 256-bit)
│   ├── requirements.txt
│   ├── static/
│   └── templates/
├── config/                 # Salinan konfigurasi server (tanpa private key / .env)
│   ├── nginx-absensi.conf  # Reverse proxy HTTPS + redirect HTTP (Syarat 4)
│   ├── absensi.service     # Layanan systemd berjalan sebagai user appsvc (Syarat 5)
│   ├── sshd-hardening.conf # PermitRootLogin no & MaxAuthTries 3 (Syarat 5)
│   └── ufw-status.txt      # Aturan firewall default deny (Syarat 6)
├── scripts/
│   └── backup.sh           # Skrip backup terenkripsi AES-256 + SHA-256 (Syarat 7)
├── .gitignore              # Mencegah .env, *.pem, *.db, *.pass, dan *.enc masuk repositori
└── README.md
```

---

## 2. Prasyarat & Dependencies

### A. Dependencies Sistem / Server (Ubuntu 24.04.5 LTS)
* **Python 3** (`python3`, `python3-venv`, `python3-pip`) — runtime backend dan isolasi pustaka.
* **SQLite 3** (bawaan Python) — basis data relasional untuk tabel `kelas`, `mahasiswa`, dan `kehadiran`.
* **Nginx** — *reverse proxy* HTTPS (port 443) dan pengalihan HTTP (port 80).
* **OpenSSL** — pembuatan sertifikat *self-signed* (RSA 2048-bit) dan enkripsi berkas backup (`AES-256-CBC`).
* **UFW (Uncomplicated Firewall)** — firewall *default deny incoming*.
* **OpenSSH Server** — akses administrasi jarak jauh dengan hardening (`PermitRootLogin no`, `MaxAuthTries 3`).
* **Cron & Git** — penjadwalan backup otomatis harian dan manajemen versi kode.

### B. Dependencies Python
* **`versi_rentan/requirements.txt`:**
  * `Flask==3.0.3` — *web framework* Python untuk routing, session, dan template Jinja2.
* **`versi_aman/requirements.txt`:**
  * `Flask` — *web framework* utama.
  * `bcrypt` — *hashing* dan verifikasi password dengan *salt* unik per akun (Syarat 2).
  * `cryptography` — enkripsi terautentikasi `AESGCM` 256-bit untuk kolom sensitif `catatan_izin` (Syarat 3).
  * `python-dotenv` — memuat kunci rahasia (`APP_KEY` dan `FLASK_SECRET_KEY`) dari berkas `.env` di luar kode sumber.

### C. Dependencies Frontend
* **Bootstrap 5.3.3** — disimpan secara lokal di `static/bootstrap.min.css` agar tampilan tetap berjalan optimal tanpa koneksi internet di jaringan Host-Only.

---

## 3. Cara Cloning & Menjalankan Aplikasi

### A. Cloning Repositori
Karena repositori ini bersifat **Private**, pastikan akun GitHub sudah ditambahkan sebagai kolaborator, lalu jalankan:

```bash
git clone [https://github.com/Mamduhhh/uts-keamanan-absensi-0145.git](https://github.com/Mamduhhh/uts-keamanan-absensi-0145.git)
cd uts-keamanan-absensi-0145
```

### B. Menyiapkan Virtual Environment
```bash
sudo apt update && sudo apt install -y python3-venv python3-pip
python3 -m venv venv
source venv/bin/activate
```

### C. Menjalankan Versi Rentan (Khusus Localhost untuk Demo Sebelum)
> **Peringatan:** Versi rentan hanya dijalankan di `127.0.0.1` (localhost) dan tidak boleh dipublikasikan ke internet.

```bash
pip install -r versi_rentan/requirements.txt
cd versi_rentan
python3 app.py
```
Akses melalui peramban di `http://127.0.0.1:5000`.

### D. Menjalankan Versi Aman (Pengujian Lokal atau Produksi Lab via HTTPS)
1. Pasang seluruh dependencies keamanan:
   ```bash
   pip install -r versi_aman/requirements.txt
   ```
2. Buat berkas `.env` di dalam folder `versi_aman/` (tidak disertakan di repositori demi keamanan kunci):
   ```bash
   echo "APP_KEY=$(python3 -c 'import os; print(os.urandom(32).hex())')" > versi_aman/.env
   echo "FLASK_SECRET_KEY=$(python3 -c 'import os; print(os.urandom(32).hex())')" >> versi_aman/.env
   chmod 600 versi_aman/.env
   ```
3. **Jalankan lokal:** `python3 versi_aman/app.py`, lalu akses `http://127.0.0.1:5000`.
4. **Jalankan produksi lab (HTTPS + systemd):** salin folder `versi_aman/` ke `/opt/absensi/app` dengan akun layanan `appsvc`, terapkan konfigurasi di folder `config/` (`absensi.service`, `nginx-absensi.conf`, `sshd-hardening.conf`, dan aturan UFW), lalu akses melalui:
   ```text
   [https://192.168.56.102](https://192.168.56.102)
   ```

---

## 4. Daftar Akun Uji Fiktif

Seluruh data bersifat fiktif dan otomatis dibuat saat aplikasi pertama kali dijalankan (`init_db()`):

| Peran | NIM | Nama | Username | Password Uji | Keterangan |
| :--- | :--- | :--- | :--- | :--- | :--- |
| Admin | `ADM001` | Admin Sistem | `admin` | `admin123` | Mengelola kelas dan seluruh data kehadiran |
| Mahasiswa | `2201001` | Budi Santoso | `budi` | `rahasia123` | Akun uji 1 (pemilik kehadiran ID 1 & 2) |
| Mahasiswa | `2201002` | Siti Aminah | `siti` | `rahasia123` | Akun uji 2 (pemilik kehadiran ID 3 & 4; password sama untuk uji salt unik) |

---

## 5. Panduan Penggunaan Website

### 1. Registrasi & Login
1. Buka halaman utama aplikasi (`https://192.168.56.102` pada versi aman atau `http://127.0.0.1:5000` pada versi rentan). Jika muncul peringatan sertifikat *self-signed* di peramban, pilih **Advanced → Proceed**.
2. Untuk membuat akun mahasiswa baru, klik **Daftar di sini** (`/register`), lalu isi NIM, Nama Lengkap, Username, dan Password (minimal **8 karakter** pada versi aman).
3. Masuk menggunakan akun uji atau akun baru pada halaman **Login** (`/login`).

### 2. Fitur Peran Mahasiswa (`budi` / `siti`)
* **Dashboard Kehadiran (`/dashboard`):** Menampilkan riwayat kehadiran milik mahasiswa yang sedang login saja.
* **Pencarian:** Ketik nama mata kuliah pada kolom **Cari** lalu klik **Cari** untuk menyaring daftar kehadiran, atau **Reset** untuk menampilkan semua.
* **Tambah Kehadiran (`/kehadiran/tambah`):** Klik **+ Tambah Kehadiran**, pilih kelas, tanggal, status (`Hadir`, `Izin`, `Sakit`, `Alpa`), dan isi kolom teks bebas **Catatan Izin/Sakit** (otomatis terenkripsi AES-GCM di basis data pada versi aman), lalu klik **Simpan**.
* **Detail, Ubah, & Hapus:** Klik tombol **Detail**, **Ubah**, atau **Hapus** pada baris data milik sendiri. Pada versi aman, percobaan mengakses atau mengubah ID kehadiran milik mahasiswa lain (misal `/kehadiran/3` saat login sebagai `budi`) akan ditolak dengan **403 Forbidden**.

### 3. Fitur Peran Admin (`admin`)
* **Kelola Semua Kehadiran:** Melihat seluruh data kehadiran mahasiswa pada Dashboard, mencari berdasarkan nama kelas, nama mahasiswa, atau status, serta menambah, mengubah, maupun menghapus catatan kehadiran untuk mahasiswa mana pun.
* **Kelola Kelas (`/kelas`):** Klik tombol **Kelola Kelas** pada navigasi atas untuk menambah mata kuliah baru (Kode Kelas, Nama Kelas, Dosen), mengubah data kelas, atau menghapus kelas.

### 4. Logout
* Klik tombol merah **Logout** di pojok kanan atas untuk mengakhiri sesi (`session.clear()`) dan kembali ke halaman login.

---

## 6. Perbedaan Versi Rentan dan Versi Aman

| Aspek / Syarat | Versi Rentan (`versi_rentan/`) | Versi Aman (`versi_aman/` + `config/`) |
| :--- | :--- | :--- |
| **Password (Syarat 2)** | Disimpan dalam teks asli (*plaintext*), tanpa batas panjang minimum. | Di-hash memakai `bcrypt` dengan *salt* unik per akun; registrasi wajib minimal 8 karakter. |
| **Data Sensitif (Syarat 3)** | Kolom `catatan_izin` tersimpan teks asli di SQLite. | Dienkripsi AES-GCM 256-bit dengan *nonce* 12 byte acak baru di setiap enkripsi; kunci disimpan di `.env` (`chmod 600`, masuk `.gitignore`). |
| **Transportasi (Syarat 4)** | Berjalan lewat HTTP polos tanpa enkripsi. | Berjalan lewat Nginx reverse proxy HTTPS (port 443, sertifikat self-signed OpenSSL) dengan redirect HTTP (port 80). |
| **Hardening OS (Syarat 5)** | Berjalan manual sebagai user biasa/root tanpa pembatasan SSH. | Berjalan via `systemd` sebagai akun layanan non-login `appsvc`, izin direktori ketat, `PermitRootLogin no`, dan `MaxAuthTries 3`. |
| **Firewall (Syarat 6)** | Belum ada firewall (port 22, 80, 443 terbuka bebas). | UFW aktif dengan *default deny incoming*; hanya port 22 (khusus IP klien `192.168.56.1`) dan port 443 yang dibuka. |
| **Backup & Restore (Syarat 7)** | Tidak ada mekanisme pencadangan data. | Skrip `backup.sh` terjadwal via `cron`, terenkripsi AES-256-CBC + PBKDF2, verifikasi `sha256sum`, disalin ke host luar server, dan telah diuji *restore*. |
| **SQL Injection (Syarat 8)** | Kueri login dan pencarian menggabungkan string langsung (`' OR '1'='1` tembus). | Seluruh kueri SQL memakai *prepared statement* berparameter (`?`). |
| **XSS (Syarat 9)** | Kolom `catatan_izin` dirender dengan filter `| safe` sehingga `<script>` dieksekusi. | Filter `| safe` dihapus (*auto-escaping* Jinja2 aktif) dan ditambah header `Content-Security-Policy`. |
| **IDOR & Sesi (Syarat 10)** | Rute detail/edit/hapus kehadiran tidak mengecek pemilik data; cookie tanpa flag aman. | Validasi kepemilikan sisi server (`403 Forbidden` jika bukan pemilik/admin); cookie sesi menggunakan `HttpOnly`, `Secure`, dan `SameSite=Lax`. |
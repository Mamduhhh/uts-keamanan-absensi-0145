cd ~/project-absensi
cat << 'EOF' > README.md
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


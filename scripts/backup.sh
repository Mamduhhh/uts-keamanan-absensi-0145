#!/bin/bash
set -e

TGL=$(date +%F_%H%M%S)
TMP_ARCHIVE="/tmp/absensi_${TGL}.tar.gz"
OUT_ENC="/backup/absensi_${TGL}.tar.gz.enc"

# Arsipkan basis data SQLite dan berkas konfigurasi penting
tar czf "$TMP_ARCHIVE" -C / \
  opt/absensi/app/absensi.db \
  opt/absensi/app/.env \
  etc/nginx/sites-available/absensi \
  etc/systemd/system/absensi.service

# Enkripsi arsip dengan AES-256-CBC + PBKDF2 + salt
openssl enc -aes-256-cbc -pbkdf2 -salt \
  -in "$TMP_ARCHIVE" \
  -out "$OUT_ENC" \
  -pass file:/root/backup.pass

# Catat hash SHA-256 berkas backup terenkripsi
sha256sum "$OUT_ENC" >> /backup/daftar_hash.txt

# Hapus arsip mentah sementara dan pastikan hasil terenkripsi bisa disalin ke host
rm -f "$TMP_ARCHIVE"
chmod 644 "$OUT_ENC" /backup/daftar_hash.txt

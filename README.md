# ROTA — Asisten Suara AI

Aplikasi web ROTA menggunakan Flask dan Google Gemini. Antarmuka berada di `templates/index.html`, sedangkan backend berada di `flask_app.py`.

## Menjalankan secara lokal

1. Gunakan Python 3.10 atau lebih baru.
2. Buat virtual environment:

   ```bash
   python -m venv .venv
   ```

3. Aktifkan environment:
   - Windows: `.venv\\Scripts\\activate`
   - macOS/Linux: `source .venv/bin/activate`

4. Pasang dependensi:

   ```bash
   pip install -r requirements.txt
   ```

5. Atur environment variable:
   - `GEMINI_API_KEY`: API key dari Google AI Studio.
   - `FLASK_SECRET_KEY`: string acak panjang untuk keamanan session Flask.

   Kamu dapat menyalin `.env.example` menjadi `.env` sebagai catatan konfigurasi, tetapi aplikasi ini tidak memuat `.env` secara otomatis. Atur variabel tersebut di terminal atau melalui pengaturan Environment pada layanan hosting.

6. Jalankan:

   ```bash
   python flask_app.py
   ```

7. Buka `http://127.0.0.1:5000`.

## Deploy ke Render

- Hubungkan repository GitHub ke Render sebagai **Web Service**.
- Runtime: Python.
- Build command: `pip install -r requirements.txt`
- Start command: `gunicorn flask_app:app`
- Tambahkan environment variable `GEMINI_API_KEY` dan `FLASK_SECRET_KEY` di pengaturan Environment Render.
- Jangan masukkan nilai API key ke repository.

## Struktur proyek

```text
ROTA-GitHub/
├── flask_app.py
├── requirements.txt
├── .env.example
├── .gitignore
├── README.md
└── templates/
    └── index.html
```

## Catatan

- File `index.html` tetap menggunakan endpoint relatif `/proses_perintah`, sehingga frontend dan backend sebaiknya di-host sebagai satu aplikasi Flask untuk deployment awal.
- Browser mungkin meminta izin mikrofon. Fitur pengenalan suara bergantung pada dukungan browser dan HTTPS.
- Jangan pernah mengunggah file `.env` atau API key ke GitHub.

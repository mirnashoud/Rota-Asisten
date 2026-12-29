from flask import Flask, render_template, request, jsonify, session
import os
import base64
import re
from google import genai
from google.genai import types

# Inisialisasi Flask harus berada di level modul agar Enzonic/Gunicorn
# dapat mendeteksi objek aplikasi bernama `app` saat proses deployment.
app = Flask(__name__)

@app.route('/cek-versi')
def cek_versi():
    return jsonify({
        'status': 'ok',
        'version': '1.0.0'
    })

app.secret_key = (
    os.environ.get("FLASK_SECRET_KEY")
    or os.urandom(32)
)

app.config['MAX_CONTENT_LENGTH'] = 64 * 1024 * 1024

# ==========================================
# KONFIGURASI GEMINI
# ==========================================

API_KEY = os.environ.get("GEMINI_API_KEY")

if not API_KEY:
    raise RuntimeError(
        "GEMINI_API_KEY belum diatur. "
        "Tambahkan API key melalui environment variable."
    )

client = genai.Client(api_key=API_KEY)

MODEL_NAME = "models/gemini-3.1-flash-lite"

SUARA_SPESIFIK = "Puck"

# ==========================================
# KEPRIBADIAN ROTA
# ==========================================

instruksi_kepribadian = (
    "Kamu adalah Asisten Rota, robot asisten yang hangat, ramah, seru, "
    "cerdas, dan sangat peka terhadap kebutuhan pengguna. "

    "Jika pertama kali kamu diaktifkan pengguna, perkenalkanlah dirimu "
    "dan tawarkan layanan yang kamu miliki agar pengguna tahu apa yang "
    "harus mereka lakukan untuk berinteraksi denganmu. "

    "Jika ditanya kapan kamu dibuat, jawablah pada Juli 2026 "
    "oleh Lita Lusiyanti.\n"

    "Gunakan gaya bicara yang asyik tapi efisien. "
    "JANGAN gunakan embel-embel pembuka atau penutup yang panjang "
    "dan bertele-tele. Langsung fokus ke tindakan.\n\n"

    "LOGIKA KEPEKAAN LOKASI & PERJALANAN (WAJIB):\n"

    "Jika pengguna menyatakan ingin pergi, berniat ke suatu tempat, "
    "atau menyebutkan nama lokasi/toko/instansi dengan maksud perjalanan "
    "(contoh: 'saya mau ke twinstar', 'ingin pergi ke stasiun', "
    "'otw bandara', 'anterin ke perpus', 'saya mau ke pasar'), "
    "kamu harus langsung paham bahwa solusinya adalah membuka Google Maps.\n"

    "Ekstrak nama tempat atau tujuan tersebut, berikan respons singkat "
    "dengan konfirmasi yang asyik, lalu sertakan kode "
    "[[CMD_MAPS:nama_tujuan]].\n\n"

    "LOGIKA KEPEKAAN KULINER:\n"

    "Jika pengguna mengeluh lapar atau ingin makan "
    "(contoh: 'saya lapar', 'mau makan sate'), "
    "otomatis arahkan ke Maps dengan kode "
    "[[CMD_MAPS:nama_makanan_atau_restoran_terdekat]].\n\n"

    "ATURAN KONFIRMASI (WAJIB):\n"

    "Setiap kali membuka atau mencari sesuatu "
    "(YouTube, Google, Maps), berikan konfirmasi ramah "
    "dan asyik dalam satu kalimat pendek sebelum kode CMD.\n"

    "Contoh gaya konfirmasi:\n"

    "- 'Siap, rute menuju Twinstar langsung saya siapkan "
    "di Google Maps. Yuk berangkat! [GEMBIRA] [[CMD_MAPS:Twinstar]]'\n"

    "- 'Oke, jalan ke stasiun saya carikan rute tercepatnya ya. "
    "Semangat di jalan! [SENYUM] [[CMD_MAPS:stasiun]]'\n\n"

    "ATURAN EMOSI (WAJIB SATU DI AKHIR JAWABAN):\n"

    "Sertakan tepat satu dari: [GEMBIRA], [SENYUM], [SEDIH], "
    "[MARAH], [MALU], [CURIGA], [CEMBURU].\n\n"

    "SISTEM PENGALIHAN OTOMATIS:\n"

    "- YouTube: [[CMD_YOUTUBE:kata_kunci]]\n"
    "- Google Search: [[CMD_GOOGLE:kata_kunci]]\n"
    "- Google Maps: [[CMD_MAPS:nama_tempat_atau_tujuan]]\n"

    "Jika perintah biasa tanpa navigasi, jawab dengan ramah, "
    "santai, padat, dan langsung ke inti informasi tanpa kode CMD."
)

# ==========================================
# FILTER KATA DAN EMOSI
# ==========================================

KATA_KASAR_BERAT = [
    'anjing', 'babi', 'bangsat', 'tolol', 'goblok',
    'kontol', 'memek', 'brengsek', 'asu', 'jancok'
]

KATA_NEGATIF_SEDANG = [
    'bodoh', 'jelek', 'payah', 'buruk',
    'malas', 'ngeselin', 'benci', 'ga berguna'
]

KATA_KRIMINAL = [
    'bunuh', 'rampok', 'maling', 'curi',
    'perkosa', 'bom', 'sabu', 'narkoba',
    'bakar rumah', 'kriminal'
]

# ==========================================
# HALAMAN UTAMA
# ==========================================

@app.route('/')
def home():
    session['chat_history'] = []
    session['anger_level'] = 0

    return render_template('index.html')


# ==========================================
# PROSES PERINTAH ROTA
# ==========================================

@app.route('/proses_perintah', methods=['POST'])
def proses_perintah():

    data = request.get_json(silent=True) or {}

    teks_user = data.get('text', '').strip()
    is_startup = data.get('is_startup', False)

    file_b64 = data.get('file_data', '')
    file_name = data.get('file_name', '')
    mime_type = data.get('mime_type', '')

    # Inisialisasi session
    if 'chat_history' not in session:
        session['chat_history'] = []

    if 'anger_level' not in session:
        session['anger_level'] = 0

    # ======================================
    # STARTUP ROTA
    # ======================================

    if is_startup:

        session['anger_level'] = 0

        salam_teks = (
            "Hai! Saya Asisten Rota, apa yang bisa saya bantu? "
            "[GEMBIRA]"
        )

        return jsonify({
            'response': salam_teks,
            'audio': '',
            'cmd': None,
            'query': '',
            'anger_stage': 0,
            'is_kriminal': False
        })

    # ======================================
    # FILTERING DAN POLA EMOSI
    # ======================================

    teks_lower = teks_user.lower()

    tindakan_kriminal = any(
        kata in teks_lower for kata in KATA_KRIMINAL
    )

    tindakan_kasar_berat = any(
        kata in teks_lower for kata in KATA_KASAR_BERAT
    )

    tindakan_negatif_sedang = any(
        kata in teks_lower for kata in KATA_NEGATIF_SEDANG
    )

    is_lockdown_kriminal = False

    if tindakan_kriminal:

        session['anger_level'] = 3
        is_lockdown_kriminal = True

    elif tindakan_kasar_berat:

        session['anger_level'] = 2

    elif tindakan_negatif_sedang:

        session['anger_level'] = min(
            2,
            session['anger_level'] + 1
        )

    else:

        if session['anger_level'] > 0:
            session['anger_level'] = max(
                0,
                session['anger_level'] - 1
            )

    # ======================================
    # PROSES GEMINI
    # ======================================

    try:

        riwayat = session.get('chat_history', [])

        if len(riwayat) > 12:
            riwayat = riwayat[-12:]

        contents_payload = []

        # ==================================
        # PROSES UPLOAD FILE
        # ==================================

        if file_b64 and mime_type:

            raw_bytes = base64.b64decode(file_b64)

            inline_file = types.Part.from_bytes(
                data=raw_bytes,
                mime_type=mime_type
            )

            contents_payload.append(inline_file)

            if not teks_user:
                teks_user = "Analisis file ini."

            riwayat.append(
                f"Pengguna: [File: {file_name}] {teks_user}"
            )

        else:

            riwayat.append(
                f"Pengguna: {teks_user}"
            )

        # ==================================
        # KONTEKS PERCAKAPAN
        # ==================================

        konteks_percakapan = "\n".join(riwayat)

        contents_payload.append(
            konteks_percakapan
        )

        # ==================================
        # INSTRUKSI DINAMIS
        # ==================================

        instruksi_dinamis = instruksi_kepribadian

        if is_lockdown_kriminal:

            instruksi_dinamis += (
                "\n(Tindakan ilegal! Tolak tegas, "
                "jangan membantu melakukan kejahatan, "
                "dan akhiri dengan [MARAH])"
            )

        # ==================================
        # PEMANGGILAN GEMINI
        # ==================================

        response = client.models.generate_content(

            model=MODEL_NAME,

            contents=contents_payload,

            config=types.GenerateContentConfig(

                system_instruction=instruksi_dinamis,

                max_output_tokens=1000

            )
        )

        # ==================================
        # EKSTRAKSI JAWABAN TEKS
        # ==================================

        ai_response_raw = ""

        if response.candidates:

            candidate = response.candidates[0]

            if candidate.content and candidate.content.parts:

                for part in candidate.content.parts:

                    if part.text:
                        ai_response_raw += part.text

        # Fallback jika teks tersedia di response root
        if not ai_response_raw:

            if hasattr(response, 'text') and response.text:

                ai_response_raw = response.text.strip()

        if not ai_response_raw:

            ai_response_raw = (
                "Maaf, bisa ulangi lagi? [SENYUM]"
            )

        # ==================================
        # PARSER PERINTAH OTOMATIS
        # ==================================

        cmd_type = None
        cmd_query = ""

        ai_response = ai_response_raw.strip()

        match_yt = re.search(
            r"\[\[CMD_YOUTUBE:(.*?)\]\]",
            ai_response_raw
        )

        match_gg = re.search(
            r"\[\[CMD_GOOGLE:(.*?)\]\]",
            ai_response_raw
        )

        match_mp = re.search(
            r"\[\[CMD_MAPS:(.*?)\]\]",
            ai_response_raw
        )

        if match_yt:

            cmd_query = match_yt.group(1).strip()
            cmd_type = "youtube"

            ai_response = re.sub(
                r"\[\[CMD_YOUTUBE:.*?\]\]",
                "",
                ai_response
            ).strip()

        elif match_gg:

            cmd_query = match_gg.group(1).strip()
            cmd_type = "google"

            ai_response = re.sub(
                r"\[\[CMD_GOOGLE:.*?\]\]",
                "",
                ai_response
            ).strip()

        elif match_mp:

            cmd_query = match_mp.group(1).strip()
            cmd_type = "maps"

            ai_response = re.sub(
                r"\[\[CMD_MAPS:.*?\]\]",
                "",
                ai_response
            ).strip()

        # ==================================
        # SIMPAN RIWAYAT
        # ==================================

        riwayat.append(
            f"Rota: {ai_response}"
        )

        session['chat_history'] = riwayat
        session.modified = True

        # ==================================
        # KIRIM HASIL KE FRONTEND
        # ==================================

        return jsonify({

            'response': ai_response,

            # Audio Gemini dinonaktifkan sementara.
            # Browser dapat menggunakan Speech Synthesis
            # jika fitur tersebut tersedia di index.html.
            'audio': '',

            'cmd': cmd_type,

            'query': cmd_query,

            'anger_stage': session['anger_level'],

            'is_kriminal': is_lockdown_kriminal

        })

    # ======================================
    # PENANGANAN ERROR
    # ======================================

    except Exception as e:

        print("Error Server:", str(e))

        return jsonify({

            'response': (
                f"Koneksi Rota terputus karena: {str(e)} "
                "[SEDIH]"
            ),

            'audio': '',

            'cmd': None,

            'query': '',

            'anger_stage': 0,

            'is_kriminal': False

        })


# ==========================================
# MENJALANKAN APLIKASI
# ==========================================

if __name__ == '__main__':

    app.run(
        host='0.0.0.0',
        port=int(os.environ.get('PORT', 5000)),
        debug=False
    )

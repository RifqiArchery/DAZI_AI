# DAZI AI

Robot asisten interaktif berbahasa Indonesia. DAZI melihat pengunjung lewat kamera, mengenali wajahnya, menyapa saat ia mendekat, menjawab pertanyaan lewat suara, dan menggerakkan mata serta leher mengikuti wajah.

Suara dan LLM diproses di komputer sendiri. Internet hanya dibutuhkan saat instalasi dan saat model diunduh pertama kali.

## Fitur

| Fitur | Teknologi |
|---|---|
| Deteksi wajah | OpenCV Haar Cascade |
| Pengenalan wajah | InsightFace `buffalo_l` |
| Deteksi pose, banyak orang | MediaPipe Pose Landmarker |
| Suara ke teks | RealtimeSTT + faster-whisper |
| Percakapan | Ollama (`qwen2.5:3b`) |
| Teks ke suara | Piper, suara Indonesia |
| Gerak mata, leher, mulut | ESP32 + PCA9685 |

## Struktur folder

```text
DAZI_AI/
├── main.py                    program utama, menjalankan semua modul
├── config.json                pengaturan sistem
├── greetings.json             kalimat sapaan dan kepribadian
├── requirements.txt           daftar paket Python
├── core/
│   ├── config.py              membaca config.json
│   ├── conversation.py        menyimpan riwayat percakapan
│   ├── llm.py                 mengirim pertanyaan ke Ollama
│   ├── greeting_manager.py    menentukan kapan dan bagaimana menyapa
│   └── target_lock.py         mengunci satu orang sebagai target
├── vision/
│   ├── camera.py              membuka kamera dan menggambar kotak wajah
│   ├── face_detection.py      mencari posisi wajah
│   ├── face_recognition.py    mencocokkan wajah dengan database
│   ├── pose_detector.py       mendeteksi orang dan lebar bahunya
│   └── tracker.py             mengubah posisi wajah menjadi sudut servo
├── voice/
│   ├── engine.py              alur dengar, pikir, bicara
│   ├── stt.py                 suara ke teks
│   └── tts.py                 teks ke suara
├── robot/
│   └── servo.py               mengirim perintah servo ke ESP32
├── arduino_dazi/
│   └── arduino_dazi.ino       program ESP32
├── tools/
│   └── enroll_faces.py        mendaftarkan wajah ke database
├── models/
│   ├── pose/                  model pose MediaPipe
│   ├── tts/                   model suara Piper
│   └── wake/                  model wake word "Hello Dazi"
└── data/                      dibuat sendiri, tidak ada di repo
    ├── known_faces/<nama>/    foto wajah tiap orang
    └── face_database.json     hasil pendaftaran wajah
```

## Cara kerja

```text
Kamera ─┬─ deteksi wajah ─┐
        └─ deteksi pose ──┴─ kunci target ─┬─ kenali wajah ─ sapaan ─ TTS
                                           └─ tracker ─ servo

Mikrofon ─ STT ─ LLM (Ollama) ─ TTS ─ speaker
```

Kamera, suara, dan sapaan berjalan di thread terpisah.

## Instalasi

Kebutuhan: Windows, Python 3.12, webcam, mikrofon, speaker, dan [Ollama](https://ollama.com). `insightface` mungkin perlu dikompilasi saat dipasang, jadi siapkan Microsoft C++ Build Tools.

1. Ambil kode dan pasang paket (PowerShell):

   ```powershell
   git clone --depth 1 https://github.com/RifqiArchery/DAZI_AI.git
   cd DAZI_AI
   py -3.12 -m venv .venv
   .venv\Scripts\Activate.ps1
   pip install -r requirements.txt
   ```

2. Siapkan model LLM. Sifat DAZI diatur oleh `llm.system_prompt` di `config.json`.

   ```powershell
   ollama pull qwen2.5:3b
   ollama cp qwen2.5:3b dazi
   ```

3. Sesuaikan perangkat:
   - kamera: `vision.camera_index` di `config.json`
   - mikrofon: `self.input_device_index` di `voice/stt.py` (saat ini `1`). Lihat nomornya dengan `python -m sounddevice`.

## Menjalankan

Pastikan Ollama aktif, lalu dari folder proyek:

```powershell
python main.py
```

Dua jendela akan terbuka: tampilan utama layar penuh dan kamera debug berisi kotak wajah, pose, FPS, serta status. Tekan `Q` pada salah satu jendela untuk keluar.

Saat pertama dijalankan, model Whisper dan InsightFace diunduh otomatis sehingga prosesnya lebih lama.

## Mendaftarkan wajah

1. Buat folder dengan nama orangnya dan isi beberapa foto (`.jpg`, `.jpeg`, `.png`, `.bmp`) dari sudut dan cahaya berbeda:

   ```text
   data/known_faces/Budi/foto1.jpg
   data/known_faces/Budi/foto2.jpg
   ```

2. Jalankan:

   ```powershell
   python tools/enroll_faces.py
   ```

3. Jalankan ulang `main.py`.

Database dibuat ulang setiap kali, jadi simpan foto semua orang di folder tersebut. Foto dan database wajah sudah ada di `.gitignore`. Minta izin pemilik wajah dan jangan mengunggahnya.

## Mengatur sapaan

Edit `greetings.json`. Perubahan langsung terbaca tanpa menjalankan ulang program.

| Kunci | Fungsi |
|---|---|
| `active_personality` | `calm`, `friendly`, `professional`, `energetic`, `playful`, `sarcastic`, atau `toxic` |
| `avoid_repeat` | semua kalimat dipakai dulu sebelum ada yang diulang |
| `history_per_person` | riwayat kalimat dipisah untuk tiap orang |
| `people.<nama>.greetings` | sapaan khusus. Jika `[]`, dipakai kalimat dari kepribadian aktif |
| `people.unknown.greetings` | sapaan untuk orang yang tidak dikenal atau tidak tercantum di `people` |

`{name}` diganti dengan nama orang. Nama di `people` harus sama persis dengan nama folder wajah, termasuk huruf besar dan kecil.

## Pengaturan `config.json`

| Bagian | Isi |
|---|---|
| `llm` | alamat Ollama, model, temperature, system prompt |
| `conversation` | jumlah pesan yang diingat |
| `stt` | model Whisper, bahasa, lama jeda sebelum ucapan dianggap selesai |
| `tts` | model suara dan volume |
| `vision` | kamera, resolusi, FPS |
| `pose` | jumlah orang maksimum dan batas keyakinan |
| `target_lock` | jumlah frame konfirmasi dan batas waktu target hilang |
| `face_recognition` | batas kemiripan dan interval pengenalan |
| `tracking` | rentang gerak, deadzone, arah terbalik |
| `robot` | aktif atau tidak, port serial, baudrate |
| `servos` | sudut minimum dan maksimum tiap servo |
| `ui` | `main_fullscreen` untuk layar penuh |

Perubahan di file ini baru berlaku setelah program dijalankan ulang.

## Memakai modul satu per satu

Jalankan dari folder proyek.

```python
# tanya jawab dengan LLM
from core.llm import DaziLLM

llm = DaziLLM()
print(llm.ask("Halo, kamu siapa?"))
llm.reset_memory()
```

```python
# mengucapkan teks
from voice.tts import DaziTTS

DaziTTS().speak("Halo, saya DAZI.")
```

```python
# membaca pengaturan
from core.config import config

config.get("llm.model")
config.get("ui.main_fullscreen", True)
```

```powershell
# tes kamera dan deteksi wajah saja
python -m vision.camera
```

### Fungsi utama

| Kelas | Fungsi | Kegunaan |
|---|---|---|
| `DaziMain` | `start()` / `shutdown()` | menjalankan dan mematikan seluruh sistem |
| `DaziConfig` | `get("bagian.kunci", default)` | mengambil pengaturan |
| | `reload()` | membaca ulang `config.json` |
| `DaziLLM` | `ask(prompt)` | mengembalikan jawaban LLM |
| | `reset_memory()` | menghapus riwayat percakapan |
| `DaziVoiceEngine` | `run()` / `stop()` | menjalankan dan menghentikan percakapan suara |
| `DaziSTT` | `start()` / `listen()` / `stop()` | `listen()` mengembalikan satu ucapan sebagai teks |
| `DaziTTS` | `speak(text)` | mengucapkan teks |
| `FaceDetector` | `detect(frame)` | daftar posisi wajah |
| `InsightFaceRecognizer` | `recognize(frame, face_box)` | `name`, `known`, `similarity` |
| `PoseDetector` | `detect(frame, draw=True)` | frame dan daftar orang |
| `TargetLockManager` | `update(people, lebar, tinggi)` | status dan orang yang dikunci |
| `GreetingManager` | `update(people, identity=...)` | kalimat sapaan jika waktunya menyapa |
| `DaziFaceTracker` | `update(faces, lebar, tinggi, target)` | menggerakkan servo ke arah wajah target |
| | `reset()` | mengembalikan mata dan leher ke tengah |
| `DaziServoController` | `move(nama, sudut)` | menggerakkan satu servo |
| | `move_all(sudut)` | menggerakkan semua servo |

Status target: `SEARCHING` → `CONFIRMING` → `LOCKED` → `LOST`.

## Servo dan ESP32

PCA9685 memakai alamat I2C `0x40`, SDA di GPIO 21, dan SCL di GPIO 22.

| Channel | Servo | Nama di Python | Perintah serial |
|---|---|---|---|
| 0 | Mulut | `mouth` | `M,90` |
| 1 | Mata horizontal | `eye_horizontal` | `EX,90` |
| 2 | Mata vertikal | `eye_vertical` | `EY,90` |
| 3 | Leher horizontal | `neck_horizontal` | `NX,90` |
| 4 | Leher vertikal | `neck_vertical` | `NY,90` |

`ALL,90` menggerakkan semua servo dan `STATUS` menampilkan posisi saat ini.

1. Pasang library `Adafruit PWM Servo Driver` di Arduino IDE.
2. Upload `arduino_dazi/arduino_dazi.ino` ke ESP32.
3. Tes lewat Serial Monitor (115200 baud, line ending Newline).
4. Di `config.json`, isi `robot.port` dan ubah `robot.enabled` menjadi `true`.

Secara bawaan `robot.enabled` bernilai `false`, sehingga DAZI berjalan tanpa servo.

## Keterbatasan saat ini

- Kontrol servo dari Python masih error (`KeyError: 'min_angle'`) saat `robot.enabled` bernilai `true`. Perintah lewat Serial Monitor tidak terpengaruh.
- Wake word "Hello Dazi" belum aktif, jadi DAZI menanggapi semua ucapan yang terdengar.
- Gerak mulut belum tersambung ke suara.

## Masalah umum

| Gejala | Solusi |
|---|---|
| `Ollama tidak terhubung` | jalankan Ollama, lalu cek model `dazi` dengan `ollama list` |
| `Cannot open camera` | ganti `vision.camera_index` atau tutup aplikasi lain yang memakai kamera |
| Suara tidak terdengar oleh DAZI | sesuaikan `input_device_index` di `voice/stt.py` |
| `cv2.imshow` atau `namedWindow` error | ikuti langkah di bagian bawah `requirements.txt` |
| Wajah tidak dikenali | tambah foto, daftarkan ulang, atau turunkan sedikit `similarity_threshold` |

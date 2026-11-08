# Video Editor — Rasmlardan avtomatik YouTube video

Faqat bepul vositalar bilan ikki xil video:

1. **Gapiruvchi portret** — bitta fotodan matnni gapirayotgan video (edge-tts + Wav2Lip + GFPGAN).
2. **Slayd-shou** — rasmlardan Ken Burns effekti, crossfade va musiqa bilan video (MoviePy).

## Gapiruvchi portret

### O'rnatish (bir marta)

```bash
python -m venv .venv
.venv\Scripts\python.exe -m pip install moviepy imageio-ffmpeg edge-tts opencv-python librosa torch torchvision
.venv\Scripts\python.exe -m pip install --no-deps facexlib gfpgan
.venv\Scripts\python.exe -m pip install addict future lmdb yapf scikit-image scipy tqdm

# Wav2Lip (bizning tuzatishlarimiz bilan: yangi librosa/torch, Windows yo'llari, sifatli encode)
git clone https://github.com/Rudrabha/Wav2Lip.git wav2lip
cd wav2lip && git checkout bac9a81e && git apply ../patches/wav2lip.patch && cd ..

# BasicSR (Python 3.14 uchun setup.py tuzatilgan)
git clone https://github.com/XPixelGroup/BasicSR.git basicsr_src
cd basicsr_src && git checkout 8d56e3a0 && git apply ../patches/basicsr.patch && cd ..
.venv\Scripts\python.exe -m pip install --no-build-isolation --no-deps basicsr_src
```

Model fayllari (git'da yo'q):

| Fayl | Joyi | Manba |
|---|---|---|
| `wav2lip_gan.pth` | `wav2lip/checkpoints/` | huggingface.co/rippertnt/wav2lip |
| `s3fd-619a316812.pth` | `wav2lip/face_detection/detection/sfd/s3fd.pth` yoki torch hub keshi | Wav2Lip README |
| `GFPGANv1.4.pth`, `detection_Resnet50_Final.pth` | `gfpgan_weights/` | `dl_gfpgan.sh` (HuggingFace) |

### Ishlatish

```bash
# 1) Matndan ovoz
.venv\Scripts\edge-tts.exe --voice uz-UZ-SardorNeural -f intro_script.txt --write-media intro_voice.mp3

# 2) Lab sinxronizatsiyasi (wav2lip papkasida, ffmpeg PATH'da bo'lishi kerak)
cd wav2lip
..\.venv\Scripts\python.exe inference.py --checkpoint_path checkpoints\wav2lip_gan.pth --face ..\photo.jpg --audio ..\intro_voice.mp3 --static True --outfile ..\talking_raw.mp4
cd ..

# 3) Faqat og'iz qismini asl tiniq rasmga yumshoq aralashtirish (chegara va xiralikni yo'qotadi)
.venv\Scripts\python.exe blend_mouth.py --face photo.jpg --audio intro_voice.mp3 --out talking_v3.mp4

# 4) Og'iz/lablarni GFPGAN bilan tiniqlashtirish (CPU'da ~3-4 s/kadr)
.venv\Scripts\python.exe enhance_mouth.py --video talking_v3.mp4 --face photo.jpg --audio intro_voice.mp3 --out talking_final.mp4
```

Eslatma: matnda "IT" o'rniga "ayti" deb yozing — TTS shunday to'g'ri talaffuz qiladi.

## Slayd-shou

FFmpeg alohida o'rnatilmaydi — `imageio-ffmpeg` paketidagi ffmpeg ishlatiladi.

### Ishlatish

1. Rasmlarni bitta papkaga joylang, masalan `photos/`.
2. Quyidagi buyruqni ishga tushiring:

```bash
.venv\Scripts\python.exe make_video.py --input photos --output output.mp4
```

### Foydali parametrlar

| Parametr | Ma'nosi | Standart |
|---|---|---|
| `--input` | Rasmlar papkasi (majburiy) | — |
| `--output` | Chiqadigan video fayli | `output.mp4` |
| `--music` | Fon musiqasi (mp3/wav) | yo'q |
| `--duration` | Har bir rasm necha soniya ko'rinadi | `4.0` |
| `--fade` | O'tish (crossfade) davomiyligi | `1.0` |
| `--resolution` | Masalan `1920x1080` | `1920x1080` |
| `--vertical` | YouTube Shorts uchun 1080x1920 | — |
| `--shuffle` | Rasmlar tartibini aralashtirish | — |

### Misollar

Oddiy slayd-shou, musiqa bilan:
```bash
.venv\Scripts\python.exe make_video.py --input photos --output video.mp4 --music music.mp3
```

YouTube Shorts (tik format), tezroq almashinadigan rasmlar:
```bash
.venv\Scripts\python.exe make_video.py --input photos --output shorts.mp4 --vertical --duration 2.5 --fade 0.5
```

## Musiqa va rasm manbalari (mualliflik huquqisiz, bepul)

- Musiqa: YouTube Audio Library, [Pixabay Music](https://pixabay.com/music/)
- Agar o'z rasmlaringizdan foydalansangiz — mualliflik huquqi masalasi yo'q.

## Eslatma

- Rasmlar papkadagi fayl nomi bo'yicha tartiblanadi (masalan `01.jpg`, `02.jpg`...) — shuning uchun rasmlarni oldindan raqamlab qo'ying.
- Chiqish video YouTube'ga to'g'ridan-to'g'ri yuklash uchun tayyor (H.264 / AAC).

# Video Editor — Rasmlardan avtomatik YouTube video

Faqat bepul vositalar bilan ikki xil video:

1. **Gapiruvchi portret** — bitta fotodan matnni gapirayotgan video (edge-tts + Wav2Lip + GFPGAN).
2. **Slayd-shou** — rasmlardan Ken Burns effekti, crossfade va musiqa bilan video (MoviePy).

## Ishlash tartibi (gibrid)

- Ssenariy, storyboard va kod tuzatish — Claude bilan (bulutda, telefondan ham bo'ladi), natija shu repoga push qilinadi.
- Render — o'z kompyuterda: `git pull`, so'ng `run_pipeline.py --name <nom> --photo photo.jpg`.
- Xato chiqsa, matni Claude'ga tashlanadi, tuzatish push qilinadi.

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

Eslatma: TTS qisqartmalarni noto'g'ri o'qiydi, shuning uchun matnda talaffuz bo'yicha yozing:
"IT" → `aytii`, "AI" → `ey'ay`. Subtitrda ular `storyboard_*.json` dagi `replace` orqali yana "IT"/"AI" bo'ladi.

## Bosh harakati + vertikal (9:16) animatsiyali video

Fotoga LivePortrait bilan bosh/tana harakati beriladi, so'ng lab sinxroni, GFPGAN va
so'zlarga bog'langan animatsiyalar (ism kartochkasi, terminal, yorliqlar, obuna tugmasi, subtitr) qo'shiladi.

### Qo'shimcha o'rnatish

```bash
git clone --filter=blob:none --sparse https://github.com/KwaiVGI/LivePortrait.git liveportrait
cd liveportrait && git sparse-checkout set src assets/examples/driving && cd ..
.venv\Scripts\python.exe -m pip install onnxruntime onnx tyro rich pykalman
bash dl_liveportrait.sh   # modellar -> liveportrait/pretrained_weights/
```

Harakat videosi (`driving/d13_long.mp4`): LivePortrait'ning `d13.mp4` namunasi oldinga-orqaga-oldinga
ulanib, ovoz uzunligiga kesiladi:

```bash
ffmpeg -i liveportrait/assets/examples/driving/d13.mp4 -filter_complex "[0:v]fps=25,split=3[a][b][c];[b]reverse[r];[a][r][c]concat=n=3:v=1[v]" -map "[v]" -t 25.9 driving/d13_long.mp4
```

### Ishlatish

```bash
# 1) Ovoz + har bir so'z vaqti (animatsiya va subtitr uchun)
.venv\Scripts\python.exe make_voice.py --text intro_script.txt --out voice.mp3 --words words.json

# 2) Fotodan bosh harakati (CPU, ffmpeg PATH'da)
cd liveportrait
..\.venv\Scripts\python.exe inference.py -s ..\photo.jpg -d ..\driving\d13_long.mp4 -o ..\lp_out --flag-force-cpu --no-flag-use-half-precision --animation-region pose --flag-crop-driving-video
cd ..

# 3) Lab sinxroni (video rejimi — yuz har kadrda topiladi, qutilar temp/coords.json ga yoziladi)
cd wav2lip
..\.venv\Scripts\python.exe inference.py --checkpoint_path checkpoints\wav2lip_gan.pth --face ..\lp_out\photo--d13_long.mp4 --audio ..\voice.mp3 --outfile ..\talking_raw.mp4
cd ..

# 4) Og'izni harakatlanuvchi videoga ulash, keyin butun yuzni GFPGAN bilan tiniqlashtirish
.venv\Scripts\python.exe blend_mouth.py --face lp_out\photo--d13_long.mp4 --audio voice.mp3 --out talking_v1.mp4
.venv\Scripts\python.exe enhance_mouth.py --video talking_v1.mp4 --face lp_out\photo--d13_long.mp4 --audio voice.mp3 --out talking_v2.mp4 --region face

# 5) Vertikal video: sahnalar va animatsiyalar storyboard shablonidan olinadi
.venv\Scripts\python.exe compose_video.py --video talking_v2.mp4 --words words.json --story storyboard_intro.json --audio voice.mp3 --out shorts.mp4
```

### Hammasi bitta buyruq bilan

`run_pipeline.py` yuqoridagi 1-5 qadamlarni ketma-ket ishga tushiradi (harakat videosini ham ovoz uzunligiga
o'zi moslaydi). Oraliq fayllar `build/<name>/` da, tayyor qadam qayta ishlamaydi.

```bash
# avval faqat ovoz — talaffuzni eshitib tekshirish uchun
.venv\Scripts\python.exe run_pipeline.py --name clone --photo photo.jpg --voice-only
# to'liq video -> clone_shorts.mp4
.venv\Scripts\python.exe run_pipeline.py --name clone --photo photo.jpg
```

### Storyboard shabloni

`storyboard_intro.json` — har sahna ssenariydagi so'zdan (`from`) boshlanadi va kamera joylashuvini
(`full`, `split`, `circle`) hamda elementlarni belgilaydi. Element turlari: `name_card`, `terminal`,
`title`, `pills`, `cta`. Har element `at` dagi so'z aytilganda paydo bo'ladi, shuning uchun yangi
ssenariy uchun faqat shu faylni o'zgartirish kifoya. `compose_video.py --preview "2,8,21"` tez
tekshirish uchun berilgan soniyalardagi kadrlarni PNG qilib saqlaydi.

Ikkinchi namuna — `hook_script.txt` + `storyboard_hook.json`: tanishtiruv o'rniga hook bilan boshlanadigan
("Bu videoda men gapirmayapman") ~22 soniyalik reels ssenariysi. Ism va obuna chaqirig'i oxirida keladi.

Uchinchi namuna — `howto_script.txt` + `storyboard_howto.json`: "qanday yasadim" davomi (~29 soniya),
to'rt qadam terminal va yorliqlarda ko'rsatiladi. Vosita nomlari TTS uchun talaffuz bo'yicha yozilgan
(`Layvportret`, `Vavtulip`, `jiefpigan`) va subtitrda `replace` orqali asl nomiga qaytadi.

To'rtinchi namuna — `clone_script.txt` + `storyboard_clone.json`: "klonimni qurayapman, 1-qadam" reeli (~30 soniya):
oldingi video qanday yasalgani, hammasi bepul va kodi ochiqligi, keyingi videoda o'z ovozi bo'lishi haqida.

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

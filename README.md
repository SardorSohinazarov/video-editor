# Video Editor — matn va bitta fotodan gapiruvchi video

Bitta fotosurat va matn beriladi — chiqishda ovozli, lablari qimirlaydigan, subtitr va animatsiyali
tik (9:16) video chiqadi. Hammasi bepul va ochiq vositalarda, GPU'siz oddiy kompyuterda ishlaydi.

Bu loyiha — o'z **raqamli klonimni** qadam-baqadam qurish tajribasi. Hozirgi bosqichda ko'rinish menikidan
(bitta foto), ovoz esa tayyor o'zbekcha ovozdan yoki o'z ovozim klonidan olinadi.

Ikkinchi yo'nalish — **Google Flow kliplaridan reels**: kliplar bulutda yaratiladi, montaj shu yerda kod bilan
qilinadi. Birinchisi — ["Mo'jiza"](#mojiza--flow-kliplaridan-reels).

| Kirish | Chiqish |
|---|---|
| <img src="photo.jpg" width="180" alt="Kirish fotosi"> <br> `photo.jpg` + `*_script.txt` | <a href="media/intro.mp4"><img src="media/intro.gif" width="180" alt="Tayyor video (GIF)"></a> <br> 9:16 video, 1080x1920 — [ovozi bilan ko'rish](media/intro.mp4) · [Instagram](https://www.instagram.com/reel/DffVPcyN6TQ/) |

## Videolar

| # | Video | Ssenariy | Holati |
|---|---|---|---|
| 1 | Tanishtiruv — [video fayli](media/intro.mp4) · [Instagram](https://www.instagram.com/reel/DffVPcyN6TQ/) | `intro_script.txt` | joylangan |
| 2 | "Klonimni qurayapman: 1-qadam" — [video fayli](media/clone.mp4) | `clone_script.txt` | render qilingan |
| 3 | "O'z ovozingizni bepul klonlang — 3 qadam" (o'z ovozimda) — [video fayli](media/howclone.mp4) | `howclone_script.txt` | render qilingan |
| 4 | "Mo'jiza" (Google Flow + montaj) — [video fayli](media/mojiza.mp4) | `mojiza_script.md` | render qilingan |
| 5 | "Juma kuni deploy" — musiqaga montaj, nutqsiz (`beat_montage.py`) | `storyboard_juma.json` | storyboard tayyor |
| 6 | "AI ishingizni oladimi?" — o'sha musiqaga montaj, video kadrlar + grafika | `storyboard_ai.json` (+ `ai_footage.mp4`) | storyboard tayyor |
| 7 | "Moʻjiza kutyapman" — komik: tushkun dasturchi videosi + reel dialogi 1:1 | `storyboard_mojiza.json` (+ `ai_footage.mp4`) | storyboard tayyor |
| – | "Qaysi biri men?" (A/B, zaxira) | `ab_script.txt` | ssenariy tayyor |
| – | "Bu videoda men gapirmayapman" (hook, zaxira) | `hook_script.txt` | ssenariy tayyor |
| – | "Qanday yasadim" (zaxira) | `howto_script.txt` | ssenariy tayyor |

> Yuqoridagi GIF ovozsiz qisqa parcha; ustiga bosilsa to'liq video ovozi bilan ochiladi.

<a href="media/clone.mp4"><img src="media/clone.gif" width="180" alt="Ikkinchi video (GIF)"></a>

Ikkinchi videodan parcha: montaj stolidagi yo'lakchalar har bir vosita aytilgan paytda paydo bo'ladi.

## Mo'jiza — Flow kliplaridan reels

AI ishini olib qo'yishidan qo'rqqan dasturchi haqida 19,5 soniyalik kulgili va achinarli reels.
To'liq ssenariy, xabar manbalari va caption: [mojiza_script.md](mojiza_script.md).

| Video | Muqova | Telegram xabarlari |
|---|---|---|
| <a href="media/mojiza.mp4"><img src="media/mojiza.gif" width="180" alt="Mo'jiza videosi (GIF)"></a> | <img src="media/mojiza_cover.jpg" width="180" alt="Muqova"> | <img src="media/mojiza/telegram_kartalari.jpg" width="180" alt="Telegram xabarlari"> |

Kliplar uchun yaratilgan rasmlar:

| 1. Telefon | 2. Robot "Tur" deydi | 3. Quti bilan | Sinov (ishlatilmagan) | Muqova, 2-variant |
|---|---|---|---|---|
| <img src="media/mojiza/1_telefon.jpg" width="140" alt="Telefon"> | <img src="media/mojiza/2_robot_tur.jpg" width="140" alt="Robot"> | <img src="media/mojiza/3_quti.jpg" width="140" alt="Quti"> | <img src="media/mojiza/sinov_robot.jpg" width="140" alt="Sinov"> | <img src="media/mojiza/muqova_robotli.jpg" width="140" alt="Robotli muqova"> |

```mermaid
flowchart LR
    F["Foto"] --> I["Rasmlar<br/>Google Flow"]
    I --> K["5 ta klip<br/>Veo 3.1 Lite"]
    K --> M["compose_mojiza.py"]
    A["Fon audiosi"] --> M
    L["Nashr logolari"] --> M
    M --> O["mojiza_shorts.mp4"]
```

`compose_mojiza.py` klip chetini kesadi, xayolni o'y buluti ichida ko'rsatadi, Telegram kartalarini chizadi
va audio oxirini tozalab yumshoq tugatadi:

```bash
.venv\Scripts\python.exe compose_mojiza.py
```

Qayta render uchun kerakli xom kliplar, fon audiosi (`~/Downloads`, nomlari skript boshida) va nashr logolari
(`logos/D.png`, `Q.png`, `K.png`) repoda yo'q. Shriftlar Windows'dan olinadi.
Fon audiosi kinodan: mualliflik huquqi o'z egasida. Nashr logolari ham o'z egalariniki.

## Video qanday yasaladi

```mermaid
flowchart LR
    T["Matn<br/>*_script.txt"] --> V["1. Ovoz<br/>edge-tts"]
    V --> A["voice.mp3"]
    V --> W["So'z vaqtlari<br/>words.json"]
    P["Foto<br/>photo.jpg"] --> L["2. Bosh harakati<br/>LivePortrait"]
    D["Namuna harakat<br/>videosi"] --> L
    L --> M["3. Lab sinxroni<br/>Wav2Lip"]
    A --> M
    M --> B["4. Og'izni ulash<br/>blend_mouth.py"]
    B --> G["5. Tiniqlashtirish<br/>GFPGAN"]
    G --> C["6. Montaj<br/>compose_video.py"]
    W --> C
    S["Storyboard<br/>storyboard_*.json"] --> C
    A --> C
    C --> O["Tayyor 9:16 video"]
```

| Qadam | Vosita | Nima qiladi | Nega kerak |
|---|---|---|---|
| 1. Ovoz | [edge-tts](https://github.com/rany2/edge-tts) (Microsoft ovozlari) | Matnni o'zbekcha o'qiydi, har bir so'zning vaqtini beradi | So'z vaqtlari subtitr va animatsiyalarni ovozga bog'laydi |
| 2. Bosh harakati | [LivePortrait](https://github.com/KwaiVGI/LivePortrait) | Namuna videodagi bosh va tana harakatini fotoga ko'chiradi | Harakatsiz foto jonsiz ko'rinadi |
| 3. Lab sinxroni | [Wav2Lip](https://github.com/Rudrabha/Wav2Lip) | Og'izni ovozga moslab qimirlatadi | Gapirayotgandek ko'rinishi uchun |
| 4. Og'izni ulash | `blend_mouth.py` (OpenCV) | Wav2Lip'dan faqat og'iz qismini olib, tiniq asl kadrga yumshoq maska bilan qo'yadi | Wav2Lip yuzni 96x96 dan kattalashtiradi: xira va chegarali chiqadi |
| 5. Tiniqlashtirish | [GFPGAN](https://github.com/TencentARC/GFPGAN) | Yuzni tiklaydi | Og'iz atrofidagi qolgan xiralikni yo'qotadi (eng sekin qadam: CPU'da 3-4 s/kadr) |
| 6. Montaj | `compose_video.py` (Pillow, ffmpeg) | 9:16 kadr, kamera ko'rinishlari, grafikalar, so'zma-so'z subtitr | Reels/Shorts uchun tayyor ko'rinish |

### Animatsiyalar ovozga qanday bog'lanadi

Storyboard'da vaqt yozilmaydi — faqat **so'z** yoziladi. Montaj shu so'z qachon aytilishini `words.json` dan topadi
va grafikani aynan o'sha paytda chiqaradi. Ovoz o'zgarsa ham storyboardni qayta sozlash shart emas.

```mermaid
flowchart LR
    S1["storyboard: at = 'Layvportret'"] --> F["words.json dan izlash"]
    F --> T1["Layvportret = 14.2 s"]
    T1 --> R["14.2-soniyada terminalda<br/>'2. harakat: LivePortrait' chiqadi"]
```

Misol — `storyboard_clone.json` (38 soniyalik video) sahnalari:

| Vaqt | Boshlanish so'zi | Kamera | Ekranda |
|---|---|---|---|
| 0-11 s | "Oldingi" | `full` — yaqin plan | faqat yuz va subtitr (hook) |
| 11-23 s | "Ovozni" | `split` — tepada grafika, pastda odam | `timeline`: ovoz, harakat, lablar, subtitr yo'lakchalari birma-bir chiqadi |
| 23-29 s | "Hammasi" | `circle` — doira avatar | sarlavha va yorliqlar |
| 29-38 s | "Lekin" | `full` | obuna tugmasi, so'z aytilganda bosiladi |

Element turlari: `name_card`, `terminal`, `timeline`, `ab`, `rec`, `tts`, `summary`, `pip`, `title`, `pills`, `cta`. Kamera ko'rinishlari: `full`, `split`, `circle`.
Butun video bo'ylab turadigan elementlar storyboard'dagi `overlays` ro'yxatiga yoziladi: `steps` (qadam ko'rsatkichi),
`pops` (otilib chiqadigan kalit so'zlar), `voice_badge` (hook belgisi).
`punches` — muhim so'zda kameraning yuzga keskin yaqinlashishi (`split` ko'rinishida ishlamaydi).
`sound` — tovush: grafikalar chiqqanda effektlar (whoosh, pop, tick, click) va fon musiqasi, ovoz paytida musiqa
avtomatik pasayadi. Hammasi `tools/soundtrack.py` da kod bilan yasaladi; o'z musiqangiz uchun `"music": "fayl.mp3"`,
o'chirish uchun `"music": false` yoki `"sfx": false`.
`compose_video.py --preview "2,8,21"` berilgan soniyalardagi kadrlarni PNG qilib saqlaydi — tez tekshirish uchun.

TTS qisqartma va inglizcha nomlarni noto'g'ri o'qiydi, shuning uchun matnda talaffuz bo'yicha yoziladi
(`aytii`, `ey'ay`, `Layvportret`), subtitrda esa storyboard'dagi `replace` orqali asl yozuviga qaytadi (IT, AI, LivePortrait).

## Tez boshlash

O'rnatish tugagach (pastga qarang), butun pipeline bitta buyruq:

```bash
# avval faqat ovoz - talaffuzni eshitib tekshirish uchun
.venv\Scripts\python.exe run_pipeline.py --name clone --photo photo.jpg --voice-only
# to'liq video -> clone_shorts.mp4
.venv\Scripts\python.exe run_pipeline.py --name clone --photo photo.jpg
```

`--name clone` bo'lsa `clone_script.txt` va `storyboard_clone.json` olinadi. Oraliq fayllar `build/clone/` da saqlanadi,
tayyor qadam qayta ishlamaydi — xatodan keyin buyruqni qayta bersangiz, to'xtagan joyidan davom etadi.

O'z ovozida o'qitish (OmniVoice bilan ovoz kloni; `pip install omnivoice` va 8-12 soniyalik toza namuna kerak):

```bash
.venv\Scripts\python.exe run_pipeline.py --name clone --photo photo.jpg --my-voice voice_samples/ref2.wav
```

Namuna yonida uning aniq matni turadi (`ref2.txt`). Namunani avval `tools/debreath.py` bilan nafasdan tozalang — aks holda model nafas tovushlarini ham ko'chiradi. OmniVoice so'z vaqtlarini bermaydi, shuning uchun
`make_voice_clone.py` matnni edge-tts bilan ham o'qitib, vaqtlarni DTW orqali klon ovozga ko'chiradi.

Yangi video uchun ikkita fayl yetarli: `<nom>_script.txt` (matn) va `storyboard_<nom>.json` (sahnalar).

## O'z ovozingizni klonlang (3 qadam)

Bepul va ochiq [OmniVoice](https://github.com/k2-fsa/OmniVoice) modeli 8-12 soniyalik yozuvdan ovozingizni klonlaydi
va istalgan matnni shu ovozda o'qiydi (o'zbekchada ham). **Faqat o'z ovozingizni yoki rozilik bergan odamnikini klonlang.**

**1-qadam. Ovoz yozing.** Telefonga 8-12 soniya gapiring: jim xonada, tabiiy ohangda. Aytgan gapingizni aynan
matn qilib `ovozim.txt` ga yozib qo'ying. Telefon odatda `m4a` yozadi, model esa `wav` so'raydi:

```bash
ffmpeg -i yozuv.m4a -ac 1 -ar 24000 ovozim.wav
```

**2-qadam. O'rnating** (Python 3.10+):

```bash
pip install omnivoice
```

**3-qadam. Klonlang:**

```bash
python tools/clone_voice.py --ref ovozim.wav --ref-text "Yozuvda aytilgan gap." --text "Salom, bu mening klon ovozim." --out klon.wav
```

Bilib qo'ying:

- Birinchi ishga tushirishda model yuklanadi (taxminan 3 GB).
- GPU bo'lmasa ham ishlaydi, lekin sekin: 4 yadroli CPU'da 40 soniyalik ovoz 7-12 daqiqa oladi. Kompyuter kuchsiz bo'lsa,
  OmniVoice sahifasidagi tayyor Google Colab daftaridan foydalaning (bepul GPU).
- Ovozda nafas tovushlari ko'p chiqsa, namunani tozalang: `python tools/debreath.py ovozim.wav ovozim_toza.wav` -
  model namunadagi nafas olish uslubini ham ko'chiradi.
- O'zbekcha matnda oʻ va gʻ ni `ʻ` belgisi bilan yozing (`o'` emas) - talaffuz to'g'ri chiqadi.

## Ishlash tartibi (gibrid)

```mermaid
sequenceDiagram
    participant Men as Men (telefon yoki kompyuter)
    participant C as Claude (bulut)
    participant G as GitHub
    participant PC as O'z kompyuterim
    Men->>C: g'oya, tahrirlar
    C->>G: ssenariy + storyboard (push)
    PC->>G: git pull
    PC->>PC: run_pipeline.py (render)
    PC-->>Men: tayyor video
    Men->>C: xato chiqsa — matni
    C->>G: tuzatish (push)
```

Yengil ish (matn, storyboard, kod) bulutda, og'ir render o'z kompyuterda: u yerda hammasi o'rnatilgan va vaqt chegarasi yo'q.

## Yo'l xaritasi: raqamli klon

```mermaid
flowchart LR
    A["1. Bitta foto + tayyor ovoz<br/>(hozirgi holat)"] --> B["2. O'z ovozim<br/>ovoz kloni"]
    B --> C["3. O'z videom<br/>haqiqiy mimika va imo-ishora"]
    C --> D["4. Matn tashlayman —<br/>video chiqadi"]
```

Hozirgi cheklovlar: ovoz meniki emas; harakat begona namunadan olinadi; lablar eng zaif joy; CPU'da 40 soniyalik video
taxminan bir soat render bo'ladi.

## O'rnatish

<details>
<summary>Gapiruvchi portret uchun asosiy o'rnatish (Windows, bir marta)</summary>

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

</details>

<details>
<summary>Bosh harakati (LivePortrait) uchun qo'shimcha o'rnatish</summary>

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

</details>

## Qadamlarni qo'lda ishlatish

<details>
<summary>Harakatli 9:16 video — qadamma-qadam buyruqlar</summary>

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

</details>

<details>
<summary>Oddiy variant: harakatsiz fotodan gapiruvchi portret</summary>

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

</details>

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

## Slayd-shou uchun musiqa va rasm manbalari (mualliflik huquqisiz, bepul)

- Musiqa: YouTube Audio Library, [Pixabay Music](https://pixabay.com/music/)
- Agar o'z rasmlaringizdan foydalansangiz — mualliflik huquqi masalasi yo'q.

## Eslatma

- Rasmlar papkadagi fayl nomi bo'yicha tartiblanadi (masalan `01.jpg`, `02.jpg`...) — shuning uchun rasmlarni oldindan raqamlab qo'ying.
- Chiqish video YouTube'ga to'g'ridan-to'g'ri yuklash uchun tayyor (H.264 / AAC).

## Musiqaga montaj (nutqsiz)

Tayyor trend musiqaga gapiruvchi avatarsiz video: `beat_montage.py` faqat Pillow va ffmpeg bilan grafika chizadi,
sahnalar va grafikalar musiqaning kuchli zarblariga soniya bo'yicha bog'lanadi (`storyboard_juma.json`).
Sahna turlari: `footage` (video fon + ustida sarlavhalar/savollar), `feed` (ijtimoiy tarmoq lentasi), `ask` (tomoshabinga savol + avatar), `versus` (ikki ustunli solishtirish), `typing` (terminal), `progress`,
`fine` (bildirishnomalar + avatar), `alarm`, `pause`, `success`, `outro` (`options` bilan — izoh uchun so'rovnoma).

```bat
.venv\Scripts\python.exe beat_montage.py --story storyboard_juma.json --audio reel.mp4 --out juma_shorts.mp4
```

`--audio` ga musiqali videoning o'zini berish mumkin — undan faqat ovoz olinadi. `--preview "2,9,13.5"` kadrlarni PNG qiladi.

`footage` sahnasi videoni loyiha papkasidan oladi (`storyboard_ai.json` uchun `ai_footage.mp4`, 9:16). `src_start` — videoning qaysi soniyasidan boshlash.

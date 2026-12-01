# Ishlash tartibi (gibrid)

Egasi bilan kelishilgan (2026-11-13): og'ir render bulut sessiyasida emas, egasining Windows kompyuterida ishlaydi.

- **Bulut sessiyasida (Claude):** ssenariy (`*_script.txt`), storyboard (`storyboard_*.json`), kod tuzatish, push.
  Renderni bu yerda boshlamang — GPU yo'q, modellarni har safar qayta yuklash kerak, xotira/vaqt chegarasi bor.
  Faqat egasi aniq so'rasa bu yerda render qiling.
- **Egasining kompyuterida:** `git pull`, so'ng
  `.venv\Scripts\python.exe run_pipeline.py --name <nom> --photo photo.jpg`
  (avval `--voice-only` bilan talaffuzni eshitib tekshirish).
- **Xato chiqsa:** egasi xato matnini tashlaydi, Claude tuzatib push qiladi.

Yangi ssenariy yozganda storyboarddagi har bir `from`/`at` so'zi matnda borligini tekshiring;
TTS noto'g'ri o'qiydigan nomlarni talaffuz bo'yicha yozib, `replace` bilan subtitrda asliga qaytaring.
Javoblar o'zbek tilida.

## Ovoz (2026-11-14 dan)

Egasi keyingi videolar uchun o'z ovozining klonini tanladi: OmniVoice. Namuna (2026-11-14 kechqurun yangilandi) =
`ref2.wav`: egasi 3-video ssenariysini o'qigan yozuvning birinchi 8,5 soniyasi, nafasi `tools/debreath.py` bilan tozalangan.
Sabab: tozalangan namuna bilan model deyarli ikki barobar kam nafas tovushi qo'shadi; egasi eshitib shu variantni tanladi.
- Namuna fayllari repoda YO'Q (maxfiylik): `voice_samples/ref2.wav` + `voice_samples/ref2.txt` egasining kompyuterida turadi.
- Ishlatish: `run_pipeline.py --name <nom> --photo photo.jpg --my-voice voice_samples/ref2.wav`
  (`pip install omnivoice edge-tts` kerak; GPU bo'lmasa 40 s ovoz taxminan 7 daqiqa).
- Talaffuz uchun ssenariyda oʻ/gʻ `ʻ` belgisi bilan yoziladi.
- Yangi namuna tayyorlaganda uni avval `python tools/debreath.py xom.wav toza.wav` dan o'tkazing; ovoz jumlama-jumla yasaladi va chiqishi ham tozalanadi.

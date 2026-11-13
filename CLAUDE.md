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

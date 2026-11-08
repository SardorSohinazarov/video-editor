from PIL import Image, ImageDraw
import os

colors = [(220, 80, 80), (80, 150, 220), (90, 200, 120), (230, 190, 70)]
here = os.path.dirname(__file__)

for i, color in enumerate(colors, start=1):
    img = Image.new("RGB", (1600, 1200), color)
    draw = ImageDraw.Draw(img)
    draw.ellipse((600, 400, 1000, 800), fill=(255, 255, 255))
    draw.text((700, 580), f"RASM {i}", fill=(0, 0, 0))
    img.save(os.path.join(here, f"{i:02d}.jpg"), quality=90)

print("Test rasmlar tayyor")

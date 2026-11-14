import sys
from PIL import Image, ImageDraw, ImageFont, ImageChops, ImageFilter
W, H = 1080, 1920
OR = (255, 122, 26)
bg = Image.new("RGB", (W, H), (255, 255, 255))
glow = Image.new("RGB", (W, H), (255, 255, 255))
gd = ImageDraw.Draw(glow)
gd.ellipse((500, 420, 1500, 1500), fill=(255, 222, 196))
gd.ellipse((-500, 1000, 500, 1900), fill=(255, 226, 204))
bg = glow.filter(ImageFilter.GaussianBlur(120))
photo = Image.open(sys.argv[1]).convert("RGB")
sc = 1.36
ph = photo.resize((int(900 * sc), int(1200 * sc)), Image.LANCZOS)
x, y = (W - ph.width) // 2, 470
region = bg.crop((x, y, x + ph.width, y + ph.height)).convert("RGB")
bg.paste(ImageChops.multiply(region, ph), (x, y))  # fotoning oq foni gradientga singadi
d = ImageDraw.Draw(bg)
B = "LiberationSans-Bold.ttf"
d.text((W / 2, 335), "DASTURCHI", font=ImageFont.truetype(B, 176), fill=(22, 22, 28), anchor="mm")
d.rounded_rectangle((220, 445, 860, 595), 34, fill=OR)
d.text((W / 2, 522), "HAYOTI", font=ImageFont.truetype(B, 150), fill=(255, 255, 255), anchor="mm")
for (cx, cy, t) in [(150, 880, "IT"), (930, 960, "AI")]:
    d.rounded_rectangle((cx - 64, cy - 50, cx + 64, cy + 50), 50, fill=OR)
    d.text((cx, cy), t, font=ImageFont.truetype(B, 54), fill=(255, 255, 255), anchor="mm")
d.rounded_rectangle((62, 1442, 658, 1637), 26, fill=(250, 248, 246), outline=(225, 220, 215), width=2)
d.rectangle((62, 1472, 70, 1607), fill=OR)
d.text((104, 1470), "Sardor", font=ImageFont.truetype(B, 66), fill=(22, 22, 28))
d.text((106, 1556), "> dasturchi_", font=ImageFont.truetype("DejaVuSansMono-Bold.ttf", 40), fill=OR)
bg.save(sys.argv[2], quality=90)

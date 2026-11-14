"""3-video ("Ovozingni klonla") muqovasi. Muhim: Instagram profil setkasi 3:4 qilib o'rtadan kesadi,
shuning uchun matn va kartochka y=240..1680 oralig'ida turishi kerak."""
import sys
from PIL import Image, ImageDraw, ImageFont, ImageChops, ImageFilter, ImageOps
W, H = 1080, 1920
OR = (255, 122, 26)
glow = Image.new("RGB", (W, H), (255, 255, 255))
gd = ImageDraw.Draw(glow)
gd.ellipse((-400, 500, 600, 1500), fill=(255, 222, 196))
gd.ellipse((600, 1100, 1500, 1900), fill=(255, 226, 204))
bg = glow.filter(ImageFilter.GaussianBlur(120))
photo = Image.open(sys.argv[1]).convert("RGB")

def put(scale, x, y, ghost=False):
    ph = photo.resize((int(900 * scale), int(1200 * scale)), Image.LANCZOS)
    if ghost:  # "klon": to'q sariq tusli, och nusxa
        g = ImageOps.colorize(ImageOps.grayscale(ph), black=(200, 90, 10), white=(255, 255, 255))
        ph = Image.blend(Image.new("RGB", ph.size, (255, 255, 255)), g, 0.55)
    box = (max(x, 0), max(y, 0), min(x + ph.width, W), min(y + ph.height, H))
    part = ph.crop((box[0] - x, box[1] - y, box[2] - x, box[3] - y))
    bg.paste(ImageChops.multiply(bg.crop(box), part), box[:2])

put(1.05, 420, 640, ghost=True)    # orqadagi klon
put(1.2, -190, 462)                # asl
d = ImageDraw.Draw(bg)
B = "LiberationSans-Bold.ttf"
d.text((W / 2, 345), "OVOZINGNI", font=ImageFont.truetype(B, 150), fill=(22, 22, 28), anchor="mm")
d.rounded_rectangle((220, 455, 860, 605), 34, fill=OR)
d.text((W / 2, 532), "KLONLA", font=ImageFont.truetype(B, 146), fill=(255, 255, 255), anchor="mm")
d.rounded_rectangle((700, 655, 1010, 755), 50, fill=OR)
d.text((855, 705), "3 qadam", font=ImageFont.truetype(B, 56), fill=(255, 255, 255), anchor="mm")
d.rounded_rectangle((62, 1440, 760, 1635), 26, fill=(250, 248, 246), outline=(225, 220, 215), width=2)
d.rectangle((62, 1470, 70, 1605), fill=OR)
d.text((104, 1466), "10 soniya ovoz", font=ImageFont.truetype(B, 66), fill=(22, 22, 28))
d.text((106, 1554), "> bepul, ochiq kod_", font=ImageFont.truetype("DejaVuSansMono-Bold.ttf", 40), fill=OR)
bg.save(sys.argv[2], quality=92)

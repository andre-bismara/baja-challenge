"""Draws the original BAJA CHALLENGE icon (sunset, dune and wheel)."""
import sys
from PIL import Image, ImageDraw

im = Image.new("RGBA", (1024, 1024), (0, 0, 0, 0))
d = ImageDraw.Draw(im)
d.rounded_rectangle((40, 40, 984, 984), 200, fill=(235, 120, 30, 255))
d.ellipse((300, 150, 724, 574), fill=(255, 215, 90, 255))
d.polygon([(40, 700), (360, 470), (620, 640), (820, 540), (984, 640), (984, 800), (40, 800)], fill=(150, 85, 55, 255))
d.rounded_rectangle((40, 720, 984, 984), 200, fill=(70, 45, 35, 255))
d.rectangle((40, 720, 984, 800), fill=(70, 45, 35, 255))
d.ellipse((312, 500, 712, 900), fill=(25, 25, 28, 255))
d.ellipse((432, 620, 592, 780), fill=(200, 200, 205, 255))
d.ellipse((482, 670, 542, 730), fill=(60, 60, 66, 255))
for tam, nome in ((256, "icone.ico"), (1024, "icone.icns")):
    im.resize((tam, tam), Image.LANCZOS).save(f"{sys.argv[1]}/{nome}")

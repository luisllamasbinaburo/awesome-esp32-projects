"""Turn a project's demo image into a light animated tile for the gallery (needs Pillow)."""
from pathlib import Path
from PIL import Image, ImageChops, ImageDraw, ImageEnhance, ImageFilter

W, H = 336, 210
STEP = 125          # ms between frames
WHOLE, CUT = 8200, 6000   # loops up to WHOLE ms are kept complete, longer ones are cut
# "fill" covers the tile, "plain" keeps the picture as it is. Anything else has its background removed.
HEAVY = {"ESP32-Kaleidoscope"}
FILL = {"ESP32_Faces", "ESP32-ParticleFaces", "ESP32-Render3D"}
PLAIN = {"ESP32-HammockRocker", "ESP32-Planetarium", "ESP32-TicTacToe", "ESP32-VideoStreaming",
         "ESP32-PromptMacropad", "Arduino-TideLife", "ESP32-AgentInbox", "M5Paper-Atlas", "M5Paper-Islet", "M5Paper-Herbario",
         "M5Paper-Starfield", "ESP32-Petuino"}
# Devices that move around inside the picture need a new cut-out for every frame
MOVING = {"ESP32-RobotArm", "ESP32-VerletRope", "ESP32-Wireframe", "ESP32-Particles", "ESP32-Sand",
          "ESP32-LightSaber", "ESP32-Fire", "ESP32-SnowGlobe", "ESP32-Slime", "ESP32-Clothes", "ESP32-Maze"}


def rounded(size, radius):
    big = Image.new("L", (size[0] * 4, size[1] * 4), 0)
    ImageDraw.Draw(big).rounded_rectangle((0, 0, size[0] * 4 - 1, size[1] * 4 - 1), radius * 4, fill=255)
    return big.resize(size, Image.LANCZOS)


def frames(path):
    im = Image.open(path)
    lengths = []
    for i in range(getattr(im, "n_frames", 1)):
        im.seek(i)
        lengths.append(int(im.info.get("duration") or 100))
    pics, times = [], []
    if sum(lengths) / len(lengths) > 300:   # slides and e-paper screens: keep every picture
        for i, ms in enumerate(lengths[:45]):
            im.seek(i)
            pics.append(im.convert("RGB"))
            times.append(min(ms, 1000))
        return pics, times
    total = sum(lengths)
    i, start = 0, 0
    for t in range(0, total if total <= WHOLE else CUT, STEP):
        while i + 1 < len(lengths) and start + lengths[i] <= t:
            start += lengths[i]
            i += 1
        im.seek(i)
        pics.append(im.convert("RGB"))
        times.append(STEP)
    return pics, times


def cutout(im):
    key = (1, 254, 3)
    work = im.copy()
    w, h = im.size
    for p in ((0, 0), (w - 1, 0), (0, h - 1), (w - 1, h - 1)):
        if work.getpixel(p) != key:
            ImageDraw.floodfill(work, p, key, thresh=40)
    diff = ImageChops.difference(work, Image.new("RGB", im.size, key)).convert("L").point(lambda v: 255 if v else 0)
    return diff.filter(ImageFilter.MinFilter(3)).filter(ImageFilter.GaussianBlur(.6))


def tile(name, source, target):
    pics, times = frames(source)
    w, h = pics[0].size
    if name in FILL:
        k = max(W / w, H / h)
    else:
        k = min((W - 28) / w, (H - 16) / h)
    size = (round(w * k), round(h * k))
    x, y = (W - size[0]) // 2, (H - size[1]) // 2
    def shape(small):
        if name in FILL:
            return Image.new("L", size, 255)
        return rounded(size, 8) if name in PLAIN else cutout(small)

    # Blurred, darkened copy of the device behind the device itself
    night = (18, 22, 32)
    mid = pics[len(pics) // 2].resize(size, Image.LANCZOS)
    back = Image.new("RGB", size, night)
    back.paste(mid, (0, 0), shape(mid))
    k = max(W / size[0], H / size[1]) * 1.15
    back = back.resize((round(size[0] * k), round(size[1] * k)))
    left, top = (back.width - W) // 2, (back.height - H) // 2
    back = back.crop((left, top, left + W, top + H)).filter(ImageFilter.GaussianBlur(26))
    back = ImageEnhance.Brightness(ImageEnhance.Color(back).enhance(1.2)).enhance(.42)
    back = ImageChops.lighter(back, Image.new("RGB", (W, H), night))
    corners, mask, out = rounded((W, H), 12), None, []
    for p in pics:
        small = p.resize(size, Image.LANCZOS)
        if mask is None or name in MOVING:
            mask = shape(small)
        f = back.copy()
        f.paste(small, (x, y), mask)
        f.putalpha(corners)
        out.append(f)
    Path(target).parent.mkdir(parents=True, exist_ok=True)
    out[0].save(target, save_all=True, append_images=out[1:], duration=times, loop=0, quality=30 if name in HEAVY else 46, method=4)

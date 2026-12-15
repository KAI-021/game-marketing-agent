import io
import textwrap

from PIL import Image, ImageDraw, ImageFont


def motif(draw, shot, ink):
    if shot == 1:
        for x in (207, 425):
            draw.line((x, 265, x + 88, 265, x + 44, 337, x + 88, 410, x, 410, x + 44, 337, x, 265),
                      fill=ink, width=4, joint="curve")
        return
    if shot == 2:
        draw.rounded_rectangle((245, 255, 475, 552), radius=14, outline=ink, width=4)
        draw.line((282, 318, 436, 318), fill=ink, width=4)
        draw.line((282, 365, 410, 365), fill=ink, width=4)
        draw.line((282, 412, 436, 412), fill=ink, width=4)
        draw.line((282, 460, 384, 460), fill=ink, width=4)
        return
    if shot == 3:
        draw.line((230, 498, 360, 370, 490, 257), fill=ink, width=5)
        draw.line((360, 370, 488, 469), fill=ink, width=5)
        for x, y in ((230, 498), (488, 469), (490, 257)):
            draw.ellipse((x - 13, y - 13, x + 13, y + 13), fill=ink)
        return
    if shot == 4:
        draw.rounded_rectangle((266, 230, 454, 545), radius=70, outline=ink, width=4)
        draw.rectangle((296, 319, 424, 542), outline=ink, width=3)
        draw.ellipse((391, 418, 406, 433), fill=ink)
        return
    if shot == 5:
        draw.ellipse((193, 299, 412, 515), outline=ink, width=4)
        draw.ellipse((309, 299, 527, 515), outline=ink, width=4)
        draw.line((360, 273, 360, 542), fill=ink, width=3)
        return
    draw.rounded_rectangle((258, 289, 462, 493), radius=42, outline=ink, width=3)
    font = ImageFont.load_default(size=136)
    draw.text((360, 382), "?", fill=ink, font=font, anchor="mm")


def card(title, shot, total, detail=""):
    image = Image.new("RGB", (720, 1280), "#17191d")
    draw = ImageDraw.Draw(image)
    label = ImageFont.load_default(size=20)
    heading = ImageFont.load_default(size=63)
    deck = ImageFont.load_default(size=25)
    accent = "#f3c77c"
    light = "#faf5e7"
    dim = "#c1b7a5"
    draw.rectangle((42, 40, 677, 1239), outline="#34333b", width=2)
    draw.text((72, 88), title.upper()[:42], fill=accent, font=label)
    draw.line((72, 146, 648, 146), fill="#a88a58", width=2)
    shift = [0, 34, -21, 15, -34][(shot - 1) % 5]
    for i in range(5):
        margin = i * 19
        x = 174 + margin + shift
        y = 224 + margin
        draw.rounded_rectangle((x, y, 546 - margin + shift, 584 - margin),
                               radius=46 - i * 3, outline="#403a38" if i else "#736249", width=2)
    motif(draw, shot, accent)
    for i in range(total):
        left = 72 + i * 38
        draw.line((left, 634, left + 29, 634), fill=accent if i < shot else "#514940", width=4)
    notes = "\n".join(textwrap.wrap(detail or "Game brief", width=19)[:4])
    draw.multiline_text((70, 680), notes, fill=light, font=heading, spacing=4)
    draw.text((72, 1010), "EDITORIAL ILLUSTRATION", fill=dim, font=label)
    draw.text((72, 1043), "AI narration", fill=dim, font=deck)
    stream = io.BytesIO()
    image.save(stream, format="PNG")
    return stream.getvalue()


def make_cards(scenes, game_name):
    result = {}
    for index, scene in enumerate(sorted(scenes, key=lambda row: row["order"]), 1):
        name = f"Editorial card {scene['scene']}"
        heading = (scene.get("card_title") or scene.get("subtitle") or "Game brief").strip()
        result[name] = card(game_name, index, len(scenes), heading)
    return result

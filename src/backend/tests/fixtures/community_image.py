from io import BytesIO

from PIL import Image


def encoded_image(format="PNG", *, animation=False):
    output = BytesIO()
    image = Image.new("RGBA" if format != "JPEG" else "RGB", (12, 8), (200, 10, 20))
    exif = Image.Exif()
    exif[270] = "private description"
    exif[274] = 6
    options = {"exif": exif} if format != "GIF" else {}
    if animation:
        options.update(
            save_all=True,
            append_images=[Image.new("RGBA", (12, 8), "blue")],
            duration=[80, 120],
            loop=2,
        )
    image.save(output, format, **options)
    return output.getvalue()

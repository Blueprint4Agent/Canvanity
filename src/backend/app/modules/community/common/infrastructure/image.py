from collections.abc import AsyncIterable
from io import BytesIO

from PIL import Image, ImageOps, UnidentifiedImageError
from starlette.concurrency import run_in_threadpool

from app.common.community_errors import AssetErrorCode
from app.common.domain.community.asset_limits import MAX_IMAGE_BYTES
from app.modules.community.common.domain.image import ImageEncoder, NormalizedImage
from app.modules.community.common.exceptions import AssetException

MAX_IMAGE_PIXELS = 16_000_000
MAX_IMAGE_FRAMES = 100


def normalize_canvas_image(data: bytes) -> NormalizedImage:
    try:
        with Image.open(BytesIO(data), formats=["PNG", "JPEG", "WEBP", "GIF"]) as source:
            count = getattr(source, "n_frames", 1)
            if (
                not 1 <= count <= MAX_IMAGE_FRAMES
                or source.width * source.height * count > MAX_IMAGE_PIXELS
            ):
                raise ValueError("image bound")
            frames, durations = [], []
            for index in range(count):
                source.seek(index)
                source.load()
                frame = ImageOps.exif_transpose(source).convert("RGBA")
                frame.info.clear()
                frames.append(frame)
                durations.append(max(20, min(10_000, int(source.info.get("duration", 100)))))
            output = BytesIO()
            options = {"quality": 85, "exif": b"", "xmp": b"", "icc_profile": b""}
            if count > 1:
                options.update(
                    save_all=True,
                    append_images=frames[1:],
                    duration=durations,
                    loop=int(source.info.get("loop", 0)),
                )
            frames[0].save(output, "WEBP", **options)
            encoded = output.getvalue()
            if len(encoded) > MAX_IMAGE_BYTES:
                raise AssetException(AssetErrorCode.TOO_LARGE)
            # Encoders may merge identical animation frames; report the actual normalized file.
            with Image.open(BytesIO(encoded)) as normalized:
                return NormalizedImage(
                    encoded, normalized.width, normalized.height, getattr(normalized, "n_frames", 1)
                )
    except (
        TypeError,
        OverflowError,
        ValueError,
        OSError,
        SyntaxError,
        EOFError,
        UnidentifiedImageError,
        Image.DecompressionBombError,
        Image.DecompressionBombWarning,
    ):
        raise AssetException(AssetErrorCode.INVALID_IMAGE) from None


class WebPImageEncoder(ImageEncoder):
    async def encode(self, chunks: AsyncIterable[bytes]) -> NormalizedImage:
        data = bytearray()
        async for chunk in chunks:
            if len(data) + len(chunk) > MAX_IMAGE_BYTES:
                raise AssetException(AssetErrorCode.TOO_LARGE)
            data.extend(chunk)
        return await run_in_threadpool(normalize_canvas_image, bytes(data))

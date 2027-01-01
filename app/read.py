"""From a photo to pieces of text. The reader is a small neural network that runs on this computer. Nothing is sent anywhere."""
import io, threading
from PIL import Image, ImageFilter, ImageOps, UnidentifiedImageError

MOST = 12_000_000; Image.MAX_IMAGE_PIXELS = 80_000_000


class NotRead(ValueError): pass


def tidy(data: bytes) -> tuple[bytes, tuple[int, int]]:
    """Turns the photo the right way up, makes it smaller, and drops what the phone wrote into it, such as the place."""
    if len(data) > MOST: raise NotRead("This photo is too large. Up to 12 MB is fine")
    try:
        im = Image.open(io.BytesIO(data))
        if im.format not in ("JPEG", "PNG", "WEBP"): raise NotRead("Please use a JPG, PNG or WEBP photo")
        im = ImageOps.exif_transpose(im).convert("RGB")
    except NotRead: raise
    except (UnidentifiedImageError, OSError, ValueError, Image.DecompressionBombError, SyntaxError): raise NotRead("This is not a photo that can be opened")
    if min(im.size) < 150: raise NotRead("This photo is too small to read")
    im.thumbnail((1800, 1800)); out = io.BytesIO(); im.save(out, "JPEG", quality=85); return out.getvalue(), im.size


class Reader:
    def __init__(self): self.engine, self.lock = None, threading.Lock()
    def __call__(self, photo: bytes) -> list[dict]:
        """Each piece: its text, its four corners and how sure the reader is (0 to 1)."""
        import numpy
        with self.lock:  # one photo at a time keeps the memory small
            if not self.engine:
                import logging
                from rapidocr import RapidOCR
                self.engine = RapidOCR(); logging.getLogger("RapidOCR").setLevel(logging.ERROR)
            im = Image.open(io.BytesIO(photo)).convert("RGB"); first = self.pieces(self.engine(numpy.asarray(im)[:, :, ::-1]))
            if sum(p["sure"] < .88 for p in first) <= len(first) * .2 and first: return first
            # Faint or grainy: a second try, smoother and with more contrast. The surer one is kept.
            strong = ImageOps.autocontrast(im.convert("L").filter(ImageFilter.GaussianBlur(1.2)), cutoff=(1, 40)).convert("RGB"); return max(first, self.pieces(self.engine(numpy.asarray(strong)[:, :, ::-1])), key=weight)
    @staticmethod
    def pieces(r) -> list[dict]:
        if r.boxes is None: return []
        return [{"text": str(t).strip(), "box": [[round(float(x)), round(float(y))] for x, y in b], "sure": round(float(s), 3)} for b, t, s in zip(r.boxes, r.txts, r.scores) if str(t).strip()]


def weight(pieces: list[dict]) -> float:
    """How much was read well. Each letter counts, and doubtful pieces count against."""
    return sum(len(p["text"]) * (p["sure"] - .7) for p in pieces)

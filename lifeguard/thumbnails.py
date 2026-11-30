"""Local portrait thumbnail loading and bounded caching for the pool scene."""

from collections import OrderedDict
from pathlib import Path

from PIL import Image, ImageDraw, ImageOps, ImageTk, UnidentifiedImageError


class ThumbnailCache:
    """Cache cropped local portraits and their Tk wrappers by file revision."""

    MAX_ENTRIES = 64

    def __init__(self):
        self._thumbnails = OrderedDict()
        self._photos = OrderedDict()

    @staticmethod
    def _key(path, size):
        if not path:
            return None
        try:
            source = Path(path)
            stat = source.stat()
        except (OSError, TypeError, ValueError):
            return None
        return (
            str(source.resolve()),
            stat.st_mtime_ns,
            stat.st_size,
            tuple(size),
        )

    def get_thumbnail(self, path, size=(48, 48)):
        """Return a circular RGBA thumbnail, or None for absent/unreadable files."""
        key = self._key(path, size)
        if key is None:
            return None
        if key in self._thumbnails:
            self._thumbnails.move_to_end(key)
            return self._thumbnails[key]
        try:
            with Image.open(key[0]) as source:
                thumbnail = ImageOps.fit(
                    source.convert("RGB"),
                    tuple(size),
                    method=Image.Resampling.LANCZOS,
                ).convert("RGBA")
            mask = Image.new("L", tuple(size), 0)
            ImageDraw.Draw(mask).ellipse(
                (0, 0, size[0] - 1, size[1] - 1),
                fill=255,
            )
            thumbnail.putalpha(mask)
        except (OSError, ValueError, UnidentifiedImageError):
            return None
        self._remember(self._thumbnails, key, thumbnail)
        return thumbnail

    def get_photo(self, master, path, size=(48, 48)):
        """Return a cached Tk-compatible portrait image for use on a Canvas."""
        key = self._key(path, size)
        if key is None:
            return None
        thumbnail = self.get_thumbnail(path, size)
        if thumbnail is None:
            return None
        if key not in self._photos:
            self._remember(
                self._photos,
                key,
                ImageTk.PhotoImage(thumbnail, master=master),
            )
        else:
            self._photos.move_to_end(key)
        return self._photos[key]

    def _remember(self, cache, key, value):
        cache[key] = value
        cache.move_to_end(key)
        while len(cache) > self.MAX_ENTRIES:
            cache.popitem(last=False)


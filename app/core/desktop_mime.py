"""Small media header detector used in place of AstrBot media_utils."""
MEDIA_MIME_EXTENSIONS={'image/jpeg':'.jpg','video/mp4':'.mp4','video/webm':'.webm','audio/mpeg':'.mp3'}
def detect_image_mime_type(buf, default_mime_type=None):
    for tag, mime in [(b'\xff\xd8\xff','jpeg'),(b'\x89PNG','png'),(b'GIF8','gif'),(b'BM','bmp')]:
        if buf.startswith(tag): return 'image/'+mime
    if buf.startswith(b'RIFF') and buf[8:12]==b'WEBP': return 'image/webp'
    if buf[4:12] in (b'ftypavif',b'ftypavis'): return 'image/avif'
    return default_mime_type

import io
import re
import uuid
import warnings
from pathlib import Path

from PIL import Image, ImageOps, UnidentifiedImageError
from sqlalchemy.orm import Session

from ..config import settings
from ..errors import fail
from ..models.core import Photo
from ..models.registration import PhotoCrop, PhotoFile


def file_path(key: str) -> Path:
    if not re.fullmatch(r"[a-f0-9]{32}\.jpg", key):
        raise ValueError("无效图片存储标识")
    root = Path(settings.photo_directory).resolve()
    root.mkdir(parents=True, exist_ok=True)
    return root / key


def save_image(image: Image.Image, files: list[str]) -> str:
    key = uuid.uuid4().hex + ".jpg"
    files.append(key)
    # 不传递原图 EXIF、GPS 和其他元数据。
    image.save(file_path(key), format="JPEG", quality=90)
    return key


def cleanup(files: list[str]):
    for key in files:
        file_path(key).unlink(missing_ok=True)


def upload(db: Session, household_id: uuid.UUID, data: bytes) -> dict:
    if not data or len(data) > settings.max_photo_bytes:
        fail(413, "INVALID_REQUEST", "照片为空或超过上传大小限制")
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            with Image.open(io.BytesIO(data)) as original:
                if original.format not in {"JPEG", "PNG", "WEBP"}:
                    fail(400, "INVALID_REQUEST", "目前支持 JPEG、PNG 和 WebP 照片")
                if original.width * original.height > settings.max_photo_pixels:
                    fail(400, "INVALID_REQUEST", "照片像素过大，请压缩后上传")
                image = ImageOps.exif_transpose(original).convert("RGBA")
                background = Image.new("RGB", image.size, "white")
                background.paste(image, mask=image.getchannel("A"))
                background.thumbnail((2048, 2048))
    except (UnidentifiedImageError, OSError, ValueError, Image.DecompressionBombError, Image.DecompressionBombWarning):
        fail(400, "INVALID_REQUEST", "无法读取照片，请选择有效的 JPEG、PNG 或 WebP")
    files = []
    try:
        key = save_image(background, files)
        photo = Photo(id=uuid.uuid4(), household_id=household_id)
        photo.url = f"/api/v1/photos/{photo.id}/content"
        db.add(photo)
        db.flush()
        meta = PhotoFile(photo_id=photo.id, storage_key=key, width=background.width,
                         height=background.height, byte_size=file_path(key).stat().st_size)
        db.add(meta)
        db.commit()
        return photo_out(photo, meta)
    except Exception:
        db.rollback()
        cleanup(files)
        raise


def get_photo(db: Session, household_id: uuid.UUID, photo_id: uuid.UUID):
    photo = db.get(Photo, photo_id)
    meta = db.get(PhotoFile, photo_id)
    if photo is None or photo.household_id != household_id or meta is None:
        fail(404, "NOT_FOUND", "照片不存在")
    return photo, meta


def photo_out(photo, meta):
    return {"id": str(photo.id), "url": photo.url, "width": meta.width,
            "height": meta.height, "byte_size": meta.byte_size}


def crop(db: Session, household_id: uuid.UUID, photo_id: uuid.UUID, bbox, files: list[str]):
    photo, meta = get_photo(db, household_id, photo_id)
    source = file_path(meta.storage_key)
    if not source.is_file():
        fail(404, "NOT_FOUND", "照片文件不存在")
    l, t, r, b = bbox
    with Image.open(source) as image:
        left, top = int(l * image.width), int(t * image.height)
        right, bottom = max(left + 1, round(r * image.width)), max(top + 1, round(b * image.height))
        cropped = image.crop((left, top, min(right, image.width), min(bottom, image.height)))
        cropped.thumbnail((512, 512))
        key = save_image(cropped, files)
        result = PhotoCrop(id=uuid.uuid4(), household_id=household_id, photo_id=photo.id,
                           storage_key=key, bbox=list(bbox), width=cropped.width, height=cropped.height)
    db.add(result)
    db.flush()
    return result


def crop_out(crop):
    return {"id": str(crop.id), "photo_id": str(crop.photo_id), "bbox": crop.bbox,
            "url": f"/api/v1/photo-crops/{crop.id}/content", "width": crop.width, "height": crop.height}


def validate_avatar(db: Session, household_id: uuid.UUID, url: str | None):
    if not url or not url.startswith(("/api/v1/photos/", "/api/v1/photo-crops/")):
        return
    match = re.fullmatch(r"/api/v1/(photos|photo-crops)/([0-9a-f-]{36})/content", url)
    if not match:
        fail(400, "INVALID_REQUEST", "头像地址无效")
    try:
        identifier = uuid.UUID(match[2])
    except ValueError:
        fail(400, "INVALID_REQUEST", "头像地址无效")
    if match[1] == "photos":
        get_photo(db, household_id, identifier)
    else:
        crop = db.get(PhotoCrop, identifier)
        if crop is None or crop.household_id != household_id:
            fail(404, "NOT_FOUND", "头像不存在")

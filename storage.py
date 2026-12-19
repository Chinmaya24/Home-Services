"""
Persistent image storage helper supporting Supabase Storage (production)
and local filesystem fallback (development/testing).

All Supabase credentials remain strictly on the backend.
"""

import io
import os
import uuid
import mimetypes
import requests
from PIL import Image, UnidentifiedImageError
from werkzeug.utils import secure_filename

ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'gif'}
PRIVATE_PREFIX = 'private://'


def is_supabase_storage_configured():
    """Return True when Supabase Storage environment variables are configured."""
    return bool(
        os.getenv('SUPABASE_URL', '').strip()
        and os.getenv('SUPABASE_SERVICE_ROLE_KEY', '').strip()
    )


def allowed_file(filename):
    """Check whether filename has an allowed image extension."""
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS


def validate_image_file(file_storage):
    """
    Validate an uploaded Werkzeug FileStorage object as a real image.

    Returns:
        tuple[bytes, str, str]: (raw_bytes, safe_filename, content_type)
    Raises:
        ValueError: If file is missing, invalid extension, or corrupted/non-image.
    """
    if not file_storage or not file_storage.filename:
        raise ValueError("No image file selected.")

    original_name = secure_filename(file_storage.filename)
    if not original_name or not allowed_file(original_name):
        raise ValueError("Unsupported file type. Allowed types: PNG, JPG, JPEG, GIF.")

    raw_bytes = file_storage.read()
    if not raw_bytes:
        raise ValueError("Uploaded file is empty.")

    try:
        with Image.open(io.BytesIO(raw_bytes)) as img:
            img.verify()
    except (UnidentifiedImageError, OSError, SyntaxError) as exc:
        raise ValueError("Invalid or corrupted image file.") from exc

    content_type = (
        file_storage.mimetype
        or mimetypes.guess_type(original_name)[0]
        or 'application/octet-stream'
    )
    return raw_bytes, original_name, content_type


def _supabase_headers(content_type=None):
    key = os.getenv('SUPABASE_SERVICE_ROLE_KEY', '').strip()
    headers = {
        'Authorization': f'Bearer {key}',
        'apikey': key,
    }
    if content_type:
        headers['Content-Type'] = content_type
    return headers


def upload_image(
    file_storage,
    category,
    owner_id,
    is_private=False,
    local_base_dir='static/uploads',
    private_local_dir='instance/private_uploads',
):
    """
    Validate and persist an uploaded image.

    Args:
        file_storage: Werkzeug FileStorage from request.files
        category: Subfolder/prefix ('portfolio', 'works', 'problems')
        owner_id: User ID for namespacing
        is_private: If True, uploads to the private bucket and returns a
            'private://<object_path>' reference instead of a public URL.
        local_base_dir: Base directory for public local development fallback.
        private_local_dir: Base directory (outside static/) for private local fallback.

    Returns:
        str: Public URL, 'private://<object_path>', or local filename.
    """
    raw_bytes, safe_name, content_type = validate_image_file(file_storage)
    unique_name = f"{uuid.uuid4().hex}_{safe_name}"

    if is_supabase_storage_configured():
        supabase_url = os.getenv('SUPABASE_URL', '').strip().rstrip('/')
        bucket = (
            os.getenv('SUPABASE_PRIVATE_BUCKET', 'problem-images').strip()
            if is_private
            else os.getenv('SUPABASE_PUBLIC_BUCKET', 'portfolio-images').strip()
        )
        object_path = f"{category}/{owner_id}/{unique_name}"
        upload_url = f"{supabase_url}/storage/v1/object/{bucket}/{object_path}"

        headers = _supabase_headers(content_type=content_type)
        headers['x-upsert'] = 'true'

        resp = requests.post(upload_url, headers=headers, data=raw_bytes, timeout=20)
        if not resp.ok:
            raise RuntimeError(f"Supabase Storage upload failed ({resp.status_code}).")

        if is_private:
            return f"{PRIVATE_PREFIX}{object_path}"
        return f"{supabase_url}/storage/v1/object/public/{bucket}/{object_path}"

    # Local filesystem fallback for development/testing
    base_dir = private_local_dir if is_private else local_base_dir
    target_dir = os.path.join(base_dir, category)
    os.makedirs(target_dir, exist_ok=True)
    local_path = os.path.join(target_dir, unique_name)
    with open(local_path, 'wb') as f:
        f.write(raw_bytes)
    return unique_name


def get_private_image_signed_url(stored_value, expires_in=300):
    """
    Generate a short-lived signed URL for a private Supabase Storage object.

    Returns None if stored_value is not a private Supabase reference.
    """
    if not stored_value or not stored_value.startswith(PRIVATE_PREFIX):
        return None
    if not is_supabase_storage_configured():
        raise RuntimeError("Supabase Storage is not configured for private image access.")

    supabase_url = os.getenv('SUPABASE_URL', '').strip().rstrip('/')
    bucket = os.getenv('SUPABASE_PRIVATE_BUCKET', 'problem-images').strip()
    object_path = stored_value[len(PRIVATE_PREFIX):]

    sign_url = f"{supabase_url}/storage/v1/object/sign/{bucket}/{object_path}"
    resp = requests.post(
        sign_url,
        headers=_supabase_headers(content_type='application/json'),
        json={'expiresIn': expires_in},
        timeout=15,
    )
    if not resp.ok:
        raise RuntimeError(f"Failed to create signed URL ({resp.status_code}).")

    data = resp.json()
    signed_path = data.get('signedURL') or data.get('signedUrl')
    if not signed_path:
        raise RuntimeError("Supabase Storage did not return a signed URL.")
    if signed_path.startswith('http://') or signed_path.startswith('https://'):
        return signed_path
    if not signed_path.startswith('/'):
        signed_path = f"/{signed_path}"
    return f"{supabase_url}/storage/v1{signed_path}"

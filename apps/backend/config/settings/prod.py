from .base import *  # noqa: F403
from .base import INTERNAL_TOKEN, SECRET_KEY, env_bool, require_secret

DEBUG = False
SESSION_COOKIE_SECURE = env_bool("DJANGO_SECURE_COOKIES", False)
CSRF_COOKIE_SECURE = SESSION_COOKIE_SECURE

require_secret("DJANGO_SECRET_KEY", SECRET_KEY, min_length=32)
require_secret("INTERNAL_TOKEN", INTERNAL_TOKEN)

from .base import *  # noqa: F403
from .base import AGENT_SERVICES, SECRET_KEY, TTS_TOKEN, env_bool, require_secret

DEBUG = False
SESSION_COOKIE_SECURE = env_bool("DJANGO_SECURE_COOKIES", False)
CSRF_COOKIE_SECURE = SESSION_COOKIE_SECURE

require_secret("DJANGO_SECRET_KEY", SECRET_KEY, min_length=32)
for _agent in AGENT_SERVICES.values():
    require_secret(_agent["token_env"], _agent["token"])
require_secret("TTS_TOKEN", TTS_TOKEN)

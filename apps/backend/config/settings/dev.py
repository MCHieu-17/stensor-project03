import warnings

from .base import *  # noqa: F403

DEBUG = True
# whitenoise warns when `collectstatic` has not run; irrelevant for local development.
warnings.filterwarnings("ignore", message="No directory at", module="django.core.handlers.base")

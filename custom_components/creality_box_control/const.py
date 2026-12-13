"""Constants for creality_box_control."""

from datetime import timedelta
from logging import Logger, getLogger
from typing import Final

LOGGER: Final[Logger] = getLogger(__package__)

DOMAIN: Final = "creality_box_control"
DEFAULT_PORT: Final = 81
REQUEST_TIMEOUT_SECONDS: Final = 10
DEFAULT_SCAN_INTERVAL: Final = timedelta(seconds=10)
CONNECTED_STATE: Final = 1

PRINT_PAUSE: Final = "print_pause"
PRINT_RESUME: Final = "print_resume"
PRINT_STOP: Final = "print_stop"

DOCUMENTATION_URL: Final = "https://github.com/pcartwright81/creality_box_control"

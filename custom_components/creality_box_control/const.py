"""Constants for creality_box_control."""

from logging import Logger, getLogger

LOGGER: Logger = getLogger(__package__)

DOMAIN = "creality_box_control"
DEFAULT_PORT = 81
REQUEST_TIMEOUT_SECONDS = 10
PRINT_PAUSE = "print_pause"
PRINT_RESUME = "print_resume"
PRINT_STOP = "print_stop"

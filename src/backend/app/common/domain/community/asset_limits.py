"""Image and multipart limits shared by request handling and image processing."""

MAX_IMAGE_BYTES = 8 * 1024 * 1024
MAX_BOARD_MEDIA_REQUEST_BYTES = MAX_IMAGE_BYTES + 64 * 1024

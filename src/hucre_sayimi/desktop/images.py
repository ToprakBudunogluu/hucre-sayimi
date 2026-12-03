import numpy as np
import tifffile
from PySide6.QtCore import QRect, Qt
from PySide6.QtGui import QImage, QPainter
from PySide6.QtWidgets import QVBoxLayout, QWidget
from skimage.segmentation import find_boundaries

from ..pipeline import FINAL_PARAMS, normalize


def read_image(path):
    image = tifffile.imread(path)
    if image.ndim != 2 or not image.size or image.dtype.kind not in "uif":
        raise ValueError("Tek kanallı, iki boyutlu bir TIFF görüntüsü seçin.")
    if not np.isfinite(image).all():
        raise ValueError("Görüntü sonlu olmayan piksel değerleri içeriyor.")
    return image


def preview_pixels(image):
    normalized = normalize(image, FINAL_PARAMS["norm_low"], FINAL_PARAMS["norm_high"])
    return np.ascontiguousarray(np.rint(normalized * 255), dtype=np.uint8)


def render_image(pixels):
    height, width = pixels.shape[:2]
    image_format = (
        QImage.Format.Format_Grayscale8 if pixels.ndim == 2 else QImage.Format.Format_RGB888
    )
    return QImage(pixels.data, width, height, pixels.strides[0], image_format).copy()


def render_boundaries(preview, labels, color=(86, 235, 177)):
    overlay = np.repeat(preview[..., None], 3, axis=2)
    overlay[find_boundaries(labels, mode="inner")] = color
    return render_image(overlay)


class ImagePanel(QWidget):
    def __init__(self, placeholder):
        super().__init__()
        self.placeholder = placeholder
        self.image = QImage()
        self.setMinimumSize(250, 220)

    def set_image(self, image):
        self.image = image
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.fillRect(self.rect(), self.palette().base())
        if self.image.isNull():
            painter.setPen(self.palette().text().color())
            painter.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, self.placeholder)
            return

        size = self.image.size().scaled(self.size(), Qt.AspectRatioMode.KeepAspectRatio)
        target = QRect((self.width() - size.width()) // 2,
                       (self.height() - size.height()) // 2, size.width(), size.height())
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        painter.drawImage(target, self.image)


def image_column(title, panel):
    container = QWidget()
    layout = QVBoxLayout(container)
    layout.setContentsMargins(0, 0, 0, 0)
    layout.addWidget(title)
    layout.addWidget(panel, 1)
    return container

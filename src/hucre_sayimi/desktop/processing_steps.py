from dataclasses import dataclass

import numpy as np
from PySide6.QtGui import QImage
from PySide6.QtWidgets import QHBoxLayout, QLabel, QListWidget, QVBoxLayout, QWidget

from .images import ImagePanel, render_image
from .workspace_ui import CANVAS_COLOR, MUTED_COLOR


@dataclass(frozen=True)
class ProcessingStep:
    title: str
    description: str
    image: QImage


def render_processing_steps(preview, steps, overlay, count):
    if "distance" in steps:
        filtered = render_image(np.rint(steps["filtered"] * 255).astype(np.uint8))
        distance = steps["distance"]
        scaled_distance = distance / max(float(distance.max()), 1e-9)
        distance_pixels = np.rint(scaled_distance * 255).astype(np.uint8)
        marker_pixels = np.repeat(distance_pixels[..., None], 3, axis=2)
        marker_pixels[steps["markers"] > 0] = (255, 190, 70)
        distance_image = render_image(distance_pixels)
        marker_image = render_image(marker_pixels)
        filter_description = "Medyan filtre, eşikleme öncesinde tekil parlak ve koyu pikselleri bastırır."
        mask_description = "Beyaz bölgeler, adaptif eşikleme ve morfolojik temizleme sonrası kalan ön plandır."
        distance_description = (
            "Uzaklık haritası çekirdek içlerine doğru aydınlanır. "
            "Birleşik bölgelerde birden fazla tepe oluşabilir."
        )
        marker_description = "Sarı alanlar, watershed’in bölgeleri ayırmak için kullandığı başlangıç noktalarıdır."
    else:
        filtered = distance_image = marker_image = QImage()
        filter_description = "Görüntü sinyal eşiğini aşmadığı için filtreleme uygulanmadı."
        mask_description = "Sinyal kontrolü boş bir ön plan maskesi üretti."
        distance_description = marker_description = (
            "Görüntü sinyal eşiğini aşmadığı için watershed çalıştırılmadı."
        )

    mask = render_image(steps["binary"].astype(np.uint8) * 255)
    return (
        ProcessingStep(
            "Orijinal görüntü",
            "TIFF’in kontrastı ekranda görünürlük için ölçeklenmiştir.",
            render_image(preview),
        ),
        ProcessingStep("Filtrelenmiş görüntü", filter_description, filtered),
        ProcessingStep("Temizlenmiş ikili maske", mask_description, mask),
        ProcessingStep("Uzaklık haritası", distance_description, distance_image),
        ProcessingStep("Watershed işaretçileri", marker_description, marker_image),
        ProcessingStep("Çekirdek sınırları", f"Son etiketlere göre bulunan toplam çekirdek sayısı {count}.", overlay),
    )


class ProcessingStepsView(QWidget):
    def __init__(self, steps):
        super().__init__()
        self.steps = steps
        self.selector = QListWidget()
        self.selector.setMaximumWidth(230)
        self.selector.setAccessibleName("İşlem adımları")
        for index, step in enumerate(steps, start=1):
            self.selector.addItem(f"{index}. {step.title}")

        self.panel = ImagePanel("Bu adım çalıştırılmadı")
        self.panel.set_canvas_colors(CANVAS_COLOR, MUTED_COLOR)
        self.description = QLabel()
        self.description.setObjectName("summary")
        self.description.setWordWrap(True)

        content = QVBoxLayout()
        content.addWidget(self.description)
        content.addWidget(self.panel, 1)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.selector)
        layout.addLayout(content, 1)

        self.selector.currentRowChanged.connect(self.show_step)
        self.selector.setCurrentRow(0)

    def show_step(self, index):
        step = self.steps[index]
        self.description.setText(step.description)
        self.panel.set_image(step.image)

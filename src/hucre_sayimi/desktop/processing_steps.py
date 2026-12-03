from dataclasses import dataclass

import numpy as np
from PySide6.QtGui import QImage
from PySide6.QtWidgets import QComboBox, QDialog, QDialogButtonBox, QLabel, QVBoxLayout

from .images import ImagePanel, render_image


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


class ProcessingStepsDialog(QDialog):
    def __init__(self, steps, parent):
        super().__init__(parent)
        self.steps = steps
        self.setWindowTitle("İşlem Adımları")
        self.resize(780, 620)

        self.selector = QComboBox()
        for index, step in enumerate(steps, start=1):
            self.selector.addItem(f"{index}. {step.title}")
        self.selector.setAccessibleName("İşlem adımı")
        self.selector.currentIndexChanged.connect(self.show_step)

        self.panel = ImagePanel("Bu adım çalıştırılmadı")
        self.description = QLabel()
        self.description.setWordWrap(True)

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        buttons.button(QDialogButtonBox.StandardButton.Close).setText("Kapat")
        buttons.rejected.connect(self.reject)

        layout = QVBoxLayout(self)
        layout.addWidget(self.selector)
        layout.addWidget(self.description)
        layout.addWidget(self.panel, 1)
        layout.addWidget(buttons)
        self.show_step(0)

    def show_step(self, index):
        step = self.steps[index]
        self.description.setText(step.description)
        self.panel.set_image(step.image)

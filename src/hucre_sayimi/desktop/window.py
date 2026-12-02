from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QImage
from PySide6.QtWidgets import (
    QCheckBox,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from .analysis import Analysis
from .images import ImagePanel, image_column, preview_pixels, read_image, render_image


COMPARISONS = {
    "watershed": (
        "Watershed açık", "Watershed kapalı", "açık − kapalı", "Medyan filtre · Adaptif eşikleme"
    ),
    "threshold": ("Otsu", "Adaptif", "adaptif − Otsu", "Medyan filtre · Watershed açık"),
}


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Çekirdek Sayımı")
        self.resize(1000, 630)
        self.image = None
        self.preview = None
        self.analysis = None
        self.results = []

        self.open_button = QPushButton("TIFF Aç…")
        self.open_button.clicked.connect(self.open_image)
        self.analyze_button = QPushButton("Analiz Et")
        self.analyze_button.setEnabled(False)
        self.analyze_button.clicked.connect(self.analyze)
        self.compare_button = QPushButton("Watershed Karşılaştır")
        self.compare_button.setEnabled(False)
        self.compare_button.clicked.connect(self.compare_watershed)
        self.threshold_button = QPushButton("Eşikleme Karşılaştır")
        self.threshold_button.setEnabled(False)
        self.threshold_button.clicked.connect(self.compare_thresholds)
        self.filename = QLabel("Görüntü seçilmedi")
        self.filename.setTextFormat(Qt.TextFormat.PlainText)
        self.filename.setMinimumWidth(0)
        self.filename.setWordWrap(True)

        toolbar = QHBoxLayout()
        toolbar.addWidget(self.open_button)
        toolbar.addWidget(self.analyze_button)
        toolbar.addWidget(self.compare_button)
        toolbar.addWidget(self.threshold_button)
        toolbar.addWidget(self.filename, 1)

        self.original_panel = ImagePanel("TIFF görüntüsü seçin")
        self.result_panel = ImagePanel("Analiz sonucu burada görünecek")
        self.comparison_panel = ImagePanel("")
        self.result_title = QLabel("Tespit edilen çekirdekler · Watershed açık")
        self.comparison_title = QLabel()
        self.count = QLabel("Toplam çekirdek: —")
        self.method_summary = QLabel("Medyan filtre · Adaptif eşikleme")
        self.mask_toggle = QCheckBox("İkili Maskeyi Göster")
        self.mask_toggle.setToolTip("Morfolojik temizleme sonrası, watershed öncesi ön plan maskesi")
        self.mask_toggle.toggled.connect(self.update_result_images)
        self.mask_toggle.hide()
        panels = QHBoxLayout()
        self.original_column = image_column(QLabel("Orijinal görüntü"), self.original_panel)
        self.comparison_column = image_column(self.comparison_title, self.comparison_panel)
        panels.addWidget(self.original_column, 1)
        panels.addWidget(image_column(self.result_title, self.result_panel), 1)
        panels.addWidget(self.comparison_column, 1)
        self.comparison_column.hide()

        summary = QHBoxLayout()
        summary.addWidget(self.method_summary, 1)
        summary.addWidget(self.mask_toggle)

        central = QWidget()
        layout = QVBoxLayout(central)
        layout.addLayout(toolbar)
        layout.addLayout(summary)
        layout.addWidget(self.count)
        layout.addLayout(panels, 1)
        self.setCentralWidget(central)

    def open_image(self):
        filename, _ = QFileDialog.getOpenFileName(
            self, "Mikroskop görüntüsü seçin", "", "TIFF görüntüleri (*.tif *.tiff)"
        )
        if not filename:
            return
        try:
            image = read_image(filename)
            preview = preview_pixels(image)
        except Exception as error:
            QMessageBox.warning(self, "Görüntü açılamadı", str(error))
            return

        self.image, self.preview = image, preview
        self.filename.setText(Path(filename).name)
        self.filename.setToolTip(filename)
        self.original_panel.set_image(render_image(preview))
        self.original_column.show()
        self.comparison_column.hide()
        self.results = []
        self.mask_toggle.setChecked(False)
        self.mask_toggle.hide()
        self.result_panel.set_image(QImage())
        self.comparison_panel.set_image(QImage())
        self.result_title.setText("Tespit edilen çekirdekler · Watershed açık")
        self.method_summary.setText("Medyan filtre · Adaptif eşikleme")
        self.count.setText("Toplam çekirdek: —")
        self.statusBar().clearMessage()
        self.analyze_button.setEnabled(True)
        self.compare_button.setEnabled(True)
        self.threshold_button.setEnabled(True)

    def analyze(self):
        self.start_analysis("single")

    def compare_watershed(self):
        self.start_analysis("watershed")

    def compare_thresholds(self):
        self.start_analysis("threshold")

    def start_analysis(self, mode):
        self.open_button.setEnabled(False)
        self.analyze_button.setEnabled(False)
        self.compare_button.setEnabled(False)
        self.threshold_button.setEnabled(False)
        self.mask_toggle.setEnabled(False)
        message = "Yöntemler karşılaştırılıyor…" if mode in COMPARISONS else "Görüntü analiz ediliyor…"
        self.statusBar().showMessage(message)
        self.analysis = Analysis(self.image, self.preview, mode, self)
        self.analysis.result.connect(self.show_result)
        self.analysis.failed.connect(self.show_error)
        self.analysis.finished.connect(self.finish_analysis)
        self.analysis.start()

    def show_result(self, results):
        mode = self.analysis.mode
        self.results = results
        self.mask_toggle.setChecked(False)
        self.mask_toggle.setVisible(mode == "threshold")
        self.update_result_images(False)
        comparing = mode in COMPARISONS
        self.original_column.setVisible(not comparing)
        self.comparison_column.setVisible(comparing)
        count = results[0].count
        if comparing:
            left, right, difference_label, summary = COMPARISONS[mode]
            right_count = results[1].count
            difference = right_count - count if mode == "threshold" else count - right_count
            self.result_title.setText(f"{left} · {count} çekirdek")
            self.comparison_title.setText(f"{right} · {right_count} çekirdek")
            self.method_summary.setText(summary)
            self.count.setText(f"Sayım farkı ({difference_label}): {difference:+d}")
            self.statusBar().showMessage("Karşılaştırma tamamlandı")
        else:
            self.result_title.setText("Tespit edilen çekirdekler · Watershed açık")
            self.method_summary.setText("Medyan filtre · Adaptif eşikleme")
            self.count.setText(f"Toplam çekirdek: {count}")
            self.statusBar().showMessage("Analiz tamamlandı")

    def update_result_images(self, show_mask):
        for panel, result in zip((self.result_panel, self.comparison_panel), self.results):
            panel.set_image(result.mask if show_mask else result.overlay)

    def show_error(self, message):
        self.statusBar().showMessage("Analiz tamamlanamadı")
        QMessageBox.warning(self, "Analiz hatası", message)

    def finish_analysis(self):
        self.analysis.deleteLater()
        self.analysis = None
        self.open_button.setEnabled(True)
        self.analyze_button.setEnabled(True)
        self.compare_button.setEnabled(True)
        self.threshold_button.setEnabled(True)
        self.mask_toggle.setEnabled(True)

    def closeEvent(self, event):
        if self.analysis is not None and self.analysis.isRunning():
            self.statusBar().showMessage("Pencereyi kapatmak için analizin bitmesini bekleyin.")
            event.ignore()
            return
        super().closeEvent(event)

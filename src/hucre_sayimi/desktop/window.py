from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QImage
from PySide6.QtWidgets import (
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


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Çekirdek Sayımı")
        self.resize(1000, 630)
        self.image = None
        self.preview = None
        self.analysis = None

        self.open_button = QPushButton("TIFF Aç…")
        self.open_button.clicked.connect(self.open_image)
        self.analyze_button = QPushButton("Analiz Et")
        self.analyze_button.setEnabled(False)
        self.analyze_button.clicked.connect(self.analyze)
        self.compare_button = QPushButton("Watershed Karşılaştır")
        self.compare_button.setEnabled(False)
        self.compare_button.clicked.connect(self.compare)
        self.filename = QLabel("Görüntü seçilmedi")
        self.filename.setTextFormat(Qt.TextFormat.PlainText)
        self.filename.setMinimumWidth(0)
        self.filename.setWordWrap(True)

        toolbar = QHBoxLayout()
        toolbar.addWidget(self.open_button)
        toolbar.addWidget(self.analyze_button)
        toolbar.addWidget(self.compare_button)
        toolbar.addWidget(self.filename, 1)

        self.original_panel = ImagePanel("TIFF görüntüsü seçin")
        self.result_panel = ImagePanel("Analiz sonucu burada görünecek")
        self.without_watershed_panel = ImagePanel("")
        self.result_title = QLabel("Tespit edilen çekirdekler · Watershed açık")
        self.without_watershed_title = QLabel("Watershed kapalı")
        self.count = QLabel("Toplam çekirdek: —")
        panels = QHBoxLayout()
        self.original_column = image_column(QLabel("Orijinal görüntü"), self.original_panel)
        self.without_watershed_column = image_column(
            self.without_watershed_title, self.without_watershed_panel
        )
        panels.addWidget(self.original_column, 1)
        panels.addWidget(image_column(self.result_title, self.result_panel), 1)
        panels.addWidget(self.without_watershed_column, 1)
        self.without_watershed_column.hide()

        central = QWidget()
        layout = QVBoxLayout(central)
        layout.addLayout(toolbar)
        layout.addWidget(QLabel("Medyan filtre · Adaptif eşikleme"))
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
        self.without_watershed_column.hide()
        self.result_panel.set_image(QImage())
        self.without_watershed_panel.set_image(QImage())
        self.result_title.setText("Tespit edilen çekirdekler · Watershed açık")
        self.count.setText("Toplam çekirdek: —")
        self.statusBar().clearMessage()
        self.analyze_button.setEnabled(True)
        self.compare_button.setEnabled(True)

    def analyze(self):
        self.start_analysis(compare=False)

    def compare(self):
        self.start_analysis(compare=True)

    def start_analysis(self, compare):
        self.open_button.setEnabled(False)
        self.analyze_button.setEnabled(False)
        self.compare_button.setEnabled(False)
        message = "Yöntemler karşılaştırılıyor…" if compare else "Görüntü analiz ediliyor…"
        self.statusBar().showMessage(message)
        self.analysis = Analysis(self.image, self.preview, compare, self)
        self.analysis.result.connect(self.show_result)
        self.analysis.failed.connect(self.show_error)
        self.analysis.finished.connect(self.finish_analysis)
        self.analysis.start()

    def show_result(self, results):
        image, count = results[True]
        self.result_panel.set_image(image)
        comparing = False in results
        self.original_column.setVisible(not comparing)
        self.without_watershed_column.setVisible(comparing)
        if comparing:
            without_image, without_count = results[False]
            self.without_watershed_panel.set_image(without_image)
            self.result_title.setText(f"Watershed açık · {count} çekirdek")
            self.without_watershed_title.setText(f"Watershed kapalı · {without_count} çekirdek")
            self.count.setText(f"Sayım farkı (açık − kapalı): {count - without_count:+d}")
            self.statusBar().showMessage("Karşılaştırma tamamlandı")
        else:
            self.result_title.setText("Tespit edilen çekirdekler · Watershed açık")
            self.count.setText(f"Toplam çekirdek: {count}")
            self.statusBar().showMessage("Analiz tamamlandı")

    def show_error(self, message):
        self.statusBar().showMessage("Analiz tamamlanamadı")
        QMessageBox.warning(self, "Analiz hatası", message)

    def finish_analysis(self):
        self.analysis.deleteLater()
        self.analysis = None
        self.open_button.setEnabled(True)
        self.analyze_button.setEnabled(True)
        self.compare_button.setEnabled(True)

    def closeEvent(self, event):
        if self.analysis is not None and self.analysis.isRunning():
            self.statusBar().showMessage("Pencereyi kapatmak için analizin bitmesini bekleyin.")
            event.ignore()
            return
        super().closeEvent(event)

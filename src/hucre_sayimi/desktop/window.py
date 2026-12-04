from pathlib import Path

from PySide6.QtCore import QSignalBlocker, Qt
from PySide6.QtGui import QImage
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QPushButton,
    QSizePolicy,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from .analysis import Analysis
from .area_distribution import AreaDistributionView
from .experiment_results import ExperimentResultsView
from .images import ImagePanel, preview_pixels, read_image, render_image
from .processing_steps import ProcessingStepsView
from .reference_results import ReferenceResultsView
from .workspace_ui import (
    CARD_INSET,
    LEFT_COLOR,
    RIGHT_COLOR,
    WORKSPACE_STYLE,
    KeyboardFocus,
    ToolGroupBar,
    ToolWithInfo,
    accent,
    dark_palette,
    image_card,
)


PANEL_GAP = 12
CARD_HEADING_HEIGHT = 22
COMPARISON_HEADER_HEIGHT = 94
VIEW_SPACING = 10
ANALYSIS_HEADER_HEIGHT = COMPARISON_HEADER_HEIGHT + VIEW_SPACING + CARD_HEADING_HEIGHT


COMPARISONS = {
    "watershed": ("Watershed açık", "Watershed kapalı", ("Medyan 3×3", "Adaptif eşik")),
    "threshold": ("Otsu", "Adaptif", ("Medyan 3×3", "Watershed açık")),
    "filter": ("Gauss", "Medyan", ("Adaptif eşik", "Watershed açık")),
}

DIFFERENCE_LEGENDS = {
    "watershed": ("Watershed ile eklenen ayırma sınırı",),
    "threshold": ("Yalnızca Otsu ön planı", "Yalnızca adaptif eşik ön planı"),
}

DETAIL_OPTIONS = {
    "threshold": (
        "İkili Maskeyi Göster", "Morfolojik temizleme sonrası, watershed öncesi ön plan maskesi"
    ),
    "filter": (
        "Filtrelenmiş Görüntüyü Göster", "Eşikleme öncesindeki filtre çıktısı"
    ),
}


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Çekirdek Sayımı")
        self.resize(1050, 720)
        self.setPalette(dark_palette())
        self.setStyleSheet(WORKSPACE_STYLE)
        self.keyboard_focus = KeyboardFocus(self)
        QApplication.instance().installEventFilter(self.keyboard_focus)
        self.image = None
        self.preview = None
        self.analysis = None
        self.comparison_results = []
        self.single_result = None
        self.reference_worker = None
        self.inspection_view = None

        self.open_button = QPushButton("TIFF Aç")
        self.open_button.setObjectName("welcome-open")
        self.open_button.setProperty("primary", True)
        self.open_button.setToolTip("Analiz edilecek tek kanallı bir TIFF görüntüsü seç.")
        self.open_button.clicked.connect(self.open_image)
        self.welcome = QWidget()
        self.welcome.setObjectName("welcome")
        welcome_layout = QVBoxLayout(self.welcome)
        welcome_layout.addWidget(self.open_button, alignment=Qt.AlignmentFlag.AlignCenter)

        self.workspace = QWidget()
        self.workspace.setObjectName("workspace")
        workspace_layout = QVBoxLayout(self.workspace)
        workspace_layout.setContentsMargins(24, 20, 24, 16)
        workspace_layout.setSpacing(12)
        workspace_layout.addLayout(self.create_header())
        workspace_layout.addWidget(self.create_toolbar())

        self.views = QStackedWidget()
        self.views.addWidget(self.create_analysis_view())
        self.views.addWidget(self.create_comparison_view())
        workspace_layout.addWidget(self.views, 1)

        self.pages = QStackedWidget()
        self.pages.addWidget(self.welcome)
        self.pages.addWidget(self.workspace)
        self.setCentralWidget(self.pages)
        self.statusBar().hide()
        self.open_button.setFocus()

    def create_header(self):
        self.filename = QLabel()
        self.filename.setObjectName("filename")
        self.filename.setTextFormat(Qt.TextFormat.PlainText)
        self.filename.setWordWrap(True)
        self.filename.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        self.back_button = QPushButton("Geri")
        self.back_button.clicked.connect(self.show_welcome)
        header = QHBoxLayout()
        header.addWidget(self.filename, 1)
        header.addWidget(ToolWithInfo(self.back_button, "Başlangıç sayfasına dön ve başka bir TIFF aç."))
        return header

    def create_toolbar(self):
        self.analyze_button = QPushButton("Analiz Et")
        self.analyze_button.setProperty("primary", True)
        self.analyze_button.clicked.connect(self.analyze)
        self.comparison_group_button = QPushButton("Karşılaştır")
        self.comparison_group_button.setCheckable(True)
        self.comparison_group_button.clicked.connect(lambda: self.toggle_tools("comparison"))
        self.inspection_group_button = QPushButton("İncele")
        self.inspection_group_button.setCheckable(True)
        self.inspection_group_button.clicked.connect(lambda: self.toggle_tools("inspection"))
        self.results_button = QPushButton("Deney Sonuçları")
        self.results_button.clicked.connect(self.show_experiment_results)

        self.post_tools = QWidget()
        self.group_headers = {}
        self.group_frames = {}
        post_layout = QHBoxLayout(self.post_tools)
        post_layout.setContentsMargins(0, 0, 0, 0)
        for button, description, group in (
            (self.comparison_group_button, "Watershed, eşikleme ve filtre seçeneklerini aç.", "comparison"),
            (self.inspection_group_button, "İşlem adımlarını, referans maskesini ve nesne alanlarını aç.", "inspection"),
            (self.results_button, "BBBC039 test kümesinin kayıtlı MAE ve F1 grafiklerini göster.", ""),
        ):
            control = ToolWithInfo(button, description, group=group)
            post_layout.addWidget(control)
            if group:
                self.group_headers[group] = control

        self.compare_button = QPushButton("Watershed")
        self.compare_button.clicked.connect(self.compare_watershed)
        self.threshold_button = QPushButton("Eşikleme")
        self.threshold_button.clicked.connect(self.compare_thresholds)
        self.filter_button = QPushButton("Filtre")
        self.filter_button.clicked.connect(self.compare_filters)
        self.steps_button = QPushButton("İşlem Adımları")
        self.steps_button.clicked.connect(self.show_processing_steps)
        self.reference_button = QPushButton("Referans Maskesi Aç…")
        self.reference_button.clicked.connect(self.open_reference)
        self.areas_button = QPushButton("Nesne Alanları")
        self.areas_button.clicked.connect(self.show_area_distribution)

        self.comparison_tools = self.tool_row("comparison", (
            (self.compare_button, "Watershed açık ve kapalı sonuçları aynı TIFF üzerinde karşılaştır."),
            (self.threshold_button, "Otsu ve adaptif eşikleme sonuçlarını ve ikili maskelerini karşılaştır."),
            (self.filter_button, "Gauss ve medyan filtrelerin sonuçlarını ve filtre çıktılarını karşılaştır."),
        ))
        self.inspection_tools = self.tool_row("inspection", (
            (self.steps_button, "İlk görüntüden son çekirdek sınırlarına kadar altı adımı incele."),
            (self.reference_button, "Tahmini bir PNG etiketiyle karşılaştır ve IoU eşiğine göre F1’i gör."),
            (self.areas_button, "Piksel alanı dağılımını incele ve eşiği aşan nesneleri işaretle."),
        ))

        bar = ToolGroupBar()
        self.tools_bar = bar
        bar.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Fixed)
        bar_layout = QVBoxLayout(bar)
        bar_layout.setContentsMargins(10, 9, 10, 9)
        bar_layout.setSpacing(8)
        top_row = QHBoxLayout()
        top_row.addWidget(ToolWithInfo(self.analyze_button, "Seçili TIFF’i varsayılan yöntemle analiz et ve çekirdekleri say."))
        top_row.addWidget(self.post_tools)
        top_row.addStretch()
        bar_layout.addLayout(top_row)
        self.tool_rows = QStackedWidget()
        self.tool_rows.addWidget(QWidget())
        self.tool_rows.addWidget(self.comparison_tools)
        self.tool_rows.addWidget(self.inspection_tools)
        bar_layout.addWidget(self.tool_rows)
        self.post_tools.hide()
        self.show_tools(None)
        return bar

    def tool_row(self, group, tools):
        frame = QFrame()
        self.group_frames[group] = frame
        frame_layout = QHBoxLayout(frame)
        frame_layout.setContentsMargins(4, 1, 4, 1)
        for button, description in tools:
            frame_layout.addWidget(ToolWithInfo(button, description))

        row = QWidget()
        layout = QHBoxLayout(row)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(frame)
        layout.addStretch()
        return row

    def toggle_tools(self, group):
        self.show_tools(None if self.tool_group == group else group)

    def show_tools(self, group):
        self.tool_group = group
        self.comparison_group_button.setChecked(group == "comparison")
        self.inspection_group_button.setChecked(group == "inspection")
        self.tool_rows.setCurrentIndex({None: 0, "comparison": 1, "inspection": 2}[group])
        self.tools_bar.show_group(group, self.group_headers.get(group), self.group_frames.get(group))

    def create_analysis_view(self):
        self.analysis_view = QWidget()
        layout = QHBoxLayout(self.analysis_view)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(PANEL_GAP)
        self.original_panel = ImagePanel("")
        self.result_panel = ImagePanel("")

        original_header = QWidget()
        original_text = QVBoxLayout(original_header)
        original_text.setContentsMargins(0, 0, 0, 0)
        original_text.setSpacing(3)
        original_title = QLabel("Orijinal görüntü")
        original_title.setObjectName("section-title")
        self.dimensions = QLabel()
        self.dimensions.setProperty("muted", True)
        original_text.addStretch()
        original_text.addWidget(original_title)
        original_text.addWidget(self.dimensions)
        original_text.addStretch()
        original_header.setFixedHeight(ANALYSIS_HEADER_HEIGHT)

        result_header = QWidget()
        result_text = QVBoxLayout(result_header)
        result_text.setContentsMargins(0, 0, 0, 0)
        result_text.setSpacing(3)
        count_line = QHBoxLayout()
        self.result_total = QLabel()
        self.result_total.setObjectName("metric")
        count_line.addWidget(self.result_total)
        count_line.addWidget(QLabel("tespit edilen çekirdek"))
        count_line.addStretch()
        result_text.addStretch()
        result_text.addLayout(count_line)
        tags = QHBoxLayout()
        self.add_tags(tags, ("Medyan 3×3", "Adaptif eşik", "Watershed açık"))
        result_text.addLayout(tags)
        result_text.addStretch()
        result_header.setFixedHeight(ANALYSIS_HEADER_HEIGHT)

        self.result_card = image_card(result_header, self.result_panel)
        policy = self.result_card.sizePolicy()
        policy.setRetainSizeWhenHidden(True)
        self.result_card.setSizePolicy(policy)
        layout.addWidget(image_card(original_header, self.original_panel), 1)
        layout.addWidget(self.result_card, 1)
        self.result_card.hide()
        return self.analysis_view

    def add_tags(self, layout, labels):
        tags = []
        for text in labels:
            label = QLabel(text)
            label.setObjectName("method-tag")
            layout.addWidget(label)
            tags.append(label)
        layout.addStretch()
        return tags

    def create_comparison_view(self):
        self.comparison_view = QWidget()
        layout = QVBoxLayout(self.comparison_view)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(VIEW_SPACING)

        self.return_to_analysis = QPushButton("Analize Dön")
        self.return_to_analysis.clicked.connect(self.return_to_single)
        self.count = QLabel()
        self.count.setObjectName("summary")
        self.count.setWordWrap(True)
        self.fixed_settings = QHBoxLayout()
        self.fixed_tags = self.add_tags(self.fixed_settings, ("", ""))

        self.detail_toggle = QCheckBox()
        self.detail_toggle.toggled.connect(self.update_result_images)
        self.detail_control = ToolWithInfo(self.detail_toggle, "")
        self.difference_toggle = QCheckBox("Farkı Göster")
        self.difference_toggle.toggled.connect(self.show_difference)
        self.difference_control = ToolWithInfo(
            self.difference_toggle, "Yöntemlerin ayrıştığı bölgeleri aynı görüntü üzerinde göster."
        )
        for control in (self.detail_control, self.difference_control):
            policy = control.sizePolicy()
            policy.setRetainSizeWhenHidden(True)
            control.setSizePolicy(policy)
        controls = QHBoxLayout()
        controls.setSpacing(14)
        controls.addWidget(ToolWithInfo(self.return_to_analysis, "Orijinal görüntüyü ve tek analiz sonucunu aç."))
        controls.addStretch()
        controls.addWidget(self.detail_control)
        controls.addWidget(self.difference_control)
        metadata = QWidget()
        metadata.setFixedHeight(COMPARISON_HEADER_HEIGHT)
        header_layout = QVBoxLayout(metadata)
        header_layout.setContentsMargins(0, 0, 0, 0)
        header_layout.setSpacing(4)
        header_layout.addLayout(controls)
        header_layout.addWidget(self.count)
        settings = QHBoxLayout()
        settings_label = QLabel("Sabit ayarlar")
        settings_label.setProperty("muted", True)
        settings.addWidget(settings_label)
        settings.addLayout(self.fixed_settings, 1)
        header_layout.addLayout(settings)
        layout.addWidget(metadata)

        pair = QWidget()
        panels = QHBoxLayout(pair)
        panels.setContentsMargins(0, 0, 0, 0)
        panels.setSpacing(PANEL_GAP)
        self.left_panel = ImagePanel("")
        self.comparison_panel = ImagePanel("")
        self.left_title = QLabel()
        self.comparison_title = QLabel()
        accent(self.left_title, LEFT_COLOR)
        accent(self.comparison_title, RIGHT_COLOR)
        for title in (self.left_title, self.comparison_title):
            title.setObjectName("section-title")
            title.setFixedHeight(CARD_HEADING_HEIGHT)
        panels.addWidget(image_card(self.left_title, self.left_panel), 1)
        panels.addWidget(image_card(self.comparison_title, self.comparison_panel), 1)

        # One image spans both cards but uses the same fit width as an individual card.
        self.difference_panel = ImagePanel("", paired_gap=PANEL_GAP + 2 * CARD_INSET)
        legend = QWidget()
        legend.setFixedHeight(CARD_HEADING_HEIGHT)
        legend_layout = QHBoxLayout(legend)
        legend_layout.setContentsMargins(0, 0, 0, 0)
        legend_layout.setSpacing(16)
        self.left_legend = QLabel()
        self.right_legend = QLabel()
        for label, color in ((self.left_legend, LEFT_COLOR), (self.right_legend, RIGHT_COLOR)):
            accent(label, color)
            legend_layout.addWidget(label)
        legend_layout.addStretch()

        self.comparison_canvases = QStackedWidget()
        self.comparison_canvases.addWidget(pair)
        self.comparison_canvases.addWidget(image_card(legend, self.difference_panel))
        layout.addWidget(self.comparison_canvases, 1)
        return self.comparison_view

    def show_difference(self, show):
        self.comparison_canvases.setCurrentIndex(int(show))
        self.detail_control.setEnabled(not show)

    def show_welcome(self):
        self.pages.setCurrentWidget(self.welcome)
        self.statusBar().hide()
        self.open_button.setFocus()

    def return_to_single(self):
        self.views.setCurrentWidget(self.analysis_view)
        self.clear_inspection()

    def clear_inspection(self):
        if self.inspection_view is not None:
            self.views.removeWidget(self.inspection_view)
            self.inspection_view.deleteLater()
            self.inspection_view = None

    def show_inspection(self, title, content):
        self.return_to_single()
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(10)
        header = QHBoxLayout()
        back = QPushButton("Analize Dön")
        back.clicked.connect(self.return_to_single)
        self.inspection_back = ToolWithInfo(back, "Orijinal görüntüye ve son çekirdek sayısına dön.")
        header.addWidget(self.inspection_back)
        heading = QLabel(title)
        heading.setObjectName("section-title")
        header.addWidget(heading, 1)
        layout.addLayout(header)
        layout.addWidget(content, 1)
        self.inspection_view = page
        self.views.addWidget(page)
        self.views.setCurrentWidget(page)

    def show_experiment_results(self):
        self.show_tools(None)
        self.show_inspection("Deney Sonuçları", ExperimentResultsView())

    def show_processing_steps(self):
        self.show_inspection("İşlem Adımları", ProcessingStepsView(self.single_result.steps))

    def show_area_distribution(self):
        self.show_inspection("Nesne Alanları", AreaDistributionView(self.preview, self.single_result))

    def open_reference(self):
        filename, _ = QFileDialog.getOpenFileName(
            self, "Referans maskesi seçin", "", "PNG maskeleri (*.png)"
        )
        if filename:
            content = ReferenceResultsView(filename, self.preview, self.single_result)
            self.show_inspection("Referans Değerlendirmesi", content)
            self.set_analysis_busy(True)
            self.reference_worker = content.worker
            self.reference_worker.finished.connect(self.finish_reference)
            self.reference_worker.start()

    def finish_reference(self):
        self.reference_worker = None
        self.set_analysis_busy(False)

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
            self.statusBar().show()
            self.statusBar().showMessage(f"Görüntü açılamadı · {error}", 8000)
            return

        self.image, self.preview = image, preview
        self.filename.setText(Path(filename).name)
        self.filename.setToolTip(filename)
        self.dimensions.setText(f"{image.shape[1]} × {image.shape[0]} piksel")
        self.original_panel.set_image(render_image(preview))
        self.comparison_results = []
        self.single_result = None
        self.result_panel.set_image(QImage())
        self.left_panel.set_image(QImage())
        self.comparison_panel.set_image(QImage())
        self.difference_panel.set_image(QImage())
        self.result_card.hide()
        self.post_tools.hide()
        self.show_tools(None)
        self.return_to_single()
        self.pages.setCurrentWidget(self.workspace)
        self.statusBar().clearMessage()
        self.statusBar().show()
        self.analyze_button.setFocus()

    def analyze(self):
        self.start_analysis("single")

    def compare_watershed(self):
        self.start_analysis("watershed")

    def compare_thresholds(self):
        self.start_analysis("threshold")

    def compare_filters(self):
        self.start_analysis("filter")

    def set_analysis_busy(self, busy):
        for control in (
            self.open_button, self.back_button, self.analyze_button, self.post_tools,
            self.comparison_tools, self.inspection_tools, self.detail_toggle, self.difference_toggle,
            self.return_to_analysis,
        ):
            control.setEnabled(not busy)
        if self.inspection_view is not None:
            self.inspection_back.setEnabled(not busy)

    def start_analysis(self, mode):
        self.set_analysis_busy(True)
        message = "Yöntemler karşılaştırılıyor…" if mode in COMPARISONS else "Görüntü analiz ediliyor…"
        self.statusBar().showMessage(message)
        self.analysis = Analysis(self.image, self.preview, mode, self)
        self.analysis.result.connect(self.show_result)
        self.analysis.failed.connect(self.show_error)
        self.analysis.finished.connect(self.finish_analysis)
        self.analysis.start()

    def show_result(self, outcome):
        results = outcome.results
        mode = self.analysis.mode
        if mode == "single":
            self.single_result = results[0]
            self.result_panel.set_image(self.single_result.overlay)
            self.result_total.setText(str(self.single_result.count))
            self.result_card.show()
            self.post_tools.show()
            self.show_tools(None)
            self.return_to_single()
            self.statusBar().showMessage("Analiz tamamlandı", 4000)
            return

        self.comparison_results = results
        with QSignalBlocker(self.detail_toggle), QSignalBlocker(self.difference_toggle):
            self.detail_toggle.setChecked(False)
            self.difference_toggle.setChecked(False)
        if mode in DETAIL_OPTIONS:
            label, description = DETAIL_OPTIONS[mode]
            self.detail_toggle.setText(label)
            self.detail_control.set_description(description)
        self.detail_control.setVisible(mode in DETAIL_OPTIONS)
        self.difference_control.setVisible(outcome.difference is not None)
        if outcome.difference is not None:
            self.difference_panel.set_image(outcome.difference)
            legend = DIFFERENCE_LEGENDS[mode]
            self.left_legend.setText(legend[0])
            self.right_legend.setVisible(len(legend) == 2)
            if len(legend) == 2:
                self.right_legend.setText(legend[1])
        self.update_result_images(False)

        left, right, fixed = COMPARISONS[mode]
        left_count, right_count = (result.count for result in results)
        self.left_title.setText(f"{left} · {left_count} nesne")
        self.comparison_title.setText(f"{right} · {right_count} nesne")
        for label, text in zip(self.fixed_tags, fixed, strict=True):
            label.setText(text)
        method, difference = (
            ("Watershed kullanılan analiz", left_count - right_count)
            if mode == "watershed" else
            ("Adaptif eşikleme" if mode == "threshold" else "Medyan filtre", right_count - left_count)
        )
        if difference:
            direction = "daha" if difference > 0 else "daha az"
            self.count.setText(f"{method} {abs(difference)} nesne {direction} buldu.")
        else:
            self.count.setText(f"İki yöntem de {left_count} nesne buldu.")
        self.show_difference(False)
        self.views.setCurrentWidget(self.comparison_view)
        self.clear_inspection()
        self.statusBar().showMessage("Karşılaştırma tamamlandı", 4000)

    def update_result_images(self, show_detail):
        for panel, result in zip((self.left_panel, self.comparison_panel), self.comparison_results):
            panel.set_image(result.detail if show_detail else result.overlay)

    def show_error(self, message):
        self.statusBar().showMessage(f"Analiz tamamlanamadı · {message}")

    def finish_analysis(self):
        self.analysis.deleteLater()
        self.analysis = None
        self.set_analysis_busy(False)

    def closeEvent(self, event):
        if any(worker is not None and worker.isRunning() for worker in (self.analysis, self.reference_worker)):
            self.statusBar().showMessage("Pencereyi kapatmak için analizin bitmesini bekleyin.")
            event.ignore()
            return
        super().closeEvent(event)

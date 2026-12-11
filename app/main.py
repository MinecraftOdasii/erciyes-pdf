#!/usr/bin/env python3
"""
Erciyes PDF - Dokunmatik akıllı tahtalar için PDF görüntüleyici.

Görüntüleme modu (varsayılan):
  - Tek veya iki parmakla kaydırma, hiçbir değişiklik yapılmaz.
  - Sağda sayfa küçük resimleri (önizleme) bulunur.

Düzenleme modu (sağ üstteki "Düzenleme Modu" düğmesi):
  - Üstte düzenleme paneli açılır.
  - Sayfaya dokunup basit metin eklenebilir, geri alınabilir, kaydedilebilir.
"""
import os
import sys
from pathlib import Path

import fitz  # PyMuPDF

from PySide6.QtCore import QPointF, QRectF, QSize, Qt, QEvent, QTimer, Signal
from PySide6.QtGui import QAction, QColor, QIcon, QImage, QKeySequence, QPainter, QPixmap
from PySide6.QtWidgets import (
    QApplication, QColorDialog, QFileDialog, QHBoxLayout, QInputDialog, QLabel,
    QListView, QListWidget, QListWidgetItem, QMainWindow, QMessageBox,
    QScrollArea, QSizePolicy, QSpinBox, QSplitter, QToolBar, QToolButton, QWidget,
)

try:
    from PySide6.QtWidgets import QScroller
except ImportError:  # eski sürümlerde yoksa kaydırma yine çalışır
    QScroller = None

APP_NAME = "Erciyes PDF"
APP_VERSION = "1.0.0"
APP_ID = "Erciyes.PDF.1"


def resource_path(rel: str) -> str:
    """Hem geliştirme ortamında hem PyInstaller paketinde doğru yolu verir."""
    base = getattr(sys, "_MEIPASS", Path(__file__).resolve().parent)
    return str(Path(base) / rel)


def find_font():
    """Türkçe karakterleri (ş, ğ, ı, İ, ç, ö, ü) destekleyen bir TTF bulur."""
    candidates = [
        r"C:\Windows\Fonts\arial.ttf",
        r"C:\Windows\Fonts\calibri.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
        "/usr/share/fonts/TTF/DejaVuSans.ttf",
    ]
    for path in candidates:
        if os.path.exists(path):
            return path
    return None


FONT_PATH = find_font()

STYLE = """
QMainWindow, QWidget#root { background: #f2f5f9; }
QToolBar { background: #1d3f8f; border: none; padding: 6px; spacing: 8px; }
QToolBar#editBar { background: #e6f6fa; border-bottom: 2px solid #14a7c8; }
QToolButton {
    color: white; background: #2c56b0; border-radius: 8px;
    padding: 10px 16px; font-size: 16px; min-height: 26px;
}
QToolButton:hover { background: #3a68cc; }
QToolButton:pressed { background: #14a7c8; }
QToolButton:checked { background: #14a7c8; }
QToolBar#editBar QToolButton { color: #1d3f8f; background: #cfeef6; }
QToolBar#editBar QToolButton:hover { background: #b4e3ef; }
QToolBar#editBar QToolButton:checked { background: #14a7c8; color: white; }
QToolButton:disabled { background: #6b7fa8; color: #c8d2e6; }
QLabel#pageLabel { color: white; font-size: 16px; font-weight: bold; padding: 0 12px; }
QLabel#editHint { color: #1d3f8f; font-size: 15px; font-weight: bold; padding: 0 12px; }
QSpinBox { font-size: 16px; min-height: 36px; min-width: 80px; padding: 4px; }
QListWidget {
    background: #dfe6ef; border: none; font-size: 14px; outline: 0;
}
QListWidget::item { color: #1d3f8f; padding: 4px; border-radius: 8px; }
QListWidget::item:selected { background: #14a7c8; color: white; }
QScrollBar:vertical { width: 26px; background: #3b4149; }
QScrollBar::handle:vertical { background: #8a97aa; border-radius: 10px; min-height: 60px; }
QScrollBar:horizontal { height: 26px; background: #3b4149; }
QScrollBar::handle:horizontal { background: #8a97aa; border-radius: 10px; min-width: 60px; }
QScrollBar::add-line, QScrollBar::sub-line { width: 0; height: 0; }
QStatusBar { background: #1d3f8f; color: white; font-size: 14px; }
"""


def centroid_delta(points):
    """Birden fazla parmağın ortalama hareketini döndürür."""
    sx = sy = 0.0
    for pt in points:
        d = pt.position() - pt.lastPosition()
        sx += d.x()
        sy += d.y()
    n = len(points)
    return QPointF(sx / n, sy / n)


class PageView(QWidget):
    """Sayfaları alt alta gösterir. Dokunmatik ve fare ile kaydırma yapar."""

    textRequested = Signal(int, float, float)   # sayfa no, sayfa içi x, y (pt)
    zoomRequested = Signal(float)               # Ctrl + tekerlek

    CACHE_LIMIT = 24
    TAP_TOLERANCE = 12.0  # bu kadardan az hareket "dokunma" sayılır

    def __init__(self, doc, scroll: QScrollArea):
        super().__init__()
        self.doc = doc
        self.scroll = scroll
        self.zoom = 1.2
        self.edit_mode = False
        self.margin = 24
        self.gap = 18
        self.cache = {}
        self.positions = []          # [x, y, w, h] (ekran pikseli)
        self._max_pt_w = 1.0

        self._touch_max = 0
        self._touch_moved = 0.0
        self._touch_down = QPointF()
        self._mouse_down = False
        self._mouse_last = QPointF()

        self.setAttribute(Qt.WA_AcceptTouchEvents, True)
        self.setAttribute(Qt.WA_NoSystemBackground, False)
        self.relayout()

    # ---------- düzen ve önbellek ----------
    def set_document(self, doc):
        self.doc = doc
        self.cache.clear()
        self.relayout()
        self.update()

    def relayout(self):
        n = self.doc.page_count if self.doc else 0
        self.positions = []
        y = self.margin
        self._max_pt_w = 1.0
        for i in range(n):
            r = self.doc[i].rect
            w, h = r.width * self.zoom, r.height * self.zoom
            self.positions.append([0, y, w, h])
            self._max_pt_w = max(self._max_pt_w, r.width)
            y += h + self.gap
        total_h = int(y + self.margin)
        vp_w = self.scroll.viewport().width()
        max_w = max((p[2] for p in self.positions), default=0)
        total_w = int(max(max_w + 2 * self.margin, vp_w))
        for p in self.positions:
            p[0] = (total_w - p[2]) / 2
        self.resize(total_w, max(total_h, self.scroll.viewport().height()))

    def set_zoom(self, z):
        self.zoom = max(0.3, min(z, 5.0))
        self.cache.clear()
        self.relayout()
        self.update()

    def fit_width(self):
        if not self.doc:
            return
        avail = self.scroll.viewport().width() - 2 * self.margin - 30
        self.set_zoom(avail / self._max_pt_w)

    def invalidate(self, i):
        self.cache.pop(i, None)
        self.update()

    def page_pixmap(self, i) -> QPixmap:
        pm = self.cache.get(i)
        if pm is not None:
            return pm
        dpr = self.devicePixelRatioF()
        pix = self.doc[i].get_pixmap(matrix=fitz.Matrix(self.zoom * dpr, self.zoom * dpr), alpha=False)
        img = QImage(pix.samples, pix.width, pix.height, pix.stride, QImage.Format_RGB888).copy()
        pm = QPixmap.fromImage(img)
        pm.setDevicePixelRatio(dpr)
        if len(self.cache) >= self.CACHE_LIMIT:
            self.cache.pop(next(iter(self.cache)))
        self.cache[i] = pm
        return pm

    def page_top(self, i) -> int:
        return int(self.positions[i][1]) if self.positions else 0

    def page_at_y(self, y) -> int:
        """Verilen içerik y koordinatındaki sayfa numarası."""
        for i, (_, py, _, ph) in enumerate(self.positions):
            if y < py + ph + self.gap / 2:
                return i
        return max(0, len(self.positions) - 1)

    # ---------- çizim ----------
    def paintEvent(self, event):
        p = QPainter(self)
        rect = event.rect()
        p.fillRect(rect, QColor("#3b4149"))
        vis = QRectF(rect)
        for i, (x, y, w, h) in enumerate(self.positions):
            pr = QRectF(x, y, w, h)
            if not pr.intersects(vis):
                continue
            p.fillRect(QRectF(x + 3, y + 4, w, h), QColor(0, 0, 0, 90))  # gölge
            pm = self.page_pixmap(i)
            p.drawPixmap(pr, pm, QRectF(pm.rect()))
        p.end()

    # ---------- kaydırma (dokunmatik + fare) ----------
    def pan(self, dx, dy):
        vb = self.scroll.verticalScrollBar()
        hb = self.scroll.horizontalScrollBar()
        vb.setValue(vb.value() - int(round(dy)))
        hb.setValue(hb.value() - int(round(dx)))

    def event(self, e):
        if e.type() in (QEvent.TouchBegin, QEvent.TouchUpdate, QEvent.TouchEnd):
            self._on_touch(e)
            return True  # Qt'nin fare taklidi ve büyüteç davranışı devre dışı kalır
        return super().event(e)

    def _on_touch(self, e):
        pts = e.points()
        if not pts:
            return
        t = e.type()
        if t == QEvent.TouchBegin:
            self._touch_moved = 0.0
            self._touch_max = len(pts)
            self._touch_down = QPointF(pts[0].position())
        elif t == QEvent.TouchUpdate:
            self._touch_max = max(self._touch_max, len(pts))
            d = centroid_delta(pts)
            self._touch_moved += abs(d.x()) + abs(d.y())
            if d.x() or d.y():
                self.pan(d.x(), d.y())
        elif t == QEvent.TouchEnd:
            if (self.edit_mode and self._touch_max == 1
                    and self._touch_moved < self.TAP_TOLERANCE):
                self._emit_text_at(self._touch_down)

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton:
            self._mouse_down = True
            self._mouse_last = QPointF(e.position())
            self._touch_down = QPointF(e.position())
            self._touch_moved = 0.0
            e.accept()

    def mouseMoveEvent(self, e):
        if self._mouse_down:
            p = QPointF(e.position())
            d = p - self._mouse_last
            self._mouse_last = p
            self._touch_moved += abs(d.x()) + abs(d.y())
            self.pan(d.x(), d.y())
            e.accept()

    def mouseReleaseEvent(self, e):
        if self._mouse_down and e.button() == Qt.LeftButton:
            self._mouse_down = False
            if self.edit_mode and self._touch_moved < self.TAP_TOLERANCE:
                self._emit_text_at(self._touch_down)
            e.accept()

    def wheelEvent(self, e):
        if e.modifiers() & Qt.ControlModifier:
            dy = e.angleDelta().y()
            if dy:
                self.zoomRequested.emit(self.zoom * (1.1 if dy > 0 else 1 / 1.1))
            e.accept()
        else:
            e.ignore()  # normal tekerlek kaydırması QScrollArea tarafından yapılır

    def contextMenuEvent(self, e):
        # Uzun basma (büyüteç / sağ tık menüsü) bu uygulamada hiçbir şey yapmaz.
        e.accept()

    def _emit_text_at(self, pos: QPointF):
        if not self.edit_mode:
            return  # görüntüleme modunda hiçbir metin isteği oluşmaz
        for i, (x, y, w, h) in enumerate(self.positions):
            if QRectF(x, y, w, h).contains(pos):
                self.textRequested.emit(i, (pos.x() - x) / self.zoom, (pos.y() - y) / self.zoom)
                return


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle(APP_NAME)
        self.setWindowIcon(QIcon(resource_path("assets/erciyes-pdf.png")))
        self.resize(1280, 800)
        self.setMinimumSize(900, 600)

        self.doc = None
        self.path = None
        self.dirty = False
        self.undo_stack = []
        self.edit_mode = False
        self.text_size = 18
        self.text_color = (0, 0, 0)
        self._thumb_gen = 0
        self._thumb_next = 0

        self._build_ui()
        self.setStyleSheet(STYLE)
        self.set_edit_mode(False)
        self.statusBar().showMessage("Bir PDF açın (Dosya > Aç veya dosyaya sağ tıklayıp Birlikte Aç).")

    # ---------- arayüz ----------
    def _build_ui(self):
        # Ana üst panel
        self.main_bar = QToolBar("Ana")
        self.main_bar.setObjectName("mainBar")
        self.main_bar.setMovable(False)
        self.main_bar.setIconSize(QSize(28, 28))
        self.addToolBar(Qt.TopToolBarArea, self.main_bar)

        self.act_open = self._action("Aç", self.open_dialog, "Ctrl+O")
        self.main_bar.addWidget(self._button(self.act_open))
        self.main_bar.addSeparator()
        self.main_bar.addWidget(self._button("Uzaklaştır", lambda: self.apply_zoom(self.view.zoom / 1.2)))
        self.main_bar.addWidget(self._button("Yakınlaştır", lambda: self.apply_zoom(self.view.zoom * 1.2)))
        self.main_bar.addWidget(self._button("Genişliğe Sığdır", self.fit_width))
        self.main_bar.addWidget(self._button("⬆ Önceki", lambda: self.go_page(-1)))
        self.main_bar.addWidget(self._button("⬇ Sonraki", lambda: self.go_page(+1)))

        self.page_label = QLabel("")
        self.page_label.setObjectName("pageLabel")
        self.main_bar.addWidget(self.page_label)

        spacer = QWidget()
        spacer.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
        self.main_bar.addWidget(spacer)

        # Sağ üst köşe: düzenleme modu düğmesi
        self.edit_toggle = QToolButton()
        self.edit_toggle.setText("✏ Düzenleme Modu")
        self.edit_toggle.setCheckable(True)
        self.edit_toggle.setToolTip("Açıkken sayfaya dokunarak metin ekleyebilirsiniz")
        self.edit_toggle.toggled.connect(self.set_edit_mode)
        self.edit_toggle.setShortcut(QKeySequence("Ctrl+E"))
        self.main_bar.addWidget(self.edit_toggle)

        # Düzenleme paneli (sadece düzenleme modunda görünür)
        self.edit_bar = QToolBar("Düzenleme")
        self.edit_bar.setObjectName("editBar")
        self.edit_bar.setMovable(False)
        self.edit_bar.setIconSize(QSize(28, 28))
        self.addToolBar(Qt.TopToolBarArea, self.edit_bar)
        self.edit_bar.addWidget(self._label("Metin eklemek için sayfaya dokunun", "editHint"))
        self.edit_bar.addWidget(self._label("Yazı boyutu:", None))
        self.size_spin = QSpinBox()
        self.size_spin.setRange(8, 96)
        self.size_spin.setValue(self.text_size)
        self.size_spin.valueChanged.connect(lambda v: setattr(self, "text_size", v))
        self.edit_bar.addWidget(self.size_spin)
        self.edit_bar.addWidget(self._button("Renk Seç", self.pick_color))
        self.edit_bar.addWidget(self._button("↶ Geri Al", self.undo))
        self.edit_bar.addWidget(self._button("💾 Kaydet", self.save))
        self.edit_bar.addWidget(self._button("Farklı Kaydet", lambda: self.save(save_as=True)))

        # Orta alan: sol taraf sayfalar, sağ taraf küçük resimler
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(False)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        self.scroll.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOn)
        self.view = PageView(None, self.scroll)
        self.view.textRequested.connect(self.on_text_requested)
        self.view.zoomRequested.connect(self.apply_zoom)
        self.scroll.setWidget(self.view)
        self.scroll.verticalScrollBar().valueChanged.connect(self._on_scroll)

        self.thumbs = QListWidget()
        self.thumbs.setViewMode(QListView.IconMode)
        self.thumbs.setFlow(QListView.TopToBottom)
        self.thumbs.setWrapping(False)
        self.thumbs.setIconSize(QSize(120, 160))
        self.thumbs.setSpacing(8)
        self.thumbs.setMinimumWidth(190)
        self.thumbs.setMaximumWidth(260)
        self.thumbs.itemClicked.connect(lambda it: self.scroll_to_page(self.thumbs.row(it)))
        if QScroller is not None:
            QScroller.grabGesture(self.thumbs.viewport(), QScroller.ScrollerGestureType.LeftMouseButtonGesture)

        splitter = QSplitter(Qt.Horizontal)
        splitter.addWidget(self.thumbs)   # sol: sayfa önizlemeleri
        splitter.addWidget(self.scroll)   # sağ: sayfalar
        splitter.setStretchFactor(0, 0)
        splitter.setStretchFactor(1, 1)
        self.setCentralWidget(splitter)

    def _action(self, text, slot, shortcut=None):
        act = QAction(text, self)
        act.triggered.connect(slot)
        if shortcut:
            act.setShortcut(QKeySequence(shortcut))
        self.addAction(act)
        return act

    def _button(self, text_or_action, slot=None):
        btn = QToolButton()
        if isinstance(text_or_action, QAction):
            btn.setDefaultAction(text_or_action)
        else:
            btn.setText(text_or_action)
            btn.clicked.connect(slot)
        btn.setToolButtonStyle(Qt.ToolButtonTextOnly)
        return btn

    def _label(self, text, object_name):
        lbl = QLabel(text)
        if object_name:
            lbl.setObjectName(object_name)
        return lbl

    # ---------- dosya işlemleri ----------
    def open_dialog(self):
        if not self._confirm_discard():
            return
        path, _ = QFileDialog.getOpenFileName(self, "PDF Aç", "", "PDF Dosyaları (*.pdf)")
        if path:
            self.open_file(path)

    def open_file(self, path):
        if not self._confirm_discard():
            return
        try:
            doc = fitz.open(path)
        except Exception as ex:
            QMessageBox.critical(self, APP_NAME, f"Dosya açılamadı:\n{ex}")
            return
        if doc.needs_pass:
            QMessageBox.warning(self, APP_NAME, "Parola korumalı PDF'ler şu an desteklenmiyor.")
            doc.close()
            return
        self._set_document(doc, path)
        self.statusBar().showMessage(f"Açıldı: {path}")

    def _set_document(self, doc, path):
        if self.doc is not None and self.doc is not doc:
            self.doc.close()
        self.doc = doc
        self.path = path
        self.dirty = False
        self.undo_stack.clear()
        self.view.set_document(doc)
        self.setWindowTitle(f"{Path(path).name} - {APP_NAME}" if path else APP_NAME)
        self.view.fit_width()
        self.scroll.verticalScrollBar().setValue(0)
        self._load_thumbs()
        self._on_scroll()

    def _confirm_discard(self):
        if not self.dirty:
            return True
        ans = QMessageBox.question(
            self, APP_NAME, "Kaydedilmemiş değişiklikler var. Kaydetmeden devam edilsin mi?",
            QMessageBox.Yes | QMessageBox.No | QMessageBox.Cancel)
        if ans == QMessageBox.Cancel:
            return False
        return ans == QMessageBox.Yes

    def save(self, save_as=False):
        if not self.doc:
            return
        try:
            if not save_as and self.path and self.doc.can_save_incrementally():
                self.doc.saveIncr()
                self.dirty = False
                self.statusBar().showMessage("Kaydedildi.")
                return
            target, _ = QFileDialog.getSaveFileName(
                self, "Farklı Kaydet", self.path or "belge.pdf", "PDF Dosyaları (*.pdf)")
            if not target:
                return
            self.doc.save(target, garbage=3, deflate=True)
            # Kaydedilen dosyayı yeniden aç ki sonraki kayıtlar doğru yere yazılsın
            self._set_document(fitz.open(target), target)
            self.statusBar().showMessage(f"Kaydedildi: {target}")
        except Exception as ex:
            QMessageBox.critical(self, APP_NAME, f"Kaydedilemedi:\n{ex}")

    # ---------- düzenleme ----------
    def set_edit_mode(self, on: bool):
        self.edit_mode = bool(on)
        self.view.edit_mode = self.edit_mode
        self.view.setCursor(Qt.CrossCursor if self.edit_mode else Qt.ArrowCursor)
        self.edit_bar.setVisible(self.edit_mode)
        self.edit_toggle.blockSignals(True)
        self.edit_toggle.setChecked(self.edit_mode)
        self.edit_toggle.blockSignals(False)
        if self.edit_mode:
            self.statusBar().showMessage("Düzenleme modu: sayfaya dokunarak metin ekleyebilirsiniz.")
        else:
            self.statusBar().showMessage("Görüntüleme modu: yalnızca kaydırma yapılır, belge değişmez.")

    def pick_color(self):
        c = QColorDialog.getColor(QColor(*self.text_color), self, "Metin Rengi")
        if c.isValid():
            self.text_color = (c.red(), c.green(), c.blue())

    def on_text_requested(self, page_index, x, y):
        if not self.doc:
            return
        text, ok = QInputDialog.getMultiLineText(self, "Metin Ekle", "Eklenecek metni yazın:")
        if not ok or not text.strip():
            return
        self._push_undo()
        page = self.doc[page_index]
        size = float(self.text_size)
        r, g, b = self.text_color
        kwargs = {"fontsize": size, "color": (r / 255, g / 255, b / 255)}
        if FONT_PATH:
            kwargs.update(fontname="erc", fontfile=FONT_PATH)
        else:
            kwargs.update(fontname="helv")  # yedek: Türkçe karakterler görünmeyebilir
        for k, line in enumerate(text.splitlines()):
            if line.strip():
                page.insert_text(fitz.Point(x, y + size + k * size * 1.25), line, **kwargs)
        self.dirty = True
        self.view.invalidate(page_index)
        self.statusBar().showMessage(f"Sayfa {page_index + 1}'e metin eklendi.")

    def _push_undo(self):
        self.undo_stack.append(self.doc.tobytes())
        if len(self.undo_stack) > 20:
            self.undo_stack.pop(0)

    def undo(self):
        if not self.undo_stack:
            self.statusBar().showMessage("Geri alınacak işlem yok.")
            return
        data = self.undo_stack.pop()
        old = fitz.open(stream=data, filetype="pdf")
        self.view.set_document(old)
        if self.doc is not None:
            self.doc.close()
        self.doc = old
        self.dirty = bool(self.undo_stack)
        self._load_thumbs()
        self.statusBar().showMessage("Son işlem geri alındı.")

    # ---------- gezinme ----------
    def apply_zoom(self, z):
        idx = self.current_page()
        self.view.set_zoom(z)
        self.scroll_to_page(idx)
        self._update_label()

    def fit_width(self):
        idx = self.current_page()
        self.view.fit_width()
        self.scroll_to_page(idx)

    def scroll_to_page(self, i):
        if not self.doc:
            return
        i = max(0, min(i, self.doc.page_count - 1))
        self.scroll.verticalScrollBar().setValue(self.view.page_top(i) - 10)

    def go_page(self, delta):
        if self.doc:
            self.scroll_to_page(self.current_page() + delta)

    def current_page(self):
        if not self.doc:
            return 0
        vb = self.scroll.verticalScrollBar()
        probe = vb.value() + self.scroll.viewport().height() * 0.3
        return self.view.page_at_y(probe)

    def _on_scroll(self, *_):
        if not self.doc:
            return
        idx = self.current_page()
        self._update_label(idx)
        self.thumbs.blockSignals(True)
        if 0 <= idx < self.thumbs.count():
            self.thumbs.setCurrentRow(idx)
        self.thumbs.blockSignals(False)

    def _update_label(self, idx=None):
        if not self.doc:
            self.page_label.setText("")
            return
        if idx is None:
            idx = self.current_page()
        self.page_label.setText(f"Sayfa {idx + 1} / {self.doc.page_count}")

    # ---------- küçük resimler (sağ panel) ----------
    def _load_thumbs(self):
        self._thumb_gen += 1
        self._thumb_next = 0
        self.thumbs.clear()
        if not self.doc:
            return
        for i in range(self.doc.page_count):
            item = QListWidgetItem(str(i + 1))
            item.setTextAlignment(Qt.AlignHCenter | Qt.AlignBottom)
            item.setSizeHint(QSize(150, 200))
            self.thumbs.addItem(item)
        QTimer.singleShot(0, self._thumb_step)

    def _thumb_step(self):
        gen = self._thumb_gen
        if not self.doc or gen != self._thumb_gen:
            return
        for _ in range(4):  # arayüzü dondurmamak için küçük parçalar halinde
            i = self._thumb_next
            if i >= self.thumbs.count():
                return
            pix = self.doc[i].get_pixmap(matrix=fitz.Matrix(0.22, 0.22), alpha=False)
            img = QImage(pix.samples, pix.width, pix.height, pix.stride, QImage.Format_RGB888).copy()
            self.thumbs.item(i).setIcon(QIcon(QPixmap.fromImage(img)))
            self._thumb_next += 1
        QTimer.singleShot(1, self._thumb_step)

    # ---------- kapanış ----------
    def closeEvent(self, event):
        if self._confirm_discard():
            event.accept()
        else:
            event.ignore()


def main():
    if os.name == "nt":
        try:
            import ctypes
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(APP_ID)
        except Exception:
            pass

    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    app.setApplicationVersion(APP_VERSION)
    app.setOrganizationName("Erciyes")
    app.setWindowIcon(QIcon(resource_path("assets/erciyes-pdf.png")))

    win = MainWindow()
    win.show()

    pdfs = [a for a in sys.argv[1:] if a.lower().endswith(".pdf") and os.path.exists(a)]
    if pdfs:
        win.open_file(os.path.abspath(pdfs[0]))

    sys.exit(app.exec())


if __name__ == "__main__":
    main()

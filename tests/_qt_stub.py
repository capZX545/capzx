"""Faithful-enough PyQt6 stub to smoke-test the GUI headlessly.

Widgets only expose the signals/methods they REALLY have, so bugs like
connecting `currentIndexChanged` on a QDoubleSpinBox raise AttributeError
here instead of shipping a broken .exe. For `tests/test_gui.py` only.
"""

import sys
import types


class _Signal:
    def __init__(self):
        self._slot = None
    def connect(self, slot=None):
        self._slot = slot
    def emit(self, *a):
        if self._slot:
            self._slot(*a)


class _Stub:
    def __init__(self, *a, **k):
        pass
    def __getattr__(self, name):
        # no-op for any undefined method. If code does w.missingSignal.connect(...),
        # this returns a plain function (no .connect) -> AttributeError (intended).
        return lambda *a, **k: None


class _AnyAttr:
    def __getattr__(self, name): return self
    def __call__(self, *a, **k): return self


class QDoubleSpinBox(_Stub):
    def __init__(self, *a, **k):
        super().__init__()
        self.valueChanged = _Signal()
    def setRange(self, a, b): pass
    def value(self): return 0.0
    def setValue(self, v): pass
    # intentionally NO currentIndexChanged


class QSpinBox(_Stub):
    def __init__(self, *a, **k):
        super().__init__()
        self.valueChanged = _Signal()
    def setRange(self, a, b): pass
    def value(self): return 0
    def setValue(self, v): pass
    # intentionally NO currentIndexChanged


class QComboBox(_Stub):
    def __init__(self, *a, **k):
        super().__init__()
        self.currentIndexChanged = _Signal()
    def addItems(self, items): pass
    def addItem(self, item): pass
    def currentIndex(self): return 0
    def setCurrentIndex(self, i): pass


class QCheckBox(_Stub):
    def __init__(self, *a, **k):
        super().__init__()
        self.stateChanged = _Signal()
    def setChecked(self, b): pass
    def isChecked(self): return True
    def setCheckState(self, s): pass


class QLineEdit(_Stub):
    def __init__(self, *a, **k):
        super().__init__()
        self.textChanged = _Signal()
    def text(self): return ""
    def setText(self, t): pass


class QPushButton(_Stub):
    def __init__(self, *a, **k):
        super().__init__()
        self.clicked = _Signal()
    def setMenu(self, m): pass
    def setText(self, t): pass


class QListWidget(_Stub):
    def __init__(self, *a, **k):
        super().__init__()
        self.currentRowChanged = _Signal()
    def addItem(self, i): pass
    def addItems(self, items): pass
    def clear(self): pass
    def setCurrentRow(self, i): pass
    def currentRow(self): return 0
    def blockSignals(self, b): pass
    def setFlow(self, f): pass
    def setFixedHeight(self, h): pass


class QListWidgetItem:
    def __init__(self, text=""): pass


class QDockWidget(_Stub):
    def setWidget(self, w): pass


class QMenu(_Stub):
    def addAction(self, *a, **k): return QAction()
    def addSeparator(self): pass
    def exec(self, *a): pass


class QAction(_Stub):
    def __init__(self, *a, **k):
        super().__init__()
        self.triggered = _Signal()
    def setCheckable(self, b): pass
    def setChecked(self, b): pass
    def setText(self, t): pass


class _MenuBar(_Stub):
    def addMenu(self, name): return QMenu()


class QMainWindow(_Stub):
    def menuBar(self): return _MenuBar()


class QApplication(_Stub):
    def __init__(self, argv=None): pass
    def setStyleSheet(self, s): pass
    def exec(self): return 0


class QTimer(_Stub):
    def __init__(self, *a, **k):
        super().__init__()
        self.timeout = _Signal()
    def start(self): pass
    def stop(self): pass
    def isActive(self): return False
    def setInterval(self, ms): pass


class QPointF:
    def __init__(self, x=0.0, y=0.0):
        self._x, self._y = x, y
    def x(self): return self._x
    def y(self): return self._y


class QPainter(_Stub):
    RenderHint = _AnyAttr()


class QImage(_Stub):
    def __init__(self, *a, **k): pass
    def fill(self, *a): pass
    def loadFromData(self, data): return False
    def width(self): return 0
    def height(self): return 0
    def save(self, *a): pass


class QPixmap(_Stub):
    def __init__(self, *a, **k): pass
    def loadFromData(self, data): return True
    def isNull(self): return True


class QTransform(_Stub):
    def __init__(self, *a, **k): pass


class QPainterPath(_Stub):
    def addPolygon(self, p): pass


class QPolygonF(_Stub):
    def __init__(self, pts=None): pass


class QByteArray(_Stub):
    def __init__(self, data=b""): pass


class QPen(_Stub): pass
class QBrush(_Stub): pass


class QColor(_Stub):
    def __init__(self, *a, **k): pass


class QContextMenuEvent(_Stub):
    def globalPos(self): return 0


class QSizePolicy(_Stub):
    Policy = _AnyAttr()


QListWidget.Flow = _AnyAttr()


class QMessageBox(_Stub):
    @staticmethod
    def information(*a, **k): return None
    @staticmethod
    def critical(*a, **k): return None
    @staticmethod
    def warning(*a, **k): return None


class QFileDialog(_Stub):
    @staticmethod
    def getOpenFileName(*a, **k): return ("", "")
    @staticmethod
    def getSaveFileName(*a, **k): return ("", "")
    @staticmethod
    def getExistingDirectory(*a, **k): return ""


class QInputDialog(_Stub):
    @staticmethod
    def getText(*a, **k): return ("", True)
    @staticmethod
    def getItem(*a, **k): return ("", True)


def _make_module(name, attrs):
    mod = types.ModuleType(name)
    for k, v in attrs.items():
        setattr(mod, k, v)
    return mod


QtCore = _make_module("PyQt6.QtCore", {
    "Qt": _AnyAttr(),
    "QTimer": QTimer,
    "QPointF": QPointF,
})
QtGui = _make_module("PyQt6.QtGui", {
    "QPainter": QPainter,
    "QImage": QImage,
    "QColor": QColor,
    "QTransform": QTransform,
    "QContextMenuEvent": QContextMenuEvent,
    "QPolygonF": QPolygonF,
    "QPixmap": QPixmap,
    "QPainterPath": QPainterPath,
    "QByteArray": QByteArray,
    "QPen": QPen,
    "QBrush": QBrush,
})
QtWidgets = _make_module("PyQt6.QtWidgets", {
    "QApplication": QApplication,
    "QMainWindow": QMainWindow,
    "QWidget": _Stub,
    "QVBoxLayout": _Stub,
    "QHBoxLayout": _Stub,
    "QFileDialog": QFileDialog,
    "QMessageBox": QMessageBox,
    "QListWidget": QListWidget,
    "QListWidgetItem": QListWidgetItem,
    "QDockWidget": QDockWidget,
    "QLabel": _Stub,
    "QLineEdit": QLineEdit,
    "QPushButton": QPushButton,
    "QFormLayout": _Stub,
    "QSpinBox": QSpinBox,
    "QDoubleSpinBox": QDoubleSpinBox,
    "QComboBox": QComboBox,
    "QCheckBox": QCheckBox,
    "QFrame": _Stub,
    "QInputDialog": QInputDialog,
    "QSizePolicy": QSizePolicy,
    "QMenu": QMenu,
    "QAction": QAction,
})

pkg = types.ModuleType("PyQt6")
sys.modules["PyQt6"] = pkg
sys.modules["PyQt6.QtCore"] = QtCore
sys.modules["PyQt6.QtGui"] = QtGui
sys.modules["PyQt6.QtWidgets"] = QtWidgets

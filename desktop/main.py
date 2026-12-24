# -*- coding: utf-8 -*-
"""律词 Lexi - Windows 悬浮法务词典（PyQt6）。"""
from __future__ import annotations

import ctypes
import ctypes.wintypes as wt
import html
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

from PyQt6.QtCore import QAbstractNativeEventFilter, QCoreApplication, QEvent, QPoint, QRect, QSize, Qt, QThread, QTimer, pyqtSignal
from PyQt6.QtGui import QAction, QColor, QFont, QGuiApplication, QIcon, QKeySequence, QPainter, QPixmap
from PyQt6.QtWidgets import (
    QApplication, QButtonGroup, QFrame, QHBoxLayout, QLabel, QLineEdit,
    QMainWindow, QMenu, QMessageBox, QPushButton, QScrollArea, QSizePolicy,
    QStackedWidget, QSystemTrayIcon, QVBoxLayout, QWidget,
)

IS_WINDOWS = sys.platform == "win32"
APP_NAME = "律词 Lexi"
APP_DIR = Path(os.getenv("APPDATA", str(Path.home()))) / "LexiDictionary"
CACHE_FILE = APP_DIR / "cache.json"
SETTINGS_FILE = APP_DIR / "settings.json"
WIN_W, WIN_H = 392, 656
WM_HOTKEY = 0x0312
HOTKEY_ID = 0x4C58
MOD_ALT, MOD_CONTROL, MOD_SHIFT, MOD_WIN, MOD_NOREPEAT = 0x1, 0x2, 0x4, 0x8, 0x4000

if IS_WINDOWS:
    user32 = ctypes.WinDLL("user32", use_last_error=True)
else:
    user32 = None


def read_json(path: Path, default):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return default


def write_json(path: Path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(path)


def E(term, phonetic, part, basics, legal, formal, general, lang="en"):
    return {
        "lang": lang, "term": term, "phonetic": phonetic, "part": part,
        "basics": basics, "legal": legal,
        "synonyms": [("合同正式用语", formal), ("普通书面用语", general)],
    }


CURATED = {
    "indemnity": E("indemnity", "/ɪnˈdem.nə.ti/", "noun · 名词", ["赔偿；补偿；保障。", "使某人免受损失或法律责任的承诺。"],
        "法律英语核心词。通常指一方就特定损失、索赔或第三方责任向另一方作出补偿的承诺；注意与 {{damages（损害赔偿金）}}、{{guarantee（担保）}} 区分。",
        ["indemnification", "hold harmless", "compensation", "reparation"], ["protection", "security", "insurance", "safeguard"]),
    "execute": E("execute", "/ˈek.sɪ.kjuːt/", "verb · 动词", ["执行；实施；完成。", "正式签署（合同、契据）使其生效。"],
        "合同法中常指正式签署并完成合同订立手续。{{executed contract}} 指已签署生效的合同，不等同于 {{executory contract（待履行合同）}}。",
        ["enter into", "sign and deliver", "consummate", "effect"], ["carry out", "perform", "complete", "implement"]),
    "consideration": E("consideration", "/kənˌsɪd.əˈreɪ.ʃən/", "noun · 名词", ["考虑；斟酌；体谅。", "对价；约因；为换取承诺而付出的代价。"],
        "英美合同法中，指一方为换取对方承诺而提供的具有法律价值的利益或代价。{{缺乏对价可能导致承诺不具约束力}}，但须结合契据等例外规则判断。",
        ["legal consideration", "quid pro quo", "bargained-for exchange"], ["payment", "recompense", "return", "factor"]),
    "forthwith": E("forthwith", "/ˌfɔːθˈwɪð/", "adverb · 副词", ["立即；马上；毫不迟延地。"],
        "合同通知、补救与违约条款中的正式时间用语，通常要求相关方在收到通知后{{立即履行或采取行动}}；具体时限应结合条款语境解释。",
        ["immediately upon notice", "without delay", "forthwith upon demand"], ["at once", "promptly", "right away", "speedily"]),
    "material": E("material", "/məˈtɪə.ri.əl/", "adjective / noun · 形容词 / 名词", ["物质的；由材料构成的；材料。", "重要的；实质性的；有重大影响的。"],
        "合同中常表示实质性的、足以影响决策或履行的。如 {{material adverse change（重大不利变化）}}、{{material breach（重大违约）}}，通常排除轻微瑕疵。",
        ["substantial", "material adverse", "legally significant"], ["important", "relevant", "significant", "notable"]),
    "party": E("party", "/ˈpɑː.ti/", "noun · 名词", ["聚会；社交活动。", "当事人；一方；参与方。"],
        "合同、诉讼或交易中的当事人或一方，如 {{Party A}}、{{third party}}、{{innocent party}}；正式文件中通常不取“聚会”义。",
        ["contracting party", "party hereto", "principal", "counterparty"], ["participant", "side", "group", "individual"]),
    "waiver": E("waiver", "/ˈweɪ.vər/", "noun · 名词", ["放弃；弃权；免责声明。", "弃权书；权利放弃条款。"],
        "指当事人明示或默示放弃已知权利。合同中常设 {{no waiver 条款}}，防止一次容忍或迟延被解释为永久放弃追究违约的权利。",
        ["express waiver", "release", "renunciation of rights", "forbearance"], ["relinquishment", "giving up", "concession", "surrender"]),
    "force majeure": E("force majeure", "/ˌfɔːs mæˈʒɜː/", "noun phrase · 名词短语", ["不可抗力；人力不可抗拒的情况。"],
        "指超出合理控制、无法预见或避免的重大事件。英美合同常通过 {{force majeure clause}} 分配通知、减损与解除后果；无约定时可能适用 frustration 规则。",
        ["force majeure event", "act of God", "impossibility of performance"], ["uncontrollable event", "unforeseen emergency", "exceptional circumstance"]),
    "termination": E("termination", "/ˌtɜː.mɪˈneɪ.ʃən/", "noun · 名词", ["终止；结束；停止。", "解雇；解除关系。"],
        "合同的终止或解除。需区分 {{termination for convenience（任意解除）}}与 {{termination for cause（因违约解除）}}；通知期、赔偿与存续条款可能不同。",
        ["rescission", "cancellation", "discharge", "expiry"], ["ending", "conclusion", "close", "cessation"]),
    "不可抗力": E("不可抗力", "", "名词短语", ["不能预见、不能避免且不能克服的客观情况。", "致使合同目的不能实现时，可依法部分或全部免除责任的法定事由。"],
        "常用于合同中的 {{force majeure clause（不可抗力条款）}}，约定通知义务、证明责任、减损措施及合同解除后果；不可随意扩大至普通商业风险。",
        ["force majeure", "force majeure event", "act of God"], ["unforeseeable circumstances", "beyond one's control", "uncontrollable event"], "zh"),
    "对价": E("对价", "", "名词", ["一方为换取对方承诺或行为而付出的代价或利益。", "英美合同法中使允诺具有约束力的重要要件。"],
        "对应 {{consideration}}。传统规则要求对价具有法律价值且经过交换；须注意“过去的对价通常不构成有效对价”等限制。",
        ["consideration", "legal consideration", "quid pro quo"], ["payment", "return benefit", "recompense"], "zh"),
    "善意取得": E("善意取得", "", "名词短语", ["无权处分人转让财产时，善意第三人在符合法定条件时取得财产权利的制度。"],
        "对应 {{bona fide acquisition}} 或 {{acquisition in good faith}}。常见要件包括受让人善意、支付合理对价并完成交付或登记。",
        ["bona fide acquisition", "acquisition in good faith", "good-faith purchase"], ["innocent acquisition", "purchase by an innocent buyer"], "zh"),
    "合同": E("合同", "", "名词", ["平等主体之间设立、变更、终止民事法律关系的协议。"],
        "对应 {{contract}}。agreement 可泛指协议，contract 更强调{{可强制执行的合意与对价}}；译法取决于文件性质与适用法。",
        ["contract", "agreement", "covenant", "instrument"], ["arrangement", "understanding", "compact", "deal"], "zh"),
    "违约": E("违约", "", "动词 / 名词", ["违反合同约定或法定义务的行为。", "未按约履行、拒绝履行或履行不符合约定。"],
        "对应 {{breach of contract}}；default 更常用于{{金钱债务到期未付}}或特定违约事件。需区分 material breach 与 minor breach。",
        ["breach of contract", "default", "non-performance"], ["broken promise", "failure to perform", "infringement"], "zh"),
    "赔偿": E("赔偿", "", "动词 / 名词", ["对因侵权或违约造成的损失给予弥补。", "补偿、赔付的钱款或行为。"],
        "按语境选择：{{indemnity}} 强调补偿承诺与责任兜底，{{damages}} 指损害赔偿金，{{compensation}} 为一般补偿。",
        ["indemnification", "damages", "compensation", "restitution"], ["reimbursement", "redress", "recompense"], "zh"),
    "解除": E("解除", "", "动词", ["停止原有的法律关系或约束。", "使合同权利义务归于消灭。"],
        "合同语境常用 {{termination}} 或 {{rescission}}。普通法下解除后果取决于合同条款、违约性质与适用法，不宜一律译为 cancel。",
        ["termination", "rescission", "discharge", "cancellation"], ["ending", "calling off", "cancellation", "dissolution"], "zh"),
    "通知": E("通知", "", "动词 / 名词", ["把事项告知他人。", "告知事项的书面或口头信息。"],
        "对应 {{notice}}。合同通知条款通常规范送达方式、收件地址与视为送达时间；正式权利行使应优先使用 notice。",
        ["notice", "written notice", "notification", "communication"], ["announcement", "advance warning", "information", "intimation"], "zh"),
}


def strip_markers(text: str) -> str:
    return text.replace("{{", "").replace("}}", "")


def legal_html(text: str) -> str:
    safe = html.escape(text).replace("\n", "<br>")
    return re.sub(r"\{\{(.+?)\}\}", r'<span style="background-color:#f8d6d1;color:#9e3f3d;font-weight:600;">\1</span>', safe)


def detect_lang(term: str) -> str:
    return "zh" if re.search(r"[\u3400-\u9fff]", term) else "en"


def http_json(url: str, timeout: float = 9.0):
    req = urllib.request.Request(url, headers={"User-Agent": "LexiDictionary/1.0 (Windows desktop)"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8", errors="replace"))


def translate(text: str, source: str, target: str) -> str:
    text = re.sub(r"\s+", " ", text).strip()
    if not text:
        return ""
    pair = f"{source}|{target}"
    url = "https://api.mymemory.translated.net/get?" + urllib.parse.urlencode({"q": text[:480], "langpair": pair})
    data = http_json(url)
    translated = str((data.get("responseData") or {}).get("translatedText") or "").strip()
    if not translated or translated.lower().startswith("mymemory warning"):
        return ""
    return html.unescape(translated)


def dictionary_api(word: str):
    url = "https://api.dictionaryapi.dev/api/v2/entries/en/" + urllib.parse.quote(word.strip().lower())
    data = http_json(url)
    return data if isinstance(data, list) and data else []


def lookup_online(term: str, lang: str):
    term = re.sub(r"\s+", " ", term).strip()
    key = term.lower() if lang == "en" else term
    curated = CURATED.get(key) or (CURATED.get(re.sub(r"\s+", "", key)) if lang == "zh" else None)
    if curated:
        return curated, "curated"
    if lang == "en":
        dict_data, error_note = [], ""
        try:
            dict_data = dictionary_api(term)
        except Exception as exc:
            error_note = f"开放词典暂不可用（{exc}）。"
        definitions, synonyms, phonetic, pos_name = [], [], "", ""
        for item in dict_data[:2]:
            phonetic = phonetic or item.get("phonetic", "")
            for p in item.get("phonetics", []) or []:
                phonetic = phonetic or p.get("text", "")
            for meaning in item.get("meanings", []) or []:
                if not pos_name:
                    pos_map = {"noun": "名词", "verb": "动词", "adjective": "形容词", "adverb": "副词", "preposition": "介词", "conjunction": "连词", "pronoun": "代词"}
                    pos_name = meaning.get("partOfSpeech", "")
                    pos_name = pos_name + (" · " + pos_map[pos_name] if pos_name in pos_map else "")
                for d in meaning.get("definitions", []) or []:
                    definition = str(d.get("definition", "")).strip()
                    if definition and definition not in definitions:
                        definitions.append(definition)
                    for syn in d.get("synonyms", []) or []:
                        if syn and syn not in synonyms:
                            synonyms.append(syn)
                for syn in meaning.get("synonyms", []) or []:
                    if syn and syn not in synonyms:
                        synonyms.append(syn)
        definitions = definitions[:3]
        zh_defs = []
        if definitions:
            try:
                joined = translate(" ||| ".join(definitions), "en", "zh-CN")
                zh_defs = [x.strip(" |") for x in re.split(r"\|\|\||\n+", joined) if x.strip(" |")]
            except Exception:
                pass
        basics = zh_defs[:3] if zh_defs else definitions[:3]
        if not basics:
            try:
                translation = translate(term, "en", "zh-CN")
                if translation:
                    basics = [translation]
            except Exception:
                pass
        if not basics:
            raise RuntimeError(error_note + "开放词典与在线翻译均未返回结果，请检查网络后重试。")
        formal = [s for s in synonyms if " " in s][:5] or synonyms[:4]
        general = [s for s in synonyms if s not in formal][:8]
        if not synonyms:
            formal, general = [term], ["在线释义"]
        legal = f"{{{{{html.escape(term)} 未命中内置人工法律词库}}。以上为在线基础释义，合同语境下请结合条款、适用法及交易角色进一步核验；可在后续版本配置 DeepL / 大模型术语库增强法律英语解析。"
        return E(term, phonetic, pos_name or "在线词条", basics, legal, formal, general, "en"), "online"

    translation = ""
    errors = []
    try:
        translation = translate(term, "zh-CN", "en")
    except Exception as exc:
        errors.append(str(exc))
    if not translation:
        raise RuntimeError("在线翻译暂未返回结果，请检查网络后重试。" + (" " + "；".join(errors) if errors else ""))
    english_term = re.sub(r"[\"“”]", "", translation).strip()
    definitions, synonyms, phonetic = [], [], ""
    if re.fullmatch(r"[A-Za-z][A-Za-z' -]{0,60}", english_term):
        try:
            data = dictionary_api(english_term)
            for item in data[:2]:
                phonetic = phonetic or item.get("phonetic", "")
                for p in item.get("phonetics", []) or []:
                    phonetic = phonetic or p.get("text", "")
                for meaning in item.get("meanings", []) or []:
                    for d in meaning.get("definitions", []) or []:
                        definition = str(d.get("definition", "")).strip()
                        if definition and definition not in definitions:
                            definitions.append(definition)
                    for syn in meaning.get("synonyms", []) or []:
                        if syn and syn not in synonyms:
                            synonyms.append(syn)
        except Exception:
            pass
    basics = [f"英文对应：{english_term}"]
    if definitions:
        basics.append("英文释义：" + definitions[0][:150] + ("…" if len(definitions[0]) > 150 else ""))
    formal = [english_term] + [s for s in synonyms if " " in s][:4]
    general = [s for s in synonyms if s not in formal][:8] or ["按合同语境选择对应术语"]
    legal = f"{{{{“{html.escape(term)}”未命中内置法务词库}}}}，当前结果为在线翻译及开放词典释义。正式合同翻译请结合定义条款、交易角色与适用法复核，不宜仅依赖机器翻译。"
    return E(term, phonetic, "在线翻译 · 中译英", basics, legal, list(dict.fromkeys(formal)), general, "zh"), "online"


class LookupWorker(QThread):
    result = pyqtSignal(int, dict, str)
    failed = pyqtSignal(int, str)

    def __init__(self, token: int, term: str, lang: str):
        super().__init__()
        self.token, self.term, self.lang = token, term, lang

    def run(self):
        try:
            entry, source = lookup_online(self.term, self.lang)
            self.result.emit(self.token, entry, source)
        except Exception as exc:
            self.failed.emit(self.token, str(exc))


class DragBar(QFrame):
    def __init__(self, win):
        super().__init__()
        self.win = win
        self.setObjectName("header")
        self.setFixedHeight(54)

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.win.begin_drag(event.globalPosition().toPoint())
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if event.buttons() & Qt.MouseButton.LeftButton:
            self.win.drag_to(event.globalPosition().toPoint())
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        self.win.end_drag()
        super().mouseReleaseEvent(event)

    def mouseDoubleClickEvent(self, event):
        self.win.reset_position()
        super().mouseDoubleClickEvent(event)


class HotkeyFilter(QAbstractNativeEventFilter):
    def __init__(self, callback):
        super().__init__()
        self.callback = callback

    def nativeEventFilter(self, event_type, message):
        try:
            if bytes(event_type) in (b"windows_generic_MSG", b"windows_dispatcher_MSG"):
                msg = wt.MSG.from_address(int(message))
                if msg.message == WM_HOTKEY and msg.wParam == HOTKEY_ID:
                    self.callback()
                    return True, 0
        except Exception:
            pass
        return False, 0


class LexiWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.settings = {"hotkey": "Ctrl+Shift+Z", "pinned": True, "pos": None}
        self.settings.update(read_json(SETTINGS_FILE, {}))
        self.cache = read_json(CACHE_FILE, {})
        self.mode = "auto"
        self.current_entry = None
        self.current_source = ""
        self.recording = False
        self.recording_base = ""
        self.hotkey_registered = False
        self.allow_close = False
        self.token = 0
        self.workers = []
        self.dragging = False
        self.drag_offset = QPoint()
        self.tray = None

        flags = Qt.WindowType.FramelessWindowHint | Qt.WindowType.Tool
        if self.settings.get("pinned", True):
            flags |= Qt.WindowType.WindowStaysOnTopHint
        self.setWindowFlags(flags)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setWindowTitle(APP_NAME)
        self.setFixedSize(WIN_W, WIN_H)
        self.setWindowIcon(make_app_icon())
        self.build_ui()
        self.build_tray()
        if IS_WINDOWS:
            self.native_filter = HotkeyFilter(lambda: QTimer.singleShot(0, self.on_global_hotkey))
            QCoreApplication.instance().installNativeEventFilter(self.native_filter)
        QTimer.singleShot(80, self.initial_setup)

    def build_ui(self):
        root = QFrame(); root.setObjectName("root"); self.setCentralWidget(root)
        outer = QVBoxLayout(root); outer.setContentsMargins(0, 0, 0, 0); outer.setSpacing(0)

        self.header = DragBar(self)
        hl = QHBoxLayout(self.header); hl.setContentsMargins(16, 0, 10, 0); hl.setSpacing(9)
        mark = QLabel("律"); mark.setObjectName("brandMark"); mark.setFixedSize(28, 28); mark.setAlignment(Qt.AlignmentFlag.AlignCenter)
        names = QVBoxLayout(); names.setSpacing(0)
        brand = QLabel("律词"); brand.setObjectName("brandName")
        sub = QLabel("法律英语 · 随时可查"); sub.setObjectName("brandSub")
        names.addWidget(brand); names.addWidget(sub)
        hl.addWidget(mark); hl.addLayout(names); hl.addStretch(1)
        self.pin_btn = QPushButton("置顶"); self.pin_btn.setObjectName("headerBtn"); self.pin_btn.setCheckable(True)
        self.pin_btn.setToolTip("切换窗口置顶"); self.pin_btn.clicked.connect(self.toggle_pin)
        self.settings_btn = QPushButton("设置"); self.settings_btn.setObjectName("headerBtn"); self.settings_btn.clicked.connect(self.open_settings)
        self.grip = QLabel("⋮⋮"); self.grip.setObjectName("grip"); self.grip.setToolTip("拖动窗口，双击标题栏可回到右下角")
        hl.addWidget(self.pin_btn); hl.addWidget(self.settings_btn); hl.addWidget(self.grip)
        outer.addWidget(self.header)

        self.stack = QStackedWidget(); outer.addWidget(self.stack, 1)
        self.search_page = self.build_search_page(); self.settings_page = self.build_settings_page()
        self.stack.addWidget(self.search_page); self.stack.addWidget(self.settings_page)

        self.toast = QLabel("", root); self.toast.setObjectName("toast"); self.toast.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.toast.hide(); self.toast_timer = QTimer(self); self.toast_timer.setSingleShot(True); self.toast_timer.timeout.connect(self.toast.hide)
        self.refresh_pin_ui(); self.refresh_mode_ui(); self.refresh_hotkey_ui(); self.refresh_cache_ui()

    def build_search_page(self):
        page = QWidget(); layout = QVBoxLayout(page); layout.setContentsMargins(0, 0, 0, 0); layout.setSpacing(0)
        top = QWidget(); top.setObjectName("searchZone"); tl = QVBoxLayout(top); tl.setContentsMargins(15, 11, 15, 9); tl.setSpacing(8)
        row = QHBoxLayout(); row.setSpacing(4)
        seg = QFrame(); seg.setObjectName("seg"); sl = QHBoxLayout(seg); sl.setContentsMargins(3, 3, 3, 3); sl.setSpacing(2)
        self.mode_group = QButtonGroup(self); self.mode_group.setExclusive(True)
        for key, text in (("auto", "自动识别"), ("en", "英译中"), ("zh", "中译英")):
            b = QPushButton(text); b.setCheckable(True); b.setProperty("modeKey", key); b.setObjectName("segBtn"); b.clicked.connect(lambda checked=False, k=key: self.set_mode(k))
            self.mode_group.addButton(b); sl.addWidget(b)
        row.addWidget(seg); row.addStretch(1)
        self.pin_hint = QLabel("● 已置顶 · 可拖动"); self.pin_hint.setObjectName("hint")
        row.addWidget(self.pin_hint); tl.addLayout(row)

        srow = QHBoxLayout(); srow.setSpacing(7)
        self.input = QLineEdit(); self.input.setObjectName("searchInput"); self.input.setPlaceholderText("输入英文或中文…"); self.input.setMaxLength(60); self.input.setClearButtonEnabled(True)
        self.input.textChanged.connect(self.update_hint); self.input.returnPressed.connect(self.query_current)
        self.query_btn = QPushButton("查询"); self.query_btn.setObjectName("queryBtn"); self.query_btn.setFixedSize(54, 42); self.query_btn.clicked.connect(self.query_current)
        srow.addWidget(self.input, 1); srow.addWidget(self.query_btn); tl.addLayout(srow)

        mrow = QHBoxLayout(); mrow.setSpacing(5)
        for term in ("indemnity", "对价", "execute"):
            q = QPushButton(term); q.setObjectName("chip"); q.clicked.connect(lambda checked=False, t=term: self.quick_query(t)); mrow.addWidget(q)
        mrow.addStretch(1); self.detect_hint = QLabel("自动识别语种"); self.detect_hint.setObjectName("hint"); mrow.addWidget(self.detect_hint); tl.addLayout(mrow)
        layout.addWidget(top)

        line = QFrame(); line.setFixedHeight(1); line.setStyleSheet("background:#f1f2ef;"); layout.addWidget(line)
        self.scroll = QScrollArea(); self.scroll.setObjectName("resultScroll"); self.scroll.setWidgetResizable(True); self.scroll.setFrameShape(QFrame.Shape.NoFrame); self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        layout.addWidget(self.scroll, 1)
        return page

    def build_settings_page(self):
        outer = QWidget(); ol = QVBoxLayout(outer); ol.setContentsMargins(0, 0, 0, 0); ol.setSpacing(0)
        head = QFrame(); head.setObjectName("settingsHead"); hl = QHBoxLayout(head); hl.setContentsMargins(10, 0, 10, 0)
        back = QPushButton("‹ 返回查词"); back.setObjectName("textBtn"); back.clicked.connect(self.close_settings)
        title = QLabel("热键与在线查询"); title.setObjectName("settingsTitle"); hl.addWidget(back); hl.addStretch(1); hl.addWidget(title); hl.addStretch(1); hl.addSpacing(62); ol.addWidget(head)
        scroll = QScrollArea(); scroll.setWidgetResizable(True); scroll.setFrameShape(QFrame.Shape.NoFrame); scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        body = QWidget(); bl = QVBoxLayout(body); bl.setContentsMargins(16, 5, 16, 18); bl.setSpacing(0)
        bl.addWidget(self.section_title("划词快捷键")); bl.addWidget(self.section_desc("在任意软件选中文字后按此热键，自动抓取文本并识别语种查询。若被占用会提示更换。"))
        self.hotkey_btn = QPushButton(""); self.hotkey_btn.setObjectName("recordBtn"); self.hotkey_btn.setMinimumHeight(54); self.hotkey_btn.clicked.connect(self.toggle_recording); bl.addWidget(self.hotkey_btn)
        self.record_status = QLabel("当前热键可用"); self.record_status.setObjectName("hint"); bl.addWidget(self.record_status); bl.addSpacing(8); bl.addWidget(self.section_line())
        bl.addWidget(self.section_title("在线词典与内置法务词库")); bl.addWidget(self.section_desc("内置高频法律词条提供音标、词性、法律僻义与语域同义替换；其余词条自动调用开放词典与在线翻译。网络不可用时可直接查询已缓存词条。"))
        bl.addWidget(self.note_box("查询链路：内置法务词库 → 本地缓存 → Free Dictionary API + MyMemory 在线翻译。无需 API Key；公共接口有速率限制。")); bl.addSpacing(10); bl.addWidget(self.section_line())
        bl.addWidget(self.section_title("本地缓存")); self.cache_stats = QLabel(""); self.cache_stats.setObjectName("cacheStats"); bl.addWidget(self.cache_stats)
        self.cache_list = QLabel(""); self.cache_list.setObjectName("cacheList"); self.cache_list.setWordWrap(True); bl.addWidget(self.cache_list)
        clear = QPushButton("清空全部缓存"); clear.setObjectName("dangerBtn"); clear.clicked.connect(self.confirm_clear_cache); bl.addWidget(clear); bl.addSpacing(10); bl.addWidget(self.section_line())
        bl.addWidget(self.section_title("悬浮窗口")); self.pin_switch = QPushButton("窗口置顶：开启"); self.pin_switch.setObjectName("outlineBtn"); self.pin_switch.clicked.connect(self.toggle_pin); bl.addWidget(self.pin_switch)
        reset = QPushButton("重置到屏幕右下角"); reset.setObjectName("outlineBtn"); reset.clicked.connect(self.reset_position); bl.addWidget(reset); bl.addSpacing(10); bl.addWidget(self.section_line())
        bl.addWidget(self.note_box("历史与缓存位置：%APPDATA%\\LexiDictionary。关闭窗口会最小化到系统托盘，右键托盘图标可查询剪贴板、打开设置或退出。"))
        bl.addStretch(1); scroll.setWidget(body); ol.addWidget(scroll, 1)
        return outer

    def section_title(self, text):
        label = QLabel(text); label.setObjectName("sectionTitle"); return label

    def section_desc(self, text):
        label = QLabel(text); label.setObjectName("sectionDesc"); label.setWordWrap(True); return label

    def section_line(self):
        line = QFrame(); line.setFixedHeight(1); line.setStyleSheet("background:#eceeea;margin:10px 0;"); return line

    def note_box(self, text):
        label = QLabel(text); label.setObjectName("noteBox"); label.setWordWrap(True); return label

    def build_tray(self):
        if not QSystemTrayIcon.isSystemTrayAvailable():
            return
        self.tray = QSystemTrayIcon(make_app_icon(), self); self.tray.setToolTip(APP_NAME + " · 随时查词")
        menu = QMenu()
        for text, slot in (("显示律词", self.show_and_raise), ("查询剪贴板", self.query_clipboard), ("热键与缓存设置", self.open_settings_external)):
            action = QAction(text, self); action.triggered.connect(slot); menu.addAction(action)
        menu.addSeparator(); quit_action = QAction("退出", self); quit_action.triggered.connect(self.quit_app); menu.addAction(quit_action)
        self.tray.setContextMenu(menu); self.tray.activated.connect(self.tray_activated); self.tray.show()

    def initial_setup(self):
        self.restore_position()
        if IS_WINDOWS:
            self.register_hotkey(self.settings.get("hotkey", "Ctrl+Shift+Z"), silent=False)
        else:
            self.record_status.setText("全局划词热键仅支持 Windows")
        self.perform_query("indemnity")

    def restore_position(self):
        pos = self.settings.get("pos")
        if isinstance(pos, list) and len(pos) == 2:
            p = QPoint(int(pos[0]), int(pos[1])); self.move(self.clamp_point(p))
        else:
            self.default_position()

    def default_position(self):
        geo = QGuiApplication.primaryScreen().availableGeometry()
        self.move(geo.x() + geo.width() - self.width() - 18, geo.y() + geo.height() - self.height() - 18)

    def clamp_point(self, p: QPoint) -> QPoint:
        geo = QGuiApplication.primaryScreen().availableGeometry()
        x = min(max(p.x(), geo.x() - 4), geo.x() + geo.width() - self.width() + 4)
        y = min(max(p.y(), geo.y()), geo.y() + geo.height() - self.height())
        return QPoint(x, y)

    def reset_position(self):
        self.default_position(); self.settings["pos"] = None; write_json(SETTINGS_FILE, self.settings); self.show_toast("已重置到屏幕右下角")

    def begin_drag(self, global_pos):
        self.dragging = True; self.drag_offset = global_pos - self.frameGeometry().topLeft()

    def drag_to(self, global_pos):
        if self.dragging:
            self.move(self.clamp_point(global_pos - self.drag_offset))

    def end_drag(self):
        if self.dragging:
            self.dragging = False; self.settings["pos"] = [self.x(), self.y()]; write_json(SETTINGS_FILE, self.settings)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if hasattr(self, "toast"):
            self.toast.adjustSize(); self.toast.move((self.width() - self.toast.width()) // 2, self.height() - self.toast.height() - 16)

    def show_toast(self, text, ms=2200):
        self.toast.setText(text); self.toast.adjustSize(); self.resizeEvent(None); self.toast.show(); self.toast.raise_(); self.toast_timer.start(ms)

    def show_and_raise(self):
        self.showNormal(); self.raise_(); self.activateWindow()

    def tray_activated(self, reason):
        if reason == QSystemTrayIcon.ActivationReason.Trigger or reason == QSystemTrayIcon.ActivationReason.DoubleClick:
            self.show_and_raise()

    def closeEvent(self, event):
        if self.allow_close:
            event.accept()
        else:
            event.ignore(); self.hide()
            if self.tray and not getattr(self, "_tray_notice_shown", False):
                self._tray_notice_shown = True; self.tray.showMessage(APP_NAME, "律词已驻留系统托盘，按 Ctrl+Shift+Z 可随时划词查询。", QSystemTrayIcon.MessageIcon.Information, 2500)

    def quit_app(self):
        self.unregister_hotkey(); self.allow_close = True; QApplication.instance().quit()

    def open_settings(self):
        self.stack.setCurrentWidget(self.settings_page); self.settings_btn.setText("查词"); self.settings_btn.clicked.disconnect(); self.settings_btn.clicked.connect(self.close_settings); self.refresh_cache_ui()

    def open_settings_external(self):
        self.show_and_raise(); self.open_settings()

    def close_settings(self):
        self.cancel_recording(); self.stack.setCurrentWidget(self.search_page); self.settings_btn.setText("设置"); self.settings_btn.clicked.disconnect(); self.settings_btn.clicked.connect(self.open_settings)

    def refresh_pin_ui(self):
        pinned = bool(self.settings.get("pinned", True)); self.pin_btn.setText("置顶" if pinned else "取消置顶"); self.pin_btn.setChecked(pinned)
        self.pin_switch.setText("窗口置顶：" + ("开启" if pinned else "关闭")); self.pin_hint.setText("● 已置顶 · 可拖动" if pinned else "○ 未置顶 · 可拖动")

    def toggle_pin(self):
        self.settings["pinned"] = not self.settings.get("pinned", True); write_json(SETTINGS_FILE, self.settings)
        geo = self.geometry(); was_visible = self.isVisible(); self.unregister_hotkey()
        flags = Qt.WindowType.FramelessWindowHint | Qt.WindowType.Tool
        if self.settings["pinned"]:
            flags |= Qt.WindowType.WindowStaysOnTopHint
        self.setWindowFlags(flags); self.refresh_pin_ui()
        if was_visible: self.show(); self.setGeometry(geo); QTimer.singleShot(80, lambda: self.register_hotkey(self.settings.get("hotkey", "Ctrl+Shift+Z"), silent=True))

    def set_mode(self, mode):
        self.mode = mode; self.refresh_mode_ui(); self.update_hint()
        if self.input.text().strip(): self.query_current()

    def refresh_mode_ui(self):
        for b in self.mode_group.buttons(): b.setChecked(b.property("modeKey") == self.mode)

    def update_hint(self):
        term = self.input.text().strip()
        if not term:
            self.detect_hint.setText({"auto": "自动识别语种", "en": "英 → 中", "zh": "中 → 英"}[self.mode]); return
        detected = detect_lang(term); warn = False
        if self.mode == "auto": text = "识别为英文 · 英 → 中" if detected == "en" else "识别为中文 · 中 → 英"
        elif self.mode == "en": text = "英 → 中" if detected == "en" else "当前需输入英文"; warn = detected != "en"
        else: text = "中 → 英" if detected == "zh" else "当前需输入中文"; warn = detected != "zh"
        self.detect_hint.setText(text); self.detect_hint.setProperty("warn", warn); self.detect_hint.style().unpolish(self.detect_hint); self.detect_hint.style().polish(self.detect_hint)

    def quick_query(self, term):
        self.mode = "auto"; self.refresh_mode_ui(); self.input.setText(term); self.perform_query(term)

    def query_current(self):
        self.perform_query(self.input.text())

    def effective_lang(self, term):
        return detect_lang(term) if self.mode == "auto" else self.mode

    def perform_query(self, raw):
        term = re.sub(r"\s+", " ", raw or "").strip()[:60]
        if not term: self.show_toast("请输入要查询的英文或中文"); self.input.setFocus(); return
        self.input.setText(term); lang = self.effective_lang(term)
        if (self.mode == "en" and detect_lang(term) != "en") or (self.mode == "zh" and detect_lang(term) != "zh"):
            self.render_message("当前方向与输入语种不一致", "请切换为对应语种，或使用“自动识别”。可选“自动识别”后重试。"); return
        key = f"{lang}:{term.lower() if lang == 'en' else term}"
        cached = self.cache.get(key)
        if cached:
            cached["ts"] = int(time.time()); write_json(CACHE_FILE, self.cache); self.refresh_cache_ui(); self.render_entry(cached["entry"], True, 4); return
        self.token += 1; token = self.token
        self.render_loading(term, lang)
        worker = LookupWorker(token, term, lang); self.workers.append(worker)
        worker.result.connect(self.lookup_finished); worker.failed.connect(self.lookup_failed); worker.finished.connect(lambda w=worker: self.worker_done(w)); worker.start()

    def worker_done(self, worker):
        if worker in self.workers: self.workers.remove(worker)
        worker.deleteLater()

    def lookup_finished(self, token, entry, source):
        if token != self.token: return
        key = f"{entry['lang']}:{entry['term'].lower() if entry['lang'] == 'en' else entry['term']}"
        self.cache[key] = {"entry": entry, "ts": int(time.time())}; write_json(CACHE_FILE, self.cache); self.refresh_cache_ui(); self.render_entry(entry, False, int(time.time() * 1000) % 120 + 180)

    def lookup_failed(self, token, message):
        if token == self.token: self.render_message("查询未完成", message + "\n请检查网络连接，或稍后重试。已缓存的词条仍可离线查询。")

    def clear_result_container(self):
        old = self.scroll.takeWidget()
        if old is not None: old.deleteLater()

    def base_result_widget(self):
        self.clear_result_container(); box = QWidget(); box.setObjectName("resultBox"); layout = QVBoxLayout(box); layout.setContentsMargins(16, 13, 16, 18); layout.setSpacing(0); self.scroll.setWidget(box); return box, layout

    def render_loading(self, term, lang):
        box, layout = self.base_result_widget(); layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        status = QLabel("正在查询 “" + term + "”…"); status.setObjectName("loadingTitle"); status.setAlignment(Qt.AlignmentFlag.AlignCenter)
        sub = QLabel("内置法务词库 → 本地缓存 → 在线词典与翻译"); sub.setObjectName("emptyText"); sub.setAlignment(Qt.AlignmentFlag.AlignCenter); sub.setWordWrap(True)
        layout.addStretch(1); layout.addWidget(status); layout.addSpacing(8); layout.addWidget(sub); layout.addStretch(1)

    def render_message(self, title, detail):
        self.current_entry = None; box, layout = self.base_result_widget(); layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        t = QLabel(title); t.setObjectName("emptyTitle"); t.setAlignment(Qt.AlignmentFlag.AlignCenter); d = QLabel(detail); d.setObjectName("emptyText"); d.setAlignment(Qt.AlignmentFlag.AlignCenter); d.setWordWrap(True); d.setMaximumWidth(285)
        layout.addStretch(1); layout.addWidget(t); layout.addSpacing(8); layout.addWidget(d); layout.addSpacing(14)
        again = QPushButton("重试当前查询"); again.setObjectName("outlineBtn"); again.clicked.connect(self.query_current); layout.addWidget(again, 0, Qt.AlignmentFlag.AlignHCenter); layout.addStretch(1)

    def render_entry(self, entry, cached, latency):
        self.current_entry = entry; box, layout = self.base_result_widget(); layout.setSpacing(0)
        top = QHBoxLayout(); badge = QLabel("缓存命中" if cached else "在线释义 · 已缓存"); badge.setObjectName("cacheBadge" if cached else "onlineBadge"); lat = QLabel(("英 → 中" if entry["lang"] == "en" else "中 → 英") + f" · {latency} ms"); lat.setObjectName("hint")
        copy_btn = QPushButton("复制"); copy_btn.setObjectName("miniBtn"); copy_btn.clicked.connect(self.copy_result); top.addWidget(badge); top.addWidget(lat); top.addStretch(1); top.addWidget(copy_btn); layout.addLayout(top); layout.addSpacing(9)
        word = QLabel(html.escape(entry["term"])); word.setObjectName("wordTitle"); word.setWordWrap(True); word.setTextFormat(Qt.TextFormat.PlainText); layout.addWidget(word)
        if entry.get("phonetic"): ph = QLabel(entry["phonetic"]); ph.setObjectName("phonetic"); layout.addWidget(ph)
        part = QLabel(html.escape(entry["part"]) + "  ·  " + ("英文词条" if entry["lang"] == "en" else "中文词条")); part.setObjectName("kind"); layout.addWidget(part); layout.addSpacing(13)
        layout.addWidget(self.result_heading("基础释义", "BASIC MEANING")); basics = QLabel(); basics.setObjectName("bodyText"); basics.setTextFormat(Qt.TextFormat.RichText); basics.setWordWrap(True); basics.setText("<br>".join(f'<span style="color:#a2a9a4;font-family:Consolas;">{i+1:02d}</span>&nbsp;&nbsp;{html.escape(x)}' for i, x in enumerate(entry["basics"]))); layout.addWidget(basics); layout.addSpacing(14)
        callout = QFrame(); callout.setObjectName("legalBox"); cl = QVBoxLayout(callout); cl.setContentsMargins(12, 10, 12, 12); cl.setSpacing(6)
        lt = QLabel("◆  熟词僻义 · 法律英语重点" if entry["lang"] == "en" else "◆  法务语境 · 译法辨析"); lt.setObjectName("legalTitle"); lb = QLabel(legal_html(entry["legal"])); lb.setObjectName("legalText"); lb.setWordWrap(True); lb.setTextFormat(Qt.TextFormat.RichText); cl.addWidget(lt); cl.addWidget(lb); layout.addWidget(callout); layout.addSpacing(14)
        layout.addWidget(self.result_heading("同义替换词", "REGISTER MATTERS")); layout.addSpacing(2)
        for idx, (label, words) in enumerate(entry.get("synonyms", [])):
            title = QLabel(("■  " if idx == 0 else "■  ") + label); title.setObjectName("formalLabel" if idx == 0 else "generalLabel")
            chips = QLabel("  ".join(html.escape(w) for w in words) or "—"); chips.setObjectName("formalWords" if idx == 0 else "generalWords"); chips.setWordWrap(True); chips.setTextFormat(Qt.TextFormat.PlainText); layout.addWidget(title); layout.addSpacing(4); layout.addWidget(chips); layout.addSpacing(9)
        note = QLabel("本地缓存读取，未发起网络请求" if cached else "本次结果已写入本地缓存"); note.setObjectName("resultNote"); layout.addSpacing(2); layout.addWidget(note); layout.addStretch(1); self.scroll.verticalScrollBar().setValue(0)

    def result_heading(self, cn, en):
        wrap = QWidget(); hl = QHBoxLayout(wrap); hl.setContentsMargins(0, 0, 0, 7); a = QLabel(cn); a.setObjectName("sectionLabel"); b = QLabel(en); b.setObjectName("sectionEn"); hl.addWidget(a); hl.addStretch(1); hl.addWidget(b); return wrap

    def copy_result(self):
        if not self.current_entry: return
        e = self.current_entry; lines = [e["term"], e.get("phonetic", ""), e["part"], "", "基础释义"] + [f"{i+1}. {x}" for i, x in enumerate(e["basics"])] + ["", "法律语境", strip_markers(e["legal"]), "", "同义替换"]
        lines += [label + "：" + "、".join(words) for label, words in e.get("synonyms", [])]
        QApplication.clipboard().setText("\n".join(x for x in lines if x is not None)); self.show_toast("释义已复制到剪贴板")

    def refresh_cache_ui(self):
        items = sorted(self.cache.items(), key=lambda kv: kv[1].get("ts", 0), reverse=True); count = len(items)
        size = len(json.dumps(self.cache, ensure_ascii=False).encode("utf-8")); size_text = f"{max(1, round(size / 1024))} KB" if size < 1024 * 1024 else f"{size / 1024 / 1024:.1f} MB"
        self.cache_stats.setText(f"缓存词条  {count} 条     占用空间  {size_text}")
        if not items: self.cache_list.setText("缓存为空，下一次查询将重新联网请求释义。"); return
        lines = []
        for _, item in items[:10]:
            e = item["entry"]; ts = item.get("ts", 0); ago = "刚刚" if time.time() - ts < 60 else time.strftime("%m-%d %H:%M", time.localtime(ts)); lines.append(f"{e['term']}    {ago}")
        self.cache_list.setText("\n".join(lines))

    def confirm_clear_cache(self):
        if QMessageBox.question(self, "清空本地缓存", f"确认清空 {len(self.cache)} 条缓存词条？清空后无法恢复。", QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No) == QMessageBox.StandardButton.Yes:
            self.cache = {}; write_json(CACHE_FILE, self.cache); self.refresh_cache_ui(); self.show_toast("本地缓存已清空")

    def refresh_hotkey_ui(self):
        combo = self.settings.get("hotkey", "Ctrl+Shift+Z"); pretty = combo.replace("+", "  +  "); self.hotkey_btn.setText(pretty if not self.recording else "请直接按下新的组合键…  Esc 取消")

    def toggle_recording(self):
        if self.recording: self.cancel_recording(); return
        if not IS_WINDOWS: self.show_toast("全局热键仅支持 Windows"); return
        self.recording = True; self.recording_base = self.settings.get("hotkey", "Ctrl+Shift+Z"); self.refresh_hotkey_ui(); self.record_status.setText("正在录制：请同时按下 Ctrl / Alt 与一个主键，按 Esc 取消"); self.setFocus(); self.grabKeyboard()

    def cancel_recording(self):
        if not self.recording: return
        self.recording = False; self.releaseKeyboard(); self.refresh_hotkey_ui(); self.record_status.setText("已取消录制，保留原快捷键")

    def keyPressEvent(self, event):
        if not self.recording:
            super().keyPressEvent(event); return
        if event.key() == Qt.Key.Key_Escape: self.cancel_recording(); return
        if event.key() in (Qt.Key.Key_Control, Qt.Key.Key_Shift, Qt.Key.Key_Alt, Qt.Key.Key_Meta): return
        seq = QKeySequence(event.keyCombination()).toString(QKeySequence.SequenceFormat.PortableText)
        if not seq: return
        self.recording = False; self.releaseKeyboard(); self.apply_new_hotkey(seq); event.accept()

    def apply_new_hotkey(self, seq):
        normalized = seq.replace("Meta", "Win")
        old = self.settings.get("hotkey", "Ctrl+Shift+Z")
        if "+" not in normalized or not any(x in normalized for x in ("Ctrl", "Alt")):
            self.refresh_hotkey_ui(); self.record_status.setText("组合键无效：至少包含 Ctrl 或 Alt 与一个主键"); self.show_toast("快捷键未包含有效修饰键"); return
        if self.register_hotkey(normalized, silent=False):
            self.settings["hotkey"] = normalized; write_json(SETTINGS_FILE, self.settings); self.record_status.setText("已注册 " + normalized.replace("+", " + ") + "，现在可在任意软件中划词"); self.show_toast("划词快捷键已更新")
        else:
            self.settings["hotkey"] = old; self.register_hotkey(old, silent=True); self.refresh_hotkey_ui(); self.record_status.setText("注册失败，已恢复原快捷键 " + old)
            QMessageBox.warning(self, "快捷键注册失败", f"{normalized.replace('+', ' + ')} 已被系统或其他应用占用。\n\n已保留原快捷键；请点击“重新录制”更换一组组合键。")

    def sequence_to_hotkey(self, seq):
        parts = [p for p in seq.replace(" ", "").split("+") if p]
        if not parts: return None, None
        mods = 0
        for p in parts[:-1]:
            if p == "Ctrl": mods |= MOD_CONTROL
            elif p == "Alt": mods |= MOD_ALT
            elif p == "Shift": mods |= MOD_SHIFT
            elif p in ("Win", "Meta"): mods |= MOD_WIN
        key = parts[-1].upper(); aliases = {"SPACE": 0x20, "TAB": 0x09, "ESC": 0x1B, "RETURN": 0x0D, "ENTER": 0x0D, "BACKSPACE": 0x08, "DELETE": 0x2E, "INSERT": 0x2D, "HOME": 0x24, "END": 0x23, "PAGEUP": 0x21, "PAGEDOWN": 0x22, "UP": 0x26, "DOWN": 0x28, "LEFT": 0x25, "RIGHT": 0x27}
        if len(key) == 1 and key.isalnum(): vk = ord(key)
        elif re.fullmatch(r"F([1-9]|1[0-2])", key): vk = 0x70 + int(key[1:]) - 1
        else: vk = aliases.get(key)
        return (mods | MOD_NOREPEAT, vk) if vk else (None, None)

    def unregister_hotkey(self):
        if IS_WINDOWS and self.hotkey_registered:
            try: user32.UnregisterHotKey(int(self.winId()), HOTKEY_ID)
            except Exception: pass
            self.hotkey_registered = False

    def register_hotkey(self, seq, silent=False):
        if not IS_WINDOWS: return False
        self.unregister_hotkey(); mods, vk = self.sequence_to_hotkey(seq)
        if not vk: return False
        ok = bool(user32.RegisterHotKey(int(self.winId()), HOTKEY_ID, mods, vk))
        if not ok:
            err = ctypes.get_last_error()
            if not silent: self.show_toast(f"热键注册失败（Windows 错误 {err}）")
            return False
        self.hotkey_registered = True; return True

    def on_global_hotkey(self):
        if self.stack.currentWidget() is not self.search_page: self.close_settings()
        previous = QApplication.clipboard().text()
        if IS_WINDOWS:
            VK_CONTROL, VK_C, KEYUP = 0x11, 0x43, 0x0002
            user32.keybd_event(VK_CONTROL, 0, 0, 0); user32.keybd_event(VK_C, 0, 0, 0); user32.keybd_event(VK_C, 0, KEYUP, 0); user32.keybd_event(VK_CONTROL, 0, KEYUP, 0)
        QTimer.singleShot(170, lambda: self.finish_selection_capture(previous))

    def finish_selection_capture(self, previous):
        text = QApplication.clipboard().text().strip()
        if text and len(text) > 100: text = text[:100]
        if not text:
            self.show_toast("未检测到选中文字，请先选中英文或中文"); return
        if previous: QTimer.singleShot(350, lambda: QApplication.clipboard().setText(previous))
        self.mode = "auto"; self.refresh_mode_ui(); self.input.setText(re.sub(r"\s+", " ", text)); self.perform_query(text)

    def query_clipboard(self):
        text = QApplication.clipboard().text().strip()
        if not text: self.show_toast("剪贴板没有可查询的文字"); return
        self.show_and_raise(); self.mode = "auto"; self.refresh_mode_ui(); self.input.setText(text[:60]); self.perform_query(text[:60])


def make_app_icon(size=64):
    pix = QPixmap(size, size); pix.fill(Qt.GlobalColor.transparent); p = QPainter(pix); p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.setBrush(QColor("#252a28")); p.setPen(Qt.PenStyle.NoPen); p.drawRoundedRect(1, 1, size - 2, size - 2, 16, 16)
    p.setPen(QColor("#ffffff")); font = QFont("Microsoft YaHei UI"); font.setPixelSize(int(size * 0.48)); font.setBold(True); p.setFont(font); p.drawText(pix.rect(), Qt.AlignmentFlag.AlignCenter, "律"); p.end(); return QIcon(pix)


QSS = """
* { font-family: 'Microsoft YaHei UI','Microsoft YaHei',sans-serif; color:#252a28; }
QFrame#root { background:#ffffff; border:1px solid #e8ebe7; border-radius:22px; }
QFrame#header { background:#ffffff; border-bottom:1px solid #eceeea; border-top-left-radius:22px; border-top-right-radius:22px; }
#brandMark { background:#252a28; color:#ffffff; border-radius:9px; font-family:'SimSun'; font-size:15px; font-weight:700; }
#brandName { font-size:14px; font-weight:700; } #brandSub { color:#7c847f; font-size:9px; }
#headerBtn { border:0; border-radius:8px; background:transparent; color:#69726d; font-size:10px; padding:7px 7px; }
#headerBtn:hover { background:#f4f5f3; color:#252a28; } #headerBtn:checked { background:#faece9; color:#9f4442; }
#grip { color:#b8beba; font-size:13px; padding-left:3px; }
QWidget#searchZone { background:#ffffff; } QFrame#seg { background:#f3f5f2; border-radius:9px; }
#segBtn { height:26px; border:0; border-radius:7px; background:transparent; color:#7d8580; font-size:10px; padding:0 9px; }
#segBtn:checked { background:#ffffff; color:#252a28; font-weight:600; }
QLineEdit#searchInput { height:42px; background:#f8f9f7; border:1px solid #e1e5e0; border-radius:11px; padding:0 11px; font-size:13px; selection-background-color:#f8d6d1; }
QLineEdit#searchInput:focus { border:1px solid #d5aaa6; background:#ffffff; }
#queryBtn { background:#252a28; color:#ffffff; border:0; border-radius:11px; font-size:11px; font-weight:700; } #queryBtn:hover { background:#9f4442; }
#chip { height:21px; border:1px solid #e9ece8; border-radius:6px; background:#ffffff; color:#77807a; font-size:9px; padding:0 7px; } #chip:hover { color:#252a28; border-color:#cfd4cf; }
#hint { color:#929995; font-size:9px; } #hint[warn="true"] { color:#9f4442; }
QScrollArea#resultScroll { background:#ffffff; border:0; } QWidget#resultBox { background:#ffffff; }
#onlineBadge { background:#eef4ef; color:#526c5c; border-radius:6px; padding:4px 7px; font-size:9px; font-weight:600; }
#cacheBadge { background:#f3f4f1; color:#606963; border-radius:6px; padding:4px 7px; font-size:9px; font-weight:600; }
#miniBtn { border:1px solid #eceeea; border-radius:7px; padding:4px 8px; background:#ffffff; color:#7a827d; font-size:9px; } #miniBtn:hover { color:#252a28; }
#wordTitle { font-family:Georgia,'Times New Roman'; font-size:27px; font-weight:700; color:#252a28; }
#phonetic { color:#69726d; font-family:'Segoe UI'; font-size:12px; margin-top:4px; } #kind { color:#7c847f; font-size:10px; margin-top:5px; }
#sectionLabel { color:#7c847f; font-size:10px; font-weight:700; } #sectionEn { color:#a3aaa5; font-size:9px; }
#bodyText { color:#363c39; font-size:12px; line-height:1.65; }
QFrame#legalBox { background:#fdf5f3; border:1px solid #f1d3cf; border-radius:11px; } #legalTitle { color:#9f4442; font-size:10px; font-weight:700; }
#legalText { color:#4b403e; font-size:12px; line-height:1.65; } #formalLabel { color:#9f4442; font-size:10px; font-weight:700; } #generalLabel { color:#526b5c; font-size:10px; font-weight:700; }
#formalWords { background:#fdf6f4; border:1px solid #f1d3cf; color:#7f4541; border-radius:7px; padding:7px 8px; font-size:11px; }
#generalWords { background:#f4f8f5; border:1px solid #dce7df; color:#4e6558; border-radius:7px; padding:7px 8px; font-size:11px; }
#resultNote { color:#a3aaa5; font-size:9px; border-top:1px dashed #eceeea; padding-top:9px; }
#loadingTitle,#emptyTitle { color:#252a28; font-size:13px; font-weight:700; } #emptyText { color:#7c847f; font-size:11px; line-height:1.7; }
QFrame#settingsHead { height:46px; background:#ffffff; border-bottom:1px solid #eceeea; } #settingsTitle { font-size:12px; font-weight:700; }
#textBtn { border:0; background:transparent; color:#7c847f; font-size:10px; padding:6px; } #textBtn:hover { color:#9f4442; }
#sectionTitle { color:#252a28; font-size:12px; font-weight:700; margin-top:9px; } #sectionDesc { color:#7c847f; font-size:10px; line-height:1.65; margin:4px 0 10px 0; }
#recordBtn { border:1px solid #dfe3de; border-radius:10px; background:#fbfbfa; color:#252a28; font-size:14px; font-weight:700; letter-spacing:1px; } #recordBtn:hover { border-color:#d5aaa6; background:#fdf6f4; }
#noteBox { background:#f6f8f5; border-radius:10px; color:#69726d; font-size:10px; line-height:1.7; padding:10px; }
#cacheStats { color:#252a28; font-size:11px; font-weight:600; margin:6px 0; } #cacheList { background:#fafbf9; border:1px solid #f0f2ef; border-radius:9px; color:#69726d; font-size:10px; line-height:1.8; padding:9px; margin-bottom:8px; }
#dangerBtn { height:34px; border:1px solid #f1d3cf; border-radius:9px; background:#ffffff; color:#9f4442; font-size:11px; font-weight:600; } #dangerBtn:hover { background:#fdf3f1; }
#outlineBtn { height:34px; border:1px solid #dfe3de; border-radius:9px; background:#ffffff; color:#444b47; font-size:11px; font-weight:600; margin-top:7px; } #outlineBtn:hover { background:#f7f8f6; border-color:#cbd0ca; }
#toast { background:#2c322f; color:#ffffff; border-radius:9px; padding:8px 12px; font-size:10px; }
QMenu { background:#ffffff; border:1px solid #dfe3de; padding:5px; } QMenu::item { padding:7px 24px 7px 12px; border-radius:6px; font-size:11px; } QMenu::item:selected { background:#f6f7f4; }
QScrollBar:vertical { background:transparent; width:8px; margin:2px; } QScrollBar::handle:vertical { background:#dfe3de; border-radius:4px; min-height:24px; } QScrollBar::add-line:vertical,QScrollBar::sub-line:vertical { height:0; }
QMessageBox { background:#ffffff; } QMessageBox QLabel { font-size:12px; color:#252a28; }
"""


def main():
    APP_DIR.mkdir(parents=True, exist_ok=True)
    app = QApplication(sys.argv); app.setApplicationName(APP_NAME); app.setOrganizationName("LexiDictionary"); app.setQuitOnLastWindowClosed(False); app.setWindowIcon(make_app_icon()); app.setStyleSheet(QSS)
    win = LexiWindow(); win.show(); win.raise_(); win.activateWindow(); sys.exit(app.exec())


if __name__ == "__main__":
    main()
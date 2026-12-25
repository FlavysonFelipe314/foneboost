"""Reconhece os aparelhos de som ligados ao PC: marca, tipo, bateria e recursos."""
import ctypes as C
import re
import uuid
import winreg
from ctypes import wintypes as W

from ..audio import equalizador

BASE = r"SOFTWARE\Microsoft\Windows\CurrentVersion\MMDevices\Audio"
CONTAINER = "{8c7ed206-3f8a-4827-b3ab-ae9e1faefc6c},2"
FORM = "{1da5d803-d492-4edd-8c23-e0c0ffee7f0e},0"
ENUMERATOR = "{a45c254e-df1c-4efd-8020-67d146a850e0},24"

BRANDS = [
    ("Xiaomi", r"redmi|xiaomi|\bmi (true|air|buds|sport)|poco"), ("Apple", r"airpods|earpods"),
    ("Beats", r"beats|powerbeats"), ("Samsung", r"galaxy buds|samsung|level u"),
    ("Sony", r"\bw[fhi]-|sony|linkbuds|ult wear"), ("JBL", r"\bjbl\b"), ("QCY", r"\bqcy\b"),
    ("Edifier", r"edifier|\bw820|\bw830"), ("Soundcore", r"soundcore|anker"),
    ("Haylou", r"haylou"), ("Philips", r"philips|\bta[hut]\d"), ("Motorola", r"moto|vervebuds"),
    ("Huawei", r"huawei|freebuds|freeclip"), ("Honor", r"honor"), ("Nothing", r"nothing|cmf|ear \("),
    ("Bose", r"bose"), ("Sennheiser", r"sennheiser|momentum|\bhd ?\d{3}"), ("Baseus", r"baseus|bowie"),
    ("Lenovo", r"lenovo|\blp\d{2}"), ("realme", r"realme"), ("OnePlus", r"oneplus"),
    ("OPPO", r"oppo|enco"), ("LG", r"\blg\b|tone free"), ("Marshall", r"marshall"),
    ("Skullcandy", r"skullcandy"), ("Logitech", r"logitech|\bg ?pro|g[3-9]\d{2}\b"),
    ("HyperX", r"hyperx|cloud (ii|alpha|stinger)"), ("Razer", r"razer|kraken|blackshark"),
    ("Pulse", r"pulse|multilaser"), ("Jabra", r"jabra"), ("1MORE", r"1more"),
    ("Google", r"pixel buds"), ("Realtek", r"realtek"), ("AMD", r"\bamd\b"), ("Intel", r"intel"),
]
# Só o que o nome identifica com segurança. Fora daqui, o app diz que não sabe.
ANC_NO = r"redmi buds 6 (play|active)|redmi buds 5a? play|airdots|wh-ch5\d0|wf-c500|tune (5\d0|110|125)"
ANC_YES = (r"redmi buds (4|5|6)( pro| lite)?( \(|$)|airpods (pro|max)|galaxy buds ?(2|3)? ?pro|"
           r"galaxy buds ?2$|galaxy buds fe|w[fh]-1000x|wh-ch7[12]0|quietcomfort|freebuds pro|"
           r"momentum (4|true wireless)|tune (7[67]0|230)nc")
KINDS = {"buds": "Fone sem fio", "over": "Headphone", "wired": "Fone com fio",
         "speaker": "Caixa de som", "laptop": "Alto-falantes do notebook", "screen": "TV ou monitor",
         "virtual": "Saída virtual"}
BUDS = r"buds|earbud|air ?(pods|dots)|\bwf-|freeclip|tws|vibe|wave (buds|1|2|3)|ear \(|enco|liberty"
STEMS = (r"airpods(?! max)|freebuds (4|5|6|pro|se)|earbuds|galaxy buds ?3|redmi buds [345](?! ?pro| play)|"
         r"redmi buds 6 lite|t13|t12|t20|xiaomi buds|ear \(|enco|vibe beam|\bi\d{1,2}s?\b|tws")
OVER = r"\bwh-|headphone|headset|max\b|quietcomfort (ultra h|4|3)|tune (5|7)\d0|kraken|cloud|over"


class Guid(C.Structure):
    _fields_ = [("bytes", C.c_ubyte * 16)]


class PropKey(C.Structure):
    _fields_ = [("fmt", Guid), ("pid", W.ULONG)]


def _key(text, pid):
    return PropKey(Guid((C.c_ubyte * 16)(*uuid.UUID(text).bytes_le)), pid)


COMPUTER = uuid.UUID("00000000-0000-0000-ffff-ffffffffffff")
KEY_BATTERY = _key("104EA319-6EE2-4701-BD47-8DDBF425BBE5", 2)
KEY_CONTAINER = _key("8C7ED206-3F8A-4827-B3AB-AE9E1FAEFC6C", 2)
KEY_CLASS = _key("2BD67D8B-8BEB-48D5-87E0-6CDA3428040A", 10)
_cm = C.WinDLL("cfgmgr32")


def _prop(node, key):
    kind, size, buf = W.ULONG(), W.ULONG(64), C.create_string_buffer(64)
    if _cm.CM_Get_DevNode_PropertyW(node, C.byref(key), C.byref(kind), buf, C.byref(size), 0):
        return None
    return buf.raw[:size.value]


def bluetooth_info():
    """{contêiner: {"battery", "class"}} dos aparelhos Bluetooth presentes."""
    found = {}
    for enumerator in ("BTHENUM", "BTHLE", "BTHLEDEVICE"):
        flags, size = 0x1 | 0x100, W.ULONG()   # por enumerador, só presentes
        if _cm.CM_Get_Device_ID_List_SizeW(C.byref(size), enumerator, flags) or size.value < 2:
            continue
        buf = C.create_unicode_buffer(size.value)
        if _cm.CM_Get_Device_ID_ListW(enumerator, buf, size, flags):
            continue
        for ident in filter(None, buf[:].split("\0")):
            node = W.DWORD()
            if _cm.CM_Locate_DevNodeW(C.byref(node), ident, 0):
                continue
            box = _prop(node, KEY_CONTAINER)
            if not box or len(box) != 16:
                continue
            item = found.setdefault(uuid.UUID(bytes_le=box), {"battery": None, "class": None})
            battery, kind = _prop(node, KEY_BATTERY), _prop(node, KEY_CLASS)
            if battery and battery[0] <= 100:
                item["battery"] = battery[0]
            if kind and len(kind) == 4:
                item["class"] = int.from_bytes(kind, "little")
    found.pop(COMPUTER, None)  # peças do próprio PC, como o adaptador Bluetooth
    return found


def _kind(name, form, bluetooth, device_class):
    low = name.lower()
    if re.search(r"cable|voicemeeter|vb-audio|virtual", low):
        return "virtual"
    if re.search(BUDS, low):
        return "buds"
    if re.search(OVER, low):
        return "over"
    if device_class and (device_class >> 8) & 0x1F == 4:
        minor = (device_class >> 2) & 0x3F
        if minor in (5, 7, 10):
            return "speaker"
        if minor == 6:
            return "over"
    if form in (8, 9):
        return "screen"
    if form in (3, 4, 5):
        return "buds" if bluetooth else "wired"
    return "speaker" if bluetooth or "usb" in low else "laptop"


def describe(name, form=None, bluetooth=False, info=None):
    low, info = name.lower(), info or {}
    kind = _kind(name, form, bluetooth, info.get("class"))
    anc = None
    if re.search(ANC_NO, low):
        anc = False
    elif re.search(ANC_YES, low):
        anc = True
    return {"name": name, "kind": kind, "kind_label": KINDS[kind],
            "shape": "stems" if kind == "buds" and re.search(STEMS, low) else kind,
            "brand": next((b for b, rx in BRANDS if re.search(rx, low)), None),
            "bluetooth": bluetooth, "battery": info.get("battery"), "anc": anc,
            "wearable": kind in ("buds", "over", "wired")}


def _scan(flow):
    bt = bluetooth_info()
    found = []
    with equalizador._open(f"{BASE}\\{flow}") as root:
        guids = [winreg.EnumKey(root, i) for i in range(winreg.QueryInfoKey(root)[0])]
    for guid in guids:
        try:
            with equalizador._open(f"{BASE}\\{flow}\\{guid}") as k, \
                    equalizador._open(f"{BASE}\\{flow}\\{guid}\\Properties") as p:
                state = equalizador._value(k, "DeviceState", 0) & 0xF
                name = equalizador._value(p, equalizador.NAME_KEY, "")
                conn = equalizador._value(p, equalizador.CONNECTION_KEY, "")
                form, blob = equalizador._value(p, FORM), equalizador._value(p, CONTAINER)
                enumerator = str(equalizador._value(p, ENUMERATOR, "")).upper()
        except OSError:
            continue
        if state != 1 or not name:
            continue
        info = None
        if isinstance(blob, bytes) and len(blob) >= 16:
            info = bt.get(uuid.UUID(bytes_le=blob[-16:]))
        wireless = info is not None or enumerator.startswith("BTH")
        found.append({"guid": guid, "label": f"{name} ({conn})", "system_name": f"{conn} ({name})",
                      "active": True, "handsfree": "hands-free" in name.lower(),
                      **describe(name, form, wireless, info)})
    return found


def outputs():
    """Saídas em uso; fones primeiro. A de chamadas ("Hands-Free") fica de fora."""
    found = [d for d in _scan("Render") if not d["handsfree"]]
    return sorted(found, key=lambda d: (not (d["wearable"] and d["bluetooth"]),
                                        not d["wearable"], d["kind"] == "virtual", d["label"]))


def microphones():
    """Microfones; os Bluetooth vão para o fim porque derrubam a qualidade do fone."""
    return sorted(_scan("Capture"), key=lambda d: (d["kind"] == "virtual", d["bluetooth"], d["label"]))


def silent_for(devices, target):
    """Saída que fica muda enquanto o som é tratado."""
    others = [d for d in devices if d["guid"] != target["guid"]]
    return next(iter(sorted(others, key=lambda d: (d["kind"] == "virtual", d["kind"] != "laptop"))), None)

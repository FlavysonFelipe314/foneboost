"""De onde vem o som: qual programa toca e o que o Windows sabe sobre a mídia. Nada sai do PC."""
import ctypes as C
import os
import re
import time
from collections import namedtuple
from ctypes import wintypes

# origem: player, web, jogo, chamada ou outro. minutos: duração da mídia, se conhecida.
Source = namedtuple("Source", "kind minutes key")
NOTHING = Source("outro", None, None)

BROWSERS = {"chrome", "msedge", "firefox", "brave", "opera", "vivaldi", "arc", "zen", "librewolf", "msedgewebview2"}
PLAYERS = {"vlc", "spotify", "mpc-hc64", "mpc-hc", "mpc-be64", "mpv", "wmplayer", "microsoft.media.player", "winamp",
           "foobar2000", "aimp", "musicbee", "itunes", "applemusic", "deezer", "tidal", "potplayermini64", "kodi",
           "plex", "stremio", "stremio-shell-ng", "smplayer", "video.ui"}
CALLS = {"discord", "teams", "ms-teams", "zoom", "whatsapp", "whatsapp.root", "skype", "slack", "webex", "telegram"}
GAMES = re.compile(r"steamapps|epic games|riot games|xboxgames|gog galaxy|ubisoft|rockstar games|ea games|"
                   r"battle\.net|\\games\\|\\jogos\\|roblox|minecraft", re.I)

_user = C.WinDLL("user32")
_user.GetForegroundWindow.restype = wintypes.HWND
_user.GetWindowThreadProcessId.argtypes = [wintypes.HWND, C.POINTER(wintypes.DWORD)]
_user.GetWindowRect.argtypes = [wintypes.HWND, C.POINTER(wintypes.RECT)]


def fullscreen_pid():
    """Processo da janela em tela cheia, ou 0."""
    window, box, pid = _user.GetForegroundWindow(), wintypes.RECT(), wintypes.DWORD()
    if not window or not _user.GetWindowRect(window, C.byref(box)):
        return 0
    _user.GetWindowThreadProcessId(window, C.byref(pid))
    full = box.right - box.left >= _user.GetSystemMetrics(0) and box.bottom - box.top >= _user.GetSystemMetrics(1)
    return pid.value if full else 0


def loudest(own):
    """(nome, caminho, pid) do programa que mais soa agora, sem contar o próprio FoneBoost."""
    from pycaw.pycaw import AudioUtilities, IAudioMeterInformation
    best, name = 0.0005, None
    for session in AudioUtilities.GetAllSessions():
        process = session.Process
        if not process or session.State != 1 or process.pid in own:
            continue
        peak = session._ctl.QueryInterface(IAudioMeterInformation).GetPeakValue()
        if peak > best:
            best, name = peak, process
    if not name:
        return None
    try:
        path = name.exe()
    except Exception:  # processo protegido
        path = ""
    return name.name().lower().removesuffix(".exe"), path, name.pid


def classify(program, media, full):
    """Junta o programa que soa com a mídia anunciada ao Windows."""
    playing = media if media and media["playing"] else None
    key = (media["app"], media["title"], media["artist"]) if playing else None
    name, path, pid = program or ("", "", 0)
    if name in CALLS:
        return Source("chamada", None, name)
    if name and name not in BROWSERS | PLAYERS and (GAMES.search(path) or pid == full):
        return Source("jogo", None, name)
    if playing:
        return Source("player", media["minutes"], key)
    if name in PLAYERS:
        return Source("player", None, name)
    if name in BROWSERS:  # navegador com som, mas sem vídeo nem música anunciados: jogo ou chamada
        return Source("web", None, name)
    return Source("outro", None, name or None)


class Watcher:
    """Lembra a última origem por instantes: entre dois sons, o medidor do programa zera."""

    def __init__(self, media, own):
        self.media, self.own = media, own
        self.program, self.seen, self.checked = None, 0.0, 0.0

    def read(self):
        now = time.monotonic()
        if now - self.checked > 0.9:
            self.checked = now
            program = loudest({os.getpid(), *self.own()})
            if program or now - self.seen > 4:
                self.program, self.seen = program, now
        return classify(self.program, self.media.now, fullscreen_pid())

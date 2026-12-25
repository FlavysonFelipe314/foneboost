"""O que está tocando no PC (Spotify, YouTube no navegador...) e os botões de controle."""
import asyncio
import threading

NAMES = (("spotify", "Spotify"), ("brave", "Brave"), ("chrome", "Chrome"), ("msedge", "Edge"),
         ("308046b0af4a39cb", "Firefox"), ("firefox", "Firefox"), ("opera", "Opera"), ("vlc", "VLC"),
         ("zune", "Media Player"), ("deezer", "Deezer"), ("tidal", "TIDAL"), ("applemusic", "Apple Music"))
PLAYING = 4


def app_name(ident):
    low = (ident or "").lower()
    return next((name for key, name in NAMES if key in low),
                (ident or "").split("!")[0].split("\\")[-1].removesuffix(".exe"))


class Media:
    """`now` é None ou um dicionário com título, artista, capa e botões disponíveis."""

    def __init__(self):
        self.now, self.rev = None, 0
        self.loop = self.session = None
        self.cover_key, self.cover, self.tries = None, None, 0
        self.alive = True

    def start(self):
        threading.Thread(target=self._main, daemon=True).start()

    def stop(self):
        self.alive = False

    def _main(self):
        try:
            asyncio.run(self._run())
        except Exception:  # sem este recurso do Windows, o app segue sem o miniplayer
            self.now = None
            self.rev += 1

    async def _run(self):
        from winrt.windows.media.control import GlobalSystemMediaTransportControlsSessionManager as Manager
        self.loop = asyncio.get_running_loop()
        manager = await Manager.request_async()
        while self.alive:
            try:
                await self._read(manager)
            except OSError:
                self._publish(None)  # o programa fechou no meio da leitura
            await asyncio.sleep(0.4)

    def _pick(self, manager):
        """O que está tocando agora; se nada toca, o último usado."""
        sessions = list(manager.get_sessions())
        current = manager.get_current_session()
        if current and current.get_playback_info().playback_status == PLAYING:
            return current
        return next((s for s in sessions if s.get_playback_info().playback_status == PLAYING), current)

    async def _read(self, manager):
        self.session = session = self._pick(manager)
        if not session:
            return self._publish(None)
        facts, info = await session.try_get_media_properties_async(), session.get_playback_info()
        if not facts or not facts.title:
            return self._publish(None)
        key = (session.source_app_user_model_id, facts.title, facts.artist)
        if key != self.cover_key:
            self.cover_key, self.cover, self.tries = key, None, 0
        # A capa às vezes chega um pouco depois do título.
        if self.cover is None and self.tries < 8:
            self.tries += 1
            self.cover = await self._load_cover(facts.thumbnail)
        length = session.get_timeline_properties().end_time.total_seconds()
        c = info.controls
        self._publish({"app": app_name(key[0]), "title": facts.title, "artist": facts.artist or "",
                       "playing": info.playback_status == PLAYING,
                       "minutes": round(length / 60, 1) if length > 1 else None, "cover": self.cover,
                       "next": c.is_next_enabled, "previous": c.is_previous_enabled,
                       "toggle": c.is_play_pause_toggle_enabled or c.is_pause_enabled or c.is_play_enabled})

    async def _load_cover(self, thumbnail):
        if not thumbnail:
            return None
        from winrt.windows.storage.streams import DataReader
        try:
            stream = await thumbnail.open_read_async()
            size = min(stream.size, 4_000_000)
            reader = DataReader(stream.get_input_stream_at(0))
            await reader.load_async(size)
            data = bytearray(size)
            reader.read_bytes(data)
            return bytes(data) or None
        except OSError:
            return None

    def _publish(self, now):
        if now != self.now:
            self.now = now
            self.rev += 1

    def press(self, action):
        """`action`: toggle, next ou previous."""
        session = self.session
        if not (session and self.loop):
            return
        method = {"toggle": session.try_toggle_play_pause_async, "next": session.try_skip_next_async,
                  "previous": session.try_skip_previous_async}[action]

        async def run():
            try:
                await method()
            except OSError:
                pass  # o programa fechou
        asyncio.run_coroutine_threadsafe(run(), self.loop)

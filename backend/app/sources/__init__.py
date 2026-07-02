from app.config import get_settings
from app.sources.base import RawItem, SourceError, SourcePlugin
from app.sources.rss import RssSource
from app.sources.telegram_web import TelegramWebSource

__all__ = ["RawItem", "SourceError", "SourcePlugin", "get_plugins"]

_plugins: dict[str, SourcePlugin] | None = None


def get_plugins() -> dict[str, SourcePlugin]:
    """Registry of active source plugins keyed by source type.

    telegram_mtproto registers only when API credentials are configured, so the
    rest of the app can treat plugin availability as the single feature switch.
    """
    global _plugins
    if _plugins is None:
        _plugins = {}
        for plugin in (RssSource(), TelegramWebSource()):
            _plugins[plugin.type] = plugin
        if get_settings().telegram_enabled:
            from app.sources.telegram_mtproto import TelegramMtprotoSource

            _plugins["telegram_mtproto"] = TelegramMtprotoSource()
    return _plugins

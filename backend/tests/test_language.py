from app.enrich.language import detect_language, initial_translation_status


def test_detects_russian():
    text = "Российские войска нанесли удар по объектам энергетической инфраструктуры."
    assert detect_language(text) == "ru"


def test_detects_ukrainian():
    text = "Сили оборони України відбили атаку противника на Харківському напрямку."
    assert detect_language(text) == "uk"


def test_detects_english():
    text = "Ukrainian forces repelled an assault near the eastern front line today."
    assert detect_language(text) == "en"


def test_urls_and_handles_ignored():
    text = "Подробнее: https://example.com/very/long/english/path @some_channel #Ukraine"
    assert detect_language(text) == "ru"


def test_too_short_returns_none():
    assert detect_language("ok") is None
    assert detect_language("https://t.me/x") is None


def test_status_mapping():
    assert initial_translation_status("en") == "skipped"
    assert initial_translation_status("ru") == "pending"
    assert initial_translation_status(None) == "pending"

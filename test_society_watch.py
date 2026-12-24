import society_watch as sw
def test_section_never_raises(monkeypatch):
    monkeypatch.setattr(sw, "fetch_society_items", lambda: (_ for _ in ()).throw(RuntimeError("x")))
    assert sw.society_section() == ""
def test_fresh_and_dedupe(monkeypatch, tmp_path):
    monkeypatch.setattr(sw, "STATE", str(tmp_path / "seen.json"))
    items = [{"society": "AGA", "title": "T", "url": "https://x/1", "date": "2026-12-20"}]
    monkeypatch.setattr(sw, "fetch_society_items", lambda: (items, []))
    assert "Society guideline watch" in sw.society_section()
    assert sw.society_section() == ""  # seen dedupe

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
def test_deferred_mark_seen(monkeypatch, tmp_path):
    # mark_seen=False must not persist until commit_society_seen() —
    # a dry run / failed send keeps items fresh for the next run.
    monkeypatch.setattr(sw, "STATE", str(tmp_path / "seen.json"))
    items = [{"society": "AGA", "title": "T", "url": "https://x/1", "date": "2026-12-20"}]
    monkeypatch.setattr(sw, "fetch_society_items", lambda: (items, []))
    assert "Society guideline watch" in sw.society_section(mark_seen=False)
    assert "Society guideline watch" in sw.society_section(mark_seen=False)
    sw.commit_society_seen()
    assert sw.society_section(mark_seen=False) == ""
def test_only_shown_marked_and_generic_url_keyed_by_title(monkeypatch, tmp_path):
    monkeypatch.setattr(sw, "STATE", str(tmp_path / "seen.json"))
    items = [{"society": "ESGE", "title": f"ESGE Guideline {n}",
              "url": "https://www.esge.com/guidelines", "date": ""} for n in range(20)]
    monkeypatch.setattr(sw, "fetch_society_items", lambda: (items, []))
    section = sw.society_section()  # marks seen immediately
    assert section.count("ESGE Guideline") == 15  # shown cap
    # remaining 5 unshown items are still fresh next run, and same-URL
    # items do not suppress each other
    assert sw.society_section().count("ESGE Guideline") == 5

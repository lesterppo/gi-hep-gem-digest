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
def test_search_rows_enriched_and_window_filtered(monkeypatch):
    # Search-endpoint rows have no date: an old EASL-style CPG must be
    # dated by id/subtype enrichment and dropped by the window, a
    # recent one kept with its date.
    from datetime import datetime, timedelta, timezone
    recent = (datetime.now(timezone.utc) - timedelta(days=2)).date().isoformat()
    def fake_get(url):
        if "/search?" in url:
            return [
                {"id": 1, "subtype": "post", "title": "New Clinical Practice Guidelines on TIPS",
                 "url": "https://easl.eu/old"},
                {"id": 2, "subtype": "post", "title": "New Clinical Practice Guidelines on MASLD",
                 "url": "https://easl.eu/new"},
            ]
        if url.endswith("/posts/1?_fields=date"):
            return {"date": "2025-04-02T15:09:33"}
        if url.endswith("/posts/2?_fields=date"):
            return {"date": recent + "T09:00:00"}
        raise RuntimeError("unavailable")
    monkeypatch.setattr(sw, "_get", fake_get)
    monkeypatch.setattr(sw, "WP", [("EASL", "https://easl.eu/wp-json/wp/v2/search?search=guideline&per_page=10")])
    items, errors = sw.fetch_society_items()
    assert [i["url"] for i in items] == ["https://easl.eu/new"]
    assert items[0]["date"] == recent

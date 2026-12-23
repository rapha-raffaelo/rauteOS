import datetime as dt
import json
from urllib.parse import urlparse, parse_qs

import pytest

from newspulse import config, drive_guides as guides, drive_link


@pytest.fixture
def source(tmp_path, monkeypatch):
    monkeypatch.setenv("NEWSPULSE_DRIVE_GUIDES", "1")
    monkeypatch.setattr(config, "DATABASE_PATH", tmp_path / "app.db")
    monkeypatch.setattr(guides, "REGISTRY", {key: (key, key) for key in ["dna", "language", "quality", "pitch", "crisis"]})
    monkeypatch.setattr(drive_link, "token", lambda **kw: "test-token")
    state = {key: dict(id=key, name=key, mimeType="application/vnd.google-apps.document", version="1", modifiedTime="2026-12-23T12:00:00Z") for key in guides.REGISTRY}
    bodies = {key: f"Verbindlicher Inhalt {key}.\n" for key in state}
    calls = []

    def call(url, **kwargs):
        calls.append(url)
        if "docs.googleapis.com" in url:
            key = urlparse(url).path.split("/")[-1]
            paragraph = lambda text: {"paragraph": {"elements": [{"textRun": {"content": text}}]}}
            table = {"table": {"tableRows": [{"tableCells": [{"content": [paragraph("Tabelleninhalt " + key)]}]}]}}
            child = {"documentTab": {"body": {"content": [table]}}}
            return {"revisionId": state[key]["version"], "tabs": [{
                "documentTab": {"body": {"content": [paragraph(bodies[key])]}}, "childTabs": [child]}]}
        # Two pages exercise complete folder traversal, including shared drives.
        query = parse_qs(urlparse(url).query)
        assert query["supportsAllDrives"] == ["true"]
        values = list(state.values())
        return dict(files=values[2:]) if query.get("pageToken") else dict(files=values[:2], nextPageToken="page2")

    monkeypatch.setattr(drive_link, "_call", call)
    return state, bodies, calls


def test_complete_atomic_sync_and_full_multitab_text(source):
    first = guides.sync(force=True)
    assert first["version"] and not first["error"]
    saved = guides.archive(first["version"])
    assert len(saved["guides"]) == 5
    assert "Tabelleninhalt dna" in saved["guides"][0]["text"]
    assert guides.path().stat().st_mode & 0o777 == 0o600
    assert all("text" not in g for g in first["guides"])
    before = len([url for url in source[2] if "docs.googleapis" in url])
    assert guides.sync(force=True)["version"] == first["version"]
    assert len([url for url in source[2] if "docs.googleapis" in url]) == before


def test_unknown_documents_and_archive_do_not_become_instructions(source):
    state, _, _ = source
    state["rogue"] = dict(id="rogue", name="Communications DNA", mimeType="application/vnd.google-apps.document")
    state["folder"] = dict(id="folder", name="Archiv", mimeType="application/vnd.google-apps.folder")
    guides.sync(force=True)
    assert {g["id"] for g in guides.snapshot()["guides"]} == set(guides.REGISTRY)


def test_placeholder_is_visible_but_never_an_instruction(source):
    state, bodies, _ = source
    state["crisis"]["name"] = "[PLATZHALTER] Krisenkommunikation"
    bodies["crisis"] = "PLATZHALTER DARF NICHT ALS ANWEISUNG WIRKEN"
    guides.sync(force=True)
    prompt = guides.enrich_prompt("Schreibe ein Holding Statement in der Krise", channel="test")
    assert "PLATZHALTER DARF NICHT ALS ANWEISUNG WIRKEN" not in prompt
    assert "Noch nicht ausgearbeitete" in prompt
    assert next(g for g in guides.status()["guides"] if g["key"] == "crisis")["status"] == "draft"


def test_first_failure_prevents_model_call(source, monkeypatch):
    monkeypatch.setattr(drive_link, "_call", lambda *a, **k: {"error": {"code": 503}})
    with pytest.raises(guides.GuideUnavailable):
        guides.enrich_prompt("Schreibe einen Pitch", channel="test")
    assert guides.status()["error"]


def test_temporary_outage_retains_last_good_snapshot(source, monkeypatch):
    first = guides.sync(force=True)
    monkeypatch.setattr(drive_link, "_call", lambda *a, **k: {"error": {"code": 503}})
    failed = guides.sync(force=True)
    assert failed["version"] == first["version"]
    assert failed["error"] and not failed["blocked"]
    assert "Verbindlicher Inhalt dna" in guides.enrich_prompt("Pitch", channel="test")


@pytest.mark.parametrize("failure", ["removed", "empty", "denied"])
def test_invalid_sources_do_not_silently_use_outdated_instructions(source, monkeypatch, failure):
    state, bodies, _ = source
    first = guides.sync(force=True)
    if failure == "removed":
        del state["pitch"]
    elif failure == "empty":
        # Empty body AND table content must be rejected.
        original = drive_link._call
        state["pitch"]["version"] = "2"
        monkeypatch.setattr(drive_link, "_call", lambda url, **kw: {"tabs": []} if "/documents/pitch" in url else original(url, **kw))
    else:
        monkeypatch.setattr(drive_link, "_call", lambda *a, **k: {"error": {"code": 403}})
    failed = guides.sync(force=True)
    assert failed["version"] == first["version"] and failed["blocked"]
    with pytest.raises(guides.GuideUnavailable):
        guides.snapshot()
    assert guides.archive(first["version"])


def test_edit_during_fetch_is_not_installed(source, monkeypatch):
    state, bodies, _ = source
    first = guides.sync(force=True)
    state["pitch"]["version"] = "2"
    original = drive_link._call

    def concurrent(url, **kw):
        result = original(url, **kw)
        if "/documents/pitch" in url:
            state["pitch"] = {**state["pitch"], "version": "3"}
        return result

    monkeypatch.setattr(drive_link, "_call", concurrent)
    failed = guides.sync(force=True)
    assert failed["version"] == first["version"] and failed["error"]


def test_pinned_workflow_uses_same_edition_after_background_sync(source):
    state, bodies, _ = source
    first = guides.sync(force=True)

    @guides.pinned
    def workflow():
        before = guides.enrich_prompt("Pitch", channel="writer")
        state["pitch"]["version"] = "2"
        bodies["pitch"] = "NEUE PITCHFASSUNG"
        guides.sync(force=True)
        after = guides.enrich_prompt("Pitch prüfen", channel="reviewer")
        assert first["version"] in before and first["version"] in after
        assert "NEUE PITCHFASSUNG" not in after

    workflow()
    assert "NEUE PITCHFASSUNG" in guides.enrich_prompt("Pitch", channel="next")


def test_routing_never_drops_universal_standards():
    assert guides.BASE <= guides.select_keys("Schreibe eine Kundenmail")
    assert "opportunity" in guides.select_keys("Filtere Themenvorschläge")
    assert "matching" in guides.select_keys("Online-Recherche nach Journalisten")
    assert "pressemitteilung" in guides.select_keys("Prüfe die Pressemitteilung")


def test_reviewer_receives_full_guides_even_when_reference_retrieval_is_off(source, monkeypatch):
    from newspulse import gemini
    guides.sync(force=True)
    captured = []

    def request(url, prompt, key):
        captured.append(prompt)
        raise RuntimeError("transport reached")

    monkeypatch.setattr(gemini, "_request", request)
    with pytest.raises(RuntimeError, match="transport reached"):
        gemini.generate("Prüfe diesen Pitch", use_shared_knowledge=False)
    assert "Verbindlicher Inhalt quality" in captured[0]
    assert "Verbindlicher Inhalt dna" in captured[0]
    assert "Tabelleninhalt pitch" in captured[0]


def test_legacy_overrides_and_dash_rewrite_no_longer_win(source, monkeypatch):
    from newspulse import brain, prose
    monkeypatch.setattr(brain, "_override_source", lambda: {"house_style": "VERALTETE REGEL"})
    assert "VERALTETE REGEL" not in brain.compose("{{brain:house_style}}")
    assert prose.plain("Ein Satz – mit Einschub.") == "Ein Satz – mit Einschub."


def test_statement_accepts_single_sentence_with_attribution_first(source):
    from newspulse import assets
    from newspulse.schemas import AssetDraft
    draft = AssetDraft(title="Einordnung", body="Anna Beispiel, Geschäftsführerin\n\n„Diese Entwicklung braucht Zeit.“", speaker="Anna Beispiel")
    fmt = assets.REGISTRY["statement"]
    assert assets.validate(fmt, draft, assets.Given(speaker="Anna Beispiel")) == []


def test_revoked_connection_blocks_cached_generation(source, monkeypatch):
    guides.sync(force=True)
    def revoked(**kwargs):
        raise drive_link.DriveAuthorizationError('revoked')
    monkeypatch.setattr(drive_link, 'token', revoked)
    assert guides.sync(force=True)['blocked']
    with pytest.raises(guides.GuideUnavailable):
        guides.snapshot()


def test_matching_preserves_contacts_and_records_guide_version(source):
    from newspulse import journalists
    guides.sync(force=True)
    candidates = [{'name': 'Anna', 'email': 'anna@example.org'}, {'name': 'Ben', 'email': ''}]
    def invoke(prompt, **kwargs):
        return json.dumps({'recommendations': [dict(index=i, priority=p,
            strategic_relevance='Belegt im Profil', placement_potential='Belegt im Artikel',
            reason='Passendes Thema', approach='Gezielte Anfrage', email='invented@example.org')
            for i, p in [(0, 'B'), (1, 'A')]]})
    result = journalists.apply_matching_guide('Thema', candidates, invoke=invoke)
    assert [r['name'] for r in result] == ['Ben', 'Anna']
    assert result[0]['email'] == '' and result[1]['email'] == 'anna@example.org'
    assert all(r['guide_version'] == guides.status()['version'] for r in result)
    with pytest.raises(ValueError):
        journalists.apply_matching_guide('Thema', candidates, invoke=lambda *a, **k: '{"recommendations":[]}')


def test_streaming_passes_complete_guides_via_stdin_not_argv(source, monkeypatch):
    from newspulse import streaming, shared_guides
    guides.sync(force=True)
    monkeypatch.setattr(shared_guides, 'enrich_prompt', lambda prompt, **kw: prompt)
    received = {}
    def popen(argv, **kwargs):
        received['argv'] = argv
        received['text'] = kwargs['stdin'].read()
        raise FileNotFoundError('test transport')
    monkeypatch.setattr(streaming.subprocess, 'Popen', popen)
    events = list(streaming.stream_claude('Prüfe einen Pitch'))
    assert events[-1].kind == 'error'
    assert 'Verbindlicher Inhalt dna' in received['text']
    assert 'Verbindlicher Inhalt quality' in received['text']
    assert 'Tabelleninhalt pitch' in received['text']
    assert all('Verbindlicher Inhalt' not in arg for arg in received['argv'])


def test_opportunity_is_selected_for_actual_topic_templates():
    from importlib.resources import files
    for name in ['angle', 'newsjack', 'topic_suggestions']:
        text = files('newspulse').joinpath(f'prompts/{name}.txt').read_text()
        assert 'opportunity' in guides.select_keys(text), name


def test_relative_database_configuration_supports_readonly_exports(source, tmp_path, monkeypatch):
    from pathlib import Path
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(config, 'DATABASE_PATH', Path('data/app.db'))
    current = guides.sync(force=True)
    assert current['version']
    assert guides.archive(current['version'])['guides']

"""One matter in different words and languages becomes an issue offer.

The Zenchef breach ran in English and German from 2 to 4 December and came
back on the 21st. Its headlines share no words, so the clusterer saw five
unrelated stories, and the seven-day window saw only one of them.
"""
from __future__ import annotations

import datetime as dt
import json

from newspulse import issues
from newspulse.models import Setting

from test_issues import _NOW, _slug, factory, mandate, session  # noqa: F401
from newspulse.matching import title_hash
from newspulse.models import Analysis, Article, Category, Tonality

HEADLINES = [
    ("Hackers breach reservations system used by top Dutch restaurants", "urgent.news", 19),
    ("Hackerangriff: Wiener Restaurants warnen vor Betrugsmasche", "Kurier", 18),
    ("Gastronomen warnen vor gefälschten Reservierungsnachrichten", "Die Presse", 1),
]


def _piece(session, client, title, source, days_ago, tonality=Tonality.NEGATIV):
    at = _NOW - dt.timedelta(days=days_ago)
    article = Article(title=title, url=f"https://example.de/{_slug(title, source)}", source=source,
                      published_at=at, fetched_at=at, summary_text="x", title_hash=title_hash(title, source))
    session.add(article)
    session.flush()
    session.add(Analysis(article_id=article.id, client_id=client.id, is_relevant=True, summary="x",
                         category=Category.SONSTIGES, relevance_score=7, importance_score=6,
                         tonality=tonality, analyzed_at=at))
    session.commit()
    return article


def _breach(session, client):
    return [_piece(session, client, *row) for row in HEADLINES]


class Model:
    def __init__(self, answer):
        self.answer, self.prompts = answer, []

    def __call__(self, prompt, timeout=None):
        self.prompts.append(prompt)
        return json.dumps(self.answer)


def test_the_wording_alone_offers_nothing(session, mandate):
    _breach(session, mandate)
    assert issues.propose(session, mandate, now=_NOW) is None


def test_the_morning_check_groups_the_matter_and_the_page_offers_it(session, mandate):
    pieces = _breach(session, mandate)
    model = Model({"gruppe": [1, 2, 3], "begruendung": "Derselbe Hackerangriff auf das Reservierungssystem."})
    assert issues.judge_matter(session, mandate, invoke=model, now=_NOW)
    assert "Wiener Restaurants" in model.prompts[0] and "Solaris AG" in model.prompts[0]
    offer = issues.propose(session, mandate, now=_NOW)
    assert offer is not None and set(offer.article_ids) == {p.id for p in pieces}
    assert offer.days == 3 and offer.kind is issues.Repetition.ZWEITER_TAG


def test_an_unchanged_set_is_not_asked_twice(session, mandate):
    _breach(session, mandate)
    model = Model({"gruppe": [], "begruendung": ""})
    assert issues.judge_matter(session, mandate, invoke=model, now=_NOW)
    assert not issues.judge_matter(session, mandate, invoke=model, now=_NOW)
    assert len(model.prompts) == 1
    assert issues.propose(session, mandate, now=_NOW) is None


def test_a_group_without_a_reason_offers_nothing(session, mandate):
    _breach(session, mandate)
    issues.judge_matter(session, mandate, invoke=Model({"gruppe": [1, 2, 3], "begruendung": ""}), now=_NOW)
    assert issues.propose(session, mandate, now=_NOW) is None


def test_nothing_recent_means_nothing_is_asked(session, mandate):
    _piece(session, mandate, *HEADLINES[0][:2], 19)
    _piece(session, mandate, *HEADLINES[1][:2], 18)
    model = Model({"gruppe": [1, 2], "begruendung": "Derselbe Vorfall."})
    assert not issues.judge_matter(session, mandate, invoke=model, now=_NOW)
    assert model.prompts == []


def test_a_broken_answer_offers_nothing_and_is_asked_again(session, mandate):
    _breach(session, mandate)
    assert issues.judge_matter(session, mandate, invoke=lambda prompt, timeout=None: "kein json", now=_NOW)
    assert issues.propose(session, mandate, now=_NOW) is None
    assert session.get(Setting, f"issue-matter:{mandate.id}") is None


def test_a_dismissed_matter_stays_dismissed(session, mandate):
    pieces = _breach(session, mandate)
    model = Model({"gruppe": [1, 2, 3], "begruendung": "Derselbe Hackerangriff."})
    issues.judge_matter(session, mandate, invoke=model, now=_NOW)
    offer = issues.propose(session, mandate, now=_NOW)
    issues.dismiss(session, mandate, session.get(Article, offer.article_id), by="Lucas", now=_NOW)
    assert issues.propose(session, mandate, now=_NOW) is None
    # The next morning the other two pieces are not offered under a new grouping.
    _piece(session, mandate, "Betrug mit Reservierungen geht weiter", "Falter", 0.5)
    issues.judge_matter(session, mandate, invoke=Model({"gruppe": [1, 2, 3], "begruendung": "Derselbe."}), now=_NOW)
    offer = issues.propose(session, mandate, now=_NOW)
    assert offer is None or not set(offer.article_ids) & {p.id for p in pieces}


def test_accepting_a_judged_offer_opens_the_issue_with_every_piece(session, mandate):
    pieces = _breach(session, mandate)
    issues.judge_matter(session, mandate, invoke=Model({"gruppe": [1, 2, 3], "begruendung": "Derselbe Hackerangriff."}), now=_NOW)
    offer = issues.propose(session, mandate, now=_NOW)
    issue = issues.accept(session, mandate, session.get(Article, offer.article_id), by="Lucas", now=_NOW)
    assert issue is not None and {s.article_id for s in issue.signals} == {p.id for p in pieces}
    assert issues.propose(session, mandate, now=_NOW) is None


def test_a_repetition_older_than_a_week_but_carried_today_is_offered_by_wording(session, mandate):
    _piece(session, mandate, "Solaris rügt Vertragsklauseln Verbraucherschützer", "SZ", 20)
    _piece(session, mandate, "Solaris rügt Vertragsklauseln Verbraucherschützer erneut", "FAZ", 1)
    assert issues.propose(session, mandate, now=_NOW) is not None


def test_an_old_wave_with_nothing_since_is_history(session, mandate):
    _piece(session, mandate, "Solaris rügt Vertragsklauseln Verbraucherschützer", "SZ", 20)
    _piece(session, mandate, "Solaris rügt Vertragsklauseln Verbraucherschützer erneut", "FAZ", 18)
    assert issues.propose(session, mandate, now=_NOW) is None

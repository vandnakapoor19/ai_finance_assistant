"""Knowledge milestone acceptance: provenance, coverage, retrieval and fixture math."""
import json
from pathlib import Path
from urllib.parse import urlparse

import pytest

from src.agents.portfolio import Holding, calculate_portfolio
from src.core.knowledge import ARTICLES, GLOSSARY, KnowledgeIndex

DATA = Path(__file__).resolve().parents[1] / 'data'
SOURCES = json.loads((DATA / 'knowledge/sources.json').read_text(encoding='utf-8'))
CATEGORIES = json.loads((DATA / 'knowledge/categories.json').read_text(encoding='utf-8'))
PORTFOLIOS = json.loads((DATA / 'sample_portfolios.json').read_text(encoding='utf-8'))


def test_content_has_substantive_lessons_and_traceable_references():
    assert 50 <= len(ARTICLES) <= 100
    by_source = {s['id']: s for s in SOURCES}
    assert len(by_source) == len(SOURCES)
    assert len({a['id'] for a in ARTICLES}) == len(ARTICLES)
    assert len({a['title'].casefold() for a in ARTICLES}) == len(ARTICLES)
    assert len({a['text'] for a in ARTICLES}) == len(ARTICLES)
    for article in ARTICLES:
        assert len(article['text'].split()) >= 150, article['id']
        for section in ('How it works\n', 'Illustrative example\n', 'Check your understanding\n'):
            assert section in article['text'], article['id']
        assert article['learning_objective'] and article['source_ids']
        primary = by_source[article['source_ids'][0]]
        assert article['url'] == primary['url']
        assert article['publisher'] == primary['publisher']
        assert article['source_check_status'] == primary['check_status']
        assert article['source_checked_on'] == primary['checked_on']
        assert 'not human-reviewed' in article['review_status']
        for source_id in article['source_ids']:
            source = by_source[source_id]
            parsed = urlparse(source['url'])
            assert parsed.scheme == 'https' and parsed.hostname
            assert source['title'] and source['check_status'] and source['check_scope']


def test_category_catalog_covers_every_article_once():
    categorized = []
    for category in CATEGORIES:
        ids = {a['id'] for a in ARTICLES if a['category'] == category['id']}
        assert ids == set(category['article_ids'])
        assert len(ids) == category['article_count'] > 0
        categorized.extend(category['article_ids'])
    assert len(categorized) == len(set(categorized)) == len(ARTICLES)
    assert {'stocks', 'bonds', 'etfs', 'cash', 'basics', 'portfolio', 'tax', 'retirement'} <= {c['id'] for c in CATEGORIES}


def test_glossary_links_to_matching_articles_and_sources():
    by_article = {a['id']: a for a in ARTICLES}
    assert len(GLOSSARY) >= 50
    assert len({t['term'].casefold() for t in GLOSSARY}) == len(GLOSSARY)
    assert {t['article_id'] for t in GLOSSARY} == set(by_article)
    for term in GLOSSARY:
        article = by_article[term['article_id']]
        assert term['term'] == article['title']
        assert term['category'] == article['category']
        assert term['url'] == article['url']
        assert term['source_ids'] == article['source_ids']
        assert len(term['definition'].split()) >= 8


@pytest.fixture(scope='module')
def content_index(tmp_path_factory):
    index = KnowledgeIndex(backend='tfidf', directory=tmp_path_factory.mktemp('content-index'))
    assert index.build(strict=True)['backend'] == 'faiss-tfidf'
    return index


@pytest.mark.parametrize('question,category,expected_id', [
    ('bond prices interest rates', 'bonds', 'edu-008'),
    ('ETF bid ask spread', 'etfs', 'edu-020'),
    ('emergency savings unplanned expenses', 'cash', 'edu-027'),
    ('compound growth interest', 'basics', 'edu-030'),
    ('fund overlap underlying holdings', 'portfolio', 'edu-039'),
    ('employer match vesting', 'retirement', 'edu-049'),
    ('cost basis transaction records', 'tax', 'edu-051'),
    ('savings goal deadline contributions', 'goals', 'edu-045'),
])
def test_real_learning_questions_retrieve_the_expected_lesson(content_index, question, category, expected_id):
    results = content_index.search(question, category=category)
    assert expected_id in {r['id'] for r in results}
    assert all(r['category'] == category and r['chunk_id'] and r['url'] for r in results)


@pytest.mark.parametrize('portfolio', PORTFOLIOS, ids=lambda p: p['name'])
def test_sample_portfolios_match_independently_specified_results(portfolio):
    result = calculate_portfolio([Holding.model_validate(h) for h in portfolio['holdings']])
    expected = portfolio['expected']
    for key in ('total_value', 'holding_count', 'lot_count', 'cost_basis_known_count', 'unrealized_gain_loss'):
        assert result[key] == expected[key], (portfolio['name'], key)
    actual = {a['label']: a['percent'] for a in result['allocations']}
    assert actual == pytest.approx(expected['allocation_percent'])
    assert sum(actual.values()) == pytest.approx(100)
    if any(h['asset_class'] == 'Crypto' for h in portfolio['holdings']):
        assert any('Crypto' in warning for warning in result['warnings'])

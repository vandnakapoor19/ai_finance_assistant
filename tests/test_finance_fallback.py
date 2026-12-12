"""Regressions for a general finance question when generation is unavailable."""
from unittest.mock import patch

import httpx
import pytest
from openai import APIConnectionError, AuthenticationError, RateLimitError

from src.agents.adapters import FinanceAgent
from src.agents.base import AgentRequest
from src.core.knowledge import KnowledgeIndex


@pytest.mark.parametrize('lexical_fallback', [False, True])
def test_finance_definition_retrieves_overview_not_municipal_bonds(tmp_path, lexical_fallback):
    index = KnowledgeIndex(backend='tfidf', directory=tmp_path)
    index.build(strict=True)
    if lexical_fallback:
        index.index = None
    results = index.search('what is finance?')
    assert results[0]['id'] == 'edu-061'


def test_offline_answer_is_short_relevant_and_attributed():
    with patch('src.agents.adapters.answer_finance_question', side_effect=ValueError('unavailable')):
        result = FinanceAgent().run(AgentRequest(question='what is finance?'))
    assert result.degraded
    assert 'Finance is the management of money' in result.answer
    assert 'Municipal bonds' not in result.answer
    assert 'How it works' not in result.answer
    assert len(result.answer.split()) < 140
    assert len(result.sources) == 1 and result.sources[0]['id'] == 'edu-061'
    assert result.sources[0]['url'] in result.answer


@pytest.mark.parametrize('kind,code,expected', [
    (AuthenticationError, 'invalid_api_key', 'authentication failed'),
    (RateLimitError, 'project_spend_limit_exceeded', 'spending limit has been reached'),
    (RateLimitError, 'rate_limit_exceeded', 'quota or rate limit reached'),
])
def test_expected_provider_errors_show_safe_actionable_reason(kind, code, expected):
    response = httpx.Response(429 if kind is RateLimitError else 401, request=httpx.Request('POST', 'https://api.openai.com/v1/responses'))
    error = kind('sensitive-provider-detail', response=response, body={'code': code})
    with patch('src.agents.adapters.answer_finance_question', side_effect=error):
        result = FinanceAgent().run(AgentRequest(question='what is finance?'))
    assert expected in result.answer
    assert 'sensitive-provider-detail' not in result.answer
    assert result.degraded


def test_no_relevant_content_does_not_invent_a_library_answer():
    with patch('src.agents.adapters.answer_finance_question', side_effect=APIConnectionError(request=httpx.Request('POST', 'https://api.openai.com'))), \
         patch('src.agents.adapters.retrieve', return_value=[]):
        result = FinanceAgent().run(AgentRequest(question='zxqvzzzyy'))
    assert 'could not connect' in result.answer
    assert 'No sufficiently relevant article' in result.answer
    assert result.sources == []

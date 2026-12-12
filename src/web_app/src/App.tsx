import { useEffect, useState } from 'react';
import type { FormEvent } from 'react';
import { askFinanceQuestion } from './services/financeApi';
import type { Holding } from './services/financeApi';
import Portfolio from './services/Portfolio';
import SpecialistPanel from './services/SpecialistPanel';
import { resetChatSession } from './services/specialistApi';
import SidebarIcon from './services/SidebarIcon';
import MessageText from './services/MessageText';
import { concepts } from './services/concepts';
import { createUuid } from './services/createUuid';
import './App.css';

const agents = [
  { id: 'finance', name: 'Finance Q&A' },
  { id: 'portfolio', name: 'Portfolio Analysis' },
  { id: 'market', name: 'Market Analysis' },
  { id: 'goals', name: 'Goal Planning' },
  { id: 'news', name: 'News Synthesizer' },
  { id: 'tax', name: 'Tax Education' },
  { id: 'knowledge', name: 'Learning Library' },
];

type Message = {
  id: string;
  text: string;
  agent: string;
  role: 'user' | 'assistant';
  portfolioContext?: boolean;
};

function App() {
  const [sessionQuestions, setSessionQuestions] = useState(0);
  const [openedSources, setOpenedSources] = useState<string[]>([]);
  const [exploredConcepts, setExploredConcepts] = useState<string[]>([]);
  const [activeConcept, setActiveConcept] = useState<string>();
  function trackSource(url: string) {
    setOpenedSources(previous => previous.includes(url) ? previous : [...previous, url]);
  }
  const concept = concepts.find(item => item.name === activeConcept);
  const [holdings, setHoldings] = useState<Holding[]>([]);
  const [portfolioReset, setPortfolioReset] = useState(0);
  const [usePortfolio, setUsePortfolio] = useState(true);
  const [autoRoute, setAutoRoute] = useState(false);
  const [remember, setRemember] = useState(false);
  const [activeAgent, setActiveAgent] = useState(agents[0].id);
  const [question, setQuestion] = useState('');
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState('');
  const [messages, setMessages] = useState<Message[]>(() => {
  try {
    const saved = localStorage.getItem('finnie-current-chat');
    const parsed = saved ? JSON.parse(saved) : [];
    return Array.isArray(parsed) ? parsed.filter((m): m is Message =>
      m && typeof m.id === 'string' && typeof m.text === 'string' &&
      typeof m.agent === 'string' && m.agent !== 'Portfolio Analysis' && !m.portfolioContext && (m.role === 'user' || m.role === 'assistant')) : [];
    } catch {
      return [];
    }
  });

  useEffect(() => {
  try {
    if (messages.length === 0) {
      localStorage.removeItem('finnie-current-chat');
    } else {
      localStorage.setItem('finnie-current-chat', JSON.stringify(messages.filter(message => message.agent !== 'Portfolio Analysis' && !message.portfolioContext)));
    }
  } catch {
      // The chat still works if browser storage is unavailable.
    }
  }, [messages]);

  const selectedAgent =
    agents.find((agent) => agent.id === activeAgent) ?? agents[0];

 function startConversation() {
  if (isLoading) return;

  void resetChatSession().catch(error => setError(error.message));
  setMessages([]);
  setSessionQuestions(0); setOpenedSources([]); setExploredConcepts([]); setActiveConcept(undefined);
  setUsePortfolio(true);
  setHoldings([]);
  setPortfolioReset(value => value + 1);
  setQuestion('');
  setError('');
}

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
  event.preventDefault();

  const text = question.trim();

  if (!text || isLoading) return;

  if (activeAgent !== 'finance') return;
  const attachPortfolio = usePortfolio && holdings.length > 0;
  const agentName = selectedAgent.name;
  setError('');
  setIsLoading(true);
  setQuestion('');

  setMessages((previous) => [
    ...previous,
    {
      id: createUuid(),
      text,
      agent: agentName,
      role: 'user',
      portfolioContext: attachPortfolio,
    },
  ]);

  try {
    const history = messages
    .filter((message) => message.agent === agentName && Boolean(message.portfolioContext) === attachPortfolio)
    .slice(-12)
    .map((message) => ({
      role: message.role,
      content: message.text,
    }));
    const answer = await askFinanceQuestion(text, history, attachPortfolio ? holdings : undefined, autoRoute, remember);

    setSessionQuestions(value => value + 1);
    setMessages((previous) => [
      ...previous,
      {
        id: createUuid(),
        text: answer,
        agent: agentName,
        role: 'assistant',
        portfolioContext: attachPortfolio,
      },
    ]);
  } catch (error: unknown) {
    setError(
      error instanceof Error
        ? error.message
        : 'Unable to connect to the backend.',
    );
    setMessages(previous => previous.slice(0, -1));
    setQuestion(text);
  } finally {
    setIsLoading(false);
  }
}

  return (
    <div className="app-shell">
      <aside className="sidebar">
        <a className="brand" href="/" aria-label="Finnie home">
          <span className="brand-mark">F</span>
          <span>finnie</span>
          <small>AI</small>
        </a>

        <button
          className="new-conversation"
          type="button"
          onClick={startConversation}
        >
          <span aria-hidden="true"><SidebarIcon name="plus" /></span>
          New conversation
        </button>

        <nav className="agent-navigation" aria-label="Finance agents">
          {agents.map((agent) => (
            <button
              key={agent.id}
              type="button"
              className={`agent-button ${
                activeAgent === agent.id ? 'active' : ''
              }`}
              aria-pressed={activeAgent === agent.id}
              disabled={isLoading}
              onClick={() => { setActiveAgent(agent.id); setError(''); setQuestion(''); }}
            >
              <span className="agent-icon" aria-hidden="true">
                <SidebarIcon name={agent.id} />
              </span>
              {agent.name}
            </button>
          ))}
        </nav>

        <section className="session-panel" aria-label="Your session">
          <h2>Your session</h2>
          <div className="session-stats"><div>Questions<strong>{sessionQuestions}</strong></div><div>Sources opened<strong>{openedSources.length}</strong></div></div>
          <h3>Explore concepts</h3>
          <div className="concept-buttons">{concepts.map(item => <button type="button" key={item.name}
            aria-pressed={activeConcept === item.name} onClick={() => {
              setActiveConcept(item.name); setExploredConcepts(previous => previous.includes(item.name) ? previous : [...previous, item.name]);
              setSessionQuestions(value => value + 1);
            }}>{item.name}</button>)}</div>
          {concept && <article className="concept-card" aria-live="polite"><h3>{concept.name}</h3><p>{concept.text}</p>
            <a href={concept.url} target="_blank" rel="noopener noreferrer" onClick={() => trackSource(concept.url)}>Source: {concept.publisher}</a>
          </article>}
          <h3>Concepts explored</h3><p>{exploredConcepts.length ? exploredConcepts.join(', ') : 'Choose a concept to get started.'}</p>
        </section>
        <section className="conversation-history">
          <h2>Your conversations</h2>
          <p>Your conversations will appear here.</p>
        </section>

        <div className="sidebar-bottom">
          <section className="learning-card">
            <span className="leaf-icon" aria-hidden="true"><SidebarIcon name="leaf" /></span>
            <h2>A little learning, every day.</h2>
            <p>
              There's no rush. Build your confidence at your own pace.
            </p>
          </section>

          <div className="profile">
            <span className="avatar">VK</span>
            <div>
              <strong>Vandna</strong>
              <span>Curious beginner</span>
            </div>
          </div>
        </div>
      </aside>

      <div className="workspace">
        <header className="topbar">
          <div>
            Your learning space
            <span className="breadcrumb-divider">/</span>
            <strong>Home</strong>
          </div>
          <span className="topbar-description">
            Your AI finance assistant
          </span>
        </header>

        <main className="main-content">
          <section className={`welcome-section ${activeAgent === 'portfolio' ? 'portfolio-welcome' : ''}`}>
            <div className="welcome-copy">
              <p className="eyebrow">Welcome back, Vandna</p>
              <h1>What do you want to learn today?</h1>
              <p className="welcome-description">
                Choose an agent from the sidebar or just ask a question.
              </p>
            </div>

            <div className="plant-card" aria-hidden="true">
              <svg viewBox="0 0 280 180" fill="none">
                <ellipse
                  cx="140" cy="155" rx="78" ry="10"
                  fill="#d8ceba"
                />
                <path
                  d="M135 120V48M105 120V72M170 120V61"
                  stroke="#71845c" strokeWidth="4"
                  strokeLinecap="round"
                />
                <ellipse
                  cx="122" cy="63" rx="11" ry="23"
                  transform="rotate(-40 122 63)" fill="#9aaa77"
                />
                <ellipse
                  cx="149" cy="48" rx="10" ry="24"
                  transform="rotate(30 149 48)" fill="#7f9463"
                />
                <ellipse
                  cx="94" cy="80" rx="12" ry="20"
                  transform="rotate(-45 94 80)" fill="#a9b889"
                />
                <ellipse
                  cx="117" cy="88" rx="10" ry="20"
                  transform="rotate(40 117 88)" fill="#8c9d6c"
                />
                <ellipse
                  cx="157" cy="79" rx="10" ry="21"
                  transform="rotate(-35 157 79)" fill="#a0af7c"
                />
                <ellipse
                  cx="182" cy="67" rx="10" ry="20"
                  transform="rotate(35 182 67)" fill="#899b69"
                />
                <path
                  d="M74 119H206L197 143Q140 164 83 143Z"
                  fill="#e1d6be"
                  stroke="#c6b99d"
                  strokeWidth="2"
                />
                <ellipse
                  cx="140" cy="119" rx="66" ry="13"
                  fill="#b0a17b"
                />
              </svg>
            </div>
          </section>

          <div hidden={activeAgent !== 'portfolio'}><Portfolio key={portfolioReset}
            onChange={setHoldings}
            disabled={isLoading}
            onAsk={() => { setUsePortfolio(true); setActiveAgent('finance'); setError(''); setQuestion(''); }}
            onExplained={() => setSessionQuestions(value => value + 1)} onSourceOpen={trackSource} /></div>
          {!['finance', 'portfolio'].includes(activeAgent) && <SpecialistPanel key={activeAgent + portfolioReset} agent={activeAgent} onSourceOpen={trackSource} />}
          {activeAgent === 'finance' && <>
          <div className="chat-options"><label><input type="checkbox" checked={autoRoute} disabled={isLoading} onChange={e => setAutoRoute(e.target.checked)} /> Let Finnie choose specialists</label><label><input type="checkbox" checked={remember} disabled={isLoading} onChange={e => setRemember(e.target.checked)} /> Remember locally for 7 days (without holdings)</label></div>
          {holdings.length > 0 && <label className="portfolio-context-toggle">
            <input type="checkbox" checked={usePortfolio} disabled={isLoading} onChange={event => setUsePortfolio(event.target.checked)} />
            Include my current portfolio ({holdings.length} holdings) ? both agents contribute
          </label>}
         <section
  className="message-list"
  aria-label="Conversation"
  aria-live="polite"
>
  {messages.filter(message => message.agent === selectedAgent.name).map((message) => (
    <article
      key={message.id}
      className={`message-card ${message.role}`}
    >
      <span className="message-agent">
        {message.role === 'user' ? 'You' : `Finnie / ${message.agent}`}
      </span>

      <MessageText text={message.text} onSourceOpen={trackSource} />
    </article>
  ))}

  {isLoading && <p role="status">Finnie is thinking...</p>}
</section>

{error && (
  <p className="error-message" role="alert">
    {error}
  </p>
)}
          <form className="question-form" onSubmit={handleSubmit}>
            <span className="input-mark" aria-hidden="true">F</span>

            <label className="sr-only" htmlFor="question">
              Ask {selectedAgent.name}
            </label>

            <input
              id="question"
              value={question}
              onChange={(event) => setQuestion(event.target.value)}
              placeholder={usePortfolio && holdings.length ? 'Ask about your portfolio or a financial concept...' : 'What would you like to understand about money?'}
              maxLength={4000}
            />

            <button
              type="submit"
              className="send-button"
              disabled={isLoading || !question.trim()}
              aria-label={`Send question to ${selectedAgent.name}`}
            >
              &uarr;
            </button>
          </form>
          {usePortfolio && holdings.length > 0 && <p className="education-note">Finance Q&A explains the concepts; Portfolio Analysis applies them to your current holdings. Portfolio Q&A stays in memory until reload.</p>}
          </>}

          <p className="education-note">
            Here to help you learn, not to give financial advice.
            AI can make mistakes.
          </p>
        </main>
      </div>
    </div>
  );
}

export default App;

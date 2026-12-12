import type { PortfolioExplanation } from './financeApi';

type Props = { explanation: PortfolioExplanation; onSourceOpen: (url: string) => void };
export default function SourceCards({ explanation, onSourceOpen }: Props) {
  return <section className="portfolio-explanation" aria-label="Plain language explanation">
    <p className="explanation-label">Reviewed educational explanation</p>
    {explanation.sections.map((block, index) => <div key={index}>
      <h3>{block.title}</h3><p>{block.text} {block.citations.map(id => <a key={id} href={`#portfolio-source-${id}`} aria-label={`See source ${id}`}>[{id}] </a>)}</p>
    </div>)}
    <h3>Sources</h3>
    {explanation.sources.map(source => <article className="source-card" key={source.id} id={`portfolio-source-${source.id}`}>
      <a href={source.url} target="_blank" rel="noopener noreferrer" onClick={() => onSourceOpen(source.url)}>[{source.id}] {source.title}</a>
      <small>{source.publisher}</small>
    </article>)}
    <p>Education only. Source links support the general concepts; your percentages come from your supplied values.</p>
  </section>;
}

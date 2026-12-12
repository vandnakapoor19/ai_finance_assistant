type Props = { text: string; onSourceOpen: (url: string) => void };
export default function MessageText({ text, onSourceOpen }: Props) {
  return <p>{text.split(/(https:\/\/[^\s<>]+)/g).map((part, i) =>
    part.startsWith('https://') ? <a key={i} href={part} target="_blank" rel="noopener noreferrer"
      onClick={() => onSourceOpen(part)}>{part}</a> : part)}</p>;
}

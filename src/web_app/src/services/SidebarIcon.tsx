type Props = { name: string };
export default function SidebarIcon({ name }: Props) {
  return <svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor"
    strokeWidth="1.65" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" focusable="false">
    {name === 'finance' && <><path d="M14 14H8l-4 3V5a2 2 0 0 1 2-2h10a2 2 0 0 1 2 2v7a2 2 0 0 1-2 2Z" /><path d="M9 18h7l4 3V9M8 7h6M8 10h4" /></>}
    {name === 'portfolio' && <><path d="M11 3a9 9 0 1 0 10 10H11Z" /><path d="M15 2v7h7a8 8 0 0 0-7-7Z" /></>}
    {name === 'market' && <><path d="M4 20v-4m5 4v-7m5 7v-10m5 10V7M3 12l6-5 5 2 7-6m-5 0h5v5" /></>}
    {name === 'goals' && <><path d="M5 21V4m0 0c5-5 9 5 15 0v10c-6 5-10-5-15 0" /></>}
    {name === 'news' && <><rect x="6" y="3" width="15" height="18" rx="2" /><path d="M6 7H3v12a2 2 0 0 0 2 2h3m2-14h7m-7 4h3m-3 4h7m-7 3h7" /><path d="M16 10h2v2h-2Z" /></>}
    {name === 'tax' && <><path d="m2 8 10-6 10 6ZM3 21h18M4 18h16M6 10v6m4-6v6m4-6v6m4-6v6" /></>}
    {name === 'leaf' && <><path d="M20 3C13 8 5 3 3 12a7 7 0 0 0 12 7c5-4 5-11 5-16Z" /><path d="M6 17c2-3 5-5 9-6" /></>}
    {name === 'knowledge' && <><path d="M3 4h7l2 2 2-2h7v15h-7l-2 2-2-2H3ZM12 6v15M6 8h3M6 12h3M15 8h3M15 12h3" /></>}
    {name === 'plus' && <path d="M12 5v14M5 12h14" />}
  </svg>;
}

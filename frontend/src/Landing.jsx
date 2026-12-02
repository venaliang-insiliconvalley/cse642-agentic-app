import { content as c } from "./content.js";

function Icon({ name, ...props }) {
  const paths = {
    study: <path d="m3 9 9-5 9 5-9 5-9-5Zm4 3v5c3 3 7 3 10 0v-5M21 9v8" />,
    home: <path d="m3 11 9-8 9 8M5 10v10h14V10M10 20v-7h4v7" />,
    sun: <><circle cx="12" cy="12" r="4" /><path d="M12 2v2m0 16v2M2 12h2m16 0h2M5 5l1.5 1.5m11 11L19 19M5 19l1.5-1.5m11-11L19 5" /></>,
    route: <><circle cx="6" cy="5" r="2" /><circle cx="18" cy="19" r="2" /><path d="M8 5h8a4 4 0 0 1 0 8H8a3 3 0 0 0 0 6h8" /></>,
    bag: <><rect x="5" y="7" width="14" height="14" rx="2" /><path d="M9 7V3h6v4M9 11v6m6-6v6" /></>
  };
  return <svg viewBox="0 0 24 24" width="26" height="26" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" {...props}>{paths[name]}</svg>;
}

function ValleyIllustration() {
  return <svg className="valley-art" viewBox="0 0 640 660" role="img" aria-label={c.hero.imageLabel} preserveAspectRatio="xMidYMid slice">
    <defs>
      <linearGradient id="sky" x2="0" y2="1"><stop stopColor="#b8d9e2" /><stop offset="1" stopColor="#e9efde" /></linearGradient>
      <linearGradient id="hill" x2="0" y2="1"><stop stopColor="#65958c" /><stop offset="1" stopColor="#234f4e" /></linearGradient>
      <pattern id="windows" width="22" height="26" patternUnits="userSpaceOnUse"><rect width="7" height="12" x="6" y="6" fill="#9cb8ae" /></pattern>
    </defs>
    <rect width="640" height="660" fill="url(#sky)" /><circle cx="465" cy="117" r="48" fill="#fff2bf" />
    <path d="M0 290Q90 182 182 253T350 231T640 202V660H0Z" fill="#98b7aa" />
    <path d="M0 342Q110 223 225 315T432 294T640 260V660H0Z" fill="#739c8e" />
    <path d="M0 395Q140 285 295 358T640 325V660H0Z" fill="#527e73" />
    <g fill="#e7eadb"><rect x="192" y="301" width="68" height="145" /><rect x="269" y="321" width="95" height="131" /><rect x="374" y="280" width="70" height="161" /><rect x="453" y="337" width="83" height="112" /></g>
    <g fill="url(#windows)"><rect x="192" y="305" width="68" height="141" /><rect x="269" y="325" width="95" height="127" /><rect x="374" y="284" width="70" height="157" /><rect x="453" y="341" width="83" height="108" /></g>
    <path d="M0 452Q184 377 338 434T640 397V660H0Z" fill="url(#hill)" />
    <path d="M306 660Q488 532 347 474Q304 454 320 432" fill="none" stroke="#d8cba6" strokeWidth="35" /><path d="M306 660Q488 532 347 474Q304 454 320 432" fill="none" stroke="#f4eed4" strokeWidth="2" strokeDasharray="12 14" />
    <g fill="#164642"><path d="M30 485 64 312 98 485Zm68 18 34-137 34 137ZM514 516l32-171 32 171Zm55 19 34-130 34 130Z" /><path d="M0 660V548q128-68 257 54l-24 58Zm422 0q92-121 218-100v100Z" /></g>
    <g stroke="#54776a" strokeWidth="3"><path d="M64 443v83m68-64v75m414-59v74m57-49v63" /></g>
    <g fill="#f4e9d4"><path d="m132 476 33-25 33 25v39h-66Z" /><path d="m424 491 25-20 25 20v31h-50Z" /></g><g fill="#c18165"><path d="m123 478 42-34 42 34h-12l-30-23-30 23Z" /><path d="m417 492 32-27 32 27h-10l-22-18-22 18Z" /></g><g fill="#4b7770"><rect x="157" y="490" width="14" height="25" /><rect x="442" y="501" width="12" height="21" /></g>
  </svg>;
}

function Heading({ section, id }) {
  return <><p className="eyebrow">{section.eyebrow}</p><h2 id={id}>{section.title}</h2></>;
}

export default function Landing() {
  return <div className="vena" id="top">
    <a className="skip-link" href="#main">Skip to content</a>
    <header className="site-header wrap"><a className="brand" href="/" aria-label={`${c.brand} home`}><span className="brand-symbol" aria-hidden="true">v</span><span className="brand-name">{c.brand}<small>{c.descriptor}</small></span></a><nav aria-label="Main navigation">{c.nav.map(n => <a href={n.href} key={n.href}>{n.title}</a>)}</nav><a href="/ask" className="button button-small">{c.hero.secondary}</a></header>
    <main id="main">
      <section className="hero wrap"><div className="hero-copy"><p className="eyebrow">{c.hero.eyebrow}</p><h1>{c.hero.title}</h1><p className="hero-description">{c.hero.text}</p><div className="hero-actions"><a className="button" href="#explore">{c.hero.primary}</a><a className="button button-outline" href="/ask">{c.hero.secondary}</a></div><p className="hero-note"><span aria-hidden="true">✧</span> {c.hero.note}</p></div><div className="hero-visual"><ValleyIllustration /><div className="image-caption"><span>{c.hero.location}</span><p>{c.hero.caption}</p></div><span className="visual-stamp" aria-hidden="true"><Icon name="sun" /></span></div></section>
      <section className="pathway-section wrap" aria-labelledby="starting-title"><div className="section-heading"><div><Heading section={c.start} id="starting-title" /></div><p>{c.start.text}</p></div><div className="pathway-grid">{c.start.items.map(p => <a className="pathway-card" href={p.href} key={p.title}><span className="icon-box"><Icon name={p.icon} /></span><h3>{p.title}</h3><p>{p.text}</p><span className="text-link">{p.action}</span></a>)}</div></section>
      <section id="explore" className="school-section"><div className="wrap school-grid"><div><Heading section={c.school} /><p>{c.school.text}</p><a className="text-link" href={c.school.href} target="_blank" rel="noreferrer">{c.school.link}</a><p className="source-note">{c.school.source}</p></div><div className="school-resources">{c.school.programs.map(p => <a className="program" href={p.href} target="_blank" rel="noreferrer" key={p.title}><Icon name="study" /><div><h3>{p.title}</h3><p>{p.text}</p></div></a>)}<div className="school-questions"><h3>{c.school.questionTitle}</h3><ul>{c.school.questions.map(q => <li key={q}>{q}</li>)}</ul></div></div></div></section>
      <section id="move" className="wrap move-section"><Heading section={c.move} /><p className="section-description">{c.move.text}</p><div className="move-grid">{c.move.items.map(i => <article key={i.title}><Icon name={i.icon} /><h3>{i.title}</h3><p>{i.text}</p></article>)}</div></section>
      <section id="life" className="wrap life-section"><div className="life-heading"><Heading section={c.life} /><p>{c.life.text}</p><div className="life-motif" aria-hidden="true"><Icon name="sun" width="72" height="72" /><span>{c.brand}</span></div></div><div>{c.life.items.map(i => <article className="life-item" key={i.title}><h3>{i.title}</h3><p>{i.text}</p></article>)}</div></section>
      <section id="questions" className="wrap faq-section"><div><Heading section={c.faq} /></div><div>{c.faq.items.map(i => <details key={i.title}><summary>{i.title}<span className="faq-plus" aria-hidden="true">+</span></summary><p>{i.text}</p>{i.href && <a className="text-link" href={i.href} target="_blank" rel="noreferrer">{i.link}</a>}</details>)}</div></section>
      <section className="wrap chat-section"><div><Heading section={c.chat} /><p>{c.chat.text}</p></div><div className="chat-action"><span className="preview-badge">{c.chat.badge}</span><a className="button" href="/ask">{c.chat.button}</a><p>{c.chat.note}</p></div></section>
    </main>
    <footer className="wrap site-footer"><div><a className="footer-brand" href="/">{c.brand}</a><p>{c.footer.text}</p><p>{c.footer.disclaimer}</p></div><div><a href="#top">{c.footer.top}</a><p>{c.footer.copyright}</p></div></footer>
  </div>;
}

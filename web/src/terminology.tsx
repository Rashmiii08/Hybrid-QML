import { ArrowUpRight, ChevronDown } from 'lucide-react';
import './terminology.css';

export function Terminology() {
  return <section className="terminology" aria-label="PMOS terminology">
    <div className="terminology-heading">
      <h2>PMOS (formerly PCOS)</h2>
      <p>Polyendocrine Metabolic Ovarian Syndrome</p>
    </div>
    <details>
      <summary>About the name change <ChevronDown size={17} aria-hidden="true" /></summary>
      <div className="terminology-description">
        <p>Formerly Polycystic Ovary Syndrome (PCOS), the condition was renamed Polyendocrine Metabolic Ovarian Syndrome (PMOS), announced on <time dateTime="2026-05-12">May 12, 2026</time>.</p>
        <p>The updated name better reflects its endocrine, metabolic and ovarian characteristics. It refers to the same condition. A terminology update does not establish new diagnostic criteria or clinical validation for this research prototype.</p>
        <p>Qureva AI uses the original PCOS dataset and saved models. Their historical labels and experimental results retain the PCOS name.</p>
        <div className="terminology-sources">
          <a href="https://www.endocrine.org/news-and-advocacy/news-room/2026/pcos-name-change">Endocrine Society <ArrowUpRight size={15} aria-hidden="true" /></a>
          <a href="https://www.asrm.org/news-and-events/asrm-news/latest-news/may-27-2026-pcos-is-now-pmos-understanding-the-name-change/">ASRM <ArrowUpRight size={15} aria-hidden="true" /></a>
        </div>
      </div>
    </details>
  </section>;
}

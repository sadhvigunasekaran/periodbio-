import { Fragment, type ReactNode } from 'react';

function renderInlineSegment(text: string, keyPrefix: string): ReactNode[] {
  // Match **bold**, `code`, or *italic* safely without dangerouslySetInnerHTML
  const tokenRegex = /(\*\*[^*\n]+\*\*|`[^`\n]+`|\*(?!\s)[^*\n]+?(?<!\s)\*)/g;
  const parts = text.split(tokenRegex);

  return parts.map((part, idx) => {
    const key = `${keyPrefix}-${idx}`;
    if (part.startsWith('**') && part.endsWith('**') && part.length > 4) {
      return (
        <strong key={key} className="font-semibold text-[var(--pb-champagne)]">
          {part.slice(2, -2)}
        </strong>
      );
    }
    if (part.startsWith('`') && part.endsWith('`') && part.length > 2) {
      return (
        <code
          key={key}
          className="px-1.5 py-0.5 rounded bg-white/[0.08] text-[var(--pb-teal)] text-[0.88em] font-mono"
        >
          {part.slice(1, -1)}
        </code>
      );
    }
    if (part.startsWith('*') && part.endsWith('*') && part.length > 2) {
      return (
        <em key={key} className="italic text-[var(--pb-text)]">
          {part.slice(1, -1)}
        </em>
      );
    }
    return <Fragment key={key}>{part}</Fragment>;
  });
}

function renderInlineWithBreaks(text: string, keyPrefix: string): ReactNode[] {
  const breakSegments = text.split(/<br\s*\/?>/gi);
  const nodes: ReactNode[] = [];

  breakSegments.forEach((segment, segIdx) => {
    if (segIdx > 0) {
      nodes.push(<br key={`${keyPrefix}-br-${segIdx}`} />);
    }
    nodes.push(...renderInlineSegment(segment, `${keyPrefix}-s${segIdx}`));
  });

  return nodes;
}

function isTableSeparatorLine(line: string): boolean {
  const trimmed = line.trim();
  if (!trimmed.includes('|')) return false;
  return /^\|?(\s*:?-{2,}:?\s*\|)+\s*:?-{2,}:?\s*\|?$/.test(trimmed);
}

function splitTableRow(line: string): string[] {
  let trimmed = line.trim();
  if (trimmed.startsWith('|')) trimmed = trimmed.slice(1);
  if (trimmed.endsWith('|')) trimmed = trimmed.slice(0, -1);
  return trimmed.split('|').map((cell) => cell.trim());
}

function isDividerLine(line: string): boolean {
  return /^(\s*[-*_]\s*){3,}$/.test(line.trim());
}

/**
 * Safely renders BioPulse AI Markdown (tables, headings, bullet & numbered lists,
 * horizontal dividers, <br> line breaks, **bold**, *italic*, and inline `code`)
 * as pure React elements — zero dangerouslySetInnerHTML.
 */
export function FormattedText({ text, className = '' }: { text: string; className?: string }) {
  const lines = text.replace(/\r\n/g, '\n').split('\n');
  const blocks: ReactNode[] = [];

  let i = 0;
  while (i < lines.length) {
    const rawLine = lines[i];
    const line = rawLine.trim();

    if (!line) {
      i += 1;
      continue;
    }

    // 1. Horizontal divider (---, ***, ___)
    if (isDividerLine(line)) {
      blocks.push(
        <hr key={`hr-${i}`} className="border-0 border-t border-[var(--pb-border)] my-3" />,
      );
      i += 1;
      continue;
    }

    // 2. Markdown Table (header row + separator row + optional body rows)
    if (
      line.includes('|') &&
      i + 1 < lines.length &&
      isTableSeparatorLine(lines[i + 1])
    ) {
      const headers = splitTableRow(line);
      const bodyRows: string[][] = [];
      let rowIdx = i + 2;
      while (rowIdx < lines.length) {
        const candidate = lines[rowIdx].trim();
        if (!candidate || !candidate.includes('|') || isDividerLine(candidate)) break;
        bodyRows.push(splitTableRow(candidate));
        rowIdx += 1;
      }

      blocks.push(
        <div
          key={`tbl-${i}`}
          className="overflow-x-auto my-2.5 rounded-xl border border-[var(--pb-border)] bg-black/20"
        >
          <table className="w-full text-left border-collapse text-xs">
            <thead>
              <tr className="border-b border-[var(--pb-border)] bg-white/[0.04]">
                {headers.map((header, hIdx) => (
                  <th
                    key={`th-${i}-${hIdx}`}
                    className="px-3 py-2 font-semibold text-[var(--pb-champagne)] align-top"
                  >
                    {renderInlineWithBreaks(header, `th-${i}-${hIdx}`)}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {bodyRows.map((cells, rIdx) => (
                <tr
                  key={`tr-${i}-${rIdx}`}
                  className="border-b border-[var(--pb-border)] last:border-b-0 odd:bg-white/[0.015]"
                >
                  {headers.map((_, cIdx) => (
                    <td
                      key={`td-${i}-${rIdx}-${cIdx}`}
                      className="px-3 py-2 text-[var(--pb-text-secondary)] align-top leading-relaxed"
                    >
                      {renderInlineWithBreaks(cells[cIdx] ?? '', `td-${i}-${rIdx}-${cIdx}`)}
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>,
      );

      i = rowIdx;
      continue;
    }

    // 3. Headings (# .. ####)
    const headingMatch = line.match(/^(#{1,4})\s+(.*)$/);
    if (headingMatch) {
      const level = headingMatch[1].length;
      const headingCls =
        level <= 2
          ? 'font-editorial text-xl text-[var(--pb-text)] pt-2'
          : 'font-semibold text-sm text-[var(--pb-text)] pt-1.5';
      blocks.push(
        <h4 key={`h-${i}`} className={headingCls}>
          {renderInlineWithBreaks(headingMatch[2], `h-${i}`)}
        </h4>,
      );
      i += 1;
      continue;
    }

    // 4. Unordered list block
    if (/^[-*•]\s+/.test(line)) {
      const items: { idx: number; content: string }[] = [];
      let listIdx = i;
      while (listIdx < lines.length) {
        const m = lines[listIdx].trim().match(/^[-*•]\s+(.*)$/);
        if (!m) break;
        items.push({ idx: listIdx, content: m[1] });
        listIdx += 1;
      }
      blocks.push(
        <ul key={`ul-${i}`} className="space-y-1.5 pl-1">
          {items.map((item) => (
            <li key={`li-${item.idx}`} className="flex items-start gap-2 leading-relaxed">
              <span className="text-[var(--pb-rose)] mt-0.5 shrink-0" aria-hidden="true">
                •
              </span>
              <span>{renderInlineWithBreaks(item.content, `li-${item.idx}`)}</span>
            </li>
          ))}
        </ul>,
      );
      i = listIdx;
      continue;
    }

    // 5. Ordered list block
    if (/^\d+[.)]\s+/.test(line)) {
      const items: { idx: number; num: string; content: string }[] = [];
      let listIdx = i;
      while (listIdx < lines.length) {
        const m = lines[listIdx].trim().match(/^(\d+)[.)]\s+(.*)$/);
        if (!m) break;
        items.push({ idx: listIdx, num: m[1], content: m[2] });
        listIdx += 1;
      }
      blocks.push(
        <ol key={`ol-${i}`} className="space-y-1.5 pl-1">
          {items.map((item) => (
            <li key={`oli-${item.idx}`} className="flex items-start gap-2 leading-relaxed">
              <span className="text-[var(--pb-champagne)] font-medium min-w-[1.25rem] shrink-0">
                {item.num}.
              </span>
              <span>{renderInlineWithBreaks(item.content, `oli-${item.idx}`)}</span>
            </li>
          ))}
        </ol>,
      );
      i = listIdx;
      continue;
    }

    // 6. Standard paragraph
    blocks.push(
      <p key={`p-${i}`} className="leading-relaxed">
        {renderInlineWithBreaks(line, `p-${i}`)}
      </p>,
    );
    i += 1;
  }

  return <div className={`space-y-2 ${className}`}>{blocks}</div>;
}

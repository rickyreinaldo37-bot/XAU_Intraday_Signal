/**
 * Minimal Markdown -> HTML converter for the outlook reports (headings,
 * tables, lists, blockquotes, hr, bold/italic/code). Input is escaped first,
 * so LLM-generated text can never inject markup. Mirrors the backend's
 * email renderer (app/delivery/mdhtml.py).
 */

function escapeHtml(text: string): string {
  return text
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;");
}

function inline(text: string): string {
  let out = escapeHtml(text);
  out = out.replace(/\*\*(.+?)\*\*/g, "<strong>$1</strong>");
  out = out.replace(/(^|[^*])\*([^*]+?)\*(?!\*)/g, "$1<em>$2</em>");
  out = out.replace(/`([^`]+?)`/g, "<code>$1</code>");
  return out;
}

function isTableDivider(line: string): boolean {
  const body = line.trim().replace(/^\||\|$/g, "").trim();
  if (!body) return false;
  return body.split("|").every((cell) => /^[-:\s]+$/.test(cell) && cell.includes("-"));
}

function tableCells(line: string): string[] {
  return line
    .trim()
    .replace(/^\||\|$/g, "")
    .split("|")
    .map((c) => c.trim());
}

export function markdownToHtml(markdown: string): string {
  const lines = markdown.split("\n");
  const out: string[] = [];
  let i = 0;
  let inList = false;

  const closeList = () => {
    if (inList) {
      out.push("</ul>");
      inList = false;
    }
  };

  while (i < lines.length) {
    const stripped = lines[i].trim();

    if (!stripped) {
      closeList();
      i += 1;
      continue;
    }

    const headingMatch = stripped.match(/^(#{1,6})\s+(.*)$/);
    if (headingMatch) {
      closeList();
      const level = headingMatch[1].length;
      out.push(`<h${level}>${inline(headingMatch[2])}</h${level}>`);
      i += 1;
      continue;
    }

    if (stripped === "---" || stripped === "***" || stripped === "___") {
      closeList();
      out.push("<hr/>");
      i += 1;
      continue;
    }

    if (stripped.startsWith(">")) {
      closeList();
      const quote: string[] = [];
      while (i < lines.length && lines[i].trim().startsWith(">")) {
        quote.push(lines[i].trim().replace(/^>\s?/, ""));
        i += 1;
      }
      out.push(`<blockquote><p>${inline(quote.join(" "))}</p></blockquote>`);
      continue;
    }

    if (stripped.startsWith("|") && i + 1 < lines.length && isTableDivider(lines[i + 1])) {
      closeList();
      const headers = tableCells(stripped);
      i += 2;
      const rows: string[][] = [];
      while (i < lines.length && lines[i].trim().startsWith("|")) {
        rows.push(tableCells(lines[i]));
        i += 1;
      }
      out.push('<div class="report-table-wrap"><table>');
      out.push(
        "<thead><tr>" + headers.map((h) => `<th>${inline(h)}</th>`).join("") + "</tr></thead>",
      );
      out.push("<tbody>");
      for (const row of rows) {
        out.push("<tr>" + row.map((c) => `<td>${inline(c)}</td>`).join("") + "</tr>");
      }
      out.push("</tbody></table></div>");
      continue;
    }

    if (stripped.startsWith("- ") || stripped.startsWith("* ")) {
      if (!inList) {
        out.push("<ul>");
        inList = true;
      }
      out.push(`<li>${inline(stripped.slice(2).trim())}</li>`);
      i += 1;
      continue;
    }

    closeList();
    out.push(`<p>${inline(stripped)}</p>`);
    i += 1;
  }

  closeList();
  return out.join("\n");
}

const HTML_ESCAPE_MAP = {
  "&": "&amp;",
  "<": "&lt;",
  ">": "&gt;",
  '"': "&quot;",
  "'": "&#39;",
};

export function escapeHtml(str) {
  return String(str ?? "").replace(/[&<>"']/g, (ch) => HTML_ESCAPE_MAP[ch]);
}

export function sanitizeClientHtml(rawHtml) {
  if (typeof DOMParser === "undefined") return escapeHtml(rawHtml || "");
  const doc = new DOMParser().parseFromString(String(rawHtml || ""), "text/html");
  const blockedTags = new Set(["script", "style", "iframe", "object", "embed", "form", "svg"]);
  const walk = (node) => {
    for (const child of Array.from(node.children || [])) {
      const tag = child.tagName.toLowerCase();
      if (blockedTags.has(tag)) {
        child.remove();
        continue;
      }
      for (const attr of Array.from(child.attributes)) {
        const name = attr.name.toLowerCase();
        const val = attr.value.trim();
        if (name.startsWith("on")) {
          child.removeAttribute(attr.name);
        } else if ((name === "href" || name === "src") && /^\s*(javascript|data|vbscript):/i.test(val)) {
          child.removeAttribute(attr.name);
        }
      }
      walk(child);
    }
  };
  walk(doc.body);
  return doc.body.innerHTML;
}

export function markdownToHtml(md) {
  const lines = String(md || "").split("\n");
  const out = [];
  let inCode = false;
  for (const line of lines) {
    if (line.trim().startsWith("```")) {
      out.push(inCode ? "</code></pre>" : "<pre><code>");
      inCode = !inCode;
      continue;
    }
    if (inCode) {
      out.push(`${escapeHtml(line)}\n`);
      continue;
    }
    if (line.startsWith("### ")) out.push(`<h3>${escapeHtml(line.slice(4))}</h3>`);
    else if (line.startsWith("## ")) out.push(`<h2>${escapeHtml(line.slice(3))}</h2>`);
    else if (line.startsWith("# ")) out.push(`<h1>${escapeHtml(line.slice(2))}</h1>`);
    else if (line.startsWith("> ")) out.push(`<blockquote>${escapeHtml(line.slice(2))}</blockquote>`);
    else if (line.trim()) {
      let formatted = escapeHtml(line)
        .replace(/\*\*(.+?)\*\*/g, "<strong>$1</strong>")
        .replace(/\*(.+?)\*/g, "<em>$1</em>")
        .replace(/`(.+?)`/g, "<code>$1</code>");
      out.push(`<p>${formatted}</p>`);
    }
  }
  if (inCode) out.push("</code></pre>");
  return out.join("\n");
}

export function formatDate(isoString) {
  if (!isoString) return "";
  try {
    return new Intl.DateTimeFormat("en-US", {
      month: "short",
      day: "numeric",
      year: "numeric",
    }).format(new Date(isoString));
  } catch {
    return isoString.slice(0, 10);
  }
}

export function debounce(fn, waitMs = 800) {
  let timer = null;
  return (...args) => {
    clearTimeout(timer);
    timer = setTimeout(() => fn(...args), waitMs);
  };
}

export function updatePageMeta({ title, description = "", canonicalPath = "" }) {
  if (typeof document === "undefined") return;
  document.title = title ? `${title} — Draftly` : "Draftly — Where ideas become stories.";
  let metaDesc = document.querySelector('meta[name="description"]');
  if (metaDesc && description) {
    metaDesc.setAttribute("content", description);
  }
  if (canonicalPath) {
    let link = document.querySelector('link[rel="canonical"]');
    if (!link) {
      link = document.createElement("link");
      link.setAttribute("rel", "canonical");
      document.head.appendChild(link);
    }
    link.setAttribute("href", `${window.location.origin}${canonicalPath}`);
  }
}

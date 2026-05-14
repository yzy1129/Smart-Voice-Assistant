const escapeHtml = (text) => {
  return String(text)
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#39;')
}

const renderInline = (text) => {
  let out = escapeHtml(text)
  out = out.replace(/`([^`]+)`/g, '<code>$1</code>')
  out = out.replace(/\*\*([^*]+)\*\*/g, '<strong>$1</strong>')
  out = out.replace(/\*([^*]+)\*/g, '<em>$1</em>')
  out = out.replace(/\[([^\]]+)\]\(([^)]+)\)/g, '<a href="$2" target="_blank" rel="noreferrer">$1</a>')
  return out
}

const renderBlock = (text) => {
  const lines = String(text).split(/\r?\n/)
  const out = []
  let inList = false
  for (const raw of lines) {
    const line = raw.replace(/\s+$/, '')
    const heading = line.match(/^(#{1,6})\s+(.*)$/)
    if (heading) {
      if (inList) {
        out.push('</ul>')
        inList = false
      }
      const level = heading[1].length
      out.push(`<h${level}>${renderInline(heading[2])}</h${level}>`)
      continue
    }
    const listItem = line.match(/^\s*[-*]\s+(.*)$/)
    if (listItem) {
      if (!inList) {
        out.push('<ul>')
        inList = true
      }
      out.push(`<li>${renderInline(listItem[1])}</li>`)
      continue
    }
    if (inList) {
      out.push('</ul>')
      inList = false
    }
    if (line.trim().length === 0) {
      out.push('<br/>')
      continue
    }
    out.push(`<p>${renderInline(line)}</p>`)
  }
  if (inList) out.push('</ul>')
  return out.join('\n')
}

export const renderMarkdownSafeHtml = (markdown) => {
  const input = String(markdown || '')
  const parts = input.split(/```/g)
  const out = []
  for (let i = 0; i < parts.length; i += 1) {
    const part = parts[i]
    if (i % 2 === 1) {
      out.push(`<pre><code>${escapeHtml(part)}</code></pre>`)
    } else {
      out.push(renderBlock(part))
    }
  }
  return out.join('\n')
}


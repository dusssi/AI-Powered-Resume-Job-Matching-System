/**
 * Safe Markdown-to-React parser used by the Career Copilot transcript.
 *
 * It builds React elements only - never `dangerouslySetInnerHTML` - so model
 * output cannot inject HTML. Supported syntax: headings, ordered and unordered
 * lists, fenced code blocks, inline code, bold, italic and links (http/https
 * only, always with `rel="noopener noreferrer"`).
 */
import { createElement } from "react"

const INLINE_PATTERN = /(`[^`]+`|\*\*[^*]+\*\*|\*[^*\n]+\*|\[[^\]]+\]\([^)]+\))/g
const SAFE_URL = /^https?:\/\//i

function renderInline(text, keyPrefix) {
  const parts = []
  let lastIndex = 0
  let match
  INLINE_PATTERN.lastIndex = 0
  while ((match = INLINE_PATTERN.exec(text)) !== null) {
    if (match.index > lastIndex) parts.push(text.slice(lastIndex, match.index))
    const token = match[0]
    const key = `${keyPrefix}-${match.index}`
    if (token.startsWith("`")) {
      parts.push(createElement("code", { key, className: "copilot-inline-code" }, token.slice(1, -1)))
    } else if (token.startsWith("**")) {
      parts.push(createElement("strong", { key }, token.slice(2, -2)))
    } else if (token.startsWith("*")) {
      parts.push(createElement("em", { key }, token.slice(1, -1)))
    } else {
      const link = /^\[([^\]]+)\]\(([^)]+)\)$/.exec(token)
      const label = link ? link[1] : token
      const href = link ? link[2].trim() : ""
      if (SAFE_URL.test(href)) {
        parts.push(createElement(
          "a",
          { key, href, target: "_blank", rel: "noopener noreferrer", className: "copilot-link" },
          label,
        ))
      } else {
        parts.push(label)
      }
    }
    lastIndex = match.index + token.length
  }
  if (lastIndex < text.length) parts.push(text.slice(lastIndex))
  return parts
}

function paragraph(text, key) {
  return createElement("p", { key, className: "copilot-paragraph" }, renderInline(text, key))
}

/**
 * Parse a fence, list group or paragraph starting at `index`.
 * Returns `[element, nextIndex]`.
 */
function parseBlock(lines, index, keyBase) {
  const line = lines[index]
  const fence = /^```(\w+)?\s*$/.exec(line)
  if (fence) {
    const body = []
    let cursor = index + 1
    while (cursor < lines.length && !/^```\s*$/.test(lines[cursor])) {
      body.push(lines[cursor])
      cursor += 1
    }
    return [
      createElement("pre", { key: keyBase, className: "copilot-code-block" },
        createElement("code", null, body.join("\n"))),
      cursor + 1,
    ]
  }

  const heading = /^(#{1,6})\s+(.*)$/.exec(line)
  if (heading) {
    const level = Math.min(heading[1].length, 6)
    return [
      createElement(`h${level}`, { key: keyBase, className: `copilot-heading copilot-heading-${level}` },
        renderInline(heading[2], keyBase)),
      index + 1,
    ]
  }

  const bullet = /^[-*+]\s+(.*)$/
  const ordered = /^(\d+)[.)]\s+(.*)$/
  if (bullet.test(line) || ordered.test(line)) {
    const isOrdered = !bullet.test(line)
    const items = []
    let cursor = index
    while (cursor < lines.length) {
      const current = lines[cursor]
      const match = isOrdered ? ordered.exec(current) : bullet.exec(current)
      if (!match) break
      items.push(createElement(
        "li",
        { key: `${keyBase}-li-${cursor}` },
        renderInline(isOrdered ? match[2] : match[1], `${keyBase}-li-${cursor}`),
      ))
      cursor += 1
    }
    return [
      createElement(isOrdered ? "ol" : "ul", { key: keyBase, className: "copilot-list" }, items),
      cursor,
    ]
  }

  const paragraphLines = []
  let cursor = index
  while (
    cursor < lines.length
    && lines[cursor].trim()
    && !/^```/.test(lines[cursor])
    && !/^#{1,6}\s+/.test(lines[cursor])
    && !bullet.test(lines[cursor])
    && !ordered.test(lines[cursor])
  ) {
    paragraphLines.push(lines[cursor])
    cursor += 1
  }
  return [paragraph(paragraphLines.join(" "), keyBase), cursor]
}

export function parseMarkdown(source) {
  const lines = String(source ?? "").replace(/\r\n?/g, "\n").split("\n")
  const blocks = []
  let index = 0
  while (index < lines.length) {
    if (!lines[index].trim()) {
      index += 1
      continue
    }
    const [element, next] = parseBlock(lines, index, `block-${index}`)
    blocks.push(element)
    index = next > index ? next : index + 1
  }
  return blocks
}

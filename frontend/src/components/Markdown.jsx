import { createElement, Fragment } from "react"
import { parseMarkdown } from "../utils/markdown"

export default function Markdown({ text }) {
  const blocks = parseMarkdown(text)
  return createElement(
    "div",
    { className: "copilot-markdown" },
    blocks.map((block, index) => createElement(Fragment, { key: `md-${index}` }, block)),
  )
}

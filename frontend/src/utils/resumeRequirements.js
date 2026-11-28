export function requirementSnapshot(context, sections) {
  return JSON.stringify({
    ...context,
    sections: sections.map(section => ({
      heading: section.heading,
      items: section.items.map(item => ({ text: item.text })),
    })),
  })
}

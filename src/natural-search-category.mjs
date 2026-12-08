const categoryPattern = /\b(presentation|presentations|powerpoint|slide\s+deck|image|images|screenshot|screenshots|code|spreadsheets?|documents?|archives?)\s+files?\b|\b(presentation|presentations|powerpoint|slide\s+deck)\b|\b(document)\s+(?=(?:about|on|regarding|that|which|edited|modified)\b)/i

export function findNaturalSearchCategory(query) {
  const match = query.match(categoryPattern)
  if (!match) return null
  const term = (match[1] || match[2] || match[3]).toLocaleLowerCase()
  const category = /presentation|powerpoint|slide/.test(term)
    ? 'Presentation'
    : /image|screenshot/.test(term)
      ? 'Image'
      : term === 'code'
        ? 'Code'
        : /spreadsheet/.test(term)
          ? 'Spreadsheet'
          : /archive/.test(term)
            ? 'Archive'
            : 'Document'
  return { category, phrase: match[0] }
}

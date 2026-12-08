export async function searchQuickRecall(api, query, semanticReady, onResults) {
  const keywordResults = await api.searchFiles(query, { sort: 'relevance' })
  onResults(keywordResults, 'keyword')
  if (!semanticReady) return keywordResults

  try {
    const hybridResults = await api.hybridSearch(query, {})
    onResults(hybridResults, 'hybrid')
    return hybridResults
  } catch {
    // Keyword results are already visible; an unavailable optional model never blocks Quick Recall.
    return keywordResults
  }
}

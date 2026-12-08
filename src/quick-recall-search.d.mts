type QuickRecallApi = Pick<RecallXDesktopBridge, 'searchFiles' | 'hybridSearch'>
type QuickRecallResult = RecallXSearchResult[]
type QuickRecallStage = 'keyword' | 'hybrid'

export function searchQuickRecall(
  api: QuickRecallApi,
  query: string,
  semanticReady: boolean,
  onResults: (results: QuickRecallResult, stage: QuickRecallStage) => void,
): Promise<QuickRecallResult>

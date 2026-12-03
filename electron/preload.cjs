const { contextBridge, ipcRenderer } = require('electron')

contextBridge.exposeInMainWorld('recallx', {
  checkApi: () => ipcRenderer.invoke('recallx:check-api'),
  selectFolder: () => ipcRenderer.invoke('recallx:select-folder'),
  listFolders: () => ipcRenderer.invoke('recallx:list-folders'),
  getIndexingStatus: () => ipcRenderer.invoke('recallx:indexing-status'),
  getPreferences: () => ipcRenderer.invoke('recallx:get-preferences'),
  savePreferences: preferences => ipcRenderer.invoke('recallx:save-preferences', preferences),
  getTimeline: filters => ipcRenderer.invoke('recallx:get-timeline', filters),
  discover: section => ipcRenderer.invoke('recallx:discover', section),
  listCollections: () => ipcRenderer.invoke('recallx:list-collections'),
  createCollection: collection => ipcRenderer.invoke('recallx:create-collection', collection),
  deleteCollection: collectionId => ipcRenderer.invoke('recallx:delete-collection', collectionId),
  searchFiles: (query, filters) => ipcRenderer.invoke('recallx:search-files', query, filters),
  setSearchFeedback: (query, fileId, rating) => ipcRenderer.invoke('recallx:search-feedback', query, fileId, rating),
  getSearchSuggestions: query => ipcRenderer.invoke('recallx:search-suggestions', query),
  getSearchHistory: () => ipcRenderer.invoke('recallx:search-history'),
  recordSearchHistory: query => ipcRenderer.invoke('recallx:record-search-history', query),
  deleteSearchHistory: id => ipcRenderer.invoke('recallx:delete-search-history', id),
  clearSearchHistory: () => ipcRenderer.invoke('recallx:clear-search-history'),
  openFile: fileId => ipcRenderer.invoke('recallx:open-file', fileId),
  revealFile: fileId => ipcRenderer.invoke('recallx:reveal-file', fileId),
  copyFilePath: fileId => ipcRenderer.invoke('recallx:copy-file-path', fileId),
  copyFileText: fileId => ipcRenderer.invoke('recallx:copy-file-text', fileId),
  onQuickSearchOpened: callback => {
    const listener = () => callback()
    ipcRenderer.on('recallx:quick-search-opened', listener)
    return () => ipcRenderer.removeListener('recallx:quick-search-opened', listener)
  },
  semanticSearch: (query, filters) => ipcRenderer.invoke('recallx:semantic-search', query, filters),
  hybridSearch: (query, filters) => ipcRenderer.invoke('recallx:hybrid-search', query, filters),
  getAnswerStatus: () => ipcRenderer.invoke('recallx:answer-status'),
  answerQuestion: (query, filters) => ipcRenderer.invoke('recallx:answer-question', query, filters),
  getSemanticStatus: () => ipcRenderer.invoke('recallx:semantic-status'),
  startSemanticIndex: () => ipcRenderer.invoke('recallx:start-semantic-index'),
  getSemanticIndexJob: jobId => ipcRenderer.invoke('recallx:semantic-index-job', jobId),
  getFilePreview: fileId => ipcRenderer.invoke('recallx:file-preview', fileId),
  findSimilarImages: (fileId, folderId) => ipcRenderer.invoke('recallx:find-similar-images', fileId, folderId),
  startScan: folderId => ipcRenderer.invoke('recallx:start-scan', folderId),
  getScan: scanId => ipcRenderer.invoke('recallx:get-scan', scanId),
  cancelScan: scanId => ipcRenderer.invoke('recallx:cancel-scan', scanId),
})

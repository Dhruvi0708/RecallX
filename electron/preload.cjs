const { contextBridge, ipcRenderer } = require('electron')

contextBridge.exposeInMainWorld('recallx', {
  checkApi: () => ipcRenderer.invoke('recallx:check-api'),
  selectFolder: () => ipcRenderer.invoke('recallx:select-folder'),
  listFolders: () => ipcRenderer.invoke('recallx:list-folders'),
  getTimeline: filters => ipcRenderer.invoke('recallx:get-timeline', filters),
  listCollections: () => ipcRenderer.invoke('recallx:list-collections'),
  createCollection: collection => ipcRenderer.invoke('recallx:create-collection', collection),
  deleteCollection: collectionId => ipcRenderer.invoke('recallx:delete-collection', collectionId),
  searchFiles: (query, filters) => ipcRenderer.invoke('recallx:search-files', query, filters),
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

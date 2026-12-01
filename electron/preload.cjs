const { contextBridge, ipcRenderer } = require('electron')

contextBridge.exposeInMainWorld('recallx', {
  checkApi: () => ipcRenderer.invoke('recallx:check-api'),
  selectFolder: () => ipcRenderer.invoke('recallx:select-folder'),
  listFolders: () => ipcRenderer.invoke('recallx:list-folders'),
  searchFiles: (query, folderId) => ipcRenderer.invoke('recallx:search-files', query, folderId),
  startScan: folderId => ipcRenderer.invoke('recallx:start-scan', folderId),
  getScan: scanId => ipcRenderer.invoke('recallx:get-scan', scanId),
  cancelScan: scanId => ipcRenderer.invoke('recallx:cancel-scan', scanId),
})

declare module '*.css'

interface RecallXFolder {
  folderId: string
  name: string
}

interface RecallXScanFile {
  name: string
  relative_path: string
  extension: string
  category: string
  size_bytes: number
  modified_at: string
}

interface RecallXScan {
  scan_id: string
  folder_name: string
  status: 'queued' | 'scanning' | 'cancelling' | 'complete' | 'cancelled' | 'error'
  files_seen: number
  supported_count: number
  unsupported_count: number
  total_bytes: number
  errors_count: number
  file_types: Record<string, number>
  files: RecallXScanFile[]
  error: string | null
}

interface RecallXSavedFolder {
  folder_id: string
  name: string
  last_scanned_at: string
  scan: RecallXScan
}

interface RecallXSearchResult extends RecallXScanFile {
  file_id: number
  folder_id: string
  folder_name: string
  snippet: string
  ocr_lines: Array<{ text: string; confidence: number; box: [number, number, number, number]; page_number?: number }>
}

interface RecallXSearchFilters {
  folderId?: string
  category?: string
  sort?: 'relevance' | 'recent' | 'name'
}

interface RecallXDesktopBridge {
  checkApi: () => Promise<boolean>
  selectFolder: () => Promise<RecallXFolder | null>
  listFolders: () => Promise<RecallXSavedFolder[]>
  searchFiles: (query: string, filters?: RecallXSearchFilters) => Promise<RecallXSearchResult[]>
  getFilePreview: (fileId: number) => Promise<string>
  startScan: (folderId: string) => Promise<{ scan_id: string; folder_id: string; folder_name: string; status: string }>
  getScan: (scanId: string) => Promise<RecallXScan>
  cancelScan: (scanId: string) => Promise<RecallXScan>
}

interface Window {
  recallx?: RecallXDesktopBridge
}

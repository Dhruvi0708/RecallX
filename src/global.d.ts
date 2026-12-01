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

interface RecallXDesktopBridge {
  checkApi: () => Promise<boolean>
  selectFolder: () => Promise<RecallXFolder | null>
  startScan: (folderId: string) => Promise<{ scan_id: string; folder_name: string; status: string }>
  getScan: (scanId: string) => Promise<RecallXScan>
  cancelScan: (scanId: string) => Promise<RecallXScan>
}

interface Window {
  recallx?: RecallXDesktopBridge
}

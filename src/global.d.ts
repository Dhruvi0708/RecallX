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
  watching: boolean
  scan: RecallXScan
}

interface RecallXSearchResult extends RecallXScanFile {
  file_id: number
  folder_id: string
  folder_name: string
  snippet: string
  ocr_lines: Array<{ text: string; confidence: number; box: [number, number, number, number]; page_number?: number }>
  score?: number
  match_type?: 'keyword' | 'meaning' | 'both' | 'visual'
  visual_distance?: number
  fuzzy_match?: boolean
  query_suggestion?: string | null
  source_references?: string[]
  match_reasons?: string[]
  feedback_rating?: -1 | 0 | 1
}

interface RecallXSearchFilters {
  folderId?: string
  category?: string
  sort?: 'relevance' | 'recent' | 'name'
  modifiedAfter?: string
  modifiedBefore?: string
  minSizeBytes?: number
  maxSizeBytes?: number
  extension?: string
  fileIds?: number[]
  projectId?: string
  dominantColor?: 'red' | 'orange' | 'yellow' | 'green' | 'teal' | 'blue' | 'purple' | 'pink' | 'black' | 'white' | 'gray'
}

interface RecallXSemanticStatus {
  model_name: string
  status: 'disabled' | 'indexing' | 'ready' | 'needs_refresh' | 'failed'
  indexed_files: number
  total_files: number
  passage_count: number
  error: string | null
}

interface RecallXSemanticIndexJob extends Omit<RecallXSemanticStatus, 'model_name' | 'status'> {
  job_id: string
  status: 'queued' | 'indexing' | 'complete' | 'failed'
}

interface RecallXAnswerStatus {
  status: 'ready' | 'ollama_missing' | 'model_missing'
  model_name: string
  ollama_installed: boolean
  ollama_running: boolean
  model_installed: boolean
}

interface RecallXAnswerSource {
  citation: number
  file_id: number
  name: string
  folder_name: string
  relative_path: string
  snippet: string
  match_type: string
  source_references?: string[]
}

interface RecallXSearchHistoryItem {
  id: number
  query: string
  searched_at: string
}

interface RecallXAnswer {
  answer: string
  sources: RecallXAnswerSource[]
  model_name: string
}
interface RecallXChatSession { id: string; title: string; history: Array<{ role: 'user' | 'assistant'; content: string }>; updated_at: string; project_id?: string }

type RecallXAnswerStreamEvent = { type: 'sources'; sources: RecallXAnswerSource[]; model_name: string } | { type: 'delta'; text: string } | { type: 'error'; detail: string }

interface RecallXFilePreview {
  kind: 'document' | 'image' | 'audio' | 'video'
  text?: string
  pages?: string[]
  ocr_lines?: Array<{ text: string; confidence: number; box: [number, number, number, number]; page_number?: number }>
  truncated?: boolean
  dataUrl?: string
  mimeType?: string
  transcript?: { model_name: string; language: string | null; duration_seconds: number; text: string; segments: Array<{ start: number; end: number; text: string }> }
}

interface RecallXSmartCollection {
  id: string
  name: string
  query: string
  folder_id: string | null
  folder_name: string | null
  category: string | null
  sort: 'relevance' | 'recent' | 'name'
  filters?: Pick<RecallXSearchFilters, 'modifiedAfter' | 'modifiedBefore' | 'minSizeBytes' | 'maxSizeBytes' | 'extension' | 'dominantColor'>
  created_at: string
}

interface RecallXTimelineFilters {
  period: 'week' | 'month' | 'all'
  folderId?: string
  category?: string
  offset?: number
}

interface RecallXExploreFile {
  file_id: number
  folder_id?: string
  folder_name: string
  name: string
  relative_path: string
  extension: string
  category: string
  size_bytes?: number
  modified_at: string
  kind?: string
  topics?: string[]
  urls?: string[]
  code_snippets?: string[]
  table_detected?: boolean
}

interface RecallXGraphData {
  nodes: Array<RecallXExploreFile & { topics: string[]; entities?: string[] }>
  edges: Array<{ source: number; target: number; strength: number; confidence?: number; relationship_type?: string; reasons: string[]; shared_entities?: string[]; shared_topics?: string[]; same_folder?: boolean }>
  generated_at: string
  evidence_policy?: string
}

interface RecallXProject {
  id: string
  name: string
  folder_name: string
  summary: string
  file_count: number
  updated_at: string
  topics: string[]
  files: RecallXExploreFile[]
  activity?: Array<{ event_type: string; observed_at: string; relative_path: string; related_path?: string | null; file_id: number | null }>
}

interface RecallXSavedProject {
  id: string; name: string; pinned?: boolean; members: number[]; excluded?: number[]; missing_members?: string[];
  created_at?: string; updated_at?: string
}

interface RecallXManagedImport {
  id: string; kind: 'bookmarks' | 'email'; source_name: string; source_hash: string; root_path: string;
  folder_id: string | null; scan_id: string | null; record_count: number; created_at: string;
  status: string; progress: number; indexed: number; error?: string | null
}
interface RecallXImportPreview {
  preview_id: string; kind: 'bookmarks' | 'email'; source_name: string; source_size: number;
  record_count: number; duplicate_source: boolean; duplicate_records: number;
  records: Array<{ kind: string; title?: string; url?: string; folder?: string; added_at?: string; modified_at?: string; subject?: string; sender?: string; date?: string; content?: string; attachment_names?: string[] }>
}

interface RecallXActivityEvent {
  id: number
  file_id: number | null
  folder_id: string
  folder_name: string
  relative_path: string
  event_type: 'created' | 'modified' | 'deleted' | 'moved'
  related_path?: string | null
  observed_at: string
}

interface RecallXActivityData {
  events: RecallXActivityEvent[]
  sessions: Array<{ started_at: string; ended_at: string; event_count: number; files: string[]; file_ids: number[]; event_types?: Record<string, number>; folder_name: string }>
  retention_limit: number
}

interface RecallXVersionData {
  exact_duplicates: Array<{ content_hash: string; copies: number; files: RecallXExploreFile[] }>
  near_duplicates: Array<{ similarity: number; files: RecallXExploreFile[] }>
  similar_images?: Array<{ similarity: number; distance: number; files: RecallXExploreFile[] }>
  move_links?: Array<{ folder_id: string; folder_name: string; source_path: string; destination_path: string; file_id: number | null; observed_at: string; relationship: string }>
  indexed_file_ids?: number[]
  version_timeline?: Array<{ folder_id: string; folder_name: string; relative_path: string; events: Array<{ event_type: string; observed_at: string; file_id: number | null; related_path?: string | null }> }>
  checked_images?: number
  checked_text_files: number
}

interface RecallXAnnotation { file_id: number; pinned: boolean; tags: string[]; note: string; updated_at?: string; name: string; folder_name: string; relative_path: string; extension: string; category: string; size_bytes: number; modified_at: string }
interface RecallXPrivacyReport { database_path: string; database_bytes: number; file_count: number; indexed_file_bytes: number; text_characters: number; activity_events: number; saved_searches: number; activity_tracking: boolean; activity_retention_days: number; offline_mode: boolean; processing_mode: 'balanced' | 'quiet'; category_breakdown: Array<{ category: string; file_count: number; size_bytes: number }>; folders: Array<{ folder_id: string; name: string; path: string; last_scanned_at: string | null; file_count: number; size_bytes: number; text_characters: number }>; files: Array<{ file_id: number; folder_name: string; name: string; relative_path: string; extension: string; category: string; size_bytes: number; modified_at: string; text_characters: number }>; offset: number; limit: number }
interface RecallXPlugin { schema_version: 1; id: string; name: string; version: string; description: string; permissions: ['search:read']; enabled: boolean; installed_at?: string; actions: Array<{ id: string; label: string; query: string; filters: { category?: string; extension?: string } }> }
interface RecallXOllamaModel { name: string; size: number; modified_at: string }
interface RecallXTikaStatus { version: string; license: string; installed: boolean; enabled: boolean; path: string; java: { available: boolean; version: string | null; path: string | null; message: string }; archive_size_bytes: number; archive_sha512: string; message: string }
interface RecallXTikaInstallJob { job_id: string; status: 'queued' | 'downloading' | 'cancelling' | 'complete' | 'cancelled' | 'failed'; downloaded_bytes: number; total_bytes: number; phase: string; error?: string | null }
interface RecallXOllamaPull { job_id: string; model_name: string; status: 'queued' | 'downloading' | 'complete' | 'failed'; phase: string; progress: number; total: number; completed: number; error?: string }
interface RecallXModelJob { job_id: string; status: 'queued' | 'downloading' | 'indexing' | 'cancelling' | 'complete' | 'cancelled' | 'failed'; phase: string; indexed_files: number; total_files: number; failed_files: number; downloaded_bytes: number; total_bytes: number; error?: string | null }
interface RecallXPrivacyModels { model_name: string; cache_path: string; cache_bytes: number; downloaded: boolean; semantic_status: string; legacy_office: RecallXTikaStatus; visual_model: { image_model: string; text_model: string; downloaded: boolean; cache_path: string; cache_bytes: number; approx_download_bytes: number; enabled: boolean; indexed_files: number; total_files: number; video_interval_seconds: number; video_indexed_files: number; video_total_files: number }; transcription_model: { model_name: string; downloaded: boolean; runtime_available: boolean; cache_path: string; cache_bytes: number; approx_download_bytes: number; enabled: boolean; indexed_files: number; total_files: number }; ollama_installed: boolean; ollama_running: boolean; ollama_models: RecallXOllamaModel[]; answer_model: string }
interface RecallXDeclutterData { file_count: number; total_bytes: number; estimated_recoverable_bytes: number; redundant_documents: Array<{ similarity: number; files: RecallXExploreFile[] }>; sensitive_files?: RecallXExploreFile[]; by_folder: Array<{ name: string; size_bytes: number }>; by_type: Array<{ name: string; size_bytes: number }>; large_files: RecallXExploreFile[]; forgotten_downloads: Array<RecallXExploreFile & { age_days: number }>; exact_duplicates: RecallXVersionData['exact_duplicates']; recycle_bin_only: boolean }
interface RecallXCleanupRecord { name: string; original_path: string; size_bytes: number; trashed_at: string; cleanup_warning?: string }
interface RecallXRediscoveryData { forgotten: Array<RecallXExploreFile & { explanation: string }>; connections: Array<{ older: RecallXExploreFile; recent: RecallXExploreFile; topics: string[]; score: number; explanation: string }>; on_this_day: Array<RecallXExploreFile & { years_ago: number; explanation: string }>; weekly?: Array<RecallXExploreFile & { affinity_score: number; explanation: string }> }

type RecallXDiscoverPayload = { items: Array<RecallXExploreFile & { kind: string; topics: string[] }>; categories: Record<string, number>; visual_similarity: string } | RecallXGraphData | RecallXProject[] | RecallXActivityData | RecallXVersionData | RecallXDeclutterData | RecallXRediscoveryData | RecallXAnnotation[]

interface RecallXIndexingStatus {
  active_folders: number
  queued_events: number
  failed_events: number
  processed_events: number
  errors: number
  debounce_ms: number
}

interface RecallXPreferences {
  quickSearchShortcut: string
  launchAtLogin: boolean
}

interface RecallXDesktopBridge {
  getAppVersion: () => Promise<string>
  checkApi: () => Promise<boolean>
  selectFolder: () => Promise<RecallXFolder | null>
  addDroppedFolder: (file: File) => Promise<{ scan_id: string; folder_id: string; folder_name: string; status: string }>
  listFolders: () => Promise<RecallXSavedFolder[]>
  getPrivacyReport: (offset?: number) => Promise<RecallXPrivacyReport>
  saveActivityPrivacy: (settings: { enabled: boolean; retentionDays: number }) => Promise<{ enabled: boolean; retention_days: number }>
  saveRuntimePreferences: (settings: { offlineMode: boolean; processingMode: 'balanced' | 'quiet' }) => Promise<{ offline_mode: boolean; processing_mode: 'balanced' | 'quiet' }>
  exportDiagnostics: () => Promise<boolean>
  listPlugins: () => Promise<RecallXPlugin[]>
  installPlugin: () => Promise<RecallXPlugin | null>
  removePlugin: (pluginId: string, pluginName: string) => Promise<boolean>
  runPluginSearch: (pluginId: string, actionId: string) => Promise<RecallXSearchResult[]>
  getPrivacyModels: () => Promise<RecallXPrivacyModels>
  selectOllamaAnswerModel: (modelName: string) => Promise<{ model_name: string }>
  installTika: () => Promise<{ job_id: string } | null>
  setTikaEnabled: (enabled: boolean) => Promise<{ enabled: boolean } | null>
  getTikaJob: (jobId: string) => Promise<RecallXTikaInstallJob>
  cancelTikaInstall: (jobId: string) => Promise<RecallXTikaInstallJob>
  removeTika: () => Promise<boolean>
  clearPrivacyModel: () => Promise<boolean>
  startVisualIndex: () => Promise<{ job_id: string } | null>
  setVideoSamplingInterval: (intervalSeconds: number) => Promise<{ interval_seconds: number; job_id?: string | null }>
  getVisualIndexJob: (jobId: string) => Promise<RecallXModelJob>
  cancelVisualIndex: (jobId: string) => Promise<RecallXModelJob>
  removeVisualModel: () => Promise<boolean>
  startTranscriptionIndex: () => Promise<{ job_id: string } | null>
  getTranscriptionIndexJob: (jobId: string) => Promise<RecallXModelJob>
  cancelTranscriptionIndex: (jobId: string) => Promise<RecallXModelJob>
  removeTranscriptionModel: () => Promise<boolean>
  pullOllamaModel: () => Promise<{ job_id: string }>
  getOllamaPullStatus: (jobId: string) => Promise<RecallXOllamaPull>
  removeOllamaModel: (modelName: string) => Promise<boolean>
  removeIndexedFolder: (folderId: string, folderName: string) => Promise<boolean>
  forgetIndexedFile: (fileId: number, fileName: string) => Promise<boolean>
  clearPrivacyHistory: () => Promise<boolean>
  resetPrivacyData: () => Promise<boolean>
  backupPrivacyData: () => Promise<boolean>
  restorePrivacyData: () => Promise<boolean>
  getIndexingStatus: () => Promise<RecallXIndexingStatus>
  getPreferences: () => Promise<RecallXPreferences>
  savePreferences: (preferences: RecallXPreferences) => Promise<RecallXPreferences>
  getTimeline: (filters: RecallXTimelineFilters) => Promise<RecallXSearchResult[]>
  discover(section: 'screenshots' | 'graph' | 'projects' | 'activity' | 'versions' | 'declutter' | 'rediscovery' | 'favorites'): Promise<RecallXDiscoverPayload>
  getCuratedProjects(): Promise<RecallXSavedProject[]>
  saveCuratedProjects(projects: RecallXSavedProject[]): Promise<RecallXSavedProject[]>
  selectImportSource(kind: 'bookmarks' | 'email'): Promise<string | null>
  previewImport(source: { kind: 'bookmarks' | 'email'; path: string }): Promise<RecallXImportPreview>
  confirmImport(previewId: string): Promise<{ duplicate: boolean; import?: RecallXManagedImport; scan?: RecallXScan; skipped_duplicates?: number }>
  listImports(): Promise<RecallXManagedImport[]>
  removeImport(importId: string, sourceName: string): Promise<boolean>
  setFileAnnotation: (fileId: number, annotation: Pick<RecallXAnnotation, 'pinned' | 'tags' | 'note'>) => Promise<RecallXAnnotation>
  moveToTrash: (fileId: number) => Promise<RecallXCleanupRecord | false>
  openRecycleBin: () => Promise<boolean>
  listCollections: () => Promise<RecallXSmartCollection[]>
  createCollection: (collection: { name: string; query: string; folderId?: string; category?: string; sort?: RecallXSearchFilters['sort']; filters?: RecallXSmartCollection['filters'] }) => Promise<RecallXSmartCollection>
  deleteCollection: (collectionId: string) => Promise<unknown>
  searchFiles: (query: string, filters?: RecallXSearchFilters) => Promise<RecallXSearchResult[]>
  setSearchFeedback: (query: string, fileId: number, rating: -1 | 1) => Promise<{ saved: boolean }>
  getSearchSuggestions: (query: string) => Promise<string[]>
  getSearchHistory: () => Promise<RecallXSearchHistoryItem[]>
  recordSearchHistory: (query: string) => Promise<RecallXSearchHistoryItem[]>
  deleteSearchHistory: (id: number) => Promise<{ deleted: boolean }>
  clearSearchHistory: () => Promise<{ cleared: boolean }>
  openFile: (fileId: number) => Promise<boolean>
  revealFile: (fileId: number) => Promise<boolean>
  copyFilePath: (fileId: number) => Promise<boolean>
  copyFileText: (fileId: number) => Promise<boolean>
  onQuickSearchOpened: (callback: () => void) => () => void
  semanticSearch: (query: string, filters?: RecallXSearchFilters) => Promise<RecallXSearchResult[]>
  hybridSearch: (query: string, filters?: RecallXSearchFilters) => Promise<RecallXSearchResult[]>
  getSemanticStatus: () => Promise<RecallXSemanticStatus>
  startSemanticIndex: () => Promise<{ job_id: string }>
  getSemanticIndexJob: (jobId: string) => Promise<RecallXSemanticIndexJob>
  getAnswerStatus: () => Promise<RecallXAnswerStatus>
  answerQuestion: (query: string, filters?: RecallXSearchFilters, history?: Array<{ role: 'user' | 'assistant'; content: string }>) => Promise<RecallXAnswer>
  cancelAnswer: () => Promise<boolean>
  onAnswerStream: (callback: (event: RecallXAnswerStreamEvent) => void) => () => void
  getFilePreview: (fileId: number) => Promise<RecallXFilePreview>
  getFileThumbnail: (fileId: number) => Promise<string | null>
  findSimilarImages: (fileId: number, folderId?: string) => Promise<RecallXSearchResult[]>
  startScan: (folderId: string) => Promise<{ scan_id: string; folder_id: string; folder_name: string; status: string }>
  getScan: (scanId: string) => Promise<RecallXScan>
  cancelScan: (scanId: string) => Promise<RecallXScan>
}

interface Window {
  recallx?: RecallXDesktopBridge
}

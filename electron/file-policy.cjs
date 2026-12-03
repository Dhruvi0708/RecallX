const OPENABLE_EXTENSIONS = new Set(['pdf', 'doc', 'docx', 'rtf', 'ppt', 'pptx', 'xls', 'xlsx', 'csv', 'txt', 'md', 'epub', 'zip', 'png', 'jpg', 'jpeg', 'webp', 'mp3', 'wav', 'm4a', 'ogg', 'flac', 'mp4', 'webm', 'mov', 'mkv'])

function canOpenIndexedFile(extension) {
  if (typeof extension !== 'string' || extension.length > 16) return false
  return OPENABLE_EXTENSIONS.has(extension.toLowerCase().replace(/^\./, ''))
}

module.exports = { canOpenIndexedFile }

const os = require('node:os')
const path = require('node:path')

function recallxDataDirectory() {
  if (process.env.RECALLX_DATA_DIR) return path.resolve(process.env.RECALLX_DATA_DIR)
  if (process.platform === 'win32') {
    return path.join(process.env.LOCALAPPDATA || path.join(os.homedir(), 'AppData', 'Local'), 'RecallX')
  }
  if (process.platform === 'darwin') {
    return path.join(os.homedir(), 'Library', 'Application Support', 'RecallX')
  }
  return path.join(process.env.XDG_DATA_HOME || path.join(os.homedir(), '.local', 'share'), 'RecallX')
}

module.exports = { recallxDataDirectory }

const { createHash } = require('node:crypto')
const fs = require('node:fs')
const path = require('node:path')

const outputDirectory = path.resolve(process.argv[2] || 'release')
if (!fs.existsSync(outputDirectory)) throw new Error(`Release directory not found: ${outputDirectory}`)
const artifacts = fs.readdirSync(outputDirectory, { withFileTypes: true })
  .filter(entry => entry.isFile() && /\.(exe|AppImage|deb|dmg|zip)$/i.test(entry.name))
  .map(entry => entry.name)
  .sort()
if (!artifacts.length) throw new Error('No release artifacts were found to hash.')
const lines = artifacts.map(name => {
  const filePath = path.join(outputDirectory, name)
  const digest = createHash('sha256').update(fs.readFileSync(filePath)).digest('hex')
  return `${digest}  ${name}`
})
fs.writeFileSync(path.join(outputDirectory, 'SHA256SUMS.txt'), `${lines.join('\n')}\n`, 'utf8')
process.stdout.write(`${lines.join('\n')}\n`)

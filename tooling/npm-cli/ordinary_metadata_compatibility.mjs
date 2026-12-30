import assert from 'node:assert/strict'
import { createHash } from 'node:crypto'
import { createRequire } from 'node:module'
import {
  mkdirSync, mkdtempSync, readFileSync, rmSync, utimesSync, writeFileSync,
} from 'node:fs'
import { tmpdir } from 'node:os'
import { join, resolve } from 'node:path'
import { pathToFileURL } from 'node:url'

// Ordinary, well-formed archive compatibility only. This checker does not
// reproduce advisories or replace the separate source/admission review.
const root = resolve(process.argv[2])
const esm = process.argv.includes('--esm')
const require = createRequire(join(root, 'package.json'))
const packageInfo = JSON.parse(readFileSync(join(root, 'package.json'), 'utf8'))
const exportPath = packageInfo.exports['.'][esm ? 'import' : 'require'].default
const api = esm
  ? await import(pathToFileURL(join(root, exportPath)).href)
  : require(root)
const { Header, Pax, Parser, create, extract, list, replace, update } = api
const directory = mkdtempSync(join(tmpdir(), 'rs-metadata-compatibility-'))
const results = []
const sha256 = value => createHash('sha256').update(value).digest('hex')
let current = 'initialisation'
const check = async (name, action) => {
  current = name
  const detail = await action()
  results.push({ name, passed: true, ...detail })
}

const bodyEntry = (path, body, type = 'File', linkpath = '') => {
  const header = new Header({ path, type, linkpath, size: body.length, mode: 0o644 })
  header.encode()
  return Buffer.concat([header.block, body, Buffer.alloc((512 - body.length % 512) % 512)])
}
const ending = Buffer.alloc(1024)
const read = async (input, chunkSize = input.length) => {
  const entries = []
  const metas = []
  const eofEvents = []
  const warnings = []
  const parser = new Parser({ onwarn: (code, message) => warnings.push({ code, message }) })
  parser.on('meta', value => metas.push(value))
  parser.on('nullBlock', () => eofEvents.push('nullBlock'))
  parser.on('eof', () => eofEvents.push('eof'))
  parser.on('entry', entry => {
    const chunks = []
    const record = { path: entry.path, type: entry.type, size: entry.size,
      uname: entry.uname, linkpath: entry.linkpath, chunks }
    entries.push(record)
    entry.on('data', chunk => chunks.push(chunk))
    entry.resume()
  })
  let timer
  const done = new Promise((res, rej) => {
    timer = setTimeout(() => rej(new Error('ordinary parser completion timed out')), 5000)
    parser.once('end', res)
    parser.once('error', rej)
  })
  try {
    for (let offset = 0; offset < input.length; offset += chunkSize) {
      parser.write(input.subarray(offset, offset + chunkSize))
    }
    parser.end()
    await done
  } finally {
    clearTimeout(timer)
  }
  assert.deepEqual(warnings, [])
  assert.deepEqual(eofEvents, ['nullBlock', 'eof'], 'canonical archive EOF notifications retain their order')
  for (const entry of entries) {
    entry.body = Buffer.concat(entry.chunks)
    delete entry.chunks
  }
  assert(metas.every(value => typeof value === 'string'), 'tar7 meta events remain strings')
  return { entries, metas }
}

let failure
try {
  for (const path of ['ordinary.txt', 'café.txt', `${'manual/'.repeat(16)}chapter.txt`]) {
    await check(`header round trip: ${path}`, () => {
      const header = new Header({ path, type: 'File', size: 37, mode: 0o640,
        mtime: new Date('2020-01-02T03:04:05Z') })
      header.encode()
      const decoded = new Header(header.block)
      assert.equal(decoded.path, path)
      assert.equal(decoded.size, 37)
      assert.equal(decoded.mode, 0o640)
      assert.equal(decoded.cksumValid, true)
      assert.equal(decoded.mtime.toISOString(), '2020-01-02T03:04:05.000Z')
      return { bytes: header.block.length, paxRequired: header.needPax }
    })
  }

  await check('ordinary PAX values round trip', () => {
    const input = { path: 'manual/naïve-notes.txt', size: 17, uname: 'rédacteur',
      comment: 'line one\nline two=value', mtime: new Date('2020-02-03T04:05:06Z') }
    const encoded = new Pax(input).encodeBody()
    const decoded = Pax.parse(encoded)
    for (const key of ['path', 'size', 'uname', 'comment']) assert.equal(decoded[key], input[key])
    assert.equal(decoded.mtime.toISOString(), input.mtime.toISOString())
    if (typeof Pax.parseBytes === 'function') {
      const bytes = Pax.parseBytes(Buffer.from(encoded))
      assert.equal(bytes.path, input.path)
      assert.equal(bytes.comment, input.comment)
    }
    return { fields: Object.keys(input).length, bytes: Buffer.byteLength(encoded) }
  })

  const metadataPath = `manual/${'résumé-'.repeat(15)}notes.txt`
  const metadataBody = Buffer.from('An ordinary document with UTF-8 metadata.\n')
  const metadataArchive = Buffer.concat([
    new Pax({ uname: 'archive-reader' }, true).encode(),
    new Pax({ path: metadataPath, size: metadataBody.length,
      comment: 'Document description. '.repeat(100), uname: 'local-reader' }).encode(),
    bodyEntry('document.txt', metadataBody),
    bodyEntry('next.txt', Buffer.from('next document\n')),
    ending,
  ])
  for (const chunkSize of [1, 7, 511, 513, 4096, metadataArchive.length]) {
    await check(`valid global/local PAX stream chunks: ${chunkSize}`, async () => {
      const { entries, metas } = await read(metadataArchive, chunkSize)
      assert.deepEqual(entries.map(entry => entry.path), [metadataPath, 'next.txt'])
      assert.equal(entries[0].uname, 'local-reader')
      assert.equal(entries[1].uname, 'archive-reader')
      assert(entries[0].body.equals(metadataBody))
      assert.equal(entries[1].body.toString(), 'next document\n')
      assert.equal(metas.length, 2)
      return { chunkSize, archiveBytes: metadataArchive.length, entries: entries.length,
        metadataEvents: metas.length, bodySha256: sha256(entries[0].body) }
    })
  }

  await check('ordinary GNU long name and long link', async () => {
    const path = `manual/${'chapter-'.repeat(18)}notes.txt`
    const body = Buffer.from('ordinary GNU long-name contents\n')
    const archive = Buffer.concat([
      bodyEntry('././@LongLink', Buffer.from(`${path}\0`), 'NextFileHasLongPath'),
      bodyEntry('notes.txt', body),
      bodyEntry('././@LongLink', Buffer.from(`${path}\0`), 'NextFileHasLongLinkpath'),
      bodyEntry('shortcut.txt', Buffer.alloc(0), 'SymbolicLink', 'notes.txt'),
      ending,
    ])
    const { entries, metas } = await read(archive, 37)
    assert.equal(entries[0].path, path)
    assert(entries[0].body.equals(body))
    assert.equal(entries[1].linkpath, path)
    assert.equal(entries[1].type, 'SymbolicLink')
    assert.equal(metas.length, 2)
    return { entries: entries.length, metadataEvents: metas.length, archiveBytes: archive.length }
  })

  await check('ordinary platform root helper', async () => {
    const helperPath = join(root, 'dist', esm ? 'esm' : 'commonjs', 'strip-absolute-path.js')
    const helper = esm ? await import(pathToFileURL(helperPath).href) : require(helperPath)
    const cases = [
      ['notes.txt', ['', 'notes.txt']],
      ['/manual/notes.txt', ['/', 'manual/notes.txt']],
      ['C:\\Documents\\notes.txt', ['C:\\', 'Documents\\notes.txt']],
      ['C:Documents/notes.txt', ['C:', 'Documents/notes.txt']],
    ]
    for (const [path, expected] of cases) assert.deepEqual(helper.stripAbsolutePath(path), expected)
    return { cases: cases.length }
  })

  for (const sync of [true, false]) {
    await check(`ordinary create/append/update/extract/repack: ${sync ? 'sync' : 'async'}`, async () => {
      const working = join(directory, sync ? 'sync' : 'async')
      const source = join(working, 'source')
      const output = join(working, 'output')
      mkdirSync(source, { recursive: true })
      mkdirSync(output)
      const longName = `données-${'a'.repeat(110)}.txt`
      const content = Buffer.alloc(192 * 1024)
      for (let index = 0; index < content.length; index++) content[index] = index % 251
      const original = Buffer.from('original ordinary text\n')
      const mtime = new Date('2020-01-01T00:00:00Z')
      writeFileSync(join(source, longName), content)
      writeFileSync(join(source, 'normal.txt'), original)
      for (const name of [longName, 'normal.txt']) utimesSync(join(source, name), mtime, mtime)
      const archive = join(working, 'ordinary.tar')
      const opt = { sync, cwd: source, file: archive, portable: true }
      await create(opt, [longName, 'normal.txt'])
      writeFileSync(join(source, 'added.txt'), 'first added version\n')
      utimesSync(join(source, 'added.txt'), mtime, mtime)
      const mtimes = new Map()
      await replace({ ...opt, mtimeCache: mtimes }, ['added.txt'])
      assert.equal(mtimes.get(longName).toISOString(), mtime.toISOString())
      const afterAppend = await read(readFileSync(archive), 4096)
      assert.deepEqual(afterAppend.entries.map(entry => entry.path), [longName, 'normal.txt', 'added.txt'])
      assert(afterAppend.entries[0].body.equals(content))

      writeFileSync(join(source, 'normal.txt'), 'older local content should not be added\n')
      utimesSync(join(source, 'normal.txt'), new Date('2019-01-01Z'), new Date('2019-01-01Z'))
      writeFileSync(join(source, 'added.txt'), 'newer added version\n')
      utimesSync(join(source, 'added.txt'), new Date('2021-01-01Z'), new Date('2021-01-01Z'))
      await update(opt, ['normal.txt', 'added.txt'])
      const listed = []
      await list({ file: archive, sync, onReadEntry: entry => listed.push(entry.path) })
      assert.deepEqual(listed, [longName, 'normal.txt', 'added.txt', 'added.txt'])
      await extract({ file: archive, cwd: output, sync })
      assert(readFileSync(join(output, longName)).equals(content))
      assert(readFileSync(join(output, 'normal.txt')).equals(original))
      assert.equal(readFileSync(join(output, 'added.txt'), 'utf8'), 'newer added version\n')

      const repacked = join(working, 'repacked.tar')
      await create({ ...opt, file: repacked }, [`@${archive}`])
      const repackedEntries = (await read(readFileSync(repacked), 513)).entries
      assert.deepEqual(repackedEntries.map(entry => entry.path), listed)
      assert(repackedEntries[0].body.equals(content))
      return { sync, entries: listed.length, largeFileBytes: content.length,
        metadataMtimeResolved: true, updateSkippedOlderFile: true,
        repackedEntries: repackedEntries.length, contentSha256: sha256(content) }
    })
  }
} catch (error) {
  failure = { name: current, message: error.message, stack: error.stack }
  process.exitCode = 1
} finally {
  rmSync(directory, { recursive: true, force: true })
}
console.log(JSON.stringify({
  schemaVersion: 1, scope: 'ordinary well-formed metadata and public API compatibility',
  node: process.version, platform: process.platform, architecture: process.arch,
  module: root, package: packageInfo.name, version: packageInfo.version,
  exportMode: esm ? 'esm' : 'commonjs', entrypointSha256: sha256(readFileSync(join(root, exportPath))),
  checkerSha256: sha256(readFileSync(new URL(import.meta.url))),
  passed: !failure, passedCount: results.length, results, ...(failure ? { failure } : {}),
}, null, 2))

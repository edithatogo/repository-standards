import assert from 'node:assert/strict'
import { randomBytes } from 'node:crypto'
import { mkdtempSync, readFileSync, rmSync, writeFileSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { join, resolve } from 'node:path'
import { createRequire } from 'node:module'
import { pathToFileURL } from 'node:url'
import { gzipSync, brotliCompressSync, zstdCompressSync } from 'node:zlib'

// Ordinary incompressible local data, with a fixed 256 KiB file, checks the
// public stream contract for supported codecs and end-of-input call patterns.
const root = resolve(process.argv[2])
const require = createRequire(join(root, 'package.json'))
const esm = process.argv.includes('--esm')
const packageInfo = JSON.parse(readFileSync(join(root, 'package.json'), 'utf8'))
const api = esm
  ? await import(pathToFileURL(join(root, packageInfo.exports['.'].import.default)).href)
  : require(root)
const { create, Parser } = api
const directory = mkdtempSync(join(tmpdir(), 'rs-stream-matrix-'))
const results = []
try {
  const body = randomBytes(256 * 1024)
  writeFileSync(join(directory, 'content.bin'), body)
  const archive = join(directory, 'normal.tar')
  create({ sync: true, cwd: directory, file: archive }, ['content.bin'])
  const raw = readFileSync(archive)
  for (const [codec, encode] of Object.entries({ gzip: gzipSync, brotli: brotliCompressSync, zstd: zstdCompressSync })) {
    const input = encode(raw)
    assert(input.length > body.length * 0.95)
    for (const reader of ['flowing', 'readable-read']) {
    for (const mode of ['write-end', 'prefix-end-data', 'end-data']) {
      const parser = new Parser({ brotli: codec === 'brotli', zstd: codec === 'zstd' })
      let entry
      parser.on('entry', value => { entry = value })
      let timer
      const finished = new Promise((res, rej) => {
        timer = setTimeout(() => rej(Error('stream completion timed out')), 5000)
        parser.once('end', res)
        parser.once('error', rej)
      })
      let beforeEnd
      if (mode === 'write-end') {
        assert.equal(parser.write(input), false)
        assert(entry)
        beforeEnd = entry.bufferLength
        parser.end()
        assert.equal(entry.bufferLength, beforeEnd, 'ending input preserves downstream pause')
      } else if (mode === 'prefix-end-data') {
        parser.write(input.subarray(0, 64))
        parser.end(input.subarray(64))
      } else {
        parser.end(input)
      }
      assert(entry)
      const afterEnd = entry.bufferLength
      assert(afterEnd < body.length, 'paused reader defers the remaining input')
      const chunks = []
      if (reader === 'flowing') {
        entry.on('data', chunk => chunks.push(chunk))
        entry.resume()
      } else {
        const consume = () => {
          let chunk
          while ((chunk = entry.read()) !== null) chunks.push(chunk)
        }
        entry.on('readable', consume)
        consume()
      }
      try { await finished } finally { clearTimeout(timer) }
      assert.equal(Buffer.concat(chunks).equals(body), true, 'all original bytes retain their order')
      results.push({ codec, reader, mode, bytes: body.length, compressedBytes: input.length,
        beforeEnd, afterEnd, completed: true, outputMatches: true })
    }
    }
  }
  console.log(JSON.stringify({ node: process.version, module: root, exportMode: esm ? 'esm' : 'commonjs', passed: true, results }, null, 2))
} finally {
  rmSync(directory, { recursive: true, force: true })
}

'use strict';

const fs = require('node:fs');
const path = require('node:path');

// mv 2.1.1 invokes rimraf only as (path, { disableGlob: true }, callback).
// Reject any expanded contract so an upstream change cannot silently acquire
// globbing or a broader fallback. Node's removal does not follow a final symlink.
module.exports = function removeLiteral(target, options, callback) {
  if (typeof callback !== 'function') {
    throw new TypeError('literal-rimraf requires the reviewed callback API');
  }
  if (typeof target !== 'string' || target.length === 0 ||
      !options || options.disableGlob !== true ||
      Object.keys(options).some((key) => key !== 'disableGlob')) {
    queueMicrotask(() => callback(new TypeError('literal-rimraf requires a literal path and disableGlob: true')));
    return;
  }
  const resolved = path.resolve(target);
  if (path.dirname(resolved) === resolved) {
    queueMicrotask(() => callback(new Error('literal-rimraf refuses a filesystem root')));
    return;
  }
  fs.rm(target, { recursive: true, force: true, maxRetries: 3 }, callback);
};

// Derived from @yarnpkg/core 4.9.3. Copyright (c) 2016-present, Yarn Contributors.
// BSD-2-Clause; see LICENSE and UPSTREAM.json for source identity and scope.
// Only the three pure parsing APIs used by the reviewed Renovate caller are
// exported. This package does not implement the Yarn package manager.
import { createHash } from 'node:crypto';
import querystring from 'node:querystring';

function makeHash(...args) {
  const hash = createHash('sha512');
  let acc = '';
  for (const arg of args) {
    if (typeof arg === 'string') {
      acc += arg;
    } else if (arg) {
      if (acc) {
        hash.update(acc);
        acc = '';
      }
      hash.update(arg);
    }
  }
  if (acc) hash.update(acc);
  return hash.digest('hex');
}

function makeIdent(scope, name) {
  if (scope?.startsWith('@')) {
    throw new Error("Invalid scope: don't prefix it with '@'");
  }
  return { identHash: makeHash(scope, name), scope, name };
}

function makeDescriptor(ident, range) {
  return {
    identHash: ident.identHash,
    scope: ident.scope,
    name: ident.name,
    descriptorHash: makeHash(ident.identHash, range),
    range,
  };
}

const DESCRIPTOR_REGEX_STRICT = /^(?:@([^/]+?)\/)?([^@/]+?)(?:@(.+))$/;
const DESCRIPTOR_REGEX_LOOSE = /^(?:@([^/]+?)\/)?([^@/]+?)(?:@(.+))?$/;
const DESCRIPTOR_RANGE_UNSPECIFIED = 'unknown';

function tryParseDescriptor(string, strict = false) {
  const match = strict
    ? string.match(DESCRIPTOR_REGEX_STRICT)
    : string.match(DESCRIPTOR_REGEX_LOOSE);
  if (!match) return null;
  const [, scope, name, range] = match;
  if (range === DESCRIPTOR_RANGE_UNSPECIFIED) {
    throw new Error(`Invalid range (${string})`);
  }
  const realScope = typeof scope !== 'undefined' ? scope : null;
  const realRange = typeof range !== 'undefined'
    ? range
    : DESCRIPTOR_RANGE_UNSPECIFIED;
  return makeDescriptor(makeIdent(realScope, name), realRange);
}

function parseDescriptor(string, strict = false) {
  const descriptor = tryParseDescriptor(string, strict);
  if (!descriptor) throw new Error(`Invalid descriptor (${string})`);
  return descriptor;
}

const RANGE_REGEX = /^([^#:]*:)?((?:(?!::)[^#])*)(?:#((?:(?!::).)*))?(?:::(.*))?$/;

function parseRange(range, opts) {
  const match = range.match(RANGE_REGEX);
  if (match === null) throw new Error(`Invalid range (${range})`);
  const protocol = typeof match[1] !== 'undefined' ? match[1] : null;
  if (typeof opts?.requireProtocol === 'string' && protocol !== opts.requireProtocol) {
    throw new Error(`Invalid protocol (${protocol})`);
  } else if (opts?.requireProtocol && protocol === null) {
    throw new Error(`Missing protocol (${protocol})`);
  }
  const source = typeof match[3] !== 'undefined'
    ? decodeURIComponent(match[2])
    : null;
  if (opts?.requireSource && source === null) {
    throw new Error(`Missing source (${range})`);
  }
  const rawSelector = typeof match[3] !== 'undefined'
    ? decodeURIComponent(match[3])
    : decodeURIComponent(match[2]);
  const selector = opts?.parseSelector
    ? querystring.parse(rawSelector)
    : rawSelector;
  const params = typeof match[4] !== 'undefined'
    ? querystring.parse(match[4])
    : null;
  return { protocol, source, selector, params };
}

function parseBoolean(value) {
  switch (value) {
    case 'true':
    case '1':
    case 1:
    case true:
      return true;
    case 'false':
    case '0':
    case 0:
    case false:
      return false;
    default:
      throw new Error(`Couldn't parse "${value}" as a boolean`);
  }
}

function parseOptionalBoolean(value) {
  if (typeof value === 'undefined') return value;
  return parseBoolean(value);
}

function tryParseOptionalBoolean(value) {
  try {
    return parseOptionalBoolean(value);
  } catch {
    return null;
  }
}

export const structUtils = Object.freeze({ parseDescriptor, parseRange });
export const miscUtils = Object.freeze({ tryParseOptionalBoolean });

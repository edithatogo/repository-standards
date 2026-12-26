'use strict'

// CI consumes an existing manifest. Never execute a user-supplied npm init
// template or produce a manifest that the caller could mistake for a success.
module.exports = async function unsupportedInit () {
  const error = new Error('Package initialization is disabled in the repository-standards CI distribution.')
  error.code = 'EINITDISABLED'
  throw error
}

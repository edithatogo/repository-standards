# Literal deletion for the validator's log mover

This private, dependency-free adapter replaces only `mv@2.1.1`'s `rimraf`
dependency inside the locked Renovate validation installation. Both reviewed
call sites pass `{ disableGlob: true }` and a callback. The adapter delegates
that existing behavior to Node's `fs.rm`, so no vulnerable glob implementation
is installed for an operation that must treat its path literally.

It rejects every other options shape, missing callbacks and filesystem roots.
It is not a general replacement for rimraf and exposes no CLI or sync API.
The installed caller's version and source hash are qualified by
`tests/test_renovate_dependency_security.mjs`; a caller change requires review.

Reviewed source: [mv 2.1.1 distribution metadata](https://registry.npmjs.org/mv/2.1.1).
Installed `index.js` SHA-256:
`d318ae0488967769a318ebcfcd3934f793ae391ea51397e9dbfef8e454f7fb5a`.

Native tests exercise cross-device directory moves through the real `mv`
package, literal metacharacters, missing paths, callback errors and symlinks
whose targets must survive. Remove this adapter when a supported upstream
dependency path supplies equivalent behavior without the vulnerable glob tree.

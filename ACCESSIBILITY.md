# Accessibility

## Scope and goals

This page covers repository-standards documentation, command-line policy tools
and their reports. Our goal is for contributors to read the guidance, run the
checks and understand their findings using keyboard navigation and assistive
technology. For rendered web documentation, the design target is
[WCAG 2.2 Level AA](https://www.w3.org/TR/WCAG22/).

Consumer applications have their own interfaces and assessment needs. Each
repository's local accessibility page takes precedence over account defaults;
adopting these workflows does not establish product accessibility.

## Supported surfaces

The maintained interfaces are Markdown documentation, command-line tools and
structured JSON or text reports. Use the qualified runtimes and operating
environments in the [README](README.md#installation-and-development). Reports
should remain understandable as text without depending on colour, an image or a
diagram alone. Provide a text explanation for a diagram and meaningful link
text for navigation.

This page does not declare a tested browser, terminal or screen-reader support
matrix. Record the actual environment when reporting or evaluating a barrier.

## Known limitations and assessment status

No complete WCAG conformance assessment or assistive-technology compatibility
matrix has been established for these surfaces. The community gate checks
accessibility guidance and reporting information; it does not render interfaces
or verify keyboard operation, focus order, contrast, reflow or screen-reader
behaviour. Markdown lint and unit tests also do not establish those properties.

Known barriers and proposed fixes belong in the repository's issue tracker.
Absence of an issue or a passing automated check is not evidence that a surface
has no barriers. Generated documents and downstream applications need their own
format-appropriate evaluation.

## Reporting a barrier

Open a non-sensitive [issue](https://github.com/edithatogo/repository-standards/issues)
using a bug or documentation form. Identify the page, command or report, version
or commit, task attempted, expected result and observed difficulty. Include the
browser, terminal or assistive technology if useful, and any workable
alternative. A disability diagnosis is not required.

Do not include credentials or personal records. If the report needs private
information, request a private contact route without publishing those details.
Security vulnerabilities follow [SECURITY.md](SECURITY.md). If GitHub itself
prevents you from submitting the report, use a verified contact in the affected
project's support guidance or ask a trusted person to submit the report for you.

## Contribution and verification

Use clear headings, descriptive links and useful text alternatives. Keep
command output and error explanations readable without colour. When changing
a user-facing surface, record the affected version and the checks actually
performed: automated checks where available, keyboard-only use and relevant
assistive-technology checks. Retain failures, known limits and untested surfaces
in the change's evidence.

The [community/bootstrap standard](docs/community-bootstrap-standard.md#accessibility-guidance-and-product-evaluation)
separates the documentation gate from product evaluation. Automated tools help
find barriers; human evaluation remains necessary for checks they cannot
perform. Do not claim WCAG conformance from a passing file gate.

## Ownership and maintenance

The repository maintainer owns this page and triages barrier reports. Review it
when interfaces, reporting routes or assessment evidence change. Contributions
use the existing pull-request and automated-check process. There is no
guaranteed response or remediation time; scope and test evidence are recorded
with each accepted change.

# Workbench keyboard focus review, 15 December 2026

Reviewed Workbench `a7faddfefd7eef6b01f279229c599b0b672f01b9` against `4b70cf8671d2cbc76fd4b073c3b0c6d78218b15d`.
The checked source digest is `a3f5b36821094c6d1fb79cd5831a46f584281216e8634030a61725c672e0cd71`.
Only the reusable workflow revision is normalised by the existing scanner.

A busy console action retains keyboard focus and rejects repeat submission.
The synthetic keyboard test holds one loopback request and exercises Enter twice.
Its fixed summary moved from lines 205–208 to 219–222. The summary still emits
only fixed workflow names, control outcomes and platform and browser details.
It includes no fixture contents, headers or session URL.

OpenGrep 2.0.0 scanned 131 targets. Each of the 20 results matched exactly
one prior rule, path, column range and byte-identical code span. All prior
reasons remain applicable. No rule, target, permission or suppression changed.
The previous receipt blocked all 20 results. The updated review recognised all
20 with zero blocking results. Changed source, targets or rules each blocked
all 20. Incomplete results and scanner errors were rejected. A duplicate or
new result each produced a blocker.

## Browser test routing correction, 16 December 2026

The [hosted regression](https://github.com/edithatogo/aegisworkbench/actions/runs/49559172805)
reported duplicate handling in the two overlapping Playwright routes.
Workbench 203cae08d39bb76124d4fc87f1efbbd32501bc11 now holds the API request in
the existing context handler after its origin check. The keyboard assertions,
blocked external navigation and fixed summary remain intact.

The checked source digest is 068a02fd9e4ef59b00c8d946896289bd77d75d7f06393f1bb2aa40852bb7a31e.
Against the prior reviewed caller 6f549f8732c381f8d99ceae0b01437ff7018dcef, all 20 findings
matched uniquely at identical rules, paths, coordinates and byte spans.
OpenGrep 2.0.0 covered the same 131 targets with no scan errors.
The prior digest blocked all 20, the new receipt recognised all 20,
and all seven negative controls still blocked or rejected altered inputs.
Only the digest changed in the receipt.

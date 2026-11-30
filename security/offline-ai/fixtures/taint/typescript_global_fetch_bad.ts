function recordFixture(req: { body: string }) {
  return globalThis.fetch("/fixture", {method: "POST", body: req.body});
}

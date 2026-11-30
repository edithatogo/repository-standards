async function readFixture() {
  return await (await fetch("/fixture")).json();
}

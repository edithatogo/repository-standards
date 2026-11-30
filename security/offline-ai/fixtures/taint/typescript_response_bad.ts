async function logFixtureResponse() {
  const response = await fetch("/fixture");
  const payload = await response.json();
  console.log(payload);
}

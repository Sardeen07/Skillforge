// fetch_all.js: loads every report for the dashboard.
// fetchOne(url) returns a Promise of the report.
async function fetchAll(urls, fetchOne) {
  const results = [];
  for (const url of urls) {
    results.push(await fetchOne(url));
  }
  return results;
}

module.exports = { fetchAll };

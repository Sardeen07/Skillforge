// fetch_all.js: loads every report for the dashboard.
// fetchOne(url) returns a Promise of the report.
const LIMIT = 4; // the reports API allows at most 4 requests in flight per client

async function fetchAll(urls, fetchOne, limit = LIMIT) {
  const results = new Array(urls.length);
  let next = 0;
  async function worker() {
    while (next < urls.length) {
      const i = next++;
      results[i] = await fetchOne(urls[i]);
    }
  }
  const workers = [];
  for (let w = 0; w < Math.min(limit, urls.length); w++) workers.push(worker());
  await Promise.all(workers);
  return results;
}

module.exports = { fetchAll };

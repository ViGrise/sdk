// Lists the status pages of the project, or sets the status of a component:
//   node examples/status-pages.mjs <endpoint> [page id] [component id]
// prints the pages; with a page and a component, it marks the component as
// degraded and then returns it to automatic. Build the package first;
// credentials come from VIGRISE_ACCESS_KEY_ID and VIGRISE_SECRET_ACCESS_KEY.
import { StatusPagesClient, StatusPagesServiceError } from "@vigrise/sdk/status-pages";

const [endpoint, page, component] = process.argv.slice(2);
if (!endpoint) throw new Error("usage: status-pages.mjs <endpoint> [page id] [component id]");
const statusPages = new StatusPagesClient({ endpoint });

try {
  if (page && component) {
    for (const status of ["degraded", null]) {
      const updated = await statusPages.setComponentStatus(page, component, status);
      console.log(`${updated.name} is ${updated.status}`);
    }
  } else {
    let cursor;
    do {
      const pages = await statusPages.listPages({ cursor });
      for (const { id, status, url } of pages.data) console.log(id, status, url);
      cursor = pages.nextCursor;
    } while (cursor);
  }
} catch (error) {
  if (!(error instanceof StatusPagesServiceError)) throw error;
  console.log(error.status, error.code);
}

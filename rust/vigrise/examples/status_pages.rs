//! Lists the status pages of the project, or sets the status of a component.
//!
//! `cargo run --example status_pages --features status-pages -- <endpoint> [page id] [component id]`
//! prints the pages; with a page and a component, it marks the component as
//! degraded and then returns it to automatic. Credentials come from the
//! environment or `~/.vigrise/credentials`.

use std::sync::Arc;

use vigrise::auth::Credentials;
use vigrise::status_pages::{ComponentStatus, ListOptions, StatusPagesClient};

#[tokio::main]
async fn main() -> Result<(), Box<dyn std::error::Error>> {
  let mut args = std::env::args().skip(1);
  let endpoint = args
    .next()
    .ok_or("usage: status_pages <endpoint> [page id] [component id]")?;
  let status_pages =
    StatusPagesClient::new(Arc::new(Credentials::resolve()?)).with_endpoint(endpoint);
  match (args.next(), args.next()) {
    (Some(page), Some(component)) => {
      for status in [Some(ComponentStatus::Degraded), None] {
        let component = status_pages
          .set_component_status(&page, &component, status)
          .await?;
        println!("{} is {}", component.name, component.status);
      }
    }
    _ => {
      let mut options = ListOptions::default();
      loop {
        let pages = status_pages.list_pages(&options).await?;
        for page in &pages.data {
          println!("{} {} {}", page.id, page.status, page.url);
        }
        if pages.next_cursor.is_none() {
          break;
        }
        options.cursor = pages.next_cursor;
      }
    }
  }
  Ok(())
}

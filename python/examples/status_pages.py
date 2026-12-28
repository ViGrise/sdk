"""Lists the status pages of the project, or sets the status of a component.

`python examples/status_pages.py <endpoint> [page id] [component id]` prints the pages; with a page
and a component, it marks the component as degraded and then returns it to automatic. Credentials
come from the environment or `~/.vigrise/credentials`.
"""

import sys

from vigrise.status_pages import ComponentStatus, StatusPagesClient, StatusPagesServiceError


def main() -> None:
  if len(sys.argv) < 2:
    sys.exit("usage: status_pages.py <endpoint> [page id] [component id]")
  with StatusPagesClient(endpoint=sys.argv[1]) as status_pages:
    try:
      if len(sys.argv) > 3:
        page, component = sys.argv[2], sys.argv[3]
        for status in (ComponentStatus.DEGRADED, None):
          updated = status_pages.set_component_status(page, component, status)
          print(f"{updated.name} is {updated.status}")
      else:
        cursor = None
        while True:
          pages = status_pages.list_pages(cursor=cursor)
          for page in pages.data:
            print(page.id, page.status, page.url)
          cursor = pages.next_cursor
          if cursor is None:
            break
    except StatusPagesServiceError as error:
      print(error.status, error.code)


if __name__ == "__main__":
  main()

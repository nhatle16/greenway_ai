import argparse
import json
import sys

from langgraph_sdk import get_sync_client


def format_dict(d, indent=4):
    if not d:
        return "{}"
    return json.dumps(d, indent=indent)


def check_active_threads(
    url: str,
    limit: int = 100,
    show_values: bool = False,
    delete_id: str = None,
    delete_all: bool = False,
):
    print(f"Connecting to LangGraph server at {url}...")
    try:
        client = get_sync_client(url=url)
        threads = client.threads.search(limit=limit)
    except Exception as e:
        print(f"Error connecting to the server: {e}")
        print("Please ensure your 'langgraph dev' server is running.")
        sys.exit(1)

    if delete_id:
        try:
            client.threads.delete(delete_id)
            print(f"Successfully deleted thread: {delete_id}")
        except Exception as e:
            print(f"Failed to delete thread {delete_id}: {e}")
        return

    if delete_all:
        if not threads:
            print("No threads found to delete.")
            return
        print(f"Found {len(threads)} thread(s) to delete.")
        for thread in threads:
            tid = thread["thread_id"]
            try:
                client.threads.delete(tid)
                print(f"Deleted thread: {tid}")
            except Exception as e:
                print(f"Failed to delete thread {tid}: {e}")
        print("Done deleting threads.")
        return

    print(f"\nFound {len(threads)} thread(s).")
    if not threads:
        return

    print("-" * 50)
    for i, thread in enumerate(threads, 1):
        print(f"Thread #{i}")
        print(f"ID:       {thread['thread_id']}")

        metadata = thread.get("metadata", {})
        if metadata:
            print(f"Metadata: {format_dict(metadata)}")

        if show_values:
            values = thread.get("values", {})
            print(f"Values:   {format_dict(values)}")
        print("-" * 50)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Manage active threads in LangGraph server."
    )
    parser.add_argument(
        "--url",
        default="http://localhost:2024",
        help="URL of the LangGraph API server (default: http://localhost:2024)",
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=10,
        help="Maximum number of threads to fetch (default: 10)",
    )
    parser.add_argument(
        "--show-values",
        action="store_true",
        help="Display the state values for each thread",
    )
    parser.add_argument(
        "--delete", dest="delete_id", help="Delete a specific thread by ID"
    )
    parser.add_argument(
        "--delete-all", action="store_true", help="Delete all retrieved threads"
    )

    args = parser.parse_args()
    check_active_threads(
        url=args.url,
        limit=args.limit,
        show_values=args.show_values,
        delete_id=args.delete_id,
        delete_all=args.delete_all,
    )

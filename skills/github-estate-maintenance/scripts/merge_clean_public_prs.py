#!/usr/bin/env python3
"""List the public CLEAN queue. Only the central workflow may decide eligibility."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import subprocess
import sys

QUEUE = """
query($owner: String!, $pageSize: Int!, $cursor: String) {
  user(login: $owner) {
    repositories(first: $pageSize, after: $cursor, privacy: PUBLIC, isFork: false, ownerAffiliations: OWNER) {
      pageInfo { hasNextPage endCursor }
      nodes {
        name isArchived isDisabled
        pullRequests(states: OPEN, first: 15) {
          totalCount pageInfo { hasNextPage endCursor }
          nodes { number isDraft mergeStateStatus }
        }
      }
    }
  }
}
"""
MORE = """
query($owner: String!, $name: String!, $cursor: String!) {
  repository(owner: $owner, name: $name, followRenames:false) {
    name isPrivate isFork isArchived isDisabled
    pullRequests(states: OPEN, first: 15, after: $cursor) {
      totalCount pageInfo { hasNextPage endCursor }
      nodes { number isDraft mergeStateStatus }
    }
  }
}
"""


def gql(query, variables):
    result = subprocess.run(
        ["gh", "api", "graphql", "--input", "-"],
        input=json.dumps({"query": query, "variables": variables}),
        capture_output=True,
        text=True,
        check=True,
    )
    return json.loads(result.stdout)


def pages(query, variables, keys, cursor=None):
    seen = {cursor}
    for _ in range(150):
        response = gql(query, variables | {"cursor": cursor})
        if response.get("errors"):
            raise ValueError("partial GraphQL response")
        page = response["data"]
        for key in keys:
            page = page[key]
        if query == MORE:
            if page["name"] != variables["name"] or any(
                page[k] is not False for k in ("isPrivate", "isFork", "isArchived", "isDisabled")
            ):
                raise ValueError("scope changed")
            page = page["pullRequests"]
        yield page
        info = page["pageInfo"]
        if info["hasNextPage"] is False:
            return
        cursor = info["endCursor"]
        if info["hasNextPage"] is not True or not cursor or cursor in seen:
            raise ValueError("invalid cursor")
        seen.add(cursor)
    raise ValueError("page budget exceeded")


def fetch_public_repos(owner, page_size):
    repos = []
    names = set()
    for page in pages(QUEUE, {"owner": owner, "pageSize": page_size}, ("user", "repositories")):
        for repo in page["nodes"]:
            name = repo["name"]
            if name in names:
                raise ValueError("duplicate repository")
            names.add(name)
            if repo["isArchived"] is not False or repo["isDisabled"] is not False:
                continue
            conn = repo["pullRequests"]
            info = conn["pageInfo"]
            if info["hasNextPage"] is not False:
                if not info["endCursor"]:
                    raise ValueError("missing PR cursor")
                for extra in pages(
                    MORE, {"owner": owner, "name": name}, ("repository",), info["endCursor"]
                ):
                    if extra["totalCount"] != conn["totalCount"]:
                        raise ValueError("PR count changed")
                    conn["nodes"].extend(extra["nodes"])
                    conn["pageInfo"] = extra["pageInfo"]
            if (
                len(conn["nodes"]) != conn["totalCount"]
                or len({pr["number"] for pr in conn["nodes"]}) != conn["totalCount"]
            ):
                raise ValueError("incomplete PR list")
            repos.append(repo)
    return repos


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--owner", default="edithatogo")
    parser.add_argument("--page-size", type=int, choices=range(1, 16), default=15)
    parser.add_argument("--out", type=Path)
    args = parser.parse_args(argv)
    try:
        repos = fetch_public_repos(args.owner, args.page_size)
        clean = [
            {"repo": repo["name"], "number": pr["number"]}
            for repo in repos
            for pr in repo["pullRequests"]["nodes"]
            if pr["isDraft"] is False and pr["mergeStateStatus"] == "CLEAN"
        ]
    except (subprocess.CalledProcessError, LookupError, ValueError, TypeError):
        print("Incomplete public PR inventory", file=sys.stderr)
        return 1
    receipt = json.dumps(
        {"mode": "read-only", "active_public_originals": len(repos), "clean": clean}, sort_keys=True
    )
    if args.out:
        args.out.write_text(receipt + "\n", encoding="utf-8")
    print(receipt)
    return 0


if __name__ == "__main__":
    sys.exit(main())

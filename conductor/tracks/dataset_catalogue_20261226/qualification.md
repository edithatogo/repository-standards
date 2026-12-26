# Local qualification, 26 December 2026

CPython 3.15.1, DuckDB 2.0.1 and the digest-pinned Unity Catalog 0.8.0
container were used. The public Hub registry at
`2747e50cdb910bd8d4b22e0eaba1426cfd51e0e5` matched 77 of 108 current
public listings. All 31 unmatched IDs remained visible as gaps. The proposed
registry additions passed schema, access and canonical checks offline.
Registry publication is separate and outstanding.

Of 113 public GitHub repositories, 90 active original trees were scanned,
19 forks and four archives were excluded. Twenty-seven trees yielded 752
table candidates, 38 manifests and 19 descriptors. These are file counts.

The cold-cache refresh fetched all 96 pinned files for 27 configurations.
All 31 registered tables, including four discovery and lineage projections,
passed direct and catalogue-resolved comparisons. The service denied anonymous
access. A second pass created zero objects. On the cold-cache run the replay
read all 31 tables in 210 ms directly and 1,093 ms through UC with local digest
checks in both paths. The inventory query found 172 source records covering
93 distinct authorities. These measurements describe one local run.

Keep the portable files for direct consumption. Use UC for cross-project
discovery and controlled registration. A persistent shared deployment, user
grants and rollout to private collections require their own receiving evidence.

# BAIOS developer instructions

BAIOS is a Python business operating system with a shared core and independent domain packs. Respond to the project owner in clear, practical Persian.

## Start here

1. Read [roadmap status](docs/ROADMAP_STATUS.md), [implementation log](docs/IMPLEMENTATION_LOG.md), [architecture decisions](docs/ARCHITECTURE_DECISIONS.md), and [blockers](docs/BLOCKERS.md).
2. Fetch GitHub's current `main`, open PRs, and CI results. Inspect the affected code, tests, and configuration at the actual revision.
3. Choose the first unblocked task that advances a named MVP component. Set a verifiable acceptance criterion and use a dedicated branch.

## Build and verify

- Preserve public behavior and compatibility with existing records. Keep persistence, delivery, and retries consistent under rollback and concurrency.
- Run `pytest -q` against an isolated PostgreSQL test database. Also run `pytest -q -m 'not postgres'`. When the local runner cannot open an isolated database connection, use the PostgreSQL job on the exact PR head and record the limitation. Keep production URLs and customer data out of test environments. Record exact results and skipped tests.
- Commit and push staged work. Open a PR with its MVP component, acceptance evidence, and compatibility implications. Verify the memory and PostgreSQL jobs on the exact head, review changes and feedback, and follow the repository's merge rules. Leave the PR open when required approvals or checks are pending.
- Update the roadmap and implementation log with evidence, blockers, and the next actionable task. Continue independent work when a step is blocked.

ADR-084 and ADR-085 scope work to the eight MVP components until they reach L4. The first commercial pilot and use of real data require product decisions. Obtain owner approval before incurring costs, purchasing services, changing sensitive permissions, deleting real data, transferring customer data, deploying to production, or making a foundational change that conflicts with an accepted ADR.

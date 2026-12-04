# M85 tenant reconciliation

#146/#147/#148 are historical divergent candidates. Blob comparisons against main 10c3fd4 show 8/12/16 identical changed files respectively, no independent unchanged-base changes, and 1/2/2 differing paths. Preserve current HTTP API, tenant PostgreSQL and Club code, including IN05 changes. Verify existing dependent tests and add an integrated boundary regression. No original branch mutation or acceptance-pin bypass. This is a replacement verification candidate, not a merge or closure of the historical PRs. No production or RLS certification.

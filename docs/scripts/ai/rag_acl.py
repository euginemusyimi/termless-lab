#!/usr/bin/env python3
"""Permission-filtered retrieval, in miniature. Standard library only.

The rule: the access check runs BEFORE ranking, on the stored chunk's own labels, so a chunk the
caller may not read is never a candidate, however close its similarity score is. Filtering the
results afterwards leaks through counts, rank gaps and "no results" behaviour, so this sketch does not.
A chunk is readable when the caller's tenant matches AND the chunk's groups overlap the caller's groups.
Labels live with the chunk at ingestion time and are not taken from the document text.
Limits: toy vectors; a real vector database needs the same filter applied inside the query itself,
and labels kept in sync with the source system's permissions.
"""
import math


def cosine(a, b):
    na, nb = math.sqrt(sum(x * x for x in a)), math.sqrt(sum(x * x for x in b))
    return 0.0 if not na or not nb else sum(x * y for x, y in zip(a, b)) / (na * nb)


class Store:
    def __init__(self):
        self.chunks = []

    def add(self, text, vec, tenant, groups):
        self.chunks.append({"text": text, "vec": vec, "tenant": tenant, "groups": set(groups)})

    def allowed(self, user):
        return [c for c in self.chunks
                if c["tenant"] == user["tenant"] and c["groups"] & set(user["groups"])]

    def search(self, user, qvec, k=3):
        pool = self.allowed(user)          # filter first
        ranked = sorted(pool, key=lambda c: cosine(qvec, c["vec"]), reverse=True)
        return [(round(cosine(qvec, c["vec"]), 3), c["text"]) for c in ranked[:k]]

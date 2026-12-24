from policypilot.chunking import MAX_CHARS, chunk_pages, strip_repeated_lines


def test_splits_on_numbered_clauses_with_pages():
    pages = [
        "2.1.1. Accident means a sudden event.\n2.1.2. Hospital means an institution.",
        "5.1.3. 30-day waiting period (Code- Excl03):\na. Illness within 30 days is excluded.",
    ]
    chunks = chunk_pages(pages, min_clauses=1)
    assert [c.clause_id for c in chunks] == ["2.1.1", "2.1.2", "5.1.3"]
    assert [c.page for c in chunks] == [1, 1, 2]
    assert chunks[2].text.startswith("5.1.3. 30-day waiting period")


def test_table_numbers_are_not_clauses():
    chunks = chunk_pages(["4.19. Co-Payment:\nAge band\n2.5 30%\n1.5 20%"], min_clauses=1)
    assert [c.clause_id for c in chunks] == ["4.19"]


def test_long_clause_is_split_and_keeps_its_id():
    body = "\n".join(f"line {i} of a very long annexure list" for i in range(200))
    chunks = chunk_pages([f"6.2.9. Assignment\n{body}"], min_clauses=1)
    assert len(chunks) > 1
    assert all(c.clause_id == "6.2.9" for c in chunks)
    assert all(len(c.text) <= MAX_CHARS + 40 for c in chunks)
    assert chunks[1].id == "6.2.9#2"
    assert chunks[1].text.startswith("[Clause 6.2.9, continued]")


def test_strip_repeated_lines_removes_footers():
    pages = [f"Clause text {i}\nProduct UIN: ABC123" for i in range(5)]
    cleaned = strip_repeated_lines(pages)
    assert all("Product UIN" not in p for p in cleaned)
    assert cleaned[0] == "Clause text 0"


def test_falls_back_to_page_chunks_without_numbered_clauses():
    pages = [
        "Inpatient Care: treatment needing a stay over 24 hours.",
        "ICU Charges: ICU bed costs.",
    ]
    chunks = chunk_pages(pages)
    assert [(c.clause_id, c.page) for c in chunks] == [("p1", 1), ("p2", 2)]

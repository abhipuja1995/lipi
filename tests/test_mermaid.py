from indic_voice import mermaid

VALID = """flowchart TD
    G[Greeting and intro] --> D1{Good time to talk?}
    D1 -->|yes| C[Confirm appointment]
    D1 -->|busy| E2[END - callback]
    D1 -->|wrong number| E3[END - declined]
    C --> E1[END - booked]
"""


def test_valid_parses_clean():
    report = mermaid.validate(VALID)
    assert report.ok
    assert not report.errors
    assert {"G", "D1", "C", "E1", "E2", "E3"} <= report.node_ids
    assert ("G", "D1") in report.edges


def test_missing_header_is_error():
    report = mermaid.validate("G[x] --> E1[END]")
    assert not report.ok
    assert any("header" in e.lower() for e in report.errors)


def test_dead_end_warns():
    diagram = """flowchart TD
    G[Greeting] --> C[Confirm]
    C --> X[No ending here]
"""
    report = mermaid.validate(diagram)
    assert any("dead end" in w.lower() for w in report.warnings)


def test_no_end_node_warns():
    diagram = """flowchart TD
    G[Greeting] --> C[Confirm thanks]
"""
    report = mermaid.validate(diagram)
    assert any("END" in w for w in report.warnings)


def test_script_id_mismatch_warns():
    report = mermaid.validate(VALID, script_node_ids={"G", "C", "ZZ"})
    assert any("ZZ" in w for w in report.warnings)


def test_chained_edges_split():
    diagram = "flowchart TD\n    A[a] --> B[b] --> E1[END]\n"
    report = mermaid.validate(diagram)
    assert ("A", "B") in report.edges
    assert ("B", "E1") in report.edges


def test_mid_label_edge():
    diagram = "flowchart TD\n    A[a] -- yes --> E1[END done]\n"
    report = mermaid.validate(diagram)
    assert ("A", "E1") in report.edges
    assert report.ok

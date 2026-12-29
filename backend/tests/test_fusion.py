from app.retrieval.fusion import rrf


def test_agreement_beats_a_single_top_rank():
    result = rrf([[1, 2, 3], [4, 2, 5]])
    assert result[0][0] == 2
    assert result[0][1] == 2 / 62
    assert {i for i, _ in result} == {1, 2, 3, 4, 5}

from sentimentops.training.evaluate import mcnemar


def test_mcnemar_four_cell_table_is_complete():
    result = mcnemar(
        ["positive"] * 5 + ["negative"] * 2,
        ["positive", "positive", "negative", "positive", "negative", "positive", "positive"],
        ["positive", "negative", "negative", "negative", "positive", "positive", "negative"],
    )
    assert sum(result["contingency"].values()) == 7
    assert result["total_examples"] == 7
    assert result["exact_two_sided_p_value"] != result["chi_square_continuity_corrected"]


def test_mcnemar_rejects_unpaired_lengths():
    try:
        mcnemar(["positive"], ["positive"], [])
    except ValueError as error:
        assert "same length" in str(error)
    else:
        raise AssertionError("Expected unequal inputs to be rejected")

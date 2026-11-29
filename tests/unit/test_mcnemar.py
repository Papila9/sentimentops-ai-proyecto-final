from sentimentops.training.evaluate import mcnemar


def test_mcnemar_reports_contingency_and_limitation():
    result = mcnemar(["a", "a", "b", "b"], ["a", "b", "b", "a"], ["b", "b", "b", "b"])
    assert result["contingency"]["left_correct_right_wrong"] == 1
    assert "Not a direct test" in result["interpretation"]

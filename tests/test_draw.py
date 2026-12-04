import pytest

from wichtel.draw import make_assignment


@pytest.mark.parametrize("n", [3, 4, 5, 10, 31])
def test_assignment_is_valid(n):
    ids = list(range(100, 100 + n))
    for _ in range(200):
        result = make_assignment(ids)
        assert sorted(result) == ids  # jeder schenkt
        assert sorted(result.values()) == ids  # jeder wird beschenkt
        assert all(giver != receiver for giver, receiver in result.items())


def test_assignment_is_single_cycle():
    ids = list(range(8))
    result = make_assignment(ids)
    seen, current = set(), ids[0]
    while current not in seen:
        seen.add(current)
        current = result[current]
    assert seen == set(ids)


def test_assignment_varies():
    ids = list(range(6))
    outcomes = {tuple(sorted(make_assignment(ids).items())) for _ in range(100)}
    assert len(outcomes) > 10


@pytest.mark.parametrize("ids", [[], [1], [1, 2], [1, 1, 2]])
def test_assignment_rejects_invalid_input(ids):
    with pytest.raises(ValueError):
        make_assignment(ids)

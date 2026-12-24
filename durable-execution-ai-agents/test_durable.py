from concurrent.futures import ThreadPoolExecutor

import pytest

from bank import Bank, KeyConflict
from experiment import CASES, STRATEGIES, run

EXPECTED = {"no key": (1, 2, 2), "new key each try": (1, 2, 2), "saved key": (1, 1, 2), "look first, then saved key": (1, 1, 1)}


@pytest.fixture(scope="module")
def table():
    return run()


@pytest.mark.parametrize("strategy", STRATEGIES)
def test_payments_after_a_real_crash(table, strategy):
    assert tuple(table[strategy, case] for case in CASES) == EXPECTED[strategy]


def test_key_reused_for_another_amount_is_an_error(tmp_path):
    bank = Bank(tmp_path / "b.db", 0)
    bank.pay("771", 450, "k1")
    with pytest.raises(KeyConflict):
        bank.pay("771", 540, "k1")
    assert bank.count("771") == 1


def test_two_workers_with_the_same_key_pay_once(tmp_path):
    Bank(tmp_path / "b.db", 0)
    with ThreadPoolExecutor(8) as pool:
        receipts = list(pool.map(lambda _: Bank(tmp_path / "b.db", 0).pay("771", 450, "k1"), range(8)))
    assert len(set(receipts)) == 1 and Bank(tmp_path / "b.db", 0).count("771") == 1

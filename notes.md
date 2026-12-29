## Problems and fixes

- Breaker wrote a wrong test: it expected count_vowels('café') == 2, although its
  own comment said é does not count. This made a correct fix look broken.
  Solution: added a Judge that decides whether the fix or the test is wrong.

- Judge gave different answers to the same question (ASK HUMAN, then REJECT) even
  at temperature 0. It happened only on the unclear case.
  Solution: ask 3 times; any disagreement goes to a human.
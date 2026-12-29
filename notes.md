## Problems and fixes

- Breaker wrote a wrong test: it expected count_vowels('café') == 2, although its
  own comment said é does not count. This made a correct fix look broken.
  Solution: added a Judge that decides whether the fix or the test is wrong.

- Judge gave different answers to the same question (ASK HUMAN, then REJECT) even
  at temperature 0. It happened only on the unclear case.
  Solution: ask 3 times; any disagreement goes to a human.

- A failed attack test did not show whether the fix was bad or the test was unfair.
  Solution: run the failed tests on the old code too. If they passed before,
  the fix broke something and is rejected without asking the Judge.
- My exam counted a harmless change (5 to 5.0) as a false fix. Added a separate
  "needless change" mark, which removed the single AI's only false fix.